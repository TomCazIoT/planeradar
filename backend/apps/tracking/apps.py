"""Application de détection."""

from django.apps import AppConfig


class TrackingConfig(AppConfig):
    """Configuration de l'application de détection."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tracking"
    label = "tracking"
    verbose_name = "Détection"
