"""DRF input/output serializers for apps.accounts."""

from rest_framework import serializers

from apps.accounts.models import User, UserRole


class UserOutputSerializer(serializers.ModelSerializer):
    """Read-only user profile representation."""

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "organization",
            "bio",
            "date_joined",
        ]
        read_only_fields = fields


class RegisterInputSerializer(serializers.Serializer):
    """Payload for self-registration."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(min_length=2, max_length=150)
    role = serializers.ChoiceField(
        choices=[
            (UserRole.ATTENDEE, "Attendee"),
            (UserRole.ORGANIZER, "Organizer"),
        ],
        default=UserRole.ATTENDEE,
    )
    organization = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=150,
    )
    bio = serializers.CharField(required=False, allow_blank=True, default="")


class LoginInputSerializer(serializers.Serializer):
    """Payload for email + password login."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True)


class LoginOutputSerializer(serializers.Serializer):
    """Response payload for login containing JWT pair and user summary."""

    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)
    user = UserOutputSerializer(read_only=True)


class TokenRefreshInputSerializer(serializers.Serializer):
    """Payload for refreshing JWT tokens."""

    refresh = serializers.CharField()


class TokenRefreshOutputSerializer(serializers.Serializer):
    """Response payload containing rotated JWT pair."""

    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class LogoutInputSerializer(serializers.Serializer):
    """Payload for revoking a refresh token."""

    refresh = serializers.CharField()


class LogoutOutputSerializer(serializers.Serializer):
    """Confirmation payload after logout."""

    detail = serializers.CharField(read_only=True)


class ProfileUpdateInputSerializer(serializers.Serializer):
    """Payload for updating editable profile fields on /auth/me/."""

    full_name = serializers.CharField(required=False, min_length=2, max_length=150)
    organization = serializers.CharField(required=False, allow_blank=True, max_length=150)
    bio = serializers.CharField(required=False, allow_blank=True)
