"""Domain models for Speaker and conflict-free Session scheduling."""

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import F, Func, Q, Value
from django.db.models.functions import Lower

from apps.common.models import BaseModel


class SessionType(models.TextChoices):
    """Supported conference session formats."""

    TALK = "TALK", "Talk"
    WORKSHOP = "WORKSHOP", "Workshop"
    KEYNOTE = "KEYNOTE", "Keynote"
    PANEL = "PANEL", "Panel"


class Speaker(BaseModel):
    """Reusable speaker profile managed by organizers/admins."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="managed_speakers",
    )
    name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254)
    title = models.CharField(max_length=150, blank=True, default="")
    organization = models.CharField(max_length=150, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    linkedin_url = models.URLField(max_length=500, blank=True, default="")

    class Meta:
        db_table = "schedules_speaker"
        ordering = ["name"]
        indexes = [
            models.Index(Lower("email"), name="idx_speaker_email_lower"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.organization})" if self.organization else self.name


class Session(BaseModel):
    """Scheduled conference session with DB-level track and plenary overlap exclusion."""

    event = models.ForeignKey(
        "events.Event",
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    track = models.ForeignKey(
        "events.Track",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sessions",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    session_type = models.CharField(
        max_length=20,
        choices=SessionType.choices,
        default=SessionType.TALK,
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    room_name = models.CharField(max_length=120, blank=True, default="")
    speakers = models.ManyToManyField(
        Speaker,
        blank=True,
        related_name="sessions",
    )

    class Meta:
        db_table = "schedules_session"
        ordering = ["start_time", "title"]
        indexes = [
            models.Index(fields=["event", "start_time"], name="idx_session_event_start"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="chk_session_times",
            ),
            models.CheckConstraint(
                condition=Q(session_type__in=SessionType.values),
                name="chk_session_type",
            ),
            ExclusionConstraint(
                name="excl_session_track_overlap",
                expressions=[
                    ("track", RangeOperators.EQUAL),
                    (
                        Func(
                            F("start_time"),
                            F("end_time"),
                            Value("[)"),
                            function="tstzrange",
                            output_field=DateTimeRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                condition=Q(track__isnull=False),
            ),
            ExclusionConstraint(
                name="excl_session_plenary_overlap",
                expressions=[
                    ("event", RangeOperators.EQUAL),
                    (
                        Func(
                            F("start_time"),
                            F("end_time"),
                            Value("[)"),
                            function="tstzrange",
                            output_field=DateTimeRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                condition=Q(track__isnull=True),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.event.title})"
