"""Tests for apps.common infrastructure (middleware, logging, exceptions, healthcheck, web)."""

import json
import logging
from unittest.mock import MagicMock, patch

import pytest
from django.db import OperationalError
from django.test import RequestFactory
from rest_framework.exceptions import Throttled, ValidationError

from apps.common.exceptions import (
    ConflictError,
    ValidationDomainError,
    custom_exception_handler,
)
from apps.common.logging import JsonFormatter, request_id_ctx
from apps.common.middleware import RequestIDMiddleware


class TestRequestIDAndLogging:
    def test_middleware_generates_and_echoes_request_id(self):
        factory = RequestFactory()
        request = factory.get("/api/health/")
        mock_response = MagicMock()
        mock_response.status_code = 200
        headers = {}
        mock_response.__setitem__ = lambda self, k, v: headers.__setitem__(k, v)

        middleware = RequestIDMiddleware(lambda req: mock_response)
        middleware(request)

        assert hasattr(request, "request_id")
        assert len(request.request_id) == 36
        assert headers["X-Request-ID"] == request.request_id

    def test_middleware_preserves_incoming_request_id(self):
        factory = RequestFactory()
        request = factory.get("/api/health/", HTTP_X_REQUEST_ID="custom-trace-123")
        mock_response = MagicMock()
        mock_response.status_code = 200
        headers = {}
        mock_response.__setitem__ = lambda self, k, v: headers.__setitem__(k, v)

        middleware = RequestIDMiddleware(lambda req: mock_response)
        middleware(request)

        assert request.request_id == "custom-trace-123"
        assert headers["X-Request-ID"] == "custom-trace-123"

    def test_json_formatter_outputs_structured_json(self):
        token = request_id_ctx.set("req-xyz-789")
        try:
            record = logging.LogRecord(
                name="mindovent.request",
                level=logging.INFO,
                pathname=__file__,
                lineno=10,
                msg="Test message",
                args=(),
                exc_info=None,
            )
            record.method = "GET"
            record.path = "/api/v1/events/"
            record.status_code = 200
            formatted = JsonFormatter().format(record)
            data = json.loads(formatted)
        finally:
            request_id_ctx.reset(token)

        assert data["level"] == "INFO"
        assert data["request_id"] == "req-xyz-789"
        assert data["message"] == "Test message"
        assert data["method"] == "GET"
        assert data["status_code"] == 200


class TestCustomExceptionHandler:
    def test_handles_domain_conflict_error(self):
        factory = RequestFactory()
        req = factory.post("/api/v1/events/1/sessions/")
        req.request_id = "trace-conflict-1"
        exc = ConflictError(
            "Session overlaps with an existing session.",
            code="SCHEDULING_CONFLICT",
            details={"track": ["Overlap detected."]},
        )

        resp = custom_exception_handler(exc, {"request": req})

        assert resp is not None
        assert resp.status_code == 409
        assert resp.data == {
            "success": False,
            "error": {
                "code": "SCHEDULING_CONFLICT",
                "message": "Session overlaps with an existing session.",
                "details": {"track": ["Overlap detected."]},
            },
            "request_id": "trace-conflict-1",
        }

    def test_handles_validation_domain_error(self):
        exc = ValidationDomainError("Capacity cannot be less than active registrations.")
        resp = custom_exception_handler(exc, {})
        assert resp is not None
        assert resp.status_code == 400
        assert resp.data["success"] is False
        assert resp.data["error"]["code"] == "VALIDATION_ERROR"

    def test_handles_drf_validation_and_throttled_errors(self):
        val_resp = custom_exception_handler(ValidationError({"title": ["Required"]}), {})
        assert val_resp is not None
        assert val_resp.status_code == 400
        assert val_resp.data["error"]["code"] == "VALIDATION_ERROR"

        throttle_resp = custom_exception_handler(Throttled(wait=30), {})
        assert throttle_resp is not None
        assert throttle_resp.status_code == 429
        assert throttle_resp.data["error"]["code"] == "RATE_LIMIT_EXCEEDED"


class TestHealthAndHomeViews:
    def test_healthcheck_returns_200_when_db_ok(self, api_client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_cursor

        with patch("apps.common.health.connection.cursor", return_value=mock_cm):
            response = api_client.get("/api/health/")

        assert response.status_code == 200
        assert response.json() == {"status": "healthy", "database": "ok"}
        assert "X-Request-ID" in response.headers

    def test_healthcheck_returns_503_when_db_down(self, api_client):
        with patch(
            "apps.common.health.connection.cursor",
            side_effect=OperationalError("connection refused"),
        ):
            response = api_client.get("/api/health/")

        assert response.status_code == 503
        assert response.json() == {"status": "unhealthy", "database": "error"}

    @pytest.mark.django_db
    def test_home_page_renders_tailwind_layout(self, client):
        response = client.get("/")
        assert response.status_code == 200
        content = response.content.decode("utf-8")
        assert "Mindovent" in content
        assert "css/output.css" in content
