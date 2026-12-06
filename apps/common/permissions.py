"""Shared RBAC and object-ownership DRF permission classes."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminRole(BasePermission):
    """Allow access only to authenticated users with ADMIN role or superuser flag."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (getattr(user, "role", None) == "ADMIN" or user.is_superuser)
        )


class IsOrganizerOrAdmin(BasePermission):
    """Allow read-only access publicly, and write access to ORGANIZER or ADMIN users."""

    def has_permission(self, request, view) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (getattr(user, "role", None) in {"ORGANIZER", "ADMIN"} or user.is_superuser)
        )


class IsOwnerOrAdmin(BasePermission):
    """Object-level check allowing only object.owner or ADMIN to mutate."""

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, "role", None) == "ADMIN" or user.is_superuser:
            return True
        return getattr(obj, "owner_id", None) == user.id


class IsEventOwnerOrAdmin(BasePermission):
    """Object-level check for Event-scoped resources (obj.event.owner or obj.owner)."""

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if getattr(user, "role", None) == "ADMIN" or user.is_superuser:
            return True
        event = getattr(obj, "event", obj)
        return getattr(event, "owner_id", None) == user.id


IsSpeakerOwnerOrAdmin = IsOwnerOrAdmin
