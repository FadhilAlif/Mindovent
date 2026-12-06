"""Integration tests for /api/v1/auth/ endpoints."""

import pytest
from django.core.cache import cache
from django.test import override_settings
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User, UserRole
from tests.factories import UserFactory


@pytest.mark.django_db
class TestRegisterAPI:
    url = "/api/v1/auth/register/"

    def test_register_attendee_success(self, api_client):
        payload = {
            "email": "Dev.Attendee@Mindo.io",
            "password": "ValidPassword123!",
            "full_name": "Alex Attendee",
            "role": UserRole.ATTENDEE,
            "organization": "Mindo",
        }
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "dev.attendee@mindo.io"
        assert data["role"] == UserRole.ATTENDEE
        assert "password" not in data
        assert User.objects.filter(email="dev.attendee@mindo.io").exists()

    def test_register_organizer_success(self, api_client):
        payload = {
            "email": "host@mindo.io",
            "password": "ValidPassword123!",
            "full_name": "Sam Organizer",
            "role": UserRole.ORGANIZER,
        }
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == 201
        assert response.json()["role"] == UserRole.ORGANIZER

    def test_register_rejects_admin_role(self, api_client):
        payload = {
            "email": "hacker@mindo.io",
            "password": "ValidPassword123!",
            "full_name": "Bad Actor",
            "role": UserRole.ADMIN,
        }
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == 400
        body = response.json()
        assert body["success"] is False
        assert body["error"]["code"] == "VALIDATION_ERROR"
        assert not User.objects.filter(email="hacker@mindo.io").exists()

    def test_register_rejects_case_insensitive_duplicate_email(self, api_client):
        UserFactory(email="existing@mindo.io")
        payload = {
            "email": "EXISTING@mindo.io",
            "password": "ValidPassword123!",
            "full_name": "Duplicate User",
            "role": UserRole.ATTENDEE,
        }
        response = api_client.post(self.url, payload, format="json")

        assert response.status_code == 409
        body = response.json()
        assert body["success"] is False
        assert body["error"]["code"] == "DUPLICATE_EMAIL"


@pytest.mark.django_db
class TestLoginRefreshLogoutAPI:
    login_url = "/api/v1/auth/login/"
    refresh_url = "/api/v1/auth/refresh/"
    logout_url = "/api/v1/auth/logout/"

    def test_login_returns_jwt_with_claims_case_insensitive(self, api_client):
        user = UserFactory(
            email="login@mindo.io", role=UserRole.ORGANIZER, password="SecretPass123!"
        )
        response = api_client.post(
            self.login_url,
            {"email": "LOGIN@mindo.io", "password": "SecretPass123!"},
            format="json",
        )

        assert response.status_code == 200
        data = response.json()
        assert "access" in data
        assert "refresh" in data
        assert data["user"]["id"] == str(user.id)
        decoded = AccessToken(data["access"])
        assert decoded["role"] == UserRole.ORGANIZER
        assert decoded["email"] == "login@mindo.io"

    def test_login_rejects_invalid_credentials_and_inactive_user(self, api_client):
        UserFactory(email="valid@mindo.io", password="SecretPass123!")
        bad_resp = api_client.post(
            self.login_url,
            {"email": "valid@mindo.io", "password": "WrongPassword!"},
            format="json",
        )
        assert bad_resp.status_code == 401
        assert bad_resp.json()["error"]["code"] == "AUTHENTICATION_FAILED"

        UserFactory(email="inactive@mindo.io", password="SecretPass123!", is_active=False)
        inactive_resp = api_client.post(
            self.login_url,
            {"email": "inactive@mindo.io", "password": "SecretPass123!"},
            format="json",
        )
        assert inactive_resp.status_code == 401

    def test_refresh_rotates_token_and_blacklists_previous(self, api_client):
        UserFactory(email="rot@mindo.io", password="SecretPass123!")
        login_resp = api_client.post(
            self.login_url,
            {"email": "rot@mindo.io", "password": "SecretPass123!"},
            format="json",
        )
        first_refresh = login_resp.json()["refresh"]

        refresh_resp = api_client.post(
            self.refresh_url,
            {"refresh": first_refresh},
            format="json",
        )
        assert refresh_resp.status_code == 200
        rotated_refresh = refresh_resp.json()["refresh"]
        assert rotated_refresh != first_refresh

        replay_resp = api_client.post(
            self.refresh_url,
            {"refresh": first_refresh},
            format="json",
        )
        assert replay_resp.status_code == 401

    def test_logout_blacklists_refresh_token(self, api_client, auth_client):
        user = UserFactory(email="out@mindo.io", password="SecretPass123!")
        login_resp = api_client.post(
            self.login_url,
            {"email": "out@mindo.io", "password": "SecretPass123!"},
            format="json",
        )
        refresh_token = login_resp.json()["refresh"]

        unauth_logout = api_client.post(self.logout_url, {"refresh": refresh_token}, format="json")
        assert unauth_logout.status_code == 401

        client = auth_client(user)
        logout_resp = client.post(self.logout_url, {"refresh": refresh_token}, format="json")
        assert logout_resp.status_code == 200

        reuse_resp = api_client.post(self.refresh_url, {"refresh": refresh_token}, format="json")
        assert reuse_resp.status_code == 401


@pytest.mark.django_db
class TestMeAndThrottlingAPI:
    me_url = "/api/v1/auth/me/"

    def test_me_requires_auth_and_updates_editable_fields_only(
        self, api_client, auth_client, attendee_user
    ):
        assert api_client.get(self.me_url).status_code == 401

        client = auth_client(attendee_user)
        get_resp = client.get(self.me_url)
        assert get_resp.status_code == 200
        assert get_resp.json()["email"] == attendee_user.email

        patch_resp = client.patch(
            self.me_url,
            {
                "full_name": "Updated Name",
                "organization": "Mindo Core",
                "bio": "Python developer",
                "role": UserRole.ADMIN,
                "email": "hijack@mindo.io",
            },
            format="json",
        )
        assert patch_resp.status_code == 200
        attendee_user.refresh_from_db()
        assert attendee_user.full_name == "Updated Name"
        assert attendee_user.organization == "Mindo Core"
        assert attendee_user.bio == "Python developer"
        assert attendee_user.role == UserRole.ATTENDEE
        assert attendee_user.email != "hijack@mindo.io"

    @override_settings(
        REST_FRAMEWORK={
            "DEFAULT_AUTHENTICATION_CLASSES": (
                "rest_framework_simplejwt.authentication.JWTAuthentication",
            ),
            "DEFAULT_THROTTLE_RATES": {"anon": "60/min", "user": "120/min", "auth": "2/min"},
            "EXCEPTION_HANDLER": "apps.common.exceptions.custom_exception_handler",
        }
    )
    def test_auth_endpoint_rate_limiting(self, api_client):
        cache.clear()
        url = "/api/v1/auth/login/"
        payload = {"email": "missing@mindo.io", "password": "wrong"}

        assert api_client.post(url, payload, format="json").status_code == 401
        assert api_client.post(url, payload, format="json").status_code == 401
        throttled = api_client.post(url, payload, format="json")
        assert throttled.status_code == 429
        assert throttled.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        cache.clear()
