"""Tâches Celery liées aux aéronefs."""

from django.core.management import call_command

from celery import shared_task


@shared_task(name="aircraft.import_metadata", bind=True, max_retries=0)
def import_aircraft_metadata(self) -> None:
    """Met à jour la base locale des métadonnées aéronefs OpenSky."""
    call_command("import_aircraft_database")
