"""Modèles de suivi de la collecte."""

from django.db import models


class CollectionRun(models.Model):
    """Exécution d'une collecte OpenSky."""

    STATUS_SUCCESS = "SUCCESS"
    STATUS_PARTIAL = "PARTIAL"
    STATUS_FAILED = "FAILED"
    STATUS_CHOICES = [
        (STATUS_SUCCESS, "Réussie"),
        (STATUS_PARTIAL, "Partielle"),
        (STATUS_FAILED, "Échouée"),
    ]

    started_at = models.DateTimeField("début")
    ended_at = models.DateTimeField("fin", null=True, blank=True)
    status = models.CharField("statut", max_length=16, choices=STATUS_CHOICES)
    zones_requested = models.PositiveIntegerField("zones demandées", default=0)
    aircraft_received = models.PositiveIntegerField("aéronefs reçus", default=0)
    error_code = models.CharField("code d'erreur", max_length=64, blank=True)
    error_message = models.TextField("message d'erreur", blank=True)
    quota_remaining = models.IntegerField("quota restant", null=True, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "exécution de collecte"
        verbose_name_plural = "exécutions de collecte"
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["-started_at"], name="collectionrun_started_idx")]

    def __str__(self) -> str:
        return f"Collecte {self.started_at:%Y-%m-%d %H:%M} ({self.status})"
