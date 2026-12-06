"""Read selectors for apps.registrations."""

from uuid import UUID

from django.db.models import QuerySet

from apps.common.exceptions import NotFoundError
from apps.events.models import Event
from apps.events.services import ensure_can_manage_event
from apps.registrations.models import Registration


def list_registrations_for_event(*, event_id: UUID | str, actor) -> QuerySet[Registration]:
    """Return all registrations for an event, restricted to Event Owner or Admin (BR-05)."""
    event = Event.objects.filter(id=event_id).first()
    if event is None:
        raise NotFoundError("Event was not found.")
    ensure_can_manage_event(event=event, actor=actor)
    return (
        Registration.objects.filter(event_id=event.id)
        .select_related("event", "user")
        .order_by("-registered_at")
    )


def list_registrations_for_user(*, user) -> QuerySet[Registration]:
    """Return all registrations belonging to the authenticated user."""
    return (
        Registration.objects.filter(user_id=user.id)
        .select_related("event", "event__owner", "user")
        .order_by("-registered_at")
    )


def get_registration_by_id(*, registration_id: UUID | str) -> Registration:
    """Fetch a single registration with related event and user, or raise NotFoundError."""
    registration = (
        Registration.objects.select_related("event", "user").filter(id=registration_id).first()
    )
    if registration is None:
        raise NotFoundError("Registration was not found.")
    return registration
