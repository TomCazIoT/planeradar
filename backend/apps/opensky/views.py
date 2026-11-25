"""Vues de diagnostic OpenSky."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.opensky.client import get_opensky_client


def _quota_payload(quota: Any) -> dict[str, Any] | None:
    if quota is None:
        return None
    return {
        "remaining": quota.remaining,
        "retry_after_seconds": quota.retry_after_seconds,
        "observed_at": quota.observed_at.isoformat(),
    }


class OpenSkyStatusView(APIView):
    """État de configuration et dernier quota connu d'OpenSky.

    Aucun secret n'est renvoyé. Le quota provient de la dernière requête
    effectuée par le client partagé ; il vaut ``null`` tant qu'aucune
    requête n'a été faite.
    """

    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request: Request) -> Response:
        client = get_opensky_client()
        return Response(
            {
                "configured": client.is_configured(),
                "base_url": client.base_url,
                "quota": _quota_payload(client.last_quota),
                "last_error": client.last_error,
            },
            status=status.HTTP_200_OK,
        )
