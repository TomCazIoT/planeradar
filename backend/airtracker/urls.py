"""Routage racine d'AirTracker."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("apps.system.urls")),
    path("api/", include("apps.sites.urls")),
    path("api/", include("apps.opensky.urls")),
    path("api/", include("apps.collector.urls")),
    path("api/", include("apps.tracking.urls")),
]
