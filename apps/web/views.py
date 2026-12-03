"""Presentation views for Mindovent Web Portal (delegates strictly to services/selectors)."""

from django.shortcuts import render


def home_view(request):
    """Render the initial Mindovent landing page placeholder."""
    return render(request, "events/home_placeholder.html")
