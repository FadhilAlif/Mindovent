"""Domain models for Event and Track management."""

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from apps.common.models import BaseModel


class EventStatus(models.TextChoices):
    """Lifecycle states for an Event."""

    DRAFT = "DRAFT", "Draft"
    PUBLISHED = "PUBLISHED", "Published"
    CANCELLED = "CANCELLED", "Cancelled"
    COMPLETED = "COMPLETED", "Completed"


class Event(BaseModel):
    """Technical event or conference with embedded physical/online venue details."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_events",
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    description = models.TextField(blank=True, default="")
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    capacity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=20,
        choices=EventStatus.choices,
        default=EventStatus.DRAFT,
    )
    is_online = models.BooleanField(default=False)
    venue_name = models.CharField(max_length=200, blank=True, default="")
    venue_address = models.TextField(blank=True, default="")
    venue_city = models.CharField(max_length=100, blank=True, default="")
    online_url = models.URLField(max_length=500, blank=True, default="")

    class Meta:
        db_table = "events_event"
        ordering = ["start_date", "-created_at"]
        indexes = [
            models.Index(fields=["status", "start_date"], name="idx_event_status_start"),
            models.Index(fields=["owner"], name="idx_event_owner"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="chk_event_dates",
            ),
            models.CheckConstraint(
                condition=models.Q(capacity__gte=1),
                name="chk_event_capacity_gte_1",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=EventStatus.values),
                name="chk_event_status",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class Track(BaseModel):
    """Conference track grouping sessions under an Event."""

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="tracks",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    room_name = models.CharField(max_length=120, blank=True, default="")
    color_code = models.CharField(max_length=7, default="#2563EB")

    class Meta:
        db_table = "events_track"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                models.F("event"),
                Lower("name"),
                name="uq_track_event_name_lower",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} — {self.event.title}"
