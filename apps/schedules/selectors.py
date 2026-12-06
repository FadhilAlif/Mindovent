"""Read selectors for apps.schedules."""

from uuid import UUID

from django.db.models import QuerySet

from apps.common.exceptions import NotFoundError
from apps.events.selectors import get_event_for_user
from apps.schedules.models import Session, Speaker


def list_speakers() -> QuerySet[Speaker]:
    """Return all speakers ordered by name with owner preloaded."""
    return Speaker.objects.select_related("owner").order_by("name")


def get_speaker_by_id(*, speaker_id: UUID | str) -> Speaker:
    """Return a single speaker by ID or raise NotFoundError."""
    speaker = Speaker.objects.select_related("owner").filter(id=speaker_id).first()
    if speaker is None:
        raise NotFoundError("Speaker was not found.")
    return speaker


def list_sessions_for_event(*, event_id: UUID | str, user) -> QuerySet[Session]:
    """Return chronological sessions for an event visible to the requesting user."""
    event = get_event_for_user(event_id=event_id, user=user)
    return (
        Session.objects.filter(event_id=event.id)
        .select_related("event", "track")
        .prefetch_related("speakers")
        .order_by("start_time", "title")
    )


def get_session_for_user(*, session_id: UUID | str, user) -> Session:
    """Return a session if its parent event is visible to the requesting user."""
    session = (
        Session.objects.select_related("event", "event__owner", "track")
        .prefetch_related("speakers")
        .filter(id=session_id)
        .first()
    )
    if session is None:
        raise NotFoundError("Session was not found.")
    get_event_for_user(event_id=session.event_id, user=user)
    return session
