"""Idempotent management command to seed realistic Mindovent demo data."""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts import selectors as account_selectors
from apps.accounts import services as account_services
from apps.accounts.models import User, UserRole
from apps.events import services as event_services
from apps.events.models import Event, EventStatus, Track
from apps.registrations import services as reg_services
from apps.registrations.models import ACTIVE_REGISTRATION_STATUSES, Registration, RegistrationStatus
from apps.schedules import services as schedule_services
from apps.schedules.models import Session, SessionType, Speaker


class Command(BaseCommand):
    help = "Seed idempotent demo accounts, events, tracks, speakers, sessions, and tickets."

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.localtime().replace(hour=9, minute=0, second=0, microsecond=0)

        # 1. Demo Users
        admin = account_selectors.get_user_by_email(email="admin@mindovent.dev")
        if admin is None:
            admin = User.objects.create_superuser(
                email="admin@mindovent.dev",
                password="AdminPass123!",
                full_name="Platform Admin",
                organization="Mindo Platform",
            )

        organizer = account_selectors.get_user_by_email(email="organizer@mindovent.dev")
        if organizer is None:
            organizer = account_services.register_user(
                email="organizer@mindovent.dev",
                password="OrganizerPass123!",
                full_name="Sari Pratama",
                role=UserRole.ORGANIZER,
                organization="Mindo Engineering",
                bio="Lead Conference Organizer at Mindo.",
            )

        attendee1 = account_selectors.get_user_by_email(email="attendee@mindovent.dev")
        if attendee1 is None:
            attendee1 = account_services.register_user(
                email="attendee@mindovent.dev",
                password="AttendeePass123!",
                full_name="Alex Developer",
                role=UserRole.ATTENDEE,
                organization="PyID Community",
            )

        attendee2 = account_selectors.get_user_by_email(email="maya@mindovent.dev")
        if attendee2 is None:
            attendee2 = account_services.register_user(
                email="maya@mindovent.dev",
                password="AttendeePass123!",
                full_name="Maya Kusuma",
                role=UserRole.ATTENDEE,
                organization="Jakarta Cloud Native",
            )

        # 2. Demo Events
        conf_start = now + timedelta(days=7)
        conf_end = conf_start + timedelta(hours=9)
        conf_event = Event.objects.filter(title="DjangoCon Nusantara 2026").first()
        if conf_event is None:
            conf_event = event_services.create_event(
                owner=organizer,
                title="DjangoCon Nusantara 2026",
                description=(
                    "Annual technical conference exploring Django 5.1+, PostgreSQL concurrency, "
                    "REST API architecture, and production DevOps."
                ),
                start_date=conf_start,
                end_date=conf_end,
                capacity=120,
                status=EventStatus.PUBLISHED,
                is_online=False,
                venue_name="Mindo Convention Hall",
                venue_address="Jl. Jend. Sudirman Kav. 52-53",
                venue_city="Jakarta",
            )

        workshop_start = now + timedelta(days=14)
        workshop_end = workshop_start + timedelta(hours=4)
        workshop_event = Event.objects.filter(
            title="PostgreSQL Concurrency & Performance Workshop"
        ).first()
        if workshop_event is None:
            workshop_event = event_services.create_event(
                owner=organizer,
                title="PostgreSQL Concurrency & Performance Workshop",
                description=(
                    "Deep dive into row-level locking, GiST exclusion constraints, "
                    "and zero-N+1 Django ORM query tuning."
                ),
                start_date=workshop_start,
                end_date=workshop_end,
                capacity=50,
                status=EventStatus.PUBLISHED,
                is_online=True,
                online_url="https://stream.mindovent.dev/pg-workshop",
            )

        draft_start = now + timedelta(days=21)
        draft_end = draft_start + timedelta(hours=6)
        if not Event.objects.filter(title="Mindo Internal Architecture Summit").exists():
            event_services.create_event(
                owner=organizer,
                title="Mindo Internal Architecture Summit",
                description="Upcoming draft summit (visible only to organizer and admin).",
                start_date=draft_start,
                end_date=draft_end,
                capacity=40,
                status=EventStatus.DRAFT,
                is_online=False,
                venue_name="Mindo Bandung Hub",
                venue_address="Jl. Dago No. 88",
                venue_city="Bandung",
            )

        # 3. Demo Tracks
        backend_track = Track.objects.filter(
            event=conf_event, name__iexact="Backend Architecture"
        ).first()
        if backend_track is None:
            backend_track = event_services.create_track(
                event_id=conf_event.id,
                actor=organizer,
                name="Backend Architecture",
                description="Scalable Python, Django, and database internals.",
                room_name="Hall A",
                color_code="#3E8E97",
            )

        ai_track = Track.objects.filter(event=conf_event, name__iexact="AI & Data Systems").first()
        if ai_track is None:
            ai_track = event_services.create_track(
                event_id=conf_event.id,
                actor=organizer,
                name="AI & Data Systems",
                description="Production LLM pipelines, search, and analytics.",
                room_name="Hall B",
                color_code="#E67617",
            )

        lab_track = Track.objects.filter(event=workshop_event, name__iexact="Hands-On Lab").first()
        if lab_track is None:
            lab_track = event_services.create_track(
                event_id=workshop_event.id,
                actor=organizer,
                name="Hands-On Lab",
                description="Interactive live coding exercises.",
                room_name="Virtual Room 1",
                color_code="#2563EB",
            )

        # 4. Demo Speakers
        speakers_data = [
            (
                "Dr. Elena Rostova",
                "elena@mindovent.dev",
                "Principal Database Architect",
                "Mindo Core",
                "PostgreSQL contributor specializing in GiST indexing and MVCC concurrency.",
            ),
            (
                "Budi Santoso",
                "budi.santoso@mindovent.dev",
                "Staff Python Engineer",
                "Nusantara Cloud",
                "Maintainer of high-throughput Django REST services.",
            ),
            (
                "Rina Wijaya",
                "rina@mindovent.dev",
                "Lead AI Platform Engineer",
                "DataPulse ID",
                "Architecting retrieval and evaluation systems in Python.",
            ),
            (
                "Kenji Takahashi",
                "kenji@mindovent.dev",
                "DevOps & Reliability Lead",
                "KubeWorks",
                "Zero-downtime container deployments and observability.",
            ),
        ]
        speakers: dict[str, Speaker] = {}
        for name, email, title, org, bio in speakers_data:
            spk = Speaker.objects.filter(email__iexact=email).first()
            if spk is None:
                spk = schedule_services.create_speaker(
                    owner=organizer,
                    name=name,
                    email=email,
                    title=title,
                    organization=org,
                    bio=bio,
                )
            speakers[email] = spk

        # 5. Demo Sessions (Conflict-free Plenary + Parallel Tracks + Back-to-Back)
        base_t = conf_event.start_date
        demo_sessions = [
            {
                "event": conf_event,
                "track": None,
                "title": "Opening Keynote: Building Resilient Django Monoliths",
                "session_type": SessionType.KEYNOTE,
                "start_time": base_t,
                "end_time": base_t + timedelta(hours=1),
                "room_name": "Grand Ballroom",
                "speaker_ids": [speakers["elena@mindovent.dev"].id],
                "description": "Why modular monoliths and PostgreSQL constraints scale cleanly.",
            },
            {
                "event": conf_event,
                "track": backend_track,
                "title": "Concurrency-Safe Ticketing with select_for_update()",
                "session_type": SessionType.TALK,
                "start_time": base_t + timedelta(hours=1),
                "end_time": base_t + timedelta(hours=2),
                "room_name": "Hall A",
                "speaker_ids": [speakers["budi.santoso@mindovent.dev"].id],
                "description": "Eliminating race conditions and overbooking in PostgreSQL.",
            },
            {
                "event": conf_event,
                "track": ai_track,
                "title": "Hybrid Search & Evaluation Pipelines in Python",
                "session_type": SessionType.TALK,
                "start_time": base_t + timedelta(hours=1),
                "end_time": base_t + timedelta(hours=2),
                "room_name": "Hall B",
                "speaker_ids": [speakers["rina@mindovent.dev"].id],
                "description": "Practical benchmarks for production AI services.",
            },
            {
                "event": conf_event,
                "track": backend_track,
                "title": "Zero-Downtime Migrations & CI Quality Gates",
                "session_type": SessionType.WORKSHOP,
                "start_time": base_t + timedelta(hours=2),
                "end_time": base_t + timedelta(hours=3, minutes=30),
                "room_name": "Hall A",
                "speaker_ids": [
                    speakers["elena@mindovent.dev"].id,
                    speakers["kenji@mindovent.dev"].id,
                ],
                "description": "Back-to-back hands-on migration safety patterns.",
            },
            {
                "event": workshop_event,
                "track": lab_track,
                "title": "GiST Exclusion Constraints & Query Profiling Lab",
                "session_type": SessionType.WORKSHOP,
                "start_time": workshop_event.start_date,
                "end_time": workshop_event.start_date + timedelta(hours=2),
                "room_name": "Virtual Room 1",
                "speaker_ids": [speakers["elena@mindovent.dev"].id],
                "description": "Hands-on PostgreSQL indexing and query plan inspection.",
            },
        ]
        for cfg in demo_sessions:
            if not Session.objects.filter(event=cfg["event"], title=cfg["title"]).exists():
                schedule_services.create_session(
                    event_id=cfg["event"].id,
                    actor=organizer,
                    track_id=cfg["track"].id if cfg["track"] else None,
                    title=cfg["title"],
                    description=cfg["description"],
                    session_type=cfg["session_type"],
                    start_time=cfg["start_time"],
                    end_time=cfg["end_time"],
                    room_name=cfg["room_name"],
                    speaker_ids=cfg["speaker_ids"],
                )

        # 6. Demo Registrations
        if not Registration.objects.filter(
            event=conf_event,
            user=attendee1,
            status__in=ACTIVE_REGISTRATION_STATUSES,
        ).exists():
            reg_services.register_for_event(
                event_id=conf_event.id,
                user=attendee1,
                notes="Vegetarian lunch preference",
            )

        maya_reg = Registration.objects.filter(
            event=conf_event,
            user=attendee2,
            status__in=ACTIVE_REGISTRATION_STATUSES,
        ).first()
        if maya_reg is None:
            maya_reg = reg_services.register_for_event(
                event_id=conf_event.id,
                user=attendee2,
                notes="Speaker guest pass",
            )
        if maya_reg.status == RegistrationStatus.REGISTERED:
            reg_services.check_in_registration(registration_id=maya_reg.id, actor=organizer)

        if not Registration.objects.filter(
            event=workshop_event,
            user=attendee1,
            status__in=ACTIVE_REGISTRATION_STATUSES,
        ).exists():
            reg_services.register_for_event(
                event_id=workshop_event.id,
                user=attendee1,
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded Mindovent demo data successfully:\n"
                f"  - Admin:     {admin.email} / AdminPass123!\n"
                f"  - Organizer: {organizer.email} / OrganizerPass123!\n"
                f"  - Attendee:  {attendee1.email} / AttendeePass123!\n"
                f"  - Events: {Event.objects.count()}, Tracks: {Track.objects.count()}, "
                f"Speakers: {Speaker.objects.count()}, Sessions: {Session.objects.count()}, "
                f"Registrations: {Registration.objects.count()}"
            )
        )
