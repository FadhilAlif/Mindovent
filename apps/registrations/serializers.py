"""DRF serializers for Attendee Registration endpoints."""

from rest_framework import serializers

from apps.accounts.models import User
from apps.events.models import Event
from apps.registrations.models import Registration


class RegistrationEventSummarySerializer(serializers.ModelSerializer):
    """Compact Event summary embedded in registration tickets."""

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "slug",
            "start_date",
            "end_date",
            "status",
            "is_online",
            "venue_name",
            "venue_city",
        ]
        read_only_fields = fields


class RegistrationUserSummarySerializer(serializers.ModelSerializer):
    """Compact User summary embedded in registration records."""

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "organization"]
        read_only_fields = fields


class RegistrationOutputSerializer(serializers.ModelSerializer):
    """Read-only representation of an attendee Registration and ticket."""

    event = RegistrationEventSummarySerializer(read_only=True)
    user = RegistrationUserSummarySerializer(read_only=True)

    class Meta:
        model = Registration
        fields = [
            "id",
            "event",
            "user",
            "status",
            "ticket_code",
            "notes",
            "registered_at",
            "cancelled_at",
            "checked_in_at",
            "updated_at",
        ]
        read_only_fields = fields


class RegistrationCreateInputSerializer(serializers.Serializer):
    """Optional attendee notes accepted when registering for an event."""

    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=1000,
    )
