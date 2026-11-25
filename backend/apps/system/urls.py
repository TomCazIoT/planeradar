"""Routes de l'application système."""

from django.urls import path

from apps.system.views import HealthView, SystemStatusView

app_name = "system"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("system/status/", SystemStatusView.as_view(), name="status"),
]
