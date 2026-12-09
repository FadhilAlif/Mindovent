"""Django admin registration for Registration model."""

from django.contrib import admin

from apps.registrations.models import Registration


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("ticket_code", "event", "user", "status", "registered_at", "checked_in_at")
    list_filter = ("status", "event")
    search_fields = ("ticket_code", "user__email", "user__full_name", "event__title")
    readonly_fields = ("id", "ticket_code", "registered_at", "created_at", "updated_at")
