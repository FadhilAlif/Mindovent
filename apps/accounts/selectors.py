"""Read selectors for apps.accounts."""

from uuid import UUID

from apps.accounts.models import User


def get_user_by_id(*, user_id: UUID | str) -> User | None:
    """Return a user matching the given UUID, or None."""
    return User.objects.filter(id=user_id).first()


def get_user_by_email(*, email: str) -> User | None:
    """Return a user matching email case-insensitively, or None."""
    normalized = email.strip().lower()
    if not normalized:
        return None
    return User.objects.filter(email__iexact=normalized).first()
