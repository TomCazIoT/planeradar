"""Tâches Celery de collecte."""

from django.conf import settings
from django.utils import timezone

from apps.collector.models import CollectionRun
from apps.collector.services import collect_once, is_collection_due
from apps.opensky.client import get_opensky_client
from apps.system.app_settings import get_app_settings
from apps.tracking.services import interrupt_stale_passages, process_collected
from celery import shared_task


@shared_task(name="collector.run_collection", bind=True, max_retries=0)
def run_collection(self) -> dict[str, int | bool | None]:
    """Exécute une collecte si l'intervalle réglé est écoulé, et renvoie un résumé.

    Le planificateur appelle cette tâche toutes les ``COLLECTOR_TICK_SECONDS``
    secondes ; l'intervalle réel est lu dans les réglages à chaque appel, ce
    qui permet de le modifier sans redémarrage.
    """
    config = get_app_settings()
    now = timezone.now()
    last = (
        CollectionRun.objects.order_by("-started_at").values_list("started_at", flat=True).first()
    )
    if not is_collection_due(
        now=now,
        last_started_at=last,
        interval_s=config.collection_interval_s,
        tolerance_s=settings.COLLECTOR_TICK_SECONDS / 2,
    ):
        return {"skipped": True}

    result = collect_once(client=get_opensky_client(), margin_m=config.collection_margin_m)
    process_collected(result.states, track_margin_m=config.collection_margin_m)
    # Même sans aucun aéronef reçu : c'est ainsi que les disparitions sont détectées.
    interrupt_stale_passages(result.observed_site_ids, now=result.run.started_at)
    return {
        "run_id": result.run.id,
        "zones_requested": len(result.zones),
        "aircraft_received": len(result.states),
    }
