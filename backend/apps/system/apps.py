"""Application système : diagnostics et état du socle technique."""

from django.apps import AppConfig


class SystemConfig(AppConfig):
    """Configuration de l'application système."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.system"
    label = "system"
    verbose_name = "Système"
