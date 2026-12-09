"""DRF API views for Attendee Registrations, My Tickets, Cancel, and Check-In."""

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.registrations import selectors, services
from apps.registrations.filters import RegistrationFilter
from apps.registrations.models import Registration
from apps.registrations.serializers import (
    RegistrationCreateInputSerializer,
    RegistrationOutputSerializer,
)


class EventRegistrationListCreateAPIView(GenericAPIView):
    """List an event's attendee roster (Owner/Admin) or register the active user."""

    permission_classes = [IsAuthenticated]
    serializer_class = RegistrationOutputSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = RegistrationFilter
    search_fields = ["user__full_name", "user__email", "ticket_code"]
    ordering_fields = ["registered_at", "status", "checked_in_at"]
    ordering = ["-registered_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Registration.objects.none()
        return selectors.list_registrations_for_event(
            event_id=self.kwargs["event_id"],
            actor=self.request.user,
        )

    @extend_schema(
        tags=["Registrations"],
        summary="List attendee registrations for an event (Owner/Admin only)",
        responses={200: RegistrationOutputSerializer(many=True)},
    )
    def get(self, request, event_id):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = RegistrationOutputSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = RegistrationOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Registrations"],
        summary="Register authenticated user for an event",
        request=RegistrationCreateInputSerializer,
        responses={201: RegistrationOutputSerializer},
    )
    def post(self, request, event_id):
        serializer = RegistrationCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        registration = services.register_for_event(
            event_id=event_id,
            user=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )
        return Response(
            RegistrationOutputSerializer(registration).data,
            status=status.HTTP_201_CREATED,
        )


class MyRegistrationListAPIView(GenericAPIView):
    """List tickets/registrations belonging to the authenticated user."""

    permission_classes = [IsAuthenticated]
    serializer_class = RegistrationOutputSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = RegistrationFilter
    ordering_fields = ["registered_at", "status"]
    ordering = ["-registered_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Registration.objects.none()
        return selectors.list_registrations_for_user(user=self.request.user)

    @extend_schema(
        tags=["Registrations"],
        summary="List my event registrations and tickets",
        responses={200: RegistrationOutputSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = RegistrationOutputSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = RegistrationOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class RegistrationCancelAPIView(APIView):
    """Cancel a REGISTERED ticket (Ticket Owner, Event Owner, or Admin)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Registrations"],
        summary="Cancel an active registration",
        request=None,
        responses={200: RegistrationOutputSerializer},
    )
    def post(self, request, registration_id):
        registration = services.cancel_registration(
            registration_id=registration_id,
            actor=request.user,
        )
        return Response(
            RegistrationOutputSerializer(registration).data,
            status=status.HTTP_200_OK,
        )


class RegistrationCheckInAPIView(APIView):
    """Check in a REGISTERED attendee (Event Owner or Admin only)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Registrations"],
        summary="Check in a registered attendee",
        request=None,
        responses={200: RegistrationOutputSerializer},
    )
    def post(self, request, registration_id):
        registration = services.check_in_registration(
            registration_id=registration_id,
            actor=request.user,
        )
        return Response(
            RegistrationOutputSerializer(registration).data,
            status=status.HTTP_200_OK,
        )
