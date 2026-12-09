"""Domain model for Attendee Registration with partial unique active constraint."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.common.models import BaseModel


class RegistrationStatus(models.TextChoices):
    """Lifecycle states for an attendee ticket registration."""

    REGISTERED = "REGISTERED", "Registered"
    CANCELLED = "CANCELLED", "Cancelled"
    CHECKED_IN = "CHECKED_IN", "Checked In"


ACTIVE_REGISTRATION_STATUSES = (
    RegistrationStatus.REGISTERED,
    RegistrationStatus.CHECKED_IN,
)


class Registration(BaseModel):
    """Attendee registration linking a User to an Event with a server-issued ticket code."""

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    status = models.CharField(
        max_length=20,
        choices=RegistrationStatus.choices,
        default=RegistrationStatus.REGISTERED,
    )
    ticket_code = models.CharField(max_length=20, unique=True)
    notes = models.TextField(blank=True, default="")
    registered_at = models.DateTimeField(default=timezone.now)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "registrations_registration"
        ordering = ["-registered_at"]
        indexes = [
            models.Index(fields=["event", "status"], name="idx_registration_event_status"),
            models.Index(fields=["user", "status"], name="idx_registration_user_status"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=RegistrationStatus.values),
                name="chk_registration_status",
            ),
            models.UniqueConstraint(
                fields=["event", "user"],
                condition=Q(
                    status__in=[
                        RegistrationStatus.REGISTERED,
                        RegistrationStatus.CHECKED_IN,
                    ]
                ),
                name="uq_registration_active_event_user",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.ticket_code} ({self.status}) — {self.event.title}"
