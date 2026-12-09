"""Tests for idempotent seed_demo management command."""

import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.events.models import Event, Track
from apps.registrations.models import Registration
from apps.schedules.models import Session, Speaker


@pytest.mark.django_db
def test_seed_demo_command_is_idempotent():
    call_command("seed_demo")
    first_counts = (
        User.objects.count(),
        Event.objects.count(),
        Track.objects.count(),
        Speaker.objects.count(),
        Session.objects.count(),
        Registration.objects.count(),
    )
    assert first_counts == (4, 3, 3, 4, 5, 3)

    # Running a second time must not duplicate records or fail
    call_command("seed_demo")
    second_counts = (
        User.objects.count(),
        Event.objects.count(),
        Track.objects.count(),
        Speaker.objects.count(),
        Session.objects.count(),
        Registration.objects.count(),
    )
    assert second_counts == first_counts
