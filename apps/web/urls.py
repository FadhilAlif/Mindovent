"""Web UI URL routes."""

from django.urls import path

from apps.web.views import home_view

app_name = "web"

urlpatterns = [
    path("", home_view, name="home"),
]
