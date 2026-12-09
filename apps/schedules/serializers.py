"""DRF serializers for Speaker and Session resources."""

from rest_framework import serializers

from apps.events.models import Track
from apps.schedules.models import Session, SessionType, Speaker


class SpeakerOutputSerializer(serializers.ModelSerializer):
    """Read-only representation of a Speaker profile."""

    owner_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Speaker
        fields = [
            "id",
            "owner_id",
            "name",
            "email",
            "title",
            "organization",
            "bio",
            "linkedin_url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SpeakerInputSerializer(serializers.Serializer):
    """Input serializer for creating or updating a Speaker profile."""

    name = serializers.CharField(min_length=2, max_length=150)
    email = serializers.EmailField(max_length=254)
    title = serializers.CharField(required=False, allow_blank=True, default="", max_length=150)
    organization = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=150,
    )
    bio = serializers.CharField(required=False, allow_blank=True, default="")
    linkedin_url = serializers.URLField(
        required=False,
        allow_blank=True,
        default="",
        max_length=500,
    )


class SessionTrackSummarySerializer(serializers.ModelSerializer):
    """Compact Track summary nested inside Session output."""

    class Meta:
        model = Track
        fields = ["id", "name", "room_name", "color_code"]
        read_only_fields = fields


class SessionOutputSerializer(serializers.ModelSerializer):
    """Read-only representation of a scheduled Session with track and speakers."""

    event_id = serializers.UUIDField(read_only=True)
    track = SessionTrackSummarySerializer(read_only=True, allow_null=True)
    speakers = SpeakerOutputSerializer(many=True, read_only=True)

    class Meta:
        model = Session
        fields = [
            "id",
            "event_id",
            "track",
            "title",
            "description",
            "session_type",
            "start_time",
            "end_time",
            "room_name",
            "speakers",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class SessionInputSerializer(serializers.Serializer):
    """Input serializer for scheduling or updating a Session."""

    track = serializers.UUIDField(required=False, allow_null=True, default=None)
    title = serializers.CharField(min_length=3, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    session_type = serializers.ChoiceField(
        choices=SessionType.choices,
        required=False,
        default=SessionType.TALK,
    )
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    room_name = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=120,
    )
    speaker_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )
