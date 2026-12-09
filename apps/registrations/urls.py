"""URL routes for apps.registrations."""

from django.urls import path

from apps.registrations.views import (
    EventRegistrationListCreateAPIView,
    MyRegistrationListAPIView,
    RegistrationCancelAPIView,
    RegistrationCheckInAPIView,
)

urlpatterns = [
    path(
        "events/<uuid:event_id>/registrations/",
        EventRegistrationListCreateAPIView.as_view(),
        name="event-registration-list-create",
    ),
    path(
        "registrations/me/",
        MyRegistrationListAPIView.as_view(),
        name="my-registrations",
    ),
    path(
        "registrations/<uuid:registration_id>/cancel/",
        RegistrationCancelAPIView.as_view(),
        name="registration-cancel",
    ),
    path(
        "registrations/<uuid:registration_id>/check-in/",
        RegistrationCheckInAPIView.as_view(),
        name="registration-check-in",
    ),
]
