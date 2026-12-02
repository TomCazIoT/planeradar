"""Test de la tâche de vérification Celery."""

from apps.system.tasks import ping


def test_ping_task_returns_pong() -> None:
    assert ping() == "pong"
