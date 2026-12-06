"""DRF API views for Speaker and Session endpoints."""

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsOrganizerOrAdmin
from apps.schedules import selectors, services
from apps.schedules.filters import SessionFilter, SpeakerFilter
from apps.schedules.models import Session, Speaker
from apps.schedules.serializers import (
    SessionInputSerializer,
    SessionOutputSerializer,
    SpeakerInputSerializer,
    SpeakerOutputSerializer,
)


def _map_session_service_kwargs(validated_data: dict) -> dict:
    kwargs = dict(validated_data)
    if "track" in kwargs:
        kwargs["track_id"] = kwargs.pop("track")
    return kwargs


class SpeakerListCreateAPIView(GenericAPIView):
    """List and search speakers or create a new speaker profile."""

    permission_classes = [IsOrganizerOrAdmin]
    serializer_class = SpeakerOutputSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = SpeakerFilter
    search_fields = ["name", "organization", "title"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Speaker.objects.none()
        return selectors.list_speakers()

    @extend_schema(
        tags=["Speakers"],
        summary="List speakers",
        responses={200: SpeakerOutputSerializer(many=True)},
    )
    def get(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = SpeakerOutputSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = SpeakerOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Speakers"],
        summary="Create a speaker profile",
        request=SpeakerInputSerializer,
        responses={201: SpeakerOutputSerializer},
    )
    def post(self, request):
        serializer = SpeakerInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        speaker = services.create_speaker(owner=request.user, **serializer.validated_data)
        return Response(SpeakerOutputSerializer(speaker).data, status=status.HTTP_201_CREATED)


class SpeakerDetailAPIView(APIView):
    """Retrieve, update, or delete a speaker profile."""

    permission_classes = [IsOrganizerOrAdmin]

    @extend_schema(
        tags=["Speakers"],
        summary="Get speaker details",
        responses={200: SpeakerOutputSerializer},
    )
    def get(self, request, speaker_id):
        speaker = selectors.get_speaker_by_id(speaker_id=speaker_id)
        return Response(SpeakerOutputSerializer(speaker).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Speakers"],
        summary="Replace speaker details",
        request=SpeakerInputSerializer,
        responses={200: SpeakerOutputSerializer},
    )
    def put(self, request, speaker_id):
        serializer = SpeakerInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        speaker = services.update_speaker(
            speaker_id=speaker_id,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(SpeakerOutputSerializer(speaker).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Speakers"],
        summary="Partially update speaker details",
        request=SpeakerInputSerializer,
        responses={200: SpeakerOutputSerializer},
    )
    def patch(self, request, speaker_id):
        serializer = SpeakerInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        speaker = services.update_speaker(
            speaker_id=speaker_id,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(SpeakerOutputSerializer(speaker).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Speakers"],
        summary="Delete a speaker profile",
        responses={204: None},
    )
    def delete(self, request, speaker_id):
        services.delete_speaker(speaker_id=speaker_id, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventSessionListCreateAPIView(GenericAPIView):
    """List scheduled sessions for an event or schedule a new conflict-free session."""

    permission_classes = [IsOrganizerOrAdmin]
    serializer_class = SessionOutputSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = SessionFilter
    search_fields = ["title", "description"]
    ordering_fields = ["start_time", "end_time", "title"]
    ordering = ["start_time"]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsOrganizerOrAdmin()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Session.objects.none()
        return selectors.list_sessions_for_event(
            event_id=self.kwargs["event_id"],
            user=self.request.user,
        )

    @extend_schema(
        tags=["Sessions"],
        summary="List sessions for an event",
        responses={200: SessionOutputSerializer(many=True)},
    )
    def get(self, request, event_id):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = SessionOutputSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = SessionOutputSerializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Sessions"],
        summary="Schedule a session within an event",
        request=SessionInputSerializer,
        responses={201: SessionOutputSerializer},
    )
    def post(self, request, event_id):
        serializer = SessionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = services.create_session(
            event_id=event_id,
            actor=request.user,
            **_map_session_service_kwargs(serializer.validated_data),
        )
        enriched = selectors.get_session_for_user(session_id=session.id, user=request.user)
        return Response(SessionOutputSerializer(enriched).data, status=status.HTTP_201_CREATED)


class SessionDetailAPIView(APIView):
    """Retrieve, reschedule/update, or delete a scheduled session."""

    permission_classes = [IsOrganizerOrAdmin]

    @extend_schema(
        tags=["Sessions"],
        summary="Get session details",
        responses={200: SessionOutputSerializer},
    )
    def get(self, request, session_id):
        session = selectors.get_session_for_user(session_id=session_id, user=request.user)
        return Response(SessionOutputSerializer(session).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Sessions"],
        summary="Replace session details and re-verify conflicts",
        request=SessionInputSerializer,
        responses={200: SessionOutputSerializer},
    )
    def put(self, request, session_id):
        serializer = SessionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = services.update_session(
            session_id=session_id,
            actor=request.user,
            **_map_session_service_kwargs(serializer.validated_data),
        )
        enriched = selectors.get_session_for_user(session_id=session.id, user=request.user)
        return Response(SessionOutputSerializer(enriched).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Sessions"],
        summary="Partially update session details and re-verify conflicts",
        request=SessionInputSerializer,
        responses={200: SessionOutputSerializer},
    )
    def patch(self, request, session_id):
        serializer = SessionInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        session = services.update_session(
            session_id=session_id,
            actor=request.user,
            **_map_session_service_kwargs(serializer.validated_data),
        )
        enriched = selectors.get_session_for_user(session_id=session.id, user=request.user)
        return Response(SessionOutputSerializer(enriched).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Sessions"],
        summary="Delete a scheduled session",
        responses={204: None},
    )
    def delete(self, request, session_id):
        services.delete_session(session_id=session_id, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
