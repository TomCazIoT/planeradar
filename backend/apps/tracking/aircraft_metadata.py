"""Import local de la base aéronefs OpenSky (CSV) et enrichissement des aéronefs."""

from __future__ import annotations

import csv
import logging
import re
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.tracking.models import Aircraft, AircraftMetadata

logger = logging.getLogger(__name__)

# Colonne CSV -> champ du modèle.
COLUMNS = {
    "registration": "registration",
    "manufacturerName": "manufacturer",
    "model": "model",
    "typecode": "aircraft_type",
    "icaoAircraftClass": "icao_aircraft_class",
}
# Colonnes absentes des exports OpenSky plus anciens : importées si présentes.
OPTIONAL_COLUMNS = frozenset({"icaoAircraftClass"})
REQUIRED_COLUMNS = frozenset({"icao24", *COLUMNS}) - OPTIONAL_COLUMNS
ENRICHED_FIELDS = tuple(COLUMNS.values())
ICAO24_PATTERN = re.compile(r"[0-9a-f]{6}")
# Descripteur ICAO : voilure (lettre), nombre de moteurs (chiffre ou C), motorisation (lettre).
ICAO_AIRCRAFT_CLASS_PATTERN = re.compile(r"[A-Z][0-9C][A-Z]")
BATCH_SIZE = 1000
# Part minimale des appareils classés d'un même code type pour en déduire la classe.
TYPE_CLASS_MIN_SHARE = 0.95
DOWNLOAD_TIMEOUT = (10, 60)  # connexion, lecture (secondes)
ETAG_CACHE_KEY = "aircraft-db:etag"


class AircraftDatabaseError(Exception):
    """Base aéronefs inexploitable (format inattendu ou fichier vide)."""


@dataclass
class ImportReport:
    """Bilan d'un import."""

    stored: int = 0
    skipped_rows: int = 0
    ignored_values: int = 0
    unchanged: bool = False


def apply_metadata(aircraft: Aircraft, metadata: AircraftMetadata) -> list[str]:
    """Recopie les métadonnées renseignées et renvoie les champs modifiés."""
    changed = []
    for name in ENRICHED_FIELDS:
        value = getattr(metadata, name)
        if value and getattr(aircraft, name) != value:
            setattr(aircraft, name, value)
            changed.append(name)
    return changed


def infer_classes(type_codes: Iterable[str]) -> dict[str, str]:
    """Classe OACI la plus probable de chaque code type, d'après la base locale.

    Sert aux appareils dont la base OpenSky donne le code type mais pas la classe.
    Un code type n'est retenu que si ses appareils classés concordent à
    ``TYPE_CLASS_MIN_SHARE`` près, quel que soit leur nombre. Rien n'est écrit.
    """
    codes = {code for code in type_codes if code}
    if not codes:
        return {}
    rows = (
        AircraftMetadata.objects.filter(aircraft_type__in=codes)
        .exclude(icao_aircraft_class="")
        .values("aircraft_type", "icao_aircraft_class")
        .annotate(count=Count("pk"))
        .order_by()
    )
    by_type: dict[str, dict[str, int]] = {}
    for row in rows:
        by_type.setdefault(row["aircraft_type"], {})[row["icao_aircraft_class"]] = row["count"]
    inferred = {}
    for code, counts in by_type.items():
        best = max(counts, key=lambda name: counts[name])
        if counts[best] >= TYPE_CLASS_MIN_SHARE * sum(counts.values()):
            inferred[code] = best
    return inferred


def _parse_row(row: dict[str, str | None], report: ImportReport) -> AircraftMetadata | None:
    icao24 = (row.get("icao24") or "").strip().lower()
    if not ICAO24_PATTERN.fullmatch(icao24):
        report.skipped_rows += 1
        return None
    values = {}
    for column, name in COLUMNS.items():
        value = (row.get(column) or "").strip()
        # Une valeur trop longue est aberrante : mieux vaut l'ignorer que la tronquer.
        if len(value) > AircraftMetadata._meta.get_field(name).max_length:
            report.ignored_values += 1
            value = ""
        elif name == "icao_aircraft_class" and value:
            value = value.upper()
            if not ICAO_AIRCRAFT_CLASS_PATTERN.fullmatch(value):
                report.ignored_values += 1
                value = ""
        values[name] = value
    return AircraftMetadata(icao24=icao24, **values)


def _store(batch: Iterable[AircraftMetadata]) -> None:
    AircraftMetadata.objects.bulk_create(
        batch,
        update_conflicts=True,
        unique_fields=["icao24"],
        update_fields=[*ENRICHED_FIELDS, "updated_at"],
    )


def _update_seen_aircraft() -> None:
    seen = list(Aircraft.objects.all())
    metadata = AircraftMetadata.objects.in_bulk([aircraft.icao24.lower() for aircraft in seen])
    updated = []
    for aircraft in seen:
        item = metadata.get(aircraft.icao24.lower())
        if item is not None and apply_metadata(aircraft, item):
            aircraft.updated_at = timezone.now()
            updated.append(aircraft)
    Aircraft.objects.bulk_update(updated, [*ENRICHED_FIELDS, "updated_at"])


@transaction.atomic
def import_file(path: str | Path) -> ImportReport:
    """Importe un CSV OpenSky ``aircraft-database-complete`` (tout ou rien)."""
    report = ImportReport()
    with open(path, encoding="utf-8-sig", newline="") as handle:
        # Ce format OpenSky délimite les textes par des apostrophes.
        reader = csv.DictReader(handle, quotechar="'")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise AircraftDatabaseError(f"Colonnes absentes : {', '.join(sorted(missing))}.")

        batch: dict[str, AircraftMetadata] = {}  # un ICAO24 au plus par requête
        for row in reader:
            item = _parse_row(row, report)
            if item is None:
                continue
            batch[item.icao24] = item
            if len(batch) >= BATCH_SIZE:
                _store(batch.values())
                report.stored += len(batch)
                batch = {}
        if batch:
            _store(batch.values())
            report.stored += len(batch)

    if report.stored == 0:
        raise AircraftDatabaseError("Aucune ligne exploitable dans le fichier.")
    _update_seen_aircraft()
    return report


def import_from_url(url: str | None = None, *, force: bool = False) -> ImportReport:
    """Télécharge puis importe la base, sauf si elle n'a pas changé."""
    url = url or settings.AIRCRAFT_DB_URL
    headers = {"User-Agent": "AirTracker"}
    known = cache.get(ETAG_CACHE_KEY)
    if not force and known and known[0] == url and AircraftMetadata.objects.exists():
        headers["If-None-Match"] = known[1]

    with requests.get(url, headers=headers, stream=True, timeout=DOWNLOAD_TIMEOUT) as response:
        if response.status_code == 304:
            return ImportReport(unchanged=True)
        response.raise_for_status()
        with tempfile.NamedTemporaryFile(suffix=".csv") as target:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                target.write(chunk)
            target.flush()
            report = import_file(target.name)
        etag = response.headers.get("ETag")

    if etag:
        cache.set(ETAG_CACHE_KEY, (url, etag), timeout=None)
    logger.info("Base aéronefs importée : %s", report)
    return report
