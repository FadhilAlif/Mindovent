"""Integration, concurrency, and DB constraint tests for /api/v1/registrations/."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import IntegrityError, connections, transaction
from django.utils import timezone

from apps.events.models import EventStatus
from apps.registrations import services
from apps.registrations.models import Registration, RegistrationStatus
from tests.factories import EventFactory, OrganizerFactory, RegistrationFactory, UserFactory


@pytest.mark.django_db
class TestRegistrationLifecycleAPI:
    def test_register_happy_path_ticket_code_and_live_event_metrics(
        self, api_client, auth_client, attendee_user, organizer_user
    ):
        event = EventFactory(owner=organizer_user, capacity=1, status=EventStatus.PUBLISHED)
        att_client = auth_client(attendee_user)

        resp = att_client.post(
            f"/api/v1/events/{event.id}/registrations/",
            {"notes": "Vegetarian meal"},
            format="json",
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["status"] == RegistrationStatus.REGISTERED
        assert data["ticket_code"].startswith("MND-")
        assert len(data["ticket_code"]) == 12
        assert data["notes"] == "Vegetarian meal"

        # Live computed event metrics update automatically
        ev_detail = api_client.get(f"/api/v1/events/{event.id}/").json()
        assert ev_detail["registered_count"] == 1
        assert ev_detail["available_seats"] == 0
        assert ev_detail["is_full"] is True

        # Filter has_available_seats=false finds full event
        full_list = api_client.get("/api/v1/events/?has_available_seats=false").json()["results"]
        assert any(item["id"] == str(event.id) for item in full_list)

        # My tickets lists this registration
        me_resp = att_client.get("/api/v1/registrations/me/")
        assert me_resp.status_code == 200
        assert len(me_resp.json()["results"]) == 1
        assert me_resp.json()["results"][0]["ticket_code"] == data["ticket_code"]

    def test_eligibility_guards_br11(self, api_client, auth_client, attendee_user, organizer_user):
        now = timezone.now()
        draft_event = EventFactory(owner=organizer_user, status=EventStatus.DRAFT)
        cancelled_event = EventFactory(owner=organizer_user, status=EventStatus.CANCELLED)
        past_event = EventFactory(
            owner=organizer_user,
            status=EventStatus.PUBLISHED,
            start_date=now - timedelta(days=2),
            end_date=now - timedelta(days=1),
        )
        open_event = EventFactory(owner=organizer_user, status=EventStatus.PUBLISHED)
        other_organizer = OrganizerFactory()

        # Unauthenticated -> 401
        assert api_client.post(f"/api/v1/events/{open_event.id}/registrations/").status_code == 401

        att_client = auth_client(attendee_user)
        for closed in (draft_event, cancelled_event, past_event):
            resp = att_client.post(f"/api/v1/events/{closed.id}/registrations/")
            assert resp.status_code == 400
            assert resp.json()["error"]["code"] == "EVENT_NOT_OPEN"

        # Event owner cannot register for own event
        owner_resp = auth_client(organizer_user).post(
            f"/api/v1/events/{open_event.id}/registrations/"
        )
        assert owner_resp.status_code == 400
        assert owner_resp.json()["error"]["code"] == "OWNER_CANNOT_REGISTER"

        # Non-owner organizer CAN register
        other_resp = auth_client(other_organizer).post(
            f"/api/v1/events/{open_event.id}/registrations/"
        )
        assert other_resp.status_code == 201

    def test_duplicate_active_and_capacity_full_br12_br13(
        self, auth_client, attendee_user, organizer_user
    ):
        event = EventFactory(owner=organizer_user, capacity=1, status=EventStatus.PUBLISHED)
        user2 = UserFactory()

        att_client = auth_client(attendee_user)
        assert att_client.post(f"/api/v1/events/{event.id}/registrations/").status_code == 201

        # Duplicate active registration -> 409 DUPLICATE_REGISTRATION
        dup = att_client.post(f"/api/v1/events/{event.id}/registrations/")
        assert dup.status_code == 409
        assert dup.json()["error"]["code"] == "DUPLICATE_REGISTRATION"

        # Second user hits full capacity -> 409 CAPACITY_EXCEEDED
        full = auth_client(user2).post(f"/api/v1/events/{event.id}/registrations/")
        assert full.status_code == 409
        assert full.json()["error"]["code"] == "CAPACITY_EXCEEDED"

        # Raw DB partial UniqueConstraint also enforces max 1 active row
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Registration.objects.create(
                    event=event,
                    user=attendee_user,
                    status=RegistrationStatus.REGISTERED,
                    ticket_code="MND-RAW12345",
                )

    def test_cancel_reregister_and_checked_in_guard_br14(
        self, api_client, auth_client, attendee_user, organizer_user
    ):
        event = EventFactory(owner=organizer_user, capacity=1, status=EventStatus.PUBLISHED)
        other_user = UserFactory()
        att_client = auth_client(attendee_user)

        reg1 = att_client.post(f"/api/v1/events/{event.id}/registrations/").json()
        reg1_id = reg1["id"]

        # Another attendee cannot cancel someone else's ticket
        assert (
            auth_client(other_user).post(f"/api/v1/registrations/{reg1_id}/cancel/").status_code
            == 403
        )

        # Ticket owner cancels -> seat freed immediately
        cancel_resp = att_client.post(f"/api/v1/registrations/{reg1_id}/cancel/")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == RegistrationStatus.CANCELLED
        assert cancel_resp.json()["cancelled_at"] is not None

        ev_detail = api_client.get(f"/api/v1/events/{event.id}/").json()
        assert ev_detail["registered_count"] == 0
        assert ev_detail["available_seats"] == 1

        # Re-registering succeeds with a fresh ticket code
        reg2 = att_client.post(f"/api/v1/events/{event.id}/registrations/")
        assert reg2.status_code == 201
        reg2_id = reg2.json()["id"]
        assert reg2.json()["ticket_code"] != reg1["ticket_code"]

        # Check-in by owner prevents attendee self-cancellation
        checkin_resp = auth_client(organizer_user).post(
            f"/api/v1/registrations/{reg2_id}/check-in/"
        )
        assert checkin_resp.status_code == 200
        assert checkin_resp.json()["status"] == RegistrationStatus.CHECKED_IN

        blocked_cancel = att_client.post(f"/api/v1/registrations/{reg2_id}/cancel/")
        assert blocked_cancel.status_code == 400

    def test_roster_access_check_in_and_real_event_br03_br04_integration(
        self, auth_client, attendee_user, organizer_user
    ):
        other_org = OrganizerFactory()
        event = EventFactory(owner=organizer_user, capacity=2, status=EventStatus.PUBLISHED)
        reg = RegistrationFactory(event=event, user=attendee_user, ticket_code="MND-FINDME01")
        org_client = auth_client(organizer_user)

        # Roster blocked for attendee and non-owner organizer
        assert (
            auth_client(attendee_user).get(f"/api/v1/events/{event.id}/registrations/").status_code
            == 403
        )
        assert (
            auth_client(other_org).get(f"/api/v1/events/{event.id}/registrations/").status_code
            == 403
        )

        # Owner can filter & search roster
        roster_resp = org_client.get(
            f"/api/v1/events/{event.id}/registrations/?status=REGISTERED&search=MND-FINDME01"
        )
        assert roster_resp.status_code == 200
        assert len(roster_resp.json()["results"]) == 1

        # Real BR-03: cannot shrink capacity below real active registration count (1)
        assert (
            org_client.patch(
                f"/api/v1/events/{event.id}/", {"capacity": 0}, format="json"
            ).status_code
            == 400
        )

        # Create 2nd registration so active=2, then shrink to 1 fails
        user2 = UserFactory()
        RegistrationFactory(event=event, user=user2)
        shrink_fail = org_client.patch(
            f"/api/v1/events/{event.id}/", {"capacity": 1}, format="json"
        )
        assert shrink_fail.status_code == 400

        # Real BR-04: cannot delete event with active registrations -> 409
        del_fail = org_client.delete(f"/api/v1/events/{event.id}/")
        assert del_fail.status_code == 409
        assert del_fail.json()["error"]["code"] == "EVENT_HAS_ACTIVE_REGISTRATIONS"

        # Non-owner cannot check in
        assert (
            auth_client(other_org).post(f"/api/v1/registrations/{reg.id}/check-in/").status_code
            == 403
        )


@pytest.mark.django_db(transaction=True)
class TestConcurrentRegistrationLocking:
    def test_select_for_update_prevents_overbooking_under_parallel_requests(self):
        organizer = OrganizerFactory()
        event = EventFactory(owner=organizer, capacity=1, status=EventStatus.PUBLISHED)
        contenders = [UserFactory() for _ in range(5)]

        def attempt_register(user):
            try:
                reg = services.register_for_event(event_id=event.id, user=user)
                return ("CREATED", reg.id)
            except Exception as exc:
                return ("ERROR", getattr(exc, "code", str(exc)))
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=5) as pool:
            outcomes = list(pool.map(attempt_register, contenders))

        created = [o for o in outcomes if o[0] == "CREATED"]
        rejected = [o for o in outcomes if o[0] == "ERROR"]

        assert len(created) == 1
        assert len(rejected) == 4
        assert all(err[1] == "CAPACITY_EXCEEDED" for err in rejected)
        assert (
            Registration.objects.filter(event=event, status=RegistrationStatus.REGISTERED).count()
            == 1
        )
