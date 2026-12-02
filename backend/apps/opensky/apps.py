"""Application OpenSky."""

from django.apps import AppConfig


class OpenSkyConfig(AppConfig):
    """Configuration de l'application OpenSky."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.opensky"
    label = "opensky"
    verbose_name = "OpenSky"
