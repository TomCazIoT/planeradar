"""Vues de diagnostic du collecteur."""

from __future__ import annotations

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collector.models import CollectionRun


class CollectorStatusView(APIView):
    """Dernière exécution connue du collecteur."""

    authentication_classes: list = []
    permission_classes: list = []

    def get(self, request: Request) -> Response:
        run = CollectionRun.objects.order_by("-started_at").first()
        if run is None:
            return Response(
                {"status": "never_run"},
                status=status.HTTP_200_OK,
            )
        return Response(
            {
                "status": run.status.lower(),
                "started_at": run.started_at.isoformat(),
                "ended_at": run.ended_at.isoformat() if run.ended_at else None,
                "zones_requested": run.zones_requested,
                "aircraft_received": run.aircraft_received,
                "error_code": run.error_code or None,
                "error_message": run.error_message or None,
                "quota_remaining": run.quota_remaining,
            },
            status=status.HTTP_200_OK,
        )
