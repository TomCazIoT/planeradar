"""Vues de diagnostic du socle technique."""

import logging
from collections.abc import Callable

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


def check_database() -> bool:
    """Vérifie qu'une requête simple peut être exécutée sur PostgreSQL."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except Exception:  # noqa: BLE001 - le diagnostic ne doit jamais faire échouer la vue
        logger.warning("Échec du contrôle de la base de données", exc_info=True)
        return False


def check_cache() -> bool:
    """Vérifie que le cache Redis répond en lecture et en écriture."""
    try:
        cache.set("system:healthcheck", "ok", timeout=10)
        return cache.get("system:healthcheck") == "ok"
    except Exception:  # noqa: BLE001 - le diagnostic ne doit jamais faire échouer la vue
        logger.warning("Échec du contrôle du cache Redis", exc_info=True)
        return False


def run_checks() -> dict[str, bool]:
    """Exécute les contrôles de disponibilité du socle."""
    checks: dict[str, Callable[[], bool]] = {
        "database": check_database,
        "cache": check_cache,
    }
    return {name: check() for name, check in checks.items()}


class HealthView(APIView):
    """Sonde de disponibilité utilisée par Docker et Nginx."""

    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request: Request) -> Response:
        checks = run_checks()
        healthy = all(checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", **checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class SystemStatusView(APIView):
    """État global de l'application et de ses dépendances."""

    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request: Request) -> Response:
        checks = run_checks()
        healthy = all(checks.values())
        return Response(
            {
                "status": "ok" if healthy else "degraded",
                "version": settings.APP_VERSION,
                "server_time": timezone.now().isoformat(),
                "timezone": settings.TIME_ZONE,
                "checks": {name: "ok" if result else "error" for name, result in checks.items()},
            },
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
