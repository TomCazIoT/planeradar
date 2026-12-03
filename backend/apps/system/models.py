"""Réglages de l'application modifiables depuis l'interface."""

from django.conf import settings
from django.db import models


class AppSettings(models.Model):
    """Réglages globaux : une seule ligne (``pk = 1``), lue via ``app_settings``.

    Les variables d'environnement correspondantes ne servent que de valeurs
    initiales ; une fois la ligne créée, c'est elle qui fait foi.
    """

    SINGLETON_ID = 1

    collection_interval_s = models.PositiveIntegerField("intervalle de collecte (s)")
    collection_margin_m = models.PositiveIntegerField("marge de collecte (m)")
    default_site_radius_m = models.PositiveIntegerField("rayon par défaut des sites (m)")
    position_retention_days = models.PositiveIntegerField(
        "rétention des positions et trajectoires (jours)",
        null=True,
        blank=True,
        help_text="Vide : conservation illimitée.",
    )
    unlinked_track_retention_minutes = models.PositiveIntegerField(
        "conservation des points non rattachés (min)"
    )
    max_sites = models.PositiveIntegerField("nombre maximal de sites", default=2)
    updated_at = models.DateTimeField("modifié le", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="modifié par",
    )

    class Meta:
        verbose_name = "réglages"
        verbose_name_plural = "réglages"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="appsettings_singleton"),
            models.CheckConstraint(
                condition=models.Q(collection_interval_s__gte=10, collection_interval_s__lte=3600),
                name="appsettings_interval_range",
            ),
            models.CheckConstraint(
                condition=models.Q(max_sites__gte=1, max_sites__lte=500),
                name="appsettings_max_sites_range",
            ),
            models.CheckConstraint(
                condition=models.Q(collection_margin_m__lte=50_000),
                name="appsettings_margin_range",
            ),
            models.CheckConstraint(
                condition=models.Q(default_site_radius_m__gte=1, default_site_radius_m__lte=50_000),
                name="appsettings_radius_range",
            ),
            models.CheckConstraint(
                condition=models.Q(position_retention_days__isnull=True)
                | models.Q(position_retention_days__gte=1, position_retention_days__lte=3650),
                name="appsettings_retention_range",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    unlinked_track_retention_minutes__gte=5,
                    unlinked_track_retention_minutes__lte=1440,
                ),
                name="appsettings_unlinked_range",
            ),
        ]

    def __str__(self) -> str:
        return "Réglages AirTracker"


class OpenSkyCredentials(models.Model):
    """Identifiants OpenSky saisis dans l'interface : une seule ligne (``pk = 1``).

    Le secret n'est stocké que chiffré (voir ``opensky_credentials``). Table
    séparée des réglages pour rester hors export, import et réinitialisation.
    """

    SINGLETON_ID = 1

    client_id = models.CharField("client ID", max_length=255)
    client_secret_encrypted = models.TextField("client secret (chiffré)")
    updated_at = models.DateTimeField("modifié le", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="modifié par",
    )

    class Meta:
        verbose_name = "identifiants OpenSky"
        verbose_name_plural = "identifiants OpenSky"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="openskycredentials_singleton"),
        ]

    def __str__(self) -> str:
        return "Identifiants OpenSky"


class UserProfile(models.Model):
    """Complément d'un compte. Sans profil, aucune obligation ne s'applique."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="airtracker_profile",
        verbose_name="compte",
    )
    must_change_password = models.BooleanField("doit changer son mot de passe", default=False)

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profils"

    def __str__(self) -> str:
        return f"Profil {self.user_id}"
