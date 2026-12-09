"""Factory Boy factories for Mindovent test suite."""

import secrets
from datetime import timedelta

import factory
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.events.models import Event, EventStatus, Track
from apps.registrations.models import Registration, RegistrationStatus
from apps.schedules.models import Session, SessionType, Speaker


class UserFactory(factory.django.DjangoModelFactory):
    """Factory for creating custom User instances."""

    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@mindovent.dev")
    full_name = factory.Faker("name")
    role = UserRole.ATTENDEE
    organization = "Mindo Community"
    bio = ""
    is_active = True

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        raw_password = extracted or "StrongPass123!"
        self.set_password(raw_password)
        if create:
            self.save(update_fields=["password"])


class OrganizerFactory(UserFactory):
    """Factory for ORGANIZER users."""

    email = factory.Sequence(lambda n: f"organizer{n}@mindovent.dev")
    role = UserRole.ORGANIZER


class AdminFactory(UserFactory):
    """Factory for ADMIN users."""

    email = factory.Sequence(lambda n: f"admin{n}@mindovent.dev")
    role = UserRole.ADMIN
    is_staff = True


class EventFactory(factory.django.DjangoModelFactory):
    """Factory for Event instances."""

    class Meta:
        model = Event

    owner = factory.SubFactory(OrganizerFactory)
    title = factory.Sequence(lambda n: f"Tech Conference {n}")
    slug = factory.Sequence(lambda n: f"tech-conference-{n}")
    description = "Deep dive engineering conference."
    start_date = factory.LazyFunction(lambda: timezone.now() + timedelta(days=7))
    end_date = factory.LazyAttribute(lambda obj: obj.start_date + timedelta(hours=8))
    capacity = 100
    status = EventStatus.PUBLISHED
    is_online = False
    venue_name = "Mindo Convention Hall"
    venue_address = "Jl. Sudirman No. 1"
    venue_city = "Jakarta"
    online_url = ""


class TrackFactory(factory.django.DjangoModelFactory):
    """Factory for Track instances."""

    class Meta:
        model = Track

    event = factory.SubFactory(EventFactory)
    name = factory.Sequence(lambda n: f"Track {n}")
    description = "Technical track sessions."
    room_name = "Hall A"
    color_code = "#2563EB"


class SpeakerFactory(factory.django.DjangoModelFactory):
    """Factory for Speaker instances."""

    class Meta:
        model = Speaker

    owner = factory.SubFactory(OrganizerFactory)
    name = factory.Sequence(lambda n: f"Speaker {n}")
    email = factory.Sequence(lambda n: f"speaker{n}@mindovent.dev")
    title = "Principal Engineer"
    organization = "Mindo Tech"
    bio = "Experienced backend engineer."
    linkedin_url = ""


class SessionFactory(factory.django.DjangoModelFactory):
    """Factory for Session instances."""

    class Meta:
        model = Session
        skip_postgeneration_save = True

    event = factory.SubFactory(EventFactory)
    track = factory.LazyAttribute(lambda obj: TrackFactory(event=obj.event))
    title = factory.Sequence(lambda n: f"Technical Session {n}")
    description = "In-depth engineering talk."
    session_type = SessionType.TALK
    start_time = factory.LazyAttribute(lambda obj: obj.event.start_date + timedelta(hours=1))
    end_time = factory.LazyAttribute(lambda obj: obj.start_time + timedelta(hours=1))
    room_name = "Hall A"

    @factory.post_generation
    def speakers(self, create, extracted, **kwargs):
        if not create or not extracted:
            return
        self.speakers.add(*extracted)


class RegistrationFactory(factory.django.DjangoModelFactory):
    """Factory for Registration instances."""

    class Meta:
        model = Registration

    event = factory.SubFactory(EventFactory)
    user = factory.SubFactory(UserFactory)
    status = RegistrationStatus.REGISTERED
    ticket_code = factory.LazyFunction(lambda: f"MND-{secrets.token_hex(4).upper()}")
    notes = ""
