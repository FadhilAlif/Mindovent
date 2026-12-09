"""Business logic and write services for apps.accounts."""

from django.contrib.auth.models import update_last_login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, UserRole
from apps.accounts.selectors import get_user_by_email
from apps.common.exceptions import ConflictError, ValidationDomainError

ALLOWED_SELF_SIGNUP_ROLES = frozenset({UserRole.ATTENDEE, UserRole.ORGANIZER})


def register_user(
    *,
    email: str,
    password: str,
    full_name: str,
    role: str = UserRole.ATTENDEE,
    organization: str = "",
    bio: str = "",
) -> User:
    """Register a new ATTENDEE or ORGANIZER account enforcing BR-01."""
    if role not in ALLOWED_SELF_SIGNUP_ROLES:
        raise ValidationDomainError(
            "Self-registration only allows ATTENDEE or ORGANIZER roles.",
            details={"role": ["Cannot self-register with this role."]},
        )

    cleaned_name = full_name.strip()
    if len(cleaned_name) < 2:
        raise ValidationDomainError(
            "Full name must be at least 2 characters.",
            details={"full_name": ["Ensure this field has at least 2 characters."]},
        )

    normalized_email = email.strip().lower()
    candidate_user = User(
        email=normalized_email,
        full_name=cleaned_name,
        role=role,
        organization=organization.strip(),
        bio=bio.strip(),
    )
    try:
        validate_password(password, user=candidate_user)
    except DjangoValidationError as exc:
        raise ValidationDomainError(
            "Password does not meet security requirements.",
            details={"password": list(exc.messages)},
        ) from exc

    with transaction.atomic():
        if get_user_by_email(email=normalized_email) is not None:
            raise ConflictError(
                "Email is already registered.",
                code="DUPLICATE_EMAIL",
                details={"email": ["A user with this email already exists."]},
            )
        try:
            user = User.objects.create_user(
                email=normalized_email,
                password=password,
                full_name=cleaned_name,
                role=role,
                organization=organization.strip(),
                bio=bio.strip(),
            )
        except IntegrityError as exc:
            raise ConflictError(
                "Email is already registered.",
                code="DUPLICATE_EMAIL",
                details={"email": ["A user with this email already exists."]},
            ) from exc

    return user


def authenticate_user(*, email: str, password: str) -> tuple[User, dict[str, str]]:
    """Verify credentials and issue JWT access + refresh tokens."""
    user = get_user_by_email(email=email)
    if user is None or not user.is_active or not user.check_password(password):
        raise AuthenticationFailed("Invalid email or password.")

    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    refresh["email"] = user.email
    update_last_login(None, user)

    return user, {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


def refresh_tokens(*, refresh_token: str) -> dict[str, str]:
    """Rotate refresh token and issue a fresh JWT pair."""
    serializer = TokenRefreshSerializer(data={"refresh": refresh_token})
    try:
        serializer.is_valid(raise_exception=True)
    except (TokenError, InvalidToken, DRFValidationError) as exc:
        raise AuthenticationFailed("Refresh token is invalid or has been revoked.") from exc

    validated = serializer.validated_data
    return {
        "access": str(validated["access"]),
        "refresh": str(validated["refresh"]),
    }


def logout_user(*, refresh_token: str) -> None:
    """Blacklist the supplied refresh token on logout."""
    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
    except TokenError as exc:
        raise ValidationDomainError(
            "Invalid or already revoked refresh token.",
            details={"refresh": ["Token is invalid or expired."]},
        ) from exc


def update_user_profile(
    *,
    user: User,
    full_name: str | None = None,
    organization: str | None = None,
    bio: str | None = None,
) -> User:
    """Update editable profile attributes; role and email remain immutable."""
    update_fields: list[str] = []

    if full_name is not None:
        cleaned_name = full_name.strip()
        if len(cleaned_name) < 2:
            raise ValidationDomainError(
                "Full name must be at least 2 characters.",
                details={"full_name": ["Ensure this field has at least 2 characters."]},
            )
        user.full_name = cleaned_name
        update_fields.append("full_name")

    if organization is not None:
        user.organization = organization.strip()
        update_fields.append("organization")

    if bio is not None:
        user.bio = bio.strip()
        update_fields.append("bio")

    if update_fields:
        user.save(update_fields=update_fields)

    return user
