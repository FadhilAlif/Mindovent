"""Django admin registration for Speaker and Session models."""

from django.contrib import admin

from apps.schedules.models import Session, Speaker


@admin.register(Speaker)
class SpeakerAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "title", "organization", "owner")
    search_fields = ("name", "email", "organization")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("title", "event", "track", "session_type", "start_time", "end_time")
    list_filter = ("session_type", "event")
    search_fields = ("title", "event__title", "track__name")
    readonly_fields = ("id", "created_at", "updated_at")
