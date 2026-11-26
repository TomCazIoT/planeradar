"""Routes de l'application système."""

from django.urls import path

from apps.system.auth_views import CsrfTokenView, LoginView, LogoutView, SessionView
from apps.system.views import HealthView, SystemStatusView

app_name = "system"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("system/status/", SystemStatusView.as_view(), name="status"),
    path("auth/session/", SessionView.as_view(), name="session"),
    path("auth/csrf/", CsrfTokenView.as_view(), name="csrf"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
]
