"""Integration tests for OpenAPI docs, general API throttling, and N+1 query bounds."""

import pytest
from django.core.cache import cache
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from apps.events.models import EventStatus
from apps.events.views import EventListCreateAPIView
from tests.factories import EventFactory, TrackFactory


@pytest.mark.django_db
class TestOpenAPIAndThrottling:
    def test_openapi_schema_swagger_and_redoc_endpoints(self, api_client):
        schema_resp = api_client.get("/api/schema/")
        assert schema_resp.status_code == 200
        schema_text = schema_resp.content.decode("utf-8")

        expected_paths = [
            "/api/health/",
            "/api/v1/auth/login/",
            "/api/v1/events/",
            "/api/v1/events/{event_id}/tracks/",
            "/api/v1/events/{event_id}/sessions/",
            "/api/v1/speakers/",
            "/api/v1/events/{event_id}/registrations/",
            "/api/v1/registrations/me/",
        ]
        for path in expected_paths:
            assert path in schema_text

        assert api_client.get("/api/docs/").status_code == 200
        redoc_resp = api_client.get("/api/redoc/")
        assert redoc_resp.status_code == 200
        redoc_html = redoc_resp.content.decode("utf-8")
        assert "redoc@2.5.4/bundles/redoc.standalone.js" in redoc_html
        assert "redoc@latest" not in redoc_html

    def test_general_api_anon_and_user_throttling_429(
        self, api_client, auth_client, attendee_user, monkeypatch
    ):
        cache.clear()
        monkeypatch.setattr(
            EventListCreateAPIView,
            "throttle_classes",
            [AnonRateThrottle, UserRateThrottle],
        )
        monkeypatch.setattr(AnonRateThrottle, "THROTTLE_RATES", {"anon": "2/min"})
        monkeypatch.setattr(UserRateThrottle, "THROTTLE_RATES", {"user": "2/min"})
        url = "/api/v1/events/"

        # Anonymous throttling
        assert api_client.get(url).status_code == 200
        assert api_client.get(url).status_code == 200
        anon_throttled = api_client.get(url)
        assert anon_throttled.status_code == 429
        assert anon_throttled.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in anon_throttled.headers

        # Authenticated user throttling
        client = auth_client(attendee_user)
        assert client.get(url).status_code == 200
        assert client.get(url).status_code == 200
        user_throttled = client.get(url)
        assert user_throttled.status_code == 429
        assert user_throttled.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        cache.clear()

    def test_events_list_query_count_is_bounded_no_n_plus_one(
        self, api_client, organizer_user, django_assert_max_num_queries
    ):
        for i in range(5):
            ev = EventFactory(
                owner=organizer_user,
                title=f"Scale Conf {i}",
                status=EventStatus.PUBLISHED,
            )
            TrackFactory(event=ev, name=f"Track 1 - {i}")
            TrackFactory(event=ev, name=f"Track 2 - {i}")

        with django_assert_max_num_queries(6):
            resp = api_client.get("/api/v1/events/")

        assert resp.status_code == 200
        assert resp.json()["count"] == 5
