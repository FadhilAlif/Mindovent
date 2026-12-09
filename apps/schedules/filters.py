"""Declarative django-filter FilterSets for Speaker and Session endpoints."""

import django_filters

from apps.schedules.models import Session, Speaker


class SpeakerFilter(django_filters.FilterSet):
    """Filtering options for Speaker directory."""

    organization = django_filters.CharFilter(field_name="organization", lookup_expr="icontains")

    class Meta:
        model = Speaker
        fields = ["organization"]


class SessionFilter(django_filters.FilterSet):
    """Filtering options for Event Session agendas."""

    track = django_filters.UUIDFilter(field_name="track_id")
    plenary = django_filters.BooleanFilter(method="filter_plenary")
    session_type = django_filters.CharFilter(field_name="session_type", lookup_expr="iexact")
    speaker = django_filters.UUIDFilter(field_name="speakers__id")

    class Meta:
        model = Session
        fields = ["track", "plenary", "session_type", "speaker"]

    def filter_plenary(self, queryset, name, value):
        if value is True:
            return queryset.filter(track__isnull=True)
        if value is False:
            return queryset.filter(track__isnull=False)
        return queryset
