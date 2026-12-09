"""Shared pytest fixtures for Mindovent."""

from collections.abc import Callable

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from tests.factories import AdminFactory, OrganizerFactory, UserFactory


@pytest.fixture
def api_client() -> APIClient:
    """Return an unauthenticated DRF APIClient."""
    return APIClient()


@pytest.fixture
def attendee_user(db):
    """Create and return an ATTENDEE user."""
    return UserFactory()


@pytest.fixture
def organizer_user(db):
    """Create and return an ORGANIZER user."""
    return OrganizerFactory()


@pytest.fixture
def admin_user(db):
    """Create and return an ADMIN user."""
    return AdminFactory()


@pytest.fixture
def auth_client() -> Callable[[object], APIClient]:
    """Factory fixture returning an APIClient authenticated via JWT for a given user."""

    def _make_client(user) -> APIClient:
        client = APIClient()
        refresh = RefreshToken.for_user(user)
        refresh["role"] = user.role
        refresh["email"] = user.email
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")
        return client

    return _make_client
