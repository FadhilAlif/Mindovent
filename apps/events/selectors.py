"""Read selectors and optimized queryset annotations for apps.events."""

from uuid import UUID

from django.db.models import BooleanField, Case, Count, F, IntegerField, Q, QuerySet, Value, When
from django.db.models.functions import Greatest

from apps.accounts.models import UserRole
from apps.common.exceptions import NotFoundError
from apps.events.models import Event, EventStatus, Track

ACTIVE_REGISTRATION_STATUSES = ("REGISTERED", "CHECKED_IN")


def get_active_registration_count(*, event: Event) -> int:
    """Return active registration count (REGISTERED + CHECKED_IN) for an event."""
    if "registrations" not in Event._meta.fields_map:
        return 0
    return event.registrations.filter(status__in=ACTIVE_REGISTRATION_STATUSES).count()


def annotate_event_metrics(queryset: QuerySet[Event]) -> QuerySet[Event]:
    """Annotate server-computed registration & session counters without denormalization."""
    has_registrations = "registrations" in Event._meta.fields_map
    has_sessions = "sessions" in Event._meta.fields_map

    registered_expr = (
        Count(
            "registrations",
            filter=Q(registrations__status__in=ACTIVE_REGISTRATION_STATUSES),
            distinct=True,
        )
        if has_registrations
        else Value(0, output_field=IntegerField())
    )
    session_expr = (
        Count("sessions", distinct=True) if has_sessions else Value(0, output_field=IntegerField())
    )

    return queryset.annotate(
        registered_count=registered_expr,
        session_count=session_expr,
    ).annotate(
        available_seats=Greatest(
            F("capacity") - F("registered_count"),
            Value(0),
            output_field=IntegerField(),
        ),
        is_full=Case(
            When(registered_count__gte=F("capacity"), then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        ),
    )


def _is_admin(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and (getattr(user, "role", None) == UserRole.ADMIN or user.is_superuser)
    )


def list_events_for_user(*, user) -> QuerySet[Event]:
    """Return events visible to the given user per BR-05, optimized against N+1 queries."""
    qs = annotate_event_metrics(Event.objects.select_related("owner").prefetch_related("tracks"))

    if _is_admin(user):
        return qs

    if user and user.is_authenticated and getattr(user, "role", None) == UserRole.ORGANIZER:
        return qs.filter(Q(status=EventStatus.PUBLISHED) | Q(owner_id=user.id))

    return qs.filter(status=EventStatus.PUBLISHED)


def get_event_for_user(*, event_id: UUID | str, user) -> Event:
    """Fetch a single visible event with metrics, or raise NotFoundError."""
    event = list_events_for_user(user=user).filter(id=event_id).first()
    if event is None:
        raise NotFoundError("Event was not found.")
    return event


def list_tracks_for_event(*, event_id: UUID | str, user) -> QuerySet[Track]:
    """Return tracks belonging to an event visible to the requesting user."""
    event = get_event_for_user(event_id=event_id, user=user)
    return Track.objects.filter(event_id=event.id).select_related("event")


def get_track_for_user(*, track_id: UUID | str, user) -> Track:
    """Fetch a track if its parent event is visible to the user, else raise NotFoundError."""
    track = Track.objects.select_related("event", "event__owner").filter(id=track_id).first()
    if track is None:
        raise NotFoundError("Track was not found.")
    # Enforce parent event visibility (BR-05)
    get_event_for_user(event_id=track.event_id, user=user)
    return track
