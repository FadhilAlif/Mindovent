"""Custom User model and manager using email as the authentication identifier."""

import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class UserRole(models.TextChoices):
    """Supported platform roles for RBAC."""

    ADMIN = "ADMIN", "Admin"
    ORGANIZER = "ORGANIZER", "Organizer"
    ATTENDEE = "ATTENDEE", "Attendee"


class UserManager(BaseUserManager):
    """Custom manager handling email normalization and role assignment."""

    def create_user(
        self,
        email: str,
        password: str | None = None,
        *,
        full_name: str = "",
        role: str = UserRole.ATTENDEE,
        **extra_fields,
    ):
        if not email:
            raise ValueError("An email address is required.")
        normalized_email = self.normalize_email(email).strip().lower()
        user = self.model(
            email=normalized_email,
            full_name=full_name.strip(),
            role=role,
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        *,
        full_name: str = "Platform Admin",
        **extra_fields,
    ):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(
            email=email,
            password=password,
            full_name=full_name,
            role=UserRole.ADMIN,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):
    """Custom user model with UUIDv4 PK, email login, and RBAC role."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.ATTENDEE,
    )
    organization = models.CharField(max_length=150, blank=True, default="")
    bio = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "accounts_user"
        ordering = ["-date_joined"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="uq_accounts_user_email_lower",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=UserRole.values),
                name="chk_accounts_user_role",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}>"
