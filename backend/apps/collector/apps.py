"""Application de collecte."""

from django.apps import AppConfig


class CollectorConfig(AppConfig):
    """Configuration de l'application de collecte."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.collector"
    label = "collector"
    verbose_name = "Collecte"
