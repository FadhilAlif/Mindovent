"""Web Portal URL configuration."""

from django.urls import path

from apps.web import views

app_name = "web"

urlpatterns = [
    # Auth (SCR-03, SCR-04)
    path("auth/login/", views.login_view, name="login"),
    path("auth/register/", views.register_view, name="register"),
    path("auth/logout/", views.logout_view, name="logout"),
    # Public Discovery & Event Detail (SCR-01, SCR-02)
    path("", views.event_list_view, name="event_list"),
    path("events/<uuid:event_id>/", views.event_detail_view, name="event_detail"),
    # Attendee Registration & Tickets (SCR-05)
    path(
        "events/<uuid:event_id>/register/",
        views.register_event_view,
        name="register_event",
    ),
    path("my-tickets/", views.my_tickets_view, name="my_tickets"),
    path(
        "registrations/<uuid:registration_id>/cancel/",
        views.cancel_ticket_view,
        name="cancel_ticket",
    ),
    # Organizer Console: Events (SCR-06, SCR-07)
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("dashboard/events/new/", views.event_create_view, name="event_create"),
    path("dashboard/events/<uuid:event_id>/edit/", views.event_edit_view, name="event_edit"),
    path(
        "dashboard/events/<uuid:event_id>/publish/",
        views.event_publish_view,
        name="event_publish",
    ),
    path(
        "dashboard/events/<uuid:event_id>/cancel/",
        views.event_cancel_view,
        name="event_cancel",
    ),
    path(
        "dashboard/events/<uuid:event_id>/delete/",
        views.event_delete_view,
        name="event_delete",
    ),
    # Organizer Console: Tracks, Sessions & Speakers (SCR-08, SCR-09)
    path(
        "dashboard/events/<uuid:event_id>/schedule/",
        views.schedule_manager_view,
        name="schedule_manager",
    ),
    path(
        "dashboard/events/<uuid:event_id>/tracks/add/",
        views.track_create_view,
        name="track_create",
    ),
    path(
        "dashboard/tracks/<uuid:track_id>/delete/",
        views.track_delete_view,
        name="track_delete",
    ),
    path(
        "dashboard/events/<uuid:event_id>/sessions/add/",
        views.session_create_view,
        name="session_create",
    ),
    path(
        "dashboard/sessions/<uuid:session_id>/edit/",
        views.session_edit_view,
        name="session_edit",
    ),
    path(
        "dashboard/sessions/<uuid:session_id>/delete/",
        views.session_delete_view,
        name="session_delete",
    ),
    path("dashboard/speakers/", views.speaker_list_view, name="speaker_list"),
    path(
        "dashboard/speakers/<uuid:speaker_id>/edit/",
        views.speaker_edit_view,
        name="speaker_edit",
    ),
    path(
        "dashboard/speakers/<uuid:speaker_id>/delete/",
        views.speaker_delete_view,
        name="speaker_delete",
    ),
    # Organizer Console: Attendee Roster & Check-In (SCR-10)
    path(
        "dashboard/events/<uuid:event_id>/attendees/",
        views.attendee_roster_view,
        name="attendee_roster",
    ),
    path(
        "dashboard/registrations/<uuid:registration_id>/check-in/",
        views.attendee_check_in_view,
        name="attendee_check_in",
    ),
    path(
        "dashboard/registrations/<uuid:registration_id>/cancel/",
        views.attendee_cancel_view,
        name="attendee_cancel",
    ),
]
