"""Domain exceptions and uniform DRF JSON error handler."""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.common.logging import request_id_ctx


class DomainError(Exception):
    """Base domain exception raised by the Service Layer."""

    default_code = "DOMAIN_ERROR"
    default_message = "A domain rule was violated."
    http_status = status.HTTP_400_BAD_REQUEST

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        details: dict | list | None = None,
        http_status: int | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.code = code or self.default_code
        self.details = details or {}
        if http_status is not None:
            self.http_status = http_status
        super().__init__(self.message)


class ValidationDomainError(DomainError):
    """Raised when business input rules fail (HTTP 400)."""

    default_code = "VALIDATION_ERROR"
    default_message = "Invalid input data."
    http_status = status.HTTP_400_BAD_REQUEST


class ConflictError(DomainError):
    """Raised on schedule overlaps, duplicate registrations, or capacity conflicts (HTTP 409)."""

    default_code = "CONFLICT"
    default_message = "Resource state conflict."
    http_status = status.HTTP_409_CONFLICT


class PermissionDeniedError(DomainError):
    """Raised when an actor lacks ownership or role permission (HTTP 403)."""

    default_code = "PERMISSION_DENIED"
    default_message = "You do not have permission to perform this action."
    http_status = status.HTTP_403_FORBIDDEN


class NotFoundError(DomainError):
    """Raised when a requested entity is missing or hidden (HTTP 404)."""

    default_code = "NOT_FOUND"
    default_message = "Requested resource was not found."
    http_status = status.HTTP_404_NOT_FOUND


def _get_request_id(context: dict) -> str:
    request = context.get("request")
    if request is not None:
        if hasattr(request, "request_id"):
            return str(request.request_id)
        if hasattr(request, "_request") and hasattr(request._request, "request_id"):
            return str(request._request.request_id)
    return request_id_ctx.get()


def custom_exception_handler(exc: Exception, context: dict) -> Response | None:
    """Wrap domain and DRF exceptions into Mindovent's standard error envelope."""
    req_id = _get_request_id(context)

    if isinstance(exc, DomainError):
        return Response(
            {
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
                "request_id": req_id,
            },
            status=exc.http_status,
        )

    response = exception_handler(exc, context)
    if response is None:
        return None

    code = "API_ERROR"
    message = "Request could not be processed."
    details = response.data if isinstance(response.data, dict | list) else {}

    if isinstance(exc, ValidationError):
        code = "VALIDATION_ERROR"
        message = "Validation failed."
    elif isinstance(exc, NotAuthenticated | AuthenticationFailed):
        code = "AUTHENTICATION_FAILED"
        message = str(getattr(exc, "detail", "Authentication credentials were not valid."))
    elif isinstance(exc, PermissionDenied | DjangoPermissionDenied):
        code = "PERMISSION_DENIED"
        message = "You do not have permission to perform this action."
    elif isinstance(exc, Http404):
        code = "NOT_FOUND"
        message = "Requested resource was not found."
    elif isinstance(exc, Throttled):
        code = "RATE_LIMIT_EXCEEDED"
        message = "Too many requests. Please try again later."
    elif isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])

    response.data = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": details,
        },
        "request_id": req_id,
    }
    return response
