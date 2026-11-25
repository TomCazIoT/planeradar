"""Modèle des sites de surveillance."""

from django.contrib.gis.db import models
from django.utils import timezone


class SiteQuerySet(models.QuerySet):
    """Requêtes courantes sur les sites."""

    def not_archived(self) -> "SiteQuerySet":
        return self.filter(archived_at__isnull=True)

    def active(self) -> "SiteQuerySet":
        return self.not_archived().filter(is_active=True)


class Site(models.Model):
    """Lieu géographique dont le ciel est surveillé."""

    name = models.CharField("nom", max_length=120)
    address = models.CharField("adresse", max_length=255)
    location = models.PointField("position", geography=True, srid=4326)
    radius_m = models.PositiveIntegerField("rayon (m)", default=1000)
    is_active = models.BooleanField("actif", default=True)
    archived_at = models.DateTimeField("archivé le", null=True, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    objects = SiteQuerySet.as_manager()

    class Meta:
        verbose_name = "site"
        verbose_name_plural = "sites"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(radius_m__gt=0),
                name="site_radius_positive",
            )
        ]
        indexes = [
            models.Index(fields=["is_active", "archived_at"], name="site_active_archived_idx"),
        ]

    def __str__(self) -> str:
        return self.name

    def archive(self) -> None:
        """Archive logiquement le site sans supprimer son historique."""
        self.archived_at = timezone.now()
        self.is_active = False
        self.save(update_fields=["archived_at", "is_active", "updated_at"])
