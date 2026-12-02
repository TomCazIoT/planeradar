"""Application de gestion des sites de surveillance."""

from django.apps import AppConfig


class SitesConfig(AppConfig):
    """Configuration de l'application des sites."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sites"
    label = "sites"
    verbose_name = "Sites"
