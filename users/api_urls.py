from django.urls import path

from . import api_views as v

urlpatterns = [
    path("session/", v.SessionView.as_view(), name="session"),
    path("register/", v.RegisterView.as_view(), name="register"),
    path("activate/", v.ActivateView.as_view(), name="activate"),
    path("activate/resend/", v.ResendActivationView.as_view(), name="activate-resend"),
    path("login/", v.LoginView.as_view(), name="login"),
    path("logout/", v.LogoutView.as_view(), name="logout"),
    path("password-reset/", v.PasswordResetView.as_view(), name="password-reset"),
    path("password-reset/confirm/", v.PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("me/", v.MeView.as_view(), name="me"),
    path("me/password/", v.ChangePasswordView.as_view(), name="change-password"),
    path("me/delete/", v.DeleteAccountView.as_view(), name="delete-account"),
]
