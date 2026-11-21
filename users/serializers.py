from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from projects.images import clean_image
from projects.serializers import absolute, clean_text

User = get_user_model()

NAME_RE = r"^[^\d<>{}\[\]\\/|@#$%^*=+_~`]{1,50}$"


def run_password_validators(password, user=None):
    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages))


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.RegexField(NAME_RE, max_length=50, error_messages={"invalid": "Enter a real name."})
    last_name = serializers.RegexField(NAME_RE, max_length=50, error_messages={"invalid": "Enter a real name."})
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    phone_number = serializers.RegexField(
        r"^01[0125][0-9]{8}$",
        required=False,
        allow_blank=True,
        error_messages={"invalid": "Use an Egyptian mobile number, like 01012345678."},
    )

    def validate_email(self, value):
        return value.strip().lower()

    def validate(self, attrs):
        probe = User(email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"])
        try:
            run_password_validators(attrs["password"], probe)
        except serializers.ValidationError as exc:
            raise serializers.ValidationError({"password": exc.detail})
        phone = attrs.get("phone_number") or None
        if phone and User.objects.filter(phone_number=phone).exists():
            raise serializers.ValidationError({"phone_number": "This number is already registered."})
        attrs["phone_number"] = phone
        return attrs


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class TokenSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)


class PasswordResetConfirmSerializer(TokenSerializer):
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)


class DeleteAccountSerializer(serializers.Serializer):
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class MeSerializer(serializers.ModelSerializer):
    """The signed-in user's own profile. Email is read-only (it is the login)."""

    first_name = serializers.RegexField(NAME_RE, max_length=50, error_messages={"invalid": "Enter a real name."})
    last_name = serializers.RegexField(NAME_RE, max_length=50, error_messages={"invalid": "Enter a real name."})
    phone_number = serializers.RegexField(
        r"^01[0125][0-9]{8}$", required=False, allow_blank=True, allow_null=True,
        error_messages={"invalid": "Use an Egyptian mobile number, like 01012345678."},
    )  # fmt: skip
    facebook_profile = serializers.RegexField(
        r"^https://(www\.|m\.)?facebook\.com/[A-Za-z0-9.\-_/?=]{2,200}$", required=False, allow_blank=True, allow_null=True,
        error_messages={"invalid": "Use a link that starts with https://facebook.com/"},
    )  # fmt: skip
    country = serializers.CharField(max_length=60, required=False, allow_blank=True, allow_null=True)
    avatar = serializers.SerializerMethodField()
    profile_picture = serializers.FileField(write_only=True, required=False, allow_null=True)
    name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "name", "phone_number", "birthdate",
            "facebook_profile", "country", "avatar", "profile_picture", "is_staff", "date_joined",
        ]  # fmt: skip
        read_only_fields = ["id", "email", "is_staff", "date_joined"]

    def get_avatar(self, obj):
        return absolute(self.context.get("request"), obj.profile_picture)

    def get_name(self, obj):
        return obj.get_full_name() or obj.username

    def validate_profile_picture(self, value):
        return clean_image(value, min_side=96) if value else None

    def validate_phone_number(self, value):
        value = value or None
        if value and User.objects.filter(phone_number=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("This number is already registered.")
        return value

    def validate_country(self, value):
        return clean_text(value) or None

    def validate_birthdate(self, value):
        from datetime import date

        if value and not (date(1900, 1, 1) <= value <= date.today()):
            raise serializers.ValidationError("Enter a real birth date.")
        return value

    def update(self, instance, validated):
        if "profile_picture" in validated:
            new = validated.pop("profile_picture")
            if instance.profile_picture:
                instance.profile_picture.delete(save=False)
            instance.profile_picture = new
        return super().update(instance, validated)
