"""Modèles de détection des passages."""

from django.contrib.gis.db import models as gis_models
from django.db import models

from apps.sites.models import Site


class Aircraft(models.Model):
    """Aéronef identifié par son ICAO24."""

    icao24 = models.CharField("ICAO24", max_length=6, unique=True)
    callsign = models.CharField("indicatif", max_length=8, blank=True)
    registration = models.CharField("immatriculation", max_length=16, blank=True)
    manufacturer = models.CharField("constructeur", max_length=128, blank=True)
    model = models.CharField("modèle", max_length=128, blank=True)
    aircraft_type = models.CharField("type", max_length=64, blank=True)
    # Descripteur ICAO (ex. « L2J ») : type de voilure, nombre et type de moteurs.
    icao_aircraft_class = models.CharField("classe ICAO", max_length=8, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "aéronef"
        verbose_name_plural = "aéronefs"
        ordering = ["icao24"]
        indexes = [models.Index(fields=["icao24"], name="aircraft_icao24_idx")]

    def __str__(self) -> str:
        return self.icao24


class Passage(models.Model):
    """Passage d'un aéronef dans le rayon d'un site."""

    STATUS_OPEN = "OPEN"
    STATUS_CLOSED = "CLOSED"
    STATUS_INTERRUPTED = "INTERRUPTED"
    STATUS_CHOICES = [
        (STATUS_OPEN, "En cours"),
        (STATUS_CLOSED, "Clôturé"),
        (STATUS_INTERRUPTED, "Interrompu"),
    ]

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="passages")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.CASCADE, related_name="passages")
    # Indicatif reçu pendant ce passage (vide s'il est inconnu). Celui de
    # ``Aircraft`` n'est que le dernier reçu et change d'un vol à l'autre.
    callsign = models.CharField("indicatif", max_length=8, blank=True)
    started_at = models.DateTimeField("début")
    ended_at = models.DateTimeField("fin", null=True, blank=True)
    status = models.CharField("statut", max_length=16, choices=STATUS_CHOICES, default=STATUS_OPEN)
    entry_time_estimated = models.BooleanField("entrée estimée", default=False)
    exit_time_estimated = models.BooleanField("sortie estimée", default=False)
    min_distance_m = models.FloatField("distance minimale (m)", null=True, blank=True)
    min_altitude_m = models.FloatField("altitude minimale (m)", null=True, blank=True)
    max_altitude_m = models.FloatField("altitude maximale (m)", null=True, blank=True)
    avg_velocity_mps = models.FloatField("vitesse moyenne (m/s)", null=True, blank=True)
    entry_heading = models.FloatField("cap à l'entrée (°)", null=True, blank=True)
    exit_heading = models.FloatField("cap à la sortie (°)", null=True, blank=True)
    position_count = models.PositiveIntegerField("nombre de positions", default=0)
    created_at = models.DateTimeField("créé le", auto_now_add=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "passage"
        verbose_name_plural = "passages"
        ordering = ["-started_at"]
        indexes = [
            models.Index(
                fields=["site", "aircraft", "started_at"], name="passage_site_aircraft_idx"
            ),
            models.Index(fields=["started_at"], name="passage_started_idx"),
            models.Index(fields=["status"], name="passage_status_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "aircraft"],
                condition=models.Q(ended_at__isnull=True),
                name="passage_one_open_per_site_aircraft",
            )
        ]

    def __str__(self) -> str:
        return f"{self.aircraft.icao24} @ {self.site.name} ({self.status})"


class Position(models.Model):
    """Position enregistrée pendant un passage."""

    passage = models.ForeignKey(Passage, on_delete=models.CASCADE, related_name="positions")
    position = gis_models.PointField("position", geography=True, srid=4326)
    observed_at = models.DateTimeField("observée le")
    altitude_baro_m = models.FloatField("altitude barométrique (m)", null=True, blank=True)
    altitude_geo_m = models.FloatField("altitude géométrique (m)", null=True, blank=True)
    velocity_mps = models.FloatField("vitesse (m/s)", null=True, blank=True)
    heading_deg = models.FloatField("cap (°)", null=True, blank=True)
    vertical_rate_mps = models.FloatField("taux vertical (m/s)", null=True, blank=True)
    source_timestamp = models.DateTimeField("horodatage source", null=True, blank=True)
    is_interpolated = models.BooleanField("interpolée", default=False)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "position"
        verbose_name_plural = "positions"
        ordering = ["observed_at"]
        indexes = [
            models.Index(fields=["passage", "observed_at"], name="position_passage_time_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.passage_id} @ {self.observed_at.isoformat()}"


class TrackPoint(models.Model):
    """Position observée autour d'un site (rayon + marge de collecte).

    Sert uniquement à dessiner les trajectoires : les statistiques et la
    détection des passages reposent sur ``Position``. Un point est rattaché au
    passage qu'il précède ou suit de près ; les points jamais rattachés sont
    purgés (voir ``apps.tracking.tracks``).
    """

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="track_points")
    aircraft = models.ForeignKey(Aircraft, on_delete=models.CASCADE, related_name="track_points")
    passage = models.ForeignKey(
        Passage,
        on_delete=models.CASCADE,
        related_name="track_points",
        null=True,
        blank=True,
    )
    position = gis_models.PointField("position", geography=True, srid=4326)
    observed_at = models.DateTimeField("observée le")
    altitude_baro_m = models.FloatField("altitude barométrique (m)", null=True, blank=True)
    altitude_geo_m = models.FloatField("altitude géométrique (m)", null=True, blank=True)
    velocity_mps = models.FloatField("vitesse (m/s)", null=True, blank=True)
    heading_deg = models.FloatField("cap (°)", null=True, blank=True)
    created_at = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "point de trajectoire"
        verbose_name_plural = "points de trajectoire"
        ordering = ["observed_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "aircraft", "observed_at"], name="trackpoint_unique_observation"
            )
        ]
        indexes = [
            models.Index(fields=["passage", "observed_at"], name="trackpoint_passage_time_idx"),
            models.Index(
                fields=["observed_at"],
                name="trackpoint_unlinked_idx",
                condition=models.Q(passage__isnull=True),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.aircraft_id} @ {self.site_id} {self.observed_at.isoformat()}"


class AircraftMetadata(models.Model):
    """Métadonnées issues de la base aéronefs OpenSky (stockage local)."""

    icao24 = models.CharField("ICAO24", max_length=6, primary_key=True)
    registration = models.CharField("immatriculation", max_length=16, blank=True)
    manufacturer = models.CharField("constructeur", max_length=128, blank=True)
    model = models.CharField("modèle", max_length=128, blank=True)
    aircraft_type = models.CharField("type", max_length=64, blank=True)
    # Descripteur ICAO (ex. « L2J ») : type de voilure, nombre et type de moteurs.
    icao_aircraft_class = models.CharField("classe ICAO", max_length=8, blank=True)
    updated_at = models.DateTimeField("mis à jour le", auto_now=True)

    class Meta:
        verbose_name = "métadonnée aéronef"
        verbose_name_plural = "métadonnées aéronefs"
        indexes = [models.Index(fields=["aircraft_type"], name="aircraftmeta_type_idx")]

    def __str__(self) -> str:
        return f"{self.icao24} {self.model}".strip()


class AircraftLastState(models.Model):
    """Dernier état connu d'un aéronef (temporaire)."""

    icao24 = models.CharField("ICAO24", max_length=6, primary_key=True)
    last_position = gis_models.PointField(
        "dernière position", geography=True, srid=4326, null=True, blank=True
    )
    last_seen = models.DateTimeField("dernière vue", null=True, blank=True)
    last_position_time = models.DateTimeField(
        "heure de la dernière position", null=True, blank=True
    )
    state = models.CharField("état", max_length=16, default="UNKNOWN")
    state_json = models.JSONField("état sérialisé", default=dict, blank=True)
    updated_at = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "dernier état aéronef"
        verbose_name_plural = "derniers états aéronefs"

    def __str__(self) -> str:
        return self.icao24
