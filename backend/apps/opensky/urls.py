"""Routes de l'application OpenSky."""

from django.urls import path

from apps.opensky.views import OpenSkyStatusView

app_name = "opensky"

urlpatterns = [
    path("system/opensky/", OpenSkyStatusView.as_view(), name="status"),
]
