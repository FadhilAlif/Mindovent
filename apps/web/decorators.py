"""Role-based access decorators for Mindovent Web Portal views."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render

from apps.accounts.models import UserRole


def organizer_or_admin_required(view_func):
    """Require an authenticated ORGANIZER or ADMIN user; return 403 for attendees."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        is_allowed = (
            getattr(request.user, "role", None) in {UserRole.ORGANIZER, UserRole.ADMIN}
            or request.user.is_superuser
        )
        if not is_allowed:
            return render(request, "403.html", status=403)
        return view_func(request, *args, **kwargs)

    return _wrapped
