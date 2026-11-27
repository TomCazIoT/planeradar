"""Tâches Celery de collecte."""

from apps.collector.services import collect_once
from apps.opensky.client import get_opensky_client
from apps.tracking.services import interrupt_stale_passages, process_collected
from celery import shared_task


@shared_task(name="collector.run_collection", bind=True, max_retries=0)
def run_collection(self) -> dict[str, int | None]:
    """Exécute une collecte complète et renvoie un résumé."""
    result = collect_once(client=get_opensky_client())
    process_collected(result.states)
    # Même sans aucun aéronef reçu : c'est ainsi que les disparitions sont détectées.
    interrupt_stale_passages(result.observed_site_ids, now=result.run.started_at)
    return {
        "run_id": result.run.id,
        "zones_requested": len(result.zones),
        "aircraft_received": len(result.states),
    }
