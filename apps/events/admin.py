"""Django admin registration for Event and Track models."""

from django.contrib import admin

from apps.events.models import Event, Track


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "start_date", "end_date", "capacity", "is_online", "owner")
    list_filter = ("status", "is_online", "venue_city")
    search_fields = ("title", "slug", "venue_name", "venue_city", "owner__email")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Track)
class TrackAdmin(admin.ModelAdmin):
    list_display = ("name", "event", "room_name", "color_code")
    list_filter = ("event",)
    search_fields = ("name", "room_name", "event__title")
    readonly_fields = ("id", "created_at", "updated_at")
