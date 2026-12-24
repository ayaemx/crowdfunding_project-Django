"""Account API: session-cookie auth with CSRF, email activation and password reset.

Design notes
- Responses never reveal whether an email has an account (register, login and
  password reset all answer the same way for known and unknown addresses).
  They also take the same time: passwords are hashed either way and email goes out later.
- Login, registration and reset are rate limited per client, and sign-in also per account.
- Sessions live in an HttpOnly cookie; the browser's JavaScript never sees them.
"""

import logging

from django.conf import settings
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from crowdfunding_projectt.observability import security_event

from . import lockout
from .mailer import later
from .serializers import (
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    EmailSerializer,
    LoginSerializer,
    MeSerializer,
    PasswordResetConfirmSerializer,
    RegisterSerializer,
    TokenSerializer,
    run_password_validators,
)
from .tokens import account_activation_token

User = get_user_model()
log = logging.getLogger(__name__)


def _user_from_uid(uid):
    try:
        return User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        return None


def _link(path, user, generator):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return f"{settings.SITE_URL}{path}?uid={uid}&token={generator.make_token(user)}"


def _send(user, subject, body):
    later(_deliver, user.email, subject, body)


def _deliver(address, subject, body):
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [address], fail_silently=False)
    except Exception:  # an email outage must not break sign-up; it's logged for the operator
        log.exception("Could not send '%s' email", subject)


def send_activation(user):
    link = _link("/activate", user, account_activation_token)
    _send(
        user,
        f"Activate your {settings.SITE_NAME} account",
        f"Hi {user.first_name},\n\nConfirm your email to start backing and creating campaigns:\n{link}\n\n"
        "The link works once and expires in 24 hours. If you didn't sign up, you can ignore this email.",
    )


def me(request):
    return MeSerializer(request.user, context={"request": request}).data


class Throttled(APIView):
    """Base for public auth endpoints: everyone may call them, within limits."""

    permission_classes = [permissions.AllowAny]


@method_decorator(ensure_csrf_cookie, name="get")
class SessionView(APIView):
    """GET: who am I (and set the CSRF cookie the app needs for writes)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"user": me(request) if request.user.is_authenticated else None})


class RegisterView(Throttled):
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        existing = User.objects.filter(email__iexact=data["email"]).first()
        if existing is None:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=data["email"],
                    password=data["password"],
                    first_name=data["first_name"].strip(),
                    last_name=data["last_name"].strip(),
                    phone_number=data["phone_number"],
                    is_active=False,
                )
            send_activation(user)
        else:
            User().set_password(data["password"])  # same hashing time as a new account
            if not existing.is_active:
                send_activation(existing)
        # Same answer either way, so this endpoint can't be used to find accounts.
        return Response(
            {"detail": "Check your inbox: we sent a link to activate your account."},
            status=status.HTTP_201_CREATED,
        )


class ActivateView(Throttled):
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _user_from_uid(serializer.validated_data["uid"])
        if not user or not account_activation_token.check_token(user, serializer.validated_data["token"]):
            raise ValidationError({"detail": "This activation link is invalid or has expired."})
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return Response({"user": me(request)})


class ResendActivationView(Throttled):
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data["email"], is_active=False).first()
        if user:
            send_activation(user)
        return Response({"detail": "If that account is waiting for activation, a new link is on its way."})


class LoginView(Throttled):
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]
        if lockout.is_locked(email):
            security_event("login_blocked", request, account=email)
            return Response(
                {"error": {
                    "code": "throttled",
                    "message": "Too many attempts for this account. Wait 15 minutes, or reset your password.",
                }},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )  # fmt: skip
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            User().set_password(password)  # spend the same hashing time as a real check
        if user is None or not user.check_password(password):
            failures = lockout.record_failure(email)
            security_event("login_failed", request, account=email, failures=failures)
            raise ValidationError({"detail": "Email or password is incorrect."})
        # Only someone who knows the password learns that the account is inactive.
        if not user.is_active:
            return Response(
                {"error": {"code": "inactive", "message": "Activate your account first: check your inbox for our email."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        lockout.clear(email)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        security_event("login_ok", request, account=email, level=logging.INFO, staff=user.is_staff)
        return Response({"user": me(request)})


class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        logout(request)
        return Response({"user": None})


class PasswordResetView(Throttled):
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data["email"], is_active=True).first()
        if user:
            link = _link("/reset-password", user, default_token_generator)
            _send(
                user,
                f"Reset your {settings.SITE_NAME} password",
                f"Hi {user.first_name},\n\nChoose a new password here:\n{link}\n\n"
                "The link works once and expires in 24 hours. If you didn't ask for this, ignore this email; "
                "your password stays the same.",
            )
        return Response({"detail": "If an account uses that email, a reset link is on its way."})


class PasswordResetConfirmView(Throttled):
    throttle_scope = "password_reset"

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = _user_from_uid(data["uid"])
        if not user or not default_token_generator.check_token(user, data["token"]):
            raise ValidationError({"detail": "This reset link is invalid or has expired."})
        try:
            run_password_validators(data["password"], user)
        except ValidationError as exc:
            raise ValidationError({"password": exc.detail})
        user.set_password(data["password"])
        user.save(update_fields=["password"])  # also invalidates the link and other sessions
        lockout.clear(user.email)
        security_event("password_reset", request, account=user.email, level=logging.INFO)
        return Response({"detail": "Password updated. You can sign in now."})


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = (JSONParser, MultiPartParser, FormParser)

    def get(self, request):
        return Response(me(request))

    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "login"

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            raise ValidationError({"current_password": "That isn't your current password."})
        try:
            run_password_validators(serializer.validated_data["new_password"], request.user)
        except ValidationError as exc:
            raise ValidationError({"new_password": exc.detail})
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)  # stay signed in here, sign out elsewhere
        security_event("password_changed", request, level=logging.INFO)
        return Response({"detail": "Password changed."})


class DeleteAccountView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "login"

    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["password"]):
            raise ValidationError({"password": "That password isn't right."})
        user = request.user
        if user.projects.filter(is_active=True, is_hidden=False).exclude(donations=None).exists():
            raise ValidationError(
                {"detail": "You have campaigns with backers. Cancel or finish them before deleting your account."}
            )
        security_event("account_deleted", request, level=logging.INFO)
        logout(request)
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
