"""Tâches Celery liées aux aéronefs."""

import requests
from celery.signals import worker_ready
from django.core.cache import cache
from django.db import DatabaseError
from django.utils import timezone

from apps.tracking.aircraft_metadata import import_from_url
from apps.tracking.tracks import purge_unlinked_track_points
from celery import shared_task

LOCK_KEY = "aircraft-db:lock"
TIME_LIMIT = 1800
# Laisse au backend le temps d'appliquer les migrations au premier démarrage.
STARTUP_DELAY = 120


@shared_task(
    name="aircraft.import_metadata",
    autoretry_for=(requests.RequestException, DatabaseError),
    retry_backoff=60,
    max_retries=3,
    soft_time_limit=TIME_LIMIT - 60,
    time_limit=TIME_LIMIT,
)
def import_aircraft_metadata() -> None:
    """Met à jour la base locale des métadonnées aéronefs, une exécution à la fois."""
    if not cache.add(LOCK_KEY, True, timeout=TIME_LIMIT):
        return
    try:
        import_from_url()
    finally:
        cache.delete(LOCK_KEY)


@worker_ready.connect
def schedule_startup_import(**kwargs) -> None:
    """Vérifie la base au démarrage : la planification seule peut être manquée."""
    import_aircraft_metadata.apply_async(countdown=STARTUP_DELAY)


@shared_task(name="tracking.purge_track_points", max_retries=0)
def purge_track_points() -> int:
    """Supprime les points de trajectoire jamais rattachés à un passage."""
    return purge_unlinked_track_points(now=timezone.now())
