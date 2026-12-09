"""URL routes for apps.schedules."""

from django.urls import path

from apps.schedules.views import (
    EventSessionListCreateAPIView,
    SessionDetailAPIView,
    SpeakerDetailAPIView,
    SpeakerListCreateAPIView,
)

urlpatterns = [
    path("speakers/", SpeakerListCreateAPIView.as_view(), name="speaker-list-create"),
    path("speakers/<uuid:speaker_id>/", SpeakerDetailAPIView.as_view(), name="speaker-detail"),
    path(
        "events/<uuid:event_id>/sessions/",
        EventSessionListCreateAPIView.as_view(),
        name="event-session-list-create",
    ),
    path("sessions/<uuid:session_id>/", SessionDetailAPIView.as_view(), name="session-detail"),
]
