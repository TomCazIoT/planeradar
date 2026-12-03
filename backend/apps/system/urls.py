"""Routes de l'application système."""

from django.urls import path

from apps.system.auth_views import CsrfTokenView, LoginView, LogoutView, SessionView
from apps.system.settings_views import (
    AppSettingsView,
    ExportView,
    ImportView,
    OpenSkyCredentialsView,
    ResetView,
)
from apps.system.views import HealthView, SystemStatusView

app_name = "system"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("system/status/", SystemStatusView.as_view(), name="status"),
    path("system/settings/", AppSettingsView.as_view(), name="settings"),
    path(
        "system/opensky-credentials/",
        OpenSkyCredentialsView.as_view(),
        name="opensky-credentials",
    ),
    path("system/export/", ExportView.as_view(), name="export"),
    path("system/import/", ImportView.as_view(), name="import"),
    path("system/reset/", ResetView.as_view(), name="reset"),
    path("auth/session/", SessionView.as_view(), name="session"),
    path("auth/csrf/", CsrfTokenView.as_view(), name="csrf"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
]
