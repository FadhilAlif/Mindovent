"""Business logic and atomic write services for Event and Track management."""

import re
import uuid
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from apps.accounts.models import UserRole
from apps.common.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationDomainError,
)
from apps.events.models import Event, EventStatus, Track
from apps.events.selectors import get_active_registration_count

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_URL_VALIDATOR = URLValidator()
_UNSET = object()


def _ensure_organizer_or_admin(*, actor) -> None:
    if not actor or not actor.is_authenticated:
        raise PermissionDeniedError("Authentication is required.")
    if (
        getattr(actor, "role", None) not in {UserRole.ORGANIZER, UserRole.ADMIN}
        and not actor.is_superuser
    ):
        raise PermissionDeniedError("Only organizers or admins can manage events.")


def ensure_can_manage_event(*, event: Event, actor) -> None:
    """Enforce BR-05 ownership check for mutations on an Event or its child objects."""
    if not actor or not actor.is_authenticated:
        raise PermissionDeniedError("Authentication is required.")
    if getattr(actor, "role", None) == UserRole.ADMIN or actor.is_superuser:
        return
    if event.owner_id != actor.id:
        raise PermissionDeniedError("You do not have permission to manage this event.")


def _validate_event_rules(
    *,
    title: str,
    start_date,
    end_date,
    capacity: int,
    is_online: bool,
    venue_name: str,
    venue_address: str,
    online_url: str,
) -> None:
    errors: dict[str, list[str]] = {}

    if len(title.strip()) < 3:
        errors["title"] = ["Title must be at least 3 characters long."]

    if start_date is None or end_date is None or end_date <= start_date:
        errors["end_date"] = ["End date must be after start date."]

    if capacity is None or capacity < 1:
        errors["capacity"] = ["Capacity must be at least 1."]

    if is_online:
        cleaned_url = (online_url or "").strip()
        if not cleaned_url:
            errors["online_url"] = ["Online URL is required for online events."]
        else:
            try:
                _URL_VALIDATOR(cleaned_url)
            except DjangoValidationError:
                errors["online_url"] = ["Enter a valid URL."]
    else:
        if not (venue_name or "").strip():
            errors["venue_name"] = ["Venue name is required for in-person events."]
        if not (venue_address or "").strip():
            errors["venue_address"] = ["Venue address is required for in-person events."]

    if errors:
        raise ValidationDomainError(
            "Event data failed validation.",
            details=errors,
        )


def _generate_unique_slug(title: str, *, exclude_id: UUID | None = None) -> str:
    base_slug = slugify(title)[:190] or f"event-{uuid.uuid4().hex[:8]}"
    candidate = base_slug
    counter = 1
    qs = Event.objects.all()
    if exclude_id is not None:
        qs = qs.exclude(id=exclude_id)

    while qs.filter(slug=candidate).exists():
        suffix = f"-{counter}"
        candidate = f"{base_slug[: 220 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


def create_event(
    *,
    owner,
    title: str,
    start_date,
    end_date,
    capacity: int,
    description: str = "",
    status: str = EventStatus.DRAFT,
    is_online: bool = False,
    venue_name: str = "",
    venue_address: str = "",
    venue_city: str = "",
    online_url: str = "",
) -> Event:
    """Create a new Event enforcing BR-02 and BR-05."""
    _ensure_organizer_or_admin(actor=owner)

    if status not in {EventStatus.DRAFT, EventStatus.PUBLISHED}:
        raise ValidationDomainError(
            "New events can only start in DRAFT or PUBLISHED status.",
            details={"status": ["Initial status must be DRAFT or PUBLISHED."]},
        )

    _validate_event_rules(
        title=title,
        start_date=start_date,
        end_date=end_date,
        capacity=capacity,
        is_online=is_online,
        venue_name=venue_name,
        venue_address=venue_address,
        online_url=online_url,
    )

    with transaction.atomic():
        slug = _generate_unique_slug(title)
        event = Event.objects.create(
            owner=owner,
            title=title.strip(),
            slug=slug,
            description=description.strip(),
            start_date=start_date,
            end_date=end_date,
            capacity=capacity,
            status=status,
            is_online=is_online,
            venue_name=venue_name.strip(),
            venue_address=venue_address.strip(),
            venue_city=venue_city.strip(),
            online_url=online_url.strip(),
        )
    return event


