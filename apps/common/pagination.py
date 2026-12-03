"""Shared DRF pagination configuration."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsSetPagination(PageNumberPagination):
    """Default paginated response format for all collection endpoints."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
