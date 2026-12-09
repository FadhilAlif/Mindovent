"""Integration and architectural boundary tests for Mindovent Web Portal (apps/web)."""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.events.models import Event, EventStatus, Track
from apps.registrations.models import Registration, RegistrationStatus
from apps.schedules.models import Session, SessionType, Speaker
from tests.factories import (
    EventFactory,
    OrganizerFactory,
    RegistrationFactory,
    SessionFactory,
    SpeakerFactory,
    TrackFactory,
)


@pytest.mark.django_db
class TestPublicCatalogAndAuthWebViews:
    def test_public_catalog_search_filter_and_draft_hiding(self, client, organizer_user):
        pub = EventFactory(
            owner=organizer_user,
            title="Django Nusantara Conf",
            venue_city="Jakarta",
            status=EventStatus.PUBLISHED,
        )
        draft = EventFactory(
            owner=organizer_user,
            title="Secret Draft Event",
            status=EventStatus.DRAFT,
        )

        resp = client.get(reverse("web:event_list"))
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "Django Nusantara Conf" in html
        assert "Secret Draft Event" not in html
        for hidden_link in ("API Docs", "Swagger UI", "ReDoc", "System Health"):
            assert hidden_link not in html
        assert "images/mindo-favicon.svg" in html

        favicon_resp = client.get("/favicon.ico")
        assert favicon_resp.status_code == 302
        assert favicon_resp.headers["Location"] == "/static/images/mindo-favicon.svg"

        # Search filter works
        filtered = client.get(f"{reverse('web:event_list')}?search=Nusantara&city=Jakarta")
        assert filtered.status_code == 200
        assert "Django Nusantara Conf" in filtered.content.decode("utf-8")

        # Detail view hides draft with 404, shows published
        assert client.get(reverse("web:event_detail", args=[draft.id])).status_code == 404
        detail_resp = client.get(reverse("web:event_detail", args=[pub.id]))
        assert detail_resp.status_code == 200
        assert "Django Nusantara Conf" in detail_resp.content.decode("utf-8")

    def test_web_register_login_and_logout_flow(self, client):
        reg_url = reverse("web:register")
        login_url = reverse("web:login")

        # Reject ADMIN role attempt (invalid choice on RegisterForm)
        bad_reg = client.post(
            reg_url,
            {
                "full_name": "Bad Admin",
                "email": "badadmin@mindo.io",
                "password": "StrongPassword123!",
                "role": UserRole.ADMIN,
            },
        )
        assert bad_reg.status_code == 200

        # Valid attendee signup redirects to login
        ok_reg = client.post(
            reg_url,
            {
                "full_name": "Web Attendee",
                "email": "web.att@mindo.io",
                "password": "StrongPassword123!",
                "role": UserRole.ATTENDEE,
                "organization": "Mindo",
            },
        )
        assert ok_reg.status_code == 302
        assert ok_reg.url == login_url

        # Login redirects attendee to catalog
        ok_login = client.post(
            login_url,
            {"email": "web.att@mindo.io", "password": "StrongPassword123!"},
        )
        assert ok_login.status_code == 302
        assert ok_login.url == reverse("web:event_list")

        # Logout via POST
        out_resp = client.post(reverse("web:logout"))
        assert out_resp.status_code == 302

    def test_event_detail_plenary_session_room_and_session_pluralization(
        self, client, organizer_user
    ):
        start = timezone.now() + timedelta(days=2)
        end = start + timedelta(hours=8)
        event = EventFactory(
            owner=organizer_user,
            title="Plenary Room Showcase",
            start_date=start,
            end_date=end,
            status=EventStatus.PUBLISHED,
        )
        SessionFactory(
            event=event,
            track=None,
            title="Opening Plenary",
            session_type=SessionType.KEYNOTE,
            room_name="Main Auditorium",
            start_time=start + timedelta(hours=1),
            end_time=start + timedelta(hours=2),
        )

        # Home page & detail page with 1 plenary session: singular "1 session" and room shown
        list_resp = client.get(reverse("web:event_list"))
        assert list_resp.status_code == 200
        list_html = list_resp.content.decode("utf-8")
        assert "1 session" in list_html
        assert "1 sessions" not in list_html

        detail_resp = client.get(reverse("web:event_detail", args=[event.id]))
        assert detail_resp.status_code == 200
        detail_html = detail_resp.content.decode("utf-8")
        assert "Room: Main Auditorium" in detail_html
        assert "1 session" in detail_html

        # Add a Track session inheriting track.room_name ("2 sessions" All, "1 session" Plenary)
        track = TrackFactory(event=event, name="Systems", room_name="Hall B")
        SessionFactory(
            event=event,
            track=track,
            title="Systems Deep Dive",
            room_name="",
            start_time=start + timedelta(hours=2),
            end_time=start + timedelta(hours=3),
        )

        detail_two = client.get(reverse("web:event_detail", args=[event.id]))
        assert detail_two.status_code == 200
        detail_two_html = detail_two.content.decode("utf-8")
        assert "Room: Main Auditorium" in detail_two_html
        assert "Room: Hall B" in detail_two_html
        assert "2 sessions" in detail_two_html

        plenary_only = client.get(f"{reverse('web:event_detail', args=[event.id])}?track=plenary")
        assert plenary_only.status_code == 200
        assert "1 session" in plenary_only.content.decode("utf-8")


