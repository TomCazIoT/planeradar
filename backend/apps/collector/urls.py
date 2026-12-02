"""Routes de l'application de collecte."""

from django.urls import path

from apps.collector.views import CollectorStatusView

app_name = "collector"

urlpatterns = [
    path("system/collector/", CollectorStatusView.as_view(), name="status"),
]
