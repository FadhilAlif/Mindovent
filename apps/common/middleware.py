"""Middleware for request correlation ID propagation and access logging."""

import logging
import time
import uuid

from apps.common.logging import request_id_ctx

request_logger = logging.getLogger("mindovent.request")


class RequestIDMiddleware:
    """Bind X-Request-ID per request, echo it in responses, and emit structured access logs."""

    HEADER_NAME = "X-Request-ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        req_id = request.headers.get(self.HEADER_NAME) or str(uuid.uuid4())
        request.request_id = req_id
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()

        response = None
        try:
            response = self.get_response(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            user_id = (
                str(request.user.id)
                if hasattr(request, "user") and request.user.is_authenticated
                else None
            )
            status_code = response.status_code if response is not None else 500
            request_logger.info(
                "HTTP request completed",
                extra={
                    "request_id": req_id,
                    "method": request.method,
                    "path": request.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "user_id": user_id,
                },
            )
            request_id_ctx.reset(token)

        response[self.HEADER_NAME] = req_id
        return response
