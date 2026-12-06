"""Declarative django-filter FilterSet for Registration endpoints."""

import django_filters

from apps.registrations.models import Registration


class RegistrationFilter(django_filters.FilterSet):
    """Filtering options for attendee rosters and personal tickets."""

    status = django_filters.CharFilter(field_name="status", lookup_expr="iexact")

    class Meta:
        model = Registration
        fields = ["status"]