@pytest.mark.django_db
class TestAttendeeWebWorkflow:
    def test_web_registration_my_tickets_and_cancel_frees_seat(
        self, client, attendee_user, organizer_user
    ):
        event = EventFactory(owner=organizer_user, capacity=1, status=EventStatus.PUBLISHED)
        client.force_login(attendee_user)

        reg_resp = client.post(
            reverse("web:register_event", args=[event.id]),
            {"notes": "Front row seat"},
        )
        assert reg_resp.status_code == 302
        assert reg_resp.url == reverse("web:my_tickets")

        tickets_resp = client.get(reverse("web:my_tickets"))
        assert tickets_resp.status_code == 200
        reg = Registration.objects.get(event=event, user=attendee_user)
        assert reg.ticket_code in tickets_resp.content.decode("utf-8")

        cancel_resp = client.post(reverse("web:cancel_ticket", args=[reg.id]))
        assert cancel_resp.status_code == 302
        reg.refresh_from_db()
        assert reg.status == RegistrationStatus.CANCELLED


@pytest.mark.django_db
class TestOrganizerConsoleWebViews:
    def test_dashboard_requires_organizer_or_admin(self, client, attendee_user, organizer_user):
        # Unauthenticated redirects to login
        anon_resp = client.get(reverse("web:dashboard"))
        assert anon_resp.status_code == 302

        # Attendee receives 403 Forbidden
        client.force_login(attendee_user)
        att_resp = client.get(reverse("web:dashboard"))
        assert att_resp.status_code == 403

        # Organizer accesses dashboard
        client.force_login(organizer_user)
        org_resp = client.get(reverse("web:dashboard"))
        assert org_resp.status_code == 200

    def test_organizer_creates_publishes_schedules_and_blocks_conflicts_in_ui(
        self, client, organizer_user
    ):
        client.force_login(organizer_user)
        start = timezone.localtime() + timedelta(days=3)
        end = start + timedelta(hours=8)

        # Create event via SCR-07
        create_resp = client.post(
            reverse("web:event_create"),
            {
                "title": "Mindo Web Conf",
                "description": "Full monolith showcase",
                "start_date": start.strftime("%Y-%m-%dT%H:%M"),
                "end_date": end.strftime("%Y-%m-%dT%H:%M"),
                "capacity": 50,
                "status": EventStatus.DRAFT,
                "is_online": False,
                "venue_name": "Hall Mindo",
                "venue_address": "Jl. Tech No. 99",
                "venue_city": "Bandung",
            },
        )
        assert create_resp.status_code == 302
        event = Event.objects.get(title="Mindo Web Conf")

        # Publish event
        pub_resp = client.post(reverse("web:event_publish", args=[event.id]))
        assert pub_resp.status_code == 302
        event.refresh_from_db()
        assert event.status == EventStatus.PUBLISHED

        # Add Track via SCR-08
        track_resp = client.post(
            reverse("web:track_create", args=[event.id]),
            {"name": "Platform Engineering", "room_name": "Room 1", "color_code": "#3E8E97"},
        )
        assert track_resp.status_code == 302
        track = Track.objects.get(event=event, name="Platform Engineering")

        # Add Speaker via SCR-09
        spk_resp = client.post(
            reverse("web:speaker_list"),
            {
                "name": "Budi Santoso",
                "email": "budi@mindo.io",
                "title": "Staff Engineer",
                "organization": "Mindo",
            },
        )
        assert spk_resp.status_code == 302
        speaker = Speaker.objects.get(email="budi@mindo.io")

        # Schedule valid session
        s_start = timezone.localtime(start) + timedelta(hours=1)
        s_end = s_start + timedelta(hours=1)
        sess_ok = client.post(
            reverse("web:session_create", args=[event.id]),
            {
                "title": "Scaling Django Monoliths",
                "track": str(track.id),
                "session_type": SessionType.TALK,
                "start_time": s_start.strftime("%Y-%m-%dT%H:%M"),
                "end_time": s_end.strftime("%Y-%m-%dT%H:%M"),
                "speaker_ids": [str(speaker.id)],
            },
        )
        assert sess_ok.status_code == 302
        assert Session.objects.filter(event=event, title="Scaling Django Monoliths").exists()

        # Overlapping session renders 409 error cleanly on schedule manager without crashing
        sess_conflict = client.post(
            reverse("web:session_create", args=[event.id]),
            {
                "title": "Conflicting Talk",
                "track": str(track.id),
                "session_type": SessionType.TALK,
                "start_time": (s_start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
                "end_time": (s_end + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M"),
            },
        )
        assert sess_conflict.status_code == 409
        assert "overlaps" in sess_conflict.content.decode("utf-8").lower()

    def test_attendee_roster_check_in_and_cross_organizer_403(
        self, client, attendee_user, organizer_user
    ):
        other_org = OrganizerFactory()
        event = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        reg = RegistrationFactory(event=event, user=attendee_user, ticket_code="MND-WEB00001")
        SpeakerFactory(owner=organizer_user)
        track = TrackFactory(event=event)
        session = SessionFactory(event=event, track=track)

        # Cross-organizer blocked from roster, schedule, session edit
        client.force_login(other_org)
        assert client.get(reverse("web:attendee_roster", args=[event.id])).status_code == 403
        assert client.get(reverse("web:schedule_manager", args=[event.id])).status_code == 403
        assert client.get(reverse("web:session_edit", args=[session.id])).status_code == 403

        # Owner opens roster and checks in attendee
        client.force_login(organizer_user)
        roster = client.get(
            f"{reverse('web:attendee_roster', args=[event.id])}?search=MND-WEB00001"
        )
        assert roster.status_code == 200
        assert "MND-WEB00001" in roster.content.decode("utf-8")

        checkin = client.post(reverse("web:attendee_check_in", args=[reg.id]))
        assert checkin.status_code == 302
        reg.refresh_from_db()
        assert reg.status == RegistrationStatus.CHECKED_IN

    def test_event_session_track_speaker_edit_cancel_and_delete_flows(
        self, client, attendee_user, organizer_user
    ):
        client.force_login(organizer_user)
        start = timezone.localtime() + timedelta(days=4)
        end = start + timedelta(hours=8)
        event = EventFactory(
            owner=organizer_user,
            start_date=start,
            end_date=end,
            capacity=20,
            status=EventStatus.PUBLISHED,
        )
        track = TrackFactory(event=event, name="Track Alpha")
        speaker = SpeakerFactory(owner=organizer_user, name="Speaker One")
        session = SessionFactory(
            event=event,
            track=track,
            start_time=start + timedelta(hours=1),
            end_time=start + timedelta(hours=2),
            speakers=[speaker],
        )

        # Event detail track & plenary filters
        assert (
            client.get(
                f"{reverse('web:event_detail', args=[event.id])}?track={track.id}"
            ).status_code
            == 200
        )
        assert (
            client.get(f"{reverse('web:event_detail', args=[event.id])}?track=plenary").status_code
            == 200
        )

        # Edit Event GET & POST
        assert client.get(reverse("web:event_edit", args=[event.id])).status_code == 200
        edit_ev = client.post(
            reverse("web:event_edit", args=[event.id]),
            {
                "title": "Edited Web Event",
                "description": "Updated",
                "start_date": start.strftime("%Y-%m-%dT%H:%M"),
                "end_date": end.strftime("%Y-%m-%dT%H:%M"),
                "capacity": 25,
                "is_online": True,
                "online_url": "https://stream.mindovent.dev/edited",
            },
        )
        assert edit_ev.status_code == 302
        event.refresh_from_db()
        assert event.title == "Edited Web Event"

        # Edit Session GET & POST + Delete Session
        assert client.get(reverse("web:session_edit", args=[session.id])).status_code == 200
        edit_sess = client.post(
            reverse("web:session_edit", args=[session.id]),
            {
                "title": "Renamed Session",
                "track": "",
                "session_type": SessionType.KEYNOTE,
                "start_time": (start + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M"),
                "end_time": (start + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"),
                "speaker_ids": [str(speaker.id)],
            },
        )
        assert edit_sess.status_code == 302
        assert client.post(reverse("web:session_delete", args=[session.id])).status_code == 302
        assert not Session.objects.filter(id=session.id).exists()

        # Delete Track
        assert client.post(reverse("web:track_delete", args=[track.id])).status_code == 302
        assert not Track.objects.filter(id=track.id).exists()

        # Edit & Delete Speaker
        assert client.get(reverse("web:speaker_edit", args=[speaker.id])).status_code == 200
        assert (
            client.post(
                reverse("web:speaker_edit", args=[speaker.id]),
                {"name": "Speaker Updated", "email": speaker.email},
            ).status_code
            == 302
        )
        assert client.post(reverse("web:speaker_delete", args=[speaker.id])).status_code == 302
        assert not Speaker.objects.filter(id=speaker.id).exists()

        # Active attendee blocks hard delete (BR-04);
        # organizer cancels attendee & event, then deletes event.
        reg = RegistrationFactory(event=event, user=attendee_user)
        blocked_del = client.post(reverse("web:event_delete", args=[event.id]))
        assert blocked_del.status_code == 302
        assert Event.objects.filter(id=event.id).exists()

        assert client.post(reverse("web:attendee_cancel", args=[reg.id])).status_code == 302
        assert client.post(reverse("web:event_cancel", args=[event.id])).status_code == 302
        assert client.post(reverse("web:event_delete", args=[event.id])).status_code == 302
        assert not Event.objects.filter(id=event.id).exists()

    def test_attendee_roster_and_api_render_indonesia_wib_timezone(
        self, client, organizer_user, attendee_user
    ):
        event_start = datetime(2026, 12, 11, 2, 0, tzinfo=UTC)  # 09:00 WIB
        event_end = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)  # 17:00 WIB
        event = EventFactory(
            owner=organizer_user,
            start_date=event_start,
            end_date=event_end,
            status=EventStatus.PUBLISHED,
        )
        reg = RegistrationFactory(
            event=event,
            user=attendee_user,
            status=RegistrationStatus.CHECKED_IN,
            ticket_code="MND-WIB00001",
            checked_in_at=datetime(2026, 12, 3, 23, 52, tzinfo=UTC),  # 06:52 WIB
        )

        client.force_login(organizer_user)
        roster_resp = client.get(reverse("web:attendee_roster", args=[event.id]))
        assert roster_resp.status_code == 200
        roster_html = roster_resp.content.decode("utf-8")
        assert reg.ticket_code in roster_html
        assert "Checked in 06:52 WIB" in roster_html
        assert "23:52" not in roster_html

        api_resp = client.get(f"/api/v1/events/{event.id}/")
        assert api_resp.status_code == 200
        assert api_resp.json()["start_date"].endswith("+07:00")


def test_apps_web_contains_zero_direct_orm_mutations():
    """Enforce AGENTS.md Sec 3B: apps/web must never mutate ORM models directly."""
    web_dir = Path("apps/web")
    forbidden_pattern = re.compile(
        r"\.objects\.(create|update|delete|bulk_create)\(|\.(save|delete)\("
    )

    violations = []
    for py_file in web_dir.glob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for line_no, line in enumerate(content.splitlines(), start=1):
            if forbidden_pattern.search(line):
                violations.append(f"{py_file}:{line_no}: {line.strip()}")

    assert violations == [], f"Direct ORM mutations found in apps/web: {violations}"
