"""Tâches Celery de collecte."""

from apps.collector.services import collect_once
from apps.opensky.client import get_opensky_client
from apps.tracking.services import process_collected
from celery import shared_task


@shared_task(name="collector.run_collection", bind=True, max_retries=0)
def run_collection(self) -> dict[str, int | None]:
    """Exécute une collecte complète et renvoie un résumé."""
    result = collect_once(client=get_opensky_client())
    if result.states:
        process_collected(result.states)
    return {
        "run_id": result.run.id,
        "zones_requested": len(result.zones),
        "aircraft_received": len(result.states),
    }
