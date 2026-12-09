"""URL routes for apps.events."""

from django.urls import path

from apps.events.views import (
    EventCancelAPIView,
    EventDetailAPIView,
    EventListCreateAPIView,
    EventPublishAPIView,
    EventTrackListCreateAPIView,
    TrackDetailAPIView,
)

urlpatterns = [
    path("events/", EventListCreateAPIView.as_view(), name="event-list-create"),
    path("events/<uuid:event_id>/", EventDetailAPIView.as_view(), name="event-detail"),
    path("events/<uuid:event_id>/publish/", EventPublishAPIView.as_view(), name="event-publish"),
    path("events/<uuid:event_id>/cancel/", EventCancelAPIView.as_view(), name="event-cancel"),
    path(
        "events/<uuid:event_id>/tracks/",
        EventTrackListCreateAPIView.as_view(),
        name="event-track-list-create",
    ),
    path("tracks/<uuid:track_id>/", TrackDetailAPIView.as_view(), name="track-detail"),
]
