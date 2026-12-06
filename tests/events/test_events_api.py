"""Integration and service tests for /api/v1/events/ endpoints."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone

from apps.events.models import Event, EventStatus
from tests.factories import EventFactory, OrganizerFactory, TrackFactory


@pytest.mark.django_db
class TestEventVisibilityAndFiltering:
    url = "/api/v1/events/"

    def test_visibility_rules_for_public_attendee_organizer_and_admin(
        self, api_client, auth_client, attendee_user, organizer_user, admin_user
    ):
        other_organizer = OrganizerFactory()
        pub_event = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        own_draft = EventFactory(owner=organizer_user, status=EventStatus.DRAFT, title="Own Draft")
        other_draft = EventFactory(
            owner=other_organizer, status=EventStatus.DRAFT, title="Other Draft"
        )

        # Public sees only published
        public_list = api_client.get(self.url).json()["results"]
        assert {item["id"] for item in public_list} == {str(pub_event.id)}
        assert api_client.get(f"{self.url}{own_draft.id}/").status_code == 404

        # Attendee sees only published
        att_client = auth_client(attendee_user)
        att_list = att_client.get(self.url).json()["results"]
        assert {item["id"] for item in att_list} == {str(pub_event.id)}
        assert att_client.get(f"{self.url}{own_draft.id}/").status_code == 404

        # Organizer sees published + own draft
        org_client = auth_client(organizer_user)
        org_list = org_client.get(self.url).json()["results"]
        assert {item["id"] for item in org_list} == {str(pub_event.id), str(own_draft.id)}
        assert org_client.get(f"{self.url}{other_draft.id}/").status_code == 404

        # Admin sees all
        adm_client = auth_client(admin_user)
        adm_list = adm_client.get(self.url).json()["results"]
        assert {item["id"] for item in adm_list} == {
            str(pub_event.id),
            str(own_draft.id),
            str(other_draft.id),
        }

    def test_search_filter_ordering_and_computed_metrics(self, api_client):
        now = timezone.now()
        e1 = EventFactory(
            title="Django Summit Jakarta",
            venue_city="Jakarta",
            is_online=False,
            start_date=now + timedelta(days=5),
            end_date=now + timedelta(days=6),
            capacity=50,
            status=EventStatus.PUBLISHED,
        )
        TrackFactory(event=e1, name="Backend Track")
        EventFactory(
            title="Remote Rust Conf",
            venue_city="",
            venue_name="",
            venue_address="",
            is_online=True,
            online_url="https://stream.mindovent.dev/rust",
            start_date=now + timedelta(days=15),
            end_date=now + timedelta(days=16),
            capacity=200,
            status=EventStatus.PUBLISHED,
        )

        # Search + city filter
        resp = api_client.get(f"{self.url}?search=django&city=jak&is_online=false")
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 1
        assert results[0]["id"] == str(e1.id)
        assert results[0]["registered_count"] == 0
        assert results[0]["available_seats"] == 50
        assert results[0]["is_full"] is False
        assert results[0]["session_count"] == 0

        # Date range + available seats filter
        after = (now + timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        online_resp = api_client.get(
            f"{self.url}?is_online=true&start_after={after}&has_available_seats=true"
        )
        assert online_resp.status_code == 200
        assert len(online_resp.json()["results"]) == 1
        assert online_resp.json()["results"][0]["title"] == "Remote Rust Conf"

        # Detail includes nested tracks
        detail = api_client.get(f"{self.url}{e1.id}/").json()
        assert len(detail["tracks"]) == 1
        assert detail["tracks"][0]["name"] == "Backend Track"


@pytest.mark.django_db
class TestEventMutationsAndGuards:
    url = "/api/v1/events/"

    def _valid_payload(self, **overrides):
        now = timezone.now()
        base = {
            "title": "PyCon Indonesia 2026",
            "description": "Annual Python engineering conference.",
            "start_date": (now + timedelta(days=10)).isoformat(),
            "end_date": (now + timedelta(days=11)).isoformat(),
            "capacity": 120,
            "is_online": False,
            "venue_name": "Jakarta Convention Center",
            "venue_address": "Jl. Gatot Subroto",
            "venue_city": "Jakarta",
        }
        base.update(overrides)
        return base

    def test_create_event_rbac_and_unique_slug(
        self, api_client, auth_client, attendee_user, organizer_user
    ):
        payload = self._valid_payload()
        assert api_client.post(self.url, payload, format="json").status_code == 401
        assert auth_client(attendee_user).post(self.url, payload, format="json").status_code == 403

        org_client = auth_client(organizer_user)
        r1 = org_client.post(self.url, payload, format="json")
        r2 = org_client.post(self.url, payload, format="json")
        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["slug"] == "pycon-indonesia-2026"
        assert r2.json()["slug"] == "pycon-indonesia-2026-1"
        assert r1.json()["status"] == EventStatus.DRAFT

    def test_create_event_validates_dates_and_conditional_venue_br02(
        self, auth_client, organizer_user
    ):
        org_client = auth_client(organizer_user)
        now = timezone.now()

        # end_date <= start_date
        bad_dates = self._valid_payload(
            start_date=(now + timedelta(days=5)).isoformat(),
            end_date=(now + timedelta(days=4)).isoformat(),
        )
        assert org_client.post(self.url, bad_dates, format="json").status_code == 400

        # online without online_url
        bad_online = self._valid_payload(
            is_online=True, venue_name="", venue_address="", online_url=""
        )
        resp_online = org_client.post(self.url, bad_online, format="json")
        assert resp_online.status_code == 400
        assert "online_url" in resp_online.json()["error"]["details"]

        # offline without venue_name / venue_address
        bad_offline = self._valid_payload(is_online=False, venue_name="", venue_address="")
        resp_offline = org_client.post(self.url, bad_offline, format="json")
        assert resp_offline.status_code == 400
        assert "venue_name" in resp_offline.json()["error"]["details"]
        assert "venue_address" in resp_offline.json()["error"]["details"]

    def test_cross_organizer_blocked_on_published_and_draft_events_br05(
        self, auth_client, organizer_user, admin_user
    ):
        other_organizer = OrganizerFactory()
        pub_event = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        draft_event = EventFactory(owner=organizer_user, status=EventStatus.DRAFT)
        other_client = auth_client(other_organizer)

        for ev in (pub_event, draft_event):
            assert (
                other_client.patch(
                    f"{self.url}{ev.id}/", {"title": "Hijacked"}, format="json"
                ).status_code
                == 403
            )
            assert other_client.post(f"{self.url}{ev.id}/publish/").status_code == 403
            assert other_client.post(f"{self.url}{ev.id}/cancel/").status_code == 403
            assert other_client.delete(f"{self.url}{ev.id}/").status_code == 403

        # Admin can manage another organizer's event
        adm_client = auth_client(admin_user)
        assert (
            adm_client.patch(
                f"{self.url}{draft_event.id}/", {"title": "Admin Approved"}, format="json"
            ).status_code
            == 200
        )

    def test_capacity_reduction_guard_br03_and_safe_delete_br04(self, auth_client, organizer_user):
        event = EventFactory(owner=organizer_user, capacity=50, status=EventStatus.PUBLISHED)
        TrackFactory(event=event, name="Track A")
        org_client = auth_client(organizer_user)

        with patch("apps.events.services.get_active_registration_count", return_value=20):
            shrink_resp = org_client.patch(
                f"{self.url}{event.id}/",
                {"capacity": 15},
                format="json",
            )
            assert shrink_resp.status_code == 400
            assert "capacity" in shrink_resp.json()["error"]["details"]

            ok_shrink = org_client.patch(
                f"{self.url}{event.id}/",
                {"capacity": 20},
                format="json",
            )
            assert ok_shrink.status_code == 200

            del_blocked = org_client.delete(f"{self.url}{event.id}/")
            assert del_blocked.status_code == 409
            assert del_blocked.json()["error"]["code"] == "EVENT_HAS_ACTIVE_REGISTRATIONS"

        # With 0 active registrations, delete succeeds atomically and cascades Track
        del_ok = org_client.delete(f"{self.url}{event.id}/")
        assert del_ok.status_code == 204
        assert not Event.objects.filter(id=event.id).exists()

    def test_publish_and_cancel_lifecycle_transitions(self, auth_client, organizer_user):
        event = EventFactory(owner=organizer_user, status=EventStatus.DRAFT)
        org_client = auth_client(organizer_user)

        pub_resp = org_client.post(f"{self.url}{event.id}/publish/")
        assert pub_resp.status_code == 200
        assert pub_resp.json()["status"] == EventStatus.PUBLISHED

        cancel_resp = org_client.post(f"{self.url}{event.id}/cancel/")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == EventStatus.CANCELLED

        # Cannot publish a CANCELLED event
        repub_resp = org_client.post(f"{self.url}{event.id}/publish/")
        assert repub_resp.status_code == 400
