"""Declarative django-filter FilterSets for Event and Track endpoints."""

import django_filters

from apps.events.models import Event, Track


class EventFilter(django_filters.FilterSet):
    """Advanced filtering options for Event listing endpoints."""

    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")
    is_online = django_filters.BooleanFilter(field_name="is_online")
    city = django_filters.CharFilter(field_name="venue_city", lookup_expr="icontains")
    start_after = django_filters.IsoDateTimeFilter(field_name="start_date", lookup_expr="gte")
    start_before = django_filters.IsoDateTimeFilter(field_name="start_date", lookup_expr="lte")
    has_available_seats = django_filters.BooleanFilter(method="filter_has_available_seats")

    class Meta:
        model = Event
        fields = [
            "status",
            "is_online",
            "city",
            "start_after",
            "start_before",
            "has_available_seats",
        ]

    def filter_has_available_seats(self, queryset, name, value):
        if value is True:
            return queryset.filter(is_full=False)
        if value is False:
            return queryset.filter(is_full=True)
        return queryset


class TrackFilter(django_filters.FilterSet):
    """Filtering options for Track listing endpoints."""

    name = django_filters.CharFilter(field_name="name", lookup_expr="icontains")
    room_name = django_filters.CharFilter(field_name="room_name", lookup_expr="icontains")

    class Meta:
        model = Track
        fields = ["name", "room_name"]
