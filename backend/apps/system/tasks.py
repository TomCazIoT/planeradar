"""Tâches système minimales.

La collecte OpenSky sera ajoutée à la phase 3/4. Cette tâche sert de test
de bout en bout de la chaîne Celery/Redis.
"""

from celery import shared_task


@shared_task(name="system.ping")
def ping() -> str:
    """Retourne ``pong`` pour vérifier qu'un worker consomme bien la file."""
    return "pong"
