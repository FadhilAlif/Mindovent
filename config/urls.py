"""Root URL configuration for Mindovent."""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.common.health import HealthCheckView

urlpatterns = [
    path(
        "favicon.ico",
        RedirectView.as_view(url="/static/images/mindo-favicon.svg", permanent=False),
        name="favicon",
    ),
    path("admin/", admin.site.urls),
    path("api/health/", HealthCheckView.as_view(), name="api-health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.events.urls")),
    path("api/v1/", include("apps.schedules.urls")),
    path("api/v1/", include("apps.registrations.urls")),
    path("", include("apps.web.urls")),
]
