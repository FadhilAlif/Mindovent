"""Integration tests for /api/v1/speakers/ endpoints."""

import pytest

from apps.schedules.models import Speaker
from tests.factories import OrganizerFactory, SpeakerFactory


@pytest.mark.django_db
class TestSpeakersAPI:
    url = "/api/v1/speakers/"

    def test_speaker_crud_and_search_filtering(
        self, api_client, auth_client, attendee_user, organizer_user
    ):
        payload = {
            "name": "Grace Hopper",
            "email": "Grace@Compiler.org",
            "title": "Rear Admiral",
            "organization": "US Navy",
            "bio": "Pioneer of compiler design.",
        }

        assert api_client.post(self.url, payload, format="json").status_code == 401
        assert auth_client(attendee_user).post(self.url, payload, format="json").status_code == 403

        org_client = auth_client(organizer_user)
        create_resp = org_client.post(self.url, payload, format="json")
        assert create_resp.status_code == 201
        speaker_id = create_resp.json()["id"]
        assert create_resp.json()["email"] == "grace@compiler.org"

        SpeakerFactory(name="Linus Torvalds", organization="Linux Foundation")

        # Public list & search/filter
        search_resp = api_client.get(f"{self.url}?search=hopper&organization=navy")
        assert search_resp.status_code == 200
        assert len(search_resp.json()["results"]) == 1
        assert search_resp.json()["results"][0]["id"] == speaker_id

        # Public detail
        detail_resp = api_client.get(f"{self.url}{speaker_id}/")
        assert detail_resp.status_code == 200
        assert detail_resp.json()["name"] == "Grace Hopper"

        # Update & Delete
        patch_resp = org_client.patch(
            f"{self.url}{speaker_id}/",
            {"title": "Distinguished Scientist"},
            format="json",
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["title"] == "Distinguished Scientist"

        del_resp = org_client.delete(f"{self.url}{speaker_id}/")
        assert del_resp.status_code == 204
        assert not Speaker.objects.filter(id=speaker_id).exists()

    def test_speaker_ownership_enforced_for_cross_organizer_and_admin(
        self, auth_client, organizer_user, admin_user
    ):
        other_organizer = OrganizerFactory()
        speaker = SpeakerFactory(owner=organizer_user, name="Ada Lovelace")

        other_client = auth_client(other_organizer)
        assert (
            other_client.patch(
                f"{self.url}{speaker.id}/", {"name": "Modified"}, format="json"
            ).status_code
            == 403
        )
        assert other_client.delete(f"{self.url}{speaker.id}/").status_code == 403

        adm_client = auth_client(admin_user)
        assert (
            adm_client.patch(
                f"{self.url}{speaker.id}/", {"title": "First Programmer"}, format="json"
            ).status_code
            == 200
        )
