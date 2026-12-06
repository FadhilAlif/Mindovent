"""Unit tests for accounts services, RBAC permissions, and live DB healthcheck."""

from types import SimpleNamespace

import pytest
from django.test import RequestFactory

from apps.accounts import selectors, services
from apps.accounts.models import UserRole
from apps.common.exceptions import ConflictError, ValidationDomainError
from apps.common.permissions import (
    IsAdminRole,
    IsEventOwnerOrAdmin,
    IsOrganizerOrAdmin,
    IsOwnerOrAdmin,
    IsSpeakerOwnerOrAdmin,
)


@pytest.mark.django_db
class TestAccountsServicesAndSelectors:
    def test_service_blocks_admin_self_registration_directly(self):
        with pytest.raises(ValidationDomainError) as exc_info:
            services.register_user(
                email="admin-attempt@mindo.io",
                password="StrongPassword123!",
                full_name="Attempt Admin",
                role=UserRole.ADMIN,
            )
        assert "role" in exc_info.value.details

    def test_service_blocks_short_full_name_and_duplicate_email(self):
        with pytest.raises(ValidationDomainError):
            services.register_user(
                email="short@mindo.io",
                password="StrongPassword123!",
                full_name="A",
                role=UserRole.ATTENDEE,
            )

        user = services.register_user(
            email="Unique@Mindo.io",
            password="StrongPassword123!",
            full_name="Valid User",
            role=UserRole.ATTENDEE,
        )
        assert selectors.get_user_by_id(user_id=user.id) == user
        assert selectors.get_user_by_email(email="unique@mindo.io") == user

        with pytest.raises(ConflictError) as exc_info:
            services.register_user(
                email="unique@mindo.io",
                password="StrongPassword123!",
                full_name="Duplicate User",
                role=UserRole.ATTENDEE,
            )
        assert exc_info.value.code == "DUPLICATE_EMAIL"

    def test_live_postgres_healthcheck_returns_200(self, api_client):
        response = api_client.get("/api/health/")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy", "database": "ok"}


@pytest.mark.django_db
class TestRBACPermissions:
    def _req(self, method: str, user):
        factory = RequestFactory()
        request = getattr(factory, method.lower())("/dummy/")
        request.user = user
        return request

    def test_is_admin_role(self, attendee_user, organizer_user, admin_user):
        perm = IsAdminRole()
        assert perm.has_permission(self._req("GET", attendee_user), None) is False
        assert perm.has_permission(self._req("GET", organizer_user), None) is False
        assert perm.has_permission(self._req("GET", admin_user), None) is True

    def test_is_organizer_or_admin(self, attendee_user, organizer_user, admin_user):
        perm = IsOrganizerOrAdmin()
        assert perm.has_permission(self._req("GET", attendee_user), None) is True
        assert perm.has_permission(self._req("POST", attendee_user), None) is False
        assert perm.has_permission(self._req("POST", organizer_user), None) is True
        assert perm.has_permission(self._req("POST", admin_user), None) is True

    def test_object_ownership_permissions(self, attendee_user, organizer_user, admin_user):
        other_organizer = SimpleNamespace(
            id="other-id", role=UserRole.ORGANIZER, is_authenticated=True, is_superuser=False
        )
        owned_obj = SimpleNamespace(owner_id=organizer_user.id)
        event_child = SimpleNamespace(event=owned_obj)

        owner_perm = IsOwnerOrAdmin()
        assert IsSpeakerOwnerOrAdmin is IsOwnerOrAdmin
        assert (
            owner_perm.has_object_permission(self._req("GET", attendee_user), None, owned_obj)
            is True
        )
        assert (
            owner_perm.has_object_permission(self._req("PATCH", other_organizer), None, owned_obj)
            is False
        )
        assert (
            owner_perm.has_object_permission(self._req("PATCH", organizer_user), None, owned_obj)
            is True
        )
        assert (
            owner_perm.has_object_permission(self._req("DELETE", admin_user), None, owned_obj)
            is True
        )

        event_perm = IsEventOwnerOrAdmin()
        assert (
            event_perm.has_object_permission(self._req("PATCH", other_organizer), None, event_child)
            is False
        )
        assert (
            event_perm.has_object_permission(self._req("PATCH", organizer_user), None, event_child)
            is True
        )
        assert (
            event_perm.has_object_permission(self._req("DELETE", admin_user), None, event_child)
            is True
        )
