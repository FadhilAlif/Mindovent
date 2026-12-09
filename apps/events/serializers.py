"""DRF serializers for Event and Track resources."""

from django.core.validators import RegexValidator
from rest_framework import serializers

from apps.accounts.models import User
from apps.events.models import Event, EventStatus, Track


class EventOwnerSerializer(serializers.ModelSerializer):
    """Compact read-only representation of an Event owner."""

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "organization"]
        read_only_fields = fields


class TrackOutputSerializer(serializers.ModelSerializer):
    """Read-only representation of a Track."""

    event_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Track
        fields = [
            "id",
            "event_id",
            "name",
            "description",
            "room_name",
            "color_code",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TrackInputSerializer(serializers.Serializer):
    """Input serializer for creating or updating a Track."""

    name = serializers.CharField(min_length=2, max_length=120)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    room_name = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=120,
    )
    color_code = serializers.CharField(
        required=False,
        default="#2563EB",
        max_length=7,
        validators=[
            RegexValidator(
                regex=r"^#[0-9A-Fa-f]{6}$",
                message="Color code must be a valid hex color (e.g. #2563EB).",
            )
        ],
    )


class EventListOutputSerializer(serializers.ModelSerializer):
    """List representation of an Event with server-computed capacity metrics."""

    owner = EventOwnerSerializer(read_only=True)
    registered_count = serializers.IntegerField(read_only=True, default=0)
    available_seats = serializers.IntegerField(read_only=True, default=0)
    is_full = serializers.BooleanField(read_only=True, default=False)
    session_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Event
        fields = [
            "id",
            "owner",
            "title",
            "slug",
            "description",
            "start_date",
            "end_date",
            "capacity",
            "status",
            "is_online",
            "venue_name",
            "venue_address",
            "venue_city",
            "online_url",
            "registered_count",
            "available_seats",
            "is_full",
            "session_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class EventDetailOutputSerializer(EventListOutputSerializer):
    """Detailed representation of an Event including nested tracks."""

    tracks = TrackOutputSerializer(many=True, read_only=True)

    class Meta(EventListOutputSerializer.Meta):
        fields = [*EventListOutputSerializer.Meta.fields, "tracks"]


class EventCreateInputSerializer(serializers.Serializer):
    """Input serializer for creating an Event (excludes server-managed fields)."""

    title = serializers.CharField(min_length=3, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    start_date = serializers.DateTimeField()
    end_date = serializers.DateTimeField()
    capacity = serializers.IntegerField(min_value=1)
    status = serializers.ChoiceField(
        choices=[
            (EventStatus.DRAFT, "Draft"),
            (EventStatus.PUBLISHED, "Published"),
        ],
        required=False,
        default=EventStatus.DRAFT,
    )
    is_online = serializers.BooleanField(required=False, default=False)
    venue_name = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=200,
    )
    venue_address = serializers.CharField(required=False, allow_blank=True, default="")
    venue_city = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=100,
    )
    online_url = serializers.URLField(
        required=False,
        allow_blank=True,
        default="",
        max_length=500,
    )


class EventUpdateInputSerializer(serializers.Serializer):
    """Input serializer for updating Event metadata, venue, dates, or capacity."""

    title = serializers.CharField(min_length=3, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    start_date = serializers.DateTimeField()
    end_date = serializers.DateTimeField()
    capacity = serializers.IntegerField(min_value=1)
    is_online = serializers.BooleanField(required=False, default=False)
    venue_name = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=200,
    )
    venue_address = serializers.CharField(required=False, allow_blank=True, default="")
    venue_city = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=100,
    )
    online_url = serializers.URLField(
        required=False,
        allow_blank=True,
        default="",
        max_length=500,
    )
