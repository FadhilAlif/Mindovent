"""Healthcheck endpoint verifying application and PostgreSQL readiness."""

from django.db import OperationalError, connection
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Probe endpoint for Docker Compose, load balancers, and monitoring."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    @extend_schema(
        tags=["System"],
        summary="Healthcheck probe",
        responses={
            200: {"type": "object", "example": {"status": "healthy", "database": "ok"}},
            503: {"type": "object", "example": {"status": "unhealthy", "database": "error"}},
        },
    )
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except OperationalError:
            return Response(
                {"status": "unhealthy", "database": "error"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            {"status": "healthy", "database": "ok"},
            status=status.HTTP_200_OK,
        )
