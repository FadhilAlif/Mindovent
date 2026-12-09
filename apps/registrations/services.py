"""Concurrency-safe business logic and write services for Attendee Registrations."""

import secrets
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.common.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationDomainError,
)
from apps.events.models import Event, EventStatus
from apps.events.services import ensure_can_manage_event
from apps.registrations.models import (
    ACTIVE_REGISTRATION_STATUSES,
    Registration,
    RegistrationStatus,
)


def _generate_unique_ticket_code() -> str:
    """Generate a unique server-issued ticket code formatted as MND-XXXXXXXX."""
    for _ in range(10):
        candidate = f"MND-{secrets.token_hex(4).upper()}"
        if not Registration.objects.filter(ticket_code=candidate).exists():
            return candidate
    return f"MND-{secrets.token_hex(6).upper()}"[:20]


def register_for_event(*, event_id: UUID | str, user, notes: str = "") -> Registration:
    """Register an authenticated user for an event atomically enforcing BR-11..BR-14."""
    if not user or not user.is_authenticated:
        raise PermissionDeniedError("Authentication is required to register.")

    with transaction.atomic():
        event = Event.objects.select_for_update().filter(id=event_id).first()
        if event is None:
            raise NotFoundError("Event was not found.")

        if event.status != EventStatus.PUBLISHED or event.end_date <= timezone.now():
            raise ValidationDomainError(
                "This event is not open for registration.",
                code="EVENT_NOT_OPEN",
                details={"event": ["Event must be published and not yet ended."]},
            )

        if event.owner_id == user.id:
            raise ValidationDomainError(
                "Event owners cannot register as attendees for their own event.",
                code="OWNER_CANNOT_REGISTER",
                details={"user": ["Event owner cannot register for their own event."]},
            )

        if Registration.objects.filter(
            event=event,
            user=user,
            status__in=ACTIVE_REGISTRATION_STATUSES,
        ).exists():
            raise ConflictError(
                "You already have an active registration for this event.",
                code="DUPLICATE_REGISTRATION",
                details={"event": ["Duplicate active registration is not allowed."]},
            )

        active_count = Registration.objects.filter(
            event=event,
            status__in=ACTIVE_REGISTRATION_STATUSES,
        ).count()
        if active_count >= event.capacity:
            raise ConflictError(
                "Event capacity is full.",
                code="CAPACITY_EXCEEDED",
                details={"event": [f"All {event.capacity} seats are currently occupied."]},
            )

        try:
            registration = Registration.objects.create(
                event=event,
                user=user,
                status=RegistrationStatus.REGISTERED,
                ticket_code=_generate_unique_ticket_code(),
                notes=notes.strip(),
            )
        except IntegrityError as exc:
            raise ConflictError(
                "You already have an active registration for this event.",
                code="DUPLICATE_REGISTRATION",
                details={"event": ["Duplicate active registration is not allowed."]},
            ) from exc

    return registration


def cancel_registration(*, registration_id: UUID | str, actor) -> Registration:
    """Cancel a REGISTERED ticket (releasing its seat immediately) per BR-14."""
    if not actor or not actor.is_authenticated:
        raise PermissionDeniedError("Authentication is required.")

    with transaction.atomic():
        registration = (
            Registration.objects.select_for_update()
            .select_related("event", "user")
            .filter(id=registration_id)
            .first()
        )
        if registration is None:
            raise NotFoundError("Registration was not found.")

        is_ticket_owner = registration.user_id == actor.id
        is_event_owner = registration.event.owner_id == actor.id
        is_admin = getattr(actor, "role", None) == UserRole.ADMIN or actor.is_superuser
        if not (is_ticket_owner or is_event_owner or is_admin):
            raise PermissionDeniedError("You do not have permission to cancel this registration.")

        if registration.status == RegistrationStatus.CANCELLED:
            raise ValidationDomainError(
                "Registration is already cancelled.",
                details={"status": ["Ticket is already cancelled."]},
            )

        if registration.status == RegistrationStatus.CHECKED_IN:
            raise ValidationDomainError(
                "Checked-in registrations cannot be cancelled.",
                details={"status": ["Cannot cancel a checked-in ticket."]},
            )

        registration.status = RegistrationStatus.CANCELLED
        registration.cancelled_at = timezone.now()
        registration.save(update_fields=["status", "cancelled_at", "updated_at"])

    return registration


def check_in_registration(*, registration_id: UUID | str, actor) -> Registration:
    """Mark a REGISTERED attendee as CHECKED_IN (Event Owner or Admin only)."""
    with transaction.atomic():
        registration = (
            Registration.objects.select_for_update()
            .select_related("event", "user")
            .filter(id=registration_id)
            .first()
        )
        if registration is None:
            raise NotFoundError("Registration was not found.")

        ensure_can_manage_event(event=registration.event, actor=actor)

        if registration.status == RegistrationStatus.CANCELLED:
            raise ValidationDomainError(
                "Cancelled registrations cannot be checked in.",
                details={"status": ["Cannot check in a cancelled ticket."]},
            )

        if registration.status == RegistrationStatus.CHECKED_IN:
            raise ValidationDomainError(
                "Attendee is already checked in.",
                details={"status": ["Ticket is already checked in."]},
            )

        registration.status = RegistrationStatus.CHECKED_IN
        registration.checked_in_at = timezone.now()
        registration.save(update_fields=["status", "checked_in_at", "updated_at"])

    return registration