def update_event(
    *,
    event_id: UUID | str,
    actor,
    title: str | object = _UNSET,
    description: str | object = _UNSET,
    start_date: object = _UNSET,
    end_date: object = _UNSET,
    capacity: int | object = _UNSET,
    is_online: bool | object = _UNSET,
    venue_name: str | object = _UNSET,
    venue_address: str | object = _UNSET,
    venue_city: str | object = _UNSET,
    online_url: str | object = _UNSET,
) -> Event:
    """Update an Event inside an atomic lock enforcing BR-02, BR-03, and BR-05."""
    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        ensure_can_manage_event(event=event, actor=actor)

        new_title = event.title if title is _UNSET else str(title).strip()
        new_description = event.description if description is _UNSET else str(description).strip()
        new_start = event.start_date if start_date is _UNSET else start_date
        new_end = event.end_date if end_date is _UNSET else end_date
        new_capacity = event.capacity if capacity is _UNSET else capacity
        new_is_online = event.is_online if is_online is _UNSET else bool(is_online)
        new_venue_name = event.venue_name if venue_name is _UNSET else str(venue_name).strip()
        new_venue_address = (
            event.venue_address if venue_address is _UNSET else str(venue_address).strip()
        )
        new_venue_city = event.venue_city if venue_city is _UNSET else str(venue_city).strip()
        new_online_url = event.online_url if online_url is _UNSET else str(online_url).strip()

        _validate_event_rules(
            title=new_title,
            start_date=new_start,
            end_date=new_end,
            capacity=new_capacity,
            is_online=new_is_online,
            venue_name=new_venue_name,
            venue_address=new_venue_address,
            online_url=new_online_url,
        )

        active_count = get_active_registration_count(event=event)
        if new_capacity < active_count:
            raise ValidationDomainError(
                f"Capacity cannot be less than {active_count} active registrations.",
                details={
                    "capacity": [
                        f"Capacity cannot be lowered below {active_count} active registrations."
                    ]
                },
            )

        if new_title != event.title:
            event.slug = _generate_unique_slug(new_title, exclude_id=event.id)

        event.title = new_title
        event.description = new_description
        event.start_date = new_start
        event.end_date = new_end
        event.capacity = new_capacity
        event.is_online = new_is_online
        event.venue_name = new_venue_name
        event.venue_address = new_venue_address
        event.venue_city = new_venue_city
        event.online_url = new_online_url
        event.save()

    return event


def publish_event(*, event_id: UUID | str, actor) -> Event:
    """Transition a DRAFT event to PUBLISHED."""
    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        ensure_can_manage_event(event=event, actor=actor)

        if event.status in {EventStatus.CANCELLED, EventStatus.COMPLETED}:
            raise ValidationDomainError(
                f"Cannot publish an event in {event.status} status.",
                details={"status": [f"Cannot transition from {event.status} to PUBLISHED."]},
            )

        if event.status != EventStatus.PUBLISHED:
            event.status = EventStatus.PUBLISHED
            event.save(update_fields=["status", "updated_at"])

    return event


def cancel_event(*, event_id: UUID | str, actor) -> Event:
    """Transition an event to CANCELLED."""
    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        ensure_can_manage_event(event=event, actor=actor)

        if event.status == EventStatus.COMPLETED:
            raise ValidationDomainError(
                "Completed events cannot be cancelled.",
                details={"status": ["Cannot cancel a COMPLETED event."]},
            )

        if event.status != EventStatus.CANCELLED:
            event.status = EventStatus.CANCELLED
            event.save(update_fields=["status", "updated_at"])

    return event


