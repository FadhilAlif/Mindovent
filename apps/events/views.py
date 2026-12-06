"""DRF API views for Event and Track endpoints."""

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsOrganizerOrAdmin
from apps.events import selectors, services
from apps.events.filters import EventFilter, TrackFilter
from apps.events.models import Event, Track
from apps.events.serializers import (
    EventCreateInputSerializer,
    EventDetailOutputSerializer,
    EventListOutputSerializer,
    EventUpdateInputSerializer,
    TrackInputSerializer,
    TrackOutputSerializer,
)


class EventListCreateAPIView(GenericAPIView):
    """List visible events with filtering/search/ordering or create a new event."""

    permission_classes = [IsOrganizerOrAdmin]
    serializer_class = EventListOutputSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_class = EventFilter
    search_fields = ["title", "description", "venue_name", "venue_city"]
    ordering_fields = ["start_date", "created_at", "capacity", "title"]
    ordering = ["start_date"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Event.objects.none()
        return selectors.list_events_for_user(user=self.request.user)

    @extend_schema(
        tags=["Events"],
        summary="List events",
        responses={200: EventListOutputSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = EventListOutputSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = EventListOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Events"],
        summary="Create an event",
        request=EventCreateInputSerializer,
        responses={201: EventDetailOutputSerializer},
    )
    def post(self, request):
        serializer = EventCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = services.create_event(owner=request.user, **serializer.validated_data)
        enriched = selectors.get_event_for_user(event_id=event.id, user=request.user)
        return Response(
            EventDetailOutputSerializer(enriched).data,
            status=status.HTTP_201_CREATED,
        )


class EventDetailAPIView(APIView):
    """Retrieve, update, or atomically delete a specific event."""

    permission_classes = [IsOrganizerOrAdmin]

    @extend_schema(
        tags=["Events"],
        summary="Get event details",
        responses={200: EventDetailOutputSerializer},
    )
    def get(self, request, event_id):
        event = selectors.get_event_for_user(event_id=event_id, user=request.user)
        return Response(EventDetailOutputSerializer(event).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Events"],
        summary="Replace event details",
        request=EventUpdateInputSerializer,
        responses={200: EventDetailOutputSerializer},
    )
    def put(self, request, event_id):
        serializer = EventUpdateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = services.update_event(
            event_id=event_id,
            actor=request.user,
            **serializer.validated_data,
        )
        enriched = selectors.get_event_for_user(event_id=event.id, user=request.user)
        return Response(EventDetailOutputSerializer(enriched).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Events"],
        summary="Partially update event details",
        request=EventUpdateInputSerializer,
        responses={200: EventDetailOutputSerializer},
    )
    def patch(self, request, event_id):
        serializer = EventUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        event = services.update_event(
            event_id=event_id,
            actor=request.user,
            **serializer.validated_data,
        )
        enriched = selectors.get_event_for_user(event_id=event.id, user=request.user)
        return Response(EventDetailOutputSerializer(enriched).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Events"],
        summary="Atomically delete an event with zero active registrations",
        responses={204: None},
    )
    def delete(self, request, event_id):
        services.delete_event(event_id=event_id, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventPublishAPIView(APIView):
    """Publish a DRAFT event so attendees can view and register."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Events"],
        summary="Publish an event",
        request=None,
        responses={200: EventDetailOutputSerializer},
    )
    def post(self, request, event_id):
        event = services.publish_event(event_id=event_id, actor=request.user)
        enriched = selectors.get_event_for_user(event_id=event.id, user=request.user)
        return Response(EventDetailOutputSerializer(enriched).data, status=status.HTTP_200_OK)


class EventCancelAPIView(APIView):
    """Cancel an event."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Events"],
        summary="Cancel an event",
        request=None,
        responses={200: EventDetailOutputSerializer},
    )
    def post(self, request, event_id):
        event = services.cancel_event(event_id=event_id, actor=request.user)
        enriched = selectors.get_event_for_user(event_id=event.id, user=request.user)
        return Response(EventDetailOutputSerializer(enriched).data, status=status.HTTP_200_OK)


class EventTrackListCreateAPIView(GenericAPIView):
    """List tracks for an event or create a new track under it."""

    permission_classes = [IsOrganizerOrAdmin]
    serializer_class = TrackOutputSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = TrackFilter
    search_fields = ["name", "room_name"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsOrganizerOrAdmin()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Track.objects.none()
        return selectors.list_tracks_for_event(
            event_id=self.kwargs["event_id"],
            user=self.request.user,
        )

    @extend_schema(
        tags=["Tracks"],
        summary="List tracks for an event",
        responses={200: TrackOutputSerializer(many=True)},
    )
    def get(self, request, event_id):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = TrackOutputSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = TrackOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Tracks"],
        summary="Create a track under an event",
        request=TrackInputSerializer,
        responses={201: TrackOutputSerializer},
    )
    def post(self, request, event_id):
        serializer = TrackInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        track = services.create_track(
            event_id=event_id,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(TrackOutputSerializer(track).data, status=status.HTTP_201_CREATED)


class TrackDetailAPIView(APIView):
    """Retrieve, update, or delete an individual track."""

    permission_classes = [IsOrganizerOrAdmin]

    @extend_schema(
        tags=["Tracks"],
        summary="Get track details",
        responses={200: TrackOutputSerializer},
    )
    def get(self, request, track_id):
        track = selectors.get_track_for_user(track_id=track_id, user=request.user)
        return Response(TrackOutputSerializer(track).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Tracks"],
        summary="Replace track details",
        request=TrackInputSerializer,
        responses={200: TrackOutputSerializer},
    )
    def put(self, request, track_id):
        serializer = TrackInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        track = services.update_track(
            track_id=track_id,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(TrackOutputSerializer(track).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Tracks"],
        summary="Partially update track details",
        request=TrackInputSerializer,
        responses={200: TrackOutputSerializer},
    )
    def patch(self, request, track_id):
        serializer = TrackInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        track = services.update_track(
            track_id=track_id,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(TrackOutputSerializer(track).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Tracks"],
        summary="Delete a track",
        responses={204: None},
    )
    def delete(self, request, track_id):
        services.delete_track(track_id=track_id, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
