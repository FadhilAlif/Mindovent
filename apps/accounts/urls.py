"""URL routes for apps.accounts."""

from django.urls import path

from apps.accounts.views import (
    LoginAPIView,
    LogoutAPIView,
    MeAPIView,
    RegisterAPIView,
    TokenRefreshAPIView,
)

urlpatterns = [
    path("register/", RegisterAPIView.as_view(), name="auth-register"),
    path("login/", LoginAPIView.as_view(), name="auth-login"),
    path("refresh/", TokenRefreshAPIView.as_view(), name="auth-refresh"),
    path("logout/", LogoutAPIView.as_view(), name="auth-logout"),
    path("me/", MeAPIView.as_view(), name="auth-me"),
]
