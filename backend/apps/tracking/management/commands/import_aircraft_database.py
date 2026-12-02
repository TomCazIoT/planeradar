"""Importe la base aéronefs OpenSky (CSV)."""

from __future__ import annotations

import requests
from django.core.management.base import BaseCommand, CommandError

from apps.tracking.aircraft_metadata import (
    AircraftDatabaseError,
    import_file,
    import_from_url,
)


class Command(BaseCommand):
    help = "Stocke localement la base aéronefs OpenSky et met à jour les aéronefs déjà détectés."

    def add_arguments(self, parser):
        parser.add_argument("--path", help="Fichier CSV OpenSky déjà téléchargé.")
        parser.add_argument("--url", help="URL du CSV (défaut : AIRCRAFT_DB_URL).")
        parser.add_argument(
            "--force", action="store_true", help="Réimporter même si le fichier n'a pas changé."
        )

    def handle(self, *args, **options):
        try:
            if options["path"]:
                report = import_file(options["path"])
            else:
                report = import_from_url(options["url"], force=options["force"])
        except (AircraftDatabaseError, OSError, requests.RequestException) as exc:
            raise CommandError(f"Import impossible : {exc}") from exc

        if report.unchanged:
            self.stdout.write("Base inchangée, rien à importer.")
            return
        self.stdout.write(
            self.style.SUCCESS(
                f"Import terminé : {report.stored} métadonnée(s) stockée(s), "
                f"{report.skipped_rows} ligne(s) et {report.ignored_values} valeur(s) ignorée(s)."
            )
        )
