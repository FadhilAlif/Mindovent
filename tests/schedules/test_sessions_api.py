"""Integration and DB constraint tests for /api/v1/sessions/ conflict-free scheduling."""

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.events.models import EventStatus
from apps.schedules.models import Session, SessionType
from tests.factories import (
    EventFactory,
    OrganizerFactory,
    SessionFactory,
    SpeakerFactory,
    TrackFactory,
)


@pytest.mark.django_db
class TestSessionSchedulingAndConflictsAPI:
    def _event_with_tracks(self, owner, *, status=EventStatus.PUBLISHED):
        start = timezone.now() + timedelta(days=5)
        end = start + timedelta(hours=10)
        event = EventFactory(owner=owner, start_date=start, end_date=end, status=status)
        track_a = TrackFactory(event=event, name="Track A", room_name="Room A")
        track_b = TrackFactory(event=event, name="Track B", room_name="Room B")
        return event, track_a, track_b

    def test_session_crud_filtering_and_event_session_count(
        self, api_client, auth_client, organizer_user
    ):
        event, track_a, track_b = self._event_with_tracks(organizer_user)
        speaker = SpeakerFactory(owner=organizer_user, name="Jane Doe")
        org_client = auth_client(organizer_user)
        base_url = f"/api/v1/events/{event.id}/sessions/"

        # Create plenary keynote 09:00-10:00 (relative to event.start_date)
        plenary_resp = org_client.post(
            base_url,
            {
                "track": None,
                "title": "Opening Keynote",
                "session_type": SessionType.KEYNOTE,
                "start_time": event.start_date.isoformat(),
                "end_time": (event.start_date + timedelta(hours=1)).isoformat(),
                "speaker_ids": [str(speaker.id)],
            },
            format="json",
        )
        assert plenary_resp.status_code == 201
        plenary_id = plenary_resp.json()["id"]
        assert plenary_resp.json()["track"] is None
        assert len(plenary_resp.json()["speakers"]) == 1

        # Create Track A session 10:00-11:00
        track_resp = org_client.post(
            base_url,
            {
                "track": str(track_a.id),
                "title": "Django Internals",
                "session_type": SessionType.TALK,
                "start_time": (event.start_date + timedelta(hours=1)).isoformat(),
                "end_time": (event.start_date + timedelta(hours=2)).isoformat(),
            },
            format="json",
        )
        assert track_resp.status_code == 201

        # Verify Event.session_count reflects both sessions
        ev_detail = api_client.get(f"/api/v1/events/{event.id}/").json()
        assert ev_detail["session_count"] == 2

        # Filtering: plenary=true, track, speaker, session_type
        assert len(api_client.get(f"{base_url}?plenary=true").json()["results"]) == 1
        assert len(api_client.get(f"{base_url}?track={track_a.id}").json()["results"]) == 1
        assert len(api_client.get(f"{base_url}?speaker={speaker.id}").json()["results"]) == 1
        assert len(api_client.get(f"{base_url}?session_type=KEYNOTE").json()["results"]) == 1

        # Update & delete session
        patch_resp = org_client.patch(
            f"/api/v1/sessions/{plenary_id}/",
            {"title": "Updated Opening Keynote"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["title"] == "Updated Opening Keynote"

        assert org_client.delete(f"/api/v1/sessions/{plenary_id}/").status_code == 204
        assert not Session.objects.filter(id=plenary_id).exists()

    def test_session_boundaries_br07_and_visibility_br05(
        self, api_client, auth_client, attendee_user, organizer_user
    ):
        event, track_a, _ = self._event_with_tracks(organizer_user, status=EventStatus.DRAFT)
        other_event = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        foreign_track = TrackFactory(event=other_event, name="Foreign Track")
        org_client = auth_client(organizer_user)
        base_url = f"/api/v1/events/{event.id}/sessions/"

        # Draft event sessions hidden from public
        assert api_client.get(base_url).status_code == 404

        # Attendee cannot schedule
        assert (
            auth_client(attendee_user)
            .post(
                base_url,
                {
                    "title": "Blocked",
                    "start_time": event.start_date.isoformat(),
                    "end_time": (event.start_date + timedelta(hours=1)).isoformat(),
                },
                format="json",
            )
            .status_code
            == 403
        )

        # end_time <= start_time -> 400
        assert (
            org_client.post(
                base_url,
                {
                    "track": str(track_a.id),
                    "title": "Invalid Window",
                    "start_time": (event.start_date + timedelta(hours=2)).isoformat(),
                    "end_time": (event.start_date + timedelta(hours=1)).isoformat(),
                },
                format="json",
            ).status_code
            == 400
        )

        # Outside event boundaries -> 400
        assert (
            org_client.post(
                base_url,
                {
                    "track": str(track_a.id),
                    "title": "Too Late",
                    "start_time": (event.end_date - timedelta(minutes=30)).isoformat(),
                    "end_time": (event.end_date + timedelta(minutes=30)).isoformat(),
                },
                format="json",
            ).status_code
            == 400
        )

        # Foreign track -> 400
        assert (
            org_client.post(
                base_url,
                {
                    "track": str(foreign_track.id),
                    "title": "Wrong Event Track",
                    "start_time": event.start_date.isoformat(),
                    "end_time": (event.start_date + timedelta(hours=1)).isoformat(),
                },
                format="json",
            ).status_code
            == 400
        )

    def test_track_overlap_409_and_back_to_back_allowed_br08(self, auth_client, organizer_user):
        event, track_a, _ = self._event_with_tracks(organizer_user)
        org_client = auth_client(organizer_user)
        base_url = f"/api/v1/events/{event.id}/sessions/"

        t0 = event.start_date + timedelta(hours=1)
        t1 = t0 + timedelta(hours=1)
        t2 = t1 + timedelta(hours=1)

        # 10:00 - 11:00
        assert (
            org_client.post(
                base_url,
                {
                    "track": str(track_a.id),
                    "title": "Session One",
                    "start_time": t0.isoformat(),
                    "end_time": t1.isoformat(),
                },
                format="json",
            ).status_code
            == 201
        )

        # 10:30 - 11:30 overlaps -> 409 SCHEDULING_CONFLICT
        overlap_resp = org_client.post(
            base_url,
            {
                "track": str(track_a.id),
                "title": "Overlapping Session",
                "start_time": (t0 + timedelta(minutes=30)).isoformat(),
                "end_time": (t1 + timedelta(minutes=30)).isoformat(),
            },
            format="json",
        )
        assert overlap_resp.status_code == 409
        assert overlap_resp.json()["error"]["code"] == "SCHEDULING_CONFLICT"

        # 11:00 - 12:00 back-to-back -> 201 Created
        b2b_resp = org_client.post(
            base_url,
            {
                "track": str(track_a.id),
                "title": "Back To Back Session",
                "start_time": t1.isoformat(),
                "end_time": t2.isoformat(),
            },
            format="json",
        )
        assert b2b_resp.status_code == 201

    def test_plenary_overlap_409_and_cross_event_plenary_allowed_br09(
        self, auth_client, organizer_user
    ):
        event1, _, _ = self._event_with_tracks(organizer_user)
        event2 = EventFactory(
            owner=organizer_user,
            start_date=event1.start_date,
            end_date=event1.end_date,
            status=EventStatus.PUBLISHED,
        )
        org_client = auth_client(organizer_user)

        t0 = event1.start_date
        t1 = t0 + timedelta(hours=1)
        t2 = t1 + timedelta(hours=1)

        assert (
            org_client.post(
                f"/api/v1/events/{event1.id}/sessions/",
                {
                    "track": None,
                    "title": "Keynote 1",
                    "session_type": SessionType.KEYNOTE,
                    "start_time": t0.isoformat(),
                    "end_time": t1.isoformat(),
                },
                format="json",
            ).status_code
            == 201
        )

        # Overlapping plenary in same event -> 409
        overlap = org_client.post(
            f"/api/v1/events/{event1.id}/sessions/",
            {
                "track": None,
                "title": "Keynote Conflict",
                "session_type": SessionType.KEYNOTE,
                "start_time": (t0 + timedelta(minutes=15)).isoformat(),
                "end_time": (t1 + timedelta(minutes=15)).isoformat(),
            },
            format="json",
        )
        assert overlap.status_code == 409
        assert overlap.json()["error"]["code"] == "SCHEDULING_CONFLICT"

        # Back-to-back plenary -> 201
        assert (
            org_client.post(
                f"/api/v1/events/{event1.id}/sessions/",
                {
                    "track": None,
                    "title": "Closing Plenary",
                    "session_type": SessionType.KEYNOTE,
                    "start_time": t1.isoformat(),
                    "end_time": t2.isoformat(),
                },
                format="json",
            ).status_code
            == 201
        )

        # Concurrent plenary in a different event -> 201
        assert (
            org_client.post(
                f"/api/v1/events/{event2.id}/sessions/",
                {
                    "track": None,
                    "title": "Event 2 Keynote",
                    "session_type": SessionType.KEYNOTE,
                    "start_time": t0.isoformat(),
                    "end_time": t1.isoformat(),
                },
                format="json",
            ).status_code
            == 201
        )

    def test_speaker_double_booking_across_tracks_and_events_br10(
        self, auth_client, organizer_user
    ):
        event1, track_a, track_b = self._event_with_tracks(organizer_user)
        other_org = OrganizerFactory()
        event2 = EventFactory(
            owner=other_org,
            start_date=event1.start_date,
            end_date=event1.end_date,
            status=EventStatus.PUBLISHED,
        )
        track_e2 = TrackFactory(event=event2, name="Track E2")
        speaker = SpeakerFactory(owner=organizer_user, name="Dr. Elena")

        t0 = event1.start_date + timedelta(hours=2)
        t1 = t0 + timedelta(hours=1)
        t2 = t1 + timedelta(hours=1)

        # Schedule speaker in Event 1 Track A (t0..t1)
        assert (
            auth_client(organizer_user)
            .post(
                f"/api/v1/events/{event1.id}/sessions/",
                {
                    "track": str(track_a.id),
                    "title": "Track A Talk",
                    "start_time": t0.isoformat(),
                    "end_time": t1.isoformat(),
                    "speaker_ids": [str(speaker.id)],
                },
                format="json",
            )
            .status_code
            == 201
        )

        # Double-book same speaker in Track B (overlapping) -> 409 SPEAKER_CONFLICT
        track_b_conflict = auth_client(organizer_user).post(
            f"/api/v1/events/{event1.id}/sessions/",
            {
                "track": str(track_b.id),
                "title": "Track B Parallel Talk",
                "start_time": (t0 + timedelta(minutes=30)).isoformat(),
                "end_time": (t1 + timedelta(minutes=30)).isoformat(),
                "speaker_ids": [str(speaker.id)],
            },
            format="json",
        )
        assert track_b_conflict.status_code == 409
        assert track_b_conflict.json()["error"]["code"] == "SPEAKER_CONFLICT"

        # Double-book same speaker in another Organizer's Event -> 409 SPEAKER_CONFLICT
        cross_ev_conflict = auth_client(other_org).post(
            f"/api/v1/events/{event2.id}/sessions/",
            {
                "track": str(track_e2.id),
                "title": "Cross Event Conflict",
                "start_time": t0.isoformat(),
                "end_time": t1.isoformat(),
                "speaker_ids": [str(speaker.id)],
            },
            format="json",
        )
        assert cross_ev_conflict.status_code == 409
        assert cross_ev_conflict.json()["error"]["code"] == "SPEAKER_CONFLICT"

        # Back-to-back for same speaker in Track B -> 201 Created
        b2b_speaker = auth_client(organizer_user).post(
            f"/api/v1/events/{event1.id}/sessions/",
            {
                "track": str(track_b.id),
                "title": "Track B Next Slot",
                "start_time": t1.isoformat(),
                "end_time": t2.isoformat(),
                "speaker_ids": [str(speaker.id)],
            },
            format="json",
        )
        assert b2b_speaker.status_code == 201

    def test_reschedule_session_allows_self_update_and_blocks_moving_into_conflict(
        self, auth_client, organizer_user
    ):
        event, track_a, _ = self._event_with_tracks(organizer_user)
        org_client = auth_client(organizer_user)
        t0 = event.start_date
        s1 = SessionFactory(
            event=event,
            track=track_a,
            title="Slot 1",
            start_time=t0,
            end_time=t0 + timedelta(hours=1),
        )
        s2 = SessionFactory(
            event=event,
            track=track_a,
            title="Slot 2",
            start_time=t0 + timedelta(hours=1),
            end_time=t0 + timedelta(hours=2),
        )

        # Updating s1 in place succeeds
        ok_resp = org_client.patch(
            f"/api/v1/sessions/{s1.id}/",
            {"title": "Slot 1 Renamed", "end_time": (t0 + timedelta(minutes=50)).isoformat()},
            format="json",
        )
        assert ok_resp.status_code == 200

        # Moving s2 into s1's window fails with 409
        move_conflict = org_client.patch(
            f"/api/v1/sessions/{s2.id}/",
            {"start_time": (t0 + timedelta(minutes=30)).isoformat()},
            format="json",
        )
        assert move_conflict.status_code == 409
        assert move_conflict.json()["error"]["code"] == "SCHEDULING_CONFLICT"

    def test_postgres_exclusion_constraints_block_raw_db_overlaps(self, organizer_user):
        event, track_a, _ = self._event_with_tracks(organizer_user)
        t0 = event.start_date
        t1 = t0 + timedelta(hours=1)

        Session.objects.create(
            event=event,
            track=track_a,
            title="DB Track Session 1",
            start_time=t0,
            end_time=t1,
        )
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Session.objects.create(
                    event=event,
                    track=track_a,
                    title="DB Track Overlap",
                    start_time=t0 + timedelta(minutes=30),
                    end_time=t1 + timedelta(minutes=30),
                )

        Session.objects.create(
            event=event,
            track=None,
            title="DB Plenary 1",
            session_type=SessionType.KEYNOTE,
            start_time=t0,
            end_time=t1,
        )
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Session.objects.create(
                    event=event,
                    track=None,
                    title="DB Plenary Overlap",
                    session_type=SessionType.KEYNOTE,
                    start_time=t0 + timedelta(minutes=15),
                    end_time=t1 + timedelta(minutes=15),
                )
