"""Integration tests for Event Tracks (/api/v1/events/{id}/tracks/ and /api/v1/tracks/{id}/)."""

import pytest

from apps.events.models import EventStatus, Track
from tests.factories import EventFactory, OrganizerFactory, TrackFactory


@pytest.mark.django_db
class TestTracksAPI:
    def test_track_crud_and_case_insensitive_uniqueness_br06(
        self, api_client, auth_client, organizer_user
    ):
        event1 = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        event2 = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        org_client = auth_client(organizer_user)

        # Create track on event1
        create_resp = org_client.post(
            f"/api/v1/events/{event1.id}/tracks/",
            {
                "name": "AI Engineering",
                "description": "LLM & RAG systems",
                "room_name": "Hall B",
                "color_code": "#10B981",
            },
            format="json",
        )
        assert create_resp.status_code == 201
        track_id = create_resp.json()["id"]

        # Duplicate name (case-insensitive) on same event -> 409 DUPLICATE_TRACK
        dup_resp = org_client.post(
            f"/api/v1/events/{event1.id}/tracks/",
            {"name": "ai engineering"},
            format="json",
        )
        assert dup_resp.status_code == 409
        assert dup_resp.json()["error"]["code"] == "DUPLICATE_TRACK"

        # Same name on different event -> 201 Created
        other_ev_resp = org_client.post(
            f"/api/v1/events/{event2.id}/tracks/",
            {"name": "ai engineering"},
            format="json",
        )
        assert other_ev_resp.status_code == 201

        # Public list & detail
        list_resp = api_client.get(f"/api/v1/events/{event1.id}/tracks/")
        assert list_resp.status_code == 200
        assert len(list_resp.json()["results"]) == 1

        get_resp = api_client.get(f"/api/v1/tracks/{track_id}/")
        assert get_resp.status_code == 200
        assert get_resp.json()["room_name"] == "Hall B"

        # Patch & Delete
        patch_resp = org_client.patch(
            f"/api/v1/tracks/{track_id}/",
            {"room_name": "Main Hall"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["room_name"] == "Main Hall"

        del_resp = org_client.delete(f"/api/v1/tracks/{track_id}/")
        assert del_resp.status_code == 204
        assert not Track.objects.filter(id=track_id).exists()

    def test_track_permissions_draft_visibility_and_hex_validation(
        self, api_client, auth_client, attendee_user, organizer_user
    ):
        other_organizer = OrganizerFactory()
        draft_event = EventFactory(owner=organizer_user, status=EventStatus.DRAFT)
        draft_track = TrackFactory(event=draft_event, name="Hidden Track")

        # Public cannot inspect draft event tracks
        assert api_client.get(f"/api/v1/events/{draft_event.id}/tracks/").status_code == 404
        assert api_client.get(f"/api/v1/tracks/{draft_track.id}/").status_code == 404

        # Attendee & non-owner organizer cannot create/update/delete tracks
        assert (
            auth_client(attendee_user)
            .post(f"/api/v1/events/{draft_event.id}/tracks/", {"name": "New"})
            .status_code
            == 403
        )
        assert (
            auth_client(other_organizer)
            .patch(f"/api/v1/tracks/{draft_track.id}/", {"name": "Hacked"})
            .status_code
            == 403
        )
        assert (
            auth_client(other_organizer).delete(f"/api/v1/tracks/{draft_track.id}/").status_code
            == 403
        )

        # Invalid hex color rejected with 400
        bad_color = auth_client(organizer_user).post(
            f"/api/v1/events/{draft_event.id}/tracks/",
            {"name": "Cloud", "color_code": "blue"},
            format="json",
        )
        assert bad_color.status_code == 400
