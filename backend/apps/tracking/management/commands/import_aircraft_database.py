"""Importe les métadonnées aéronefs depuis la base OpenSky (CSV)."""

from __future__ import annotations

import csv
import urllib.request
from io import TextIOWrapper

from django.core.management.base import BaseCommand

from apps.tracking.models import Aircraft, AircraftMetadata


OPENSKY_AIRCRAFT_DB_URL = (
    "https://opensky-network.org/datasets/metadata/aircraftDatabase.csv"
)


class Command(BaseCommand):
    help = (
        "Stocke localement la base aéronefs OpenSky et met à jour les "
        "aéronefs déjà détectés."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            help="Chemin vers un fichier CSV OpenSky déjà téléchargé.",
        )
        parser.add_argument(
            "--url",
            default=OPENSKY_AIRCRAFT_DB_URL,
            help="URL du CSV OpenSky à télécharger si --path n'est pas fourni.",
        )

    def handle(self, *args, **options):
        path = options.get("path")
        url = options.get("url") or OPENSKY_AIRCRAFT_DB_URL

        if path:
            self.stdout.write(f"Lecture du fichier {path}...")
            with open(path, "r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                self._import_rows(reader)
            return

        self.stdout.write(f"Téléchargement depuis {url}...")
        with urllib.request.urlopen(url) as response:
            text = TextIOWrapper(response, encoding="utf-8-sig", newline="")
            reader = csv.DictReader(text)
            self._import_rows(reader)

    def _import_rows(self, reader: csv.DictReader) -> None:
        metadata_rows: list[AircraftMetadata] = []
        count = 0
        for row in reader:
            icao24 = (row.get("icao24") or "").strip().lower()
            if not icao24:
                continue
            metadata_rows.append(
                AircraftMetadata(
                    icao24=icao24,
                    registration=(row.get("registration") or "").strip(),
                    manufacturer=(row.get("manufacturername") or "").strip(),
                    model=(row.get("model") or "").strip(),
                    aircraft_type=(row.get("typecode") or "").strip(),
                )
            )
            count += 1
            if len(metadata_rows) >= 1000:
                AircraftMetadata.objects.bulk_create(
                    metadata_rows,
                    update_conflicts=True,
                    unique_fields=["icao24"],
                    update_fields=["registration", "manufacturer", "model", "aircraft_type"],
                    batch_size=1000,
                )
                metadata_rows = []

        if metadata_rows:
            AircraftMetadata.objects.bulk_create(
                metadata_rows,
                update_conflicts=True,
                unique_fields=["icao24"],
                update_fields=["registration", "manufacturer", "model", "aircraft_type"],
                batch_size=1000,
            )

        self._update_seen_aircraft()
        self.stdout.write(
            self.style.SUCCESS(f"Import terminé : {count} métadonnée(s) stockée(s).")
        )

    def _update_seen_aircraft(self) -> None:
        seen = list(Aircraft.objects.all())
        if not seen:
            return
        metadata = {
            item.icao24: item
            for item in AircraftMetadata.objects.filter(
                icao24__in=[aircraft.icao24.lower() for aircraft in seen]
            )
        }
        updated: list[Aircraft] = []
        for aircraft in seen:
            meta = metadata.get(aircraft.icao24.lower())
            if meta is None:
                continue
            changed = False
            if meta.registration and aircraft.registration != meta.registration:
                aircraft.registration = meta.registration
                changed = True
            if meta.model and aircraft.model != meta.model:
                aircraft.model = meta.model
                changed = True
            if meta.aircraft_type and aircraft.aircraft_type != meta.aircraft_type:
                aircraft.aircraft_type = meta.aircraft_type
                changed = True
            if changed:
                updated.append(aircraft)

        if updated:
            Aircraft.objects.bulk_update(
                updated, ["registration", "model", "aircraft_type", "updated_at"]
            )