def delete_event(*, event_id: UUID | str, actor) -> None:
    """Delete an event atomically only when 0 active registrations exist (BR-04)."""
    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        ensure_can_manage_event(event=event, actor=actor)

        active_count = get_active_registration_count(event=event)
        if active_count > 0:
            raise ConflictError(
                "Cannot delete an event with active registrations. Cancel the event instead.",
                code="EVENT_HAS_ACTIVE_REGISTRATIONS",
                details={
                    "event": [
                        f"Event has {active_count} active registrations and cannot be hard-deleted."
                    ]
                },
            )

        event.delete()


def _validate_track_fields(*, name: str, color_code: str) -> None:
    errors: dict[str, list[str]] = {}
    if len(name.strip()) < 2:
        errors["name"] = ["Track name must be at least 2 characters long."]
    if not HEX_COLOR_RE.match(color_code.strip()):
        errors["color_code"] = ["Color code must be a valid hex color (e.g. #2563EB)."]
    if errors:
        raise ValidationDomainError("Track data failed validation.", details=errors)


def create_track(
    *,
    event_id: UUID | str,
    actor,
    name: str,
    description: str = "",
    room_name: str = "",
    color_code: str = "#2563EB",
) -> Track:
    """Create a Track under an Event enforcing BR-05 and BR-06."""
    cleaned_name = name.strip()
    cleaned_color = color_code.strip()
    _validate_track_fields(name=cleaned_name, color_code=cleaned_color)

    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        ensure_can_manage_event(event=event, actor=actor)

        if Track.objects.filter(event=event, name__iexact=cleaned_name).exists():
            raise ConflictError(
                "A track with this name already exists for this event.",
                code="DUPLICATE_TRACK",
                details={"name": ["Track name must be unique within the event."]},
            )

        try:
            track = Track.objects.create(
                event=event,
                name=cleaned_name,
                description=description.strip(),
                room_name=room_name.strip(),
                color_code=cleaned_color,
            )
        except IntegrityError as exc:
            raise ConflictError(
                "A track with this name already exists for this event.",
                code="DUPLICATE_TRACK",
                details={"name": ["Track name must be unique within the event."]},
            ) from exc

    return track


def update_track(
    *,
    track_id: UUID | str,
    actor,
    name: str | object = _UNSET,
    description: str | object = _UNSET,
    room_name: str | object = _UNSET,
    color_code: str | object = _UNSET,
) -> Track:
    """Update a Track enforcing BR-05 and BR-06."""
    with transaction.atomic():
        track = (
            Track.objects.select_for_update().select_related("event").filter(id=track_id).first()
        )
        if track is None:
            raise NotFoundError("Track was not found.")

        ensure_can_manage_event(event=track.event, actor=actor)

        new_name = track.name if name is _UNSET else str(name).strip()
        new_description = track.description if description is _UNSET else str(description).strip()
        new_room = track.room_name if room_name is _UNSET else str(room_name).strip()
        new_color = track.color_code if color_code is _UNSET else str(color_code).strip()

        _validate_track_fields(name=new_name, color_code=new_color)

        if (
            Track.objects.filter(event=track.event, name__iexact=new_name)
            .exclude(id=track.id)
            .exists()
        ):
            raise ConflictError(
                "A track with this name already exists for this event.",
                code="DUPLICATE_TRACK",
                details={"name": ["Track name must be unique within the event."]},
            )

        track.name = new_name
        track.description = new_description
        track.room_name = new_room
        track.color_code = new_color
        try:
            track.save()
        except IntegrityError as exc:
            raise ConflictError(
                "A track with this name already exists for this event.",
                code="DUPLICATE_TRACK",
                details={"name": ["Track name must be unique within the event."]},
            ) from exc

    return track


def delete_track(*, track_id: UUID | str, actor) -> None:
    """Delete a Track atomically after verifying event ownership."""
    with transaction.atomic():
        track = (
            Track.objects.select_for_update().select_related("event").filter(id=track_id).first()
        )
        if track is None:
            raise NotFoundError("Track was not found.")

        ensure_can_manage_event(event=track.event, actor=actor)
        track.delete()
