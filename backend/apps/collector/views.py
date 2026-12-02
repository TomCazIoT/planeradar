"""Vues de diagnostic du collecteur."""

from __future__ import annotations

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collector.models import CollectionRun


class CollectorStatusView(APIView):
    """Dernière exécution terminée du collecteur."""

    def get(self, request: Request) -> Response:
        # Une exécution en cours porte déjà le statut SUCCESS : exiger une fin.
        finished = CollectionRun.objects.filter(ended_at__isnull=False).order_by("-started_at")
        run = finished.first()
        if run is None:
            return Response(
                {"status": "never_run", "last_success_at": None},
                status=status.HTTP_200_OK,
            )
        last_success = finished.filter(status=CollectionRun.STATUS_SUCCESS).first()
        return Response(
            {
                "last_success_at": last_success.ended_at.isoformat() if last_success else None,
                "status": run.status.lower(),
                "started_at": run.started_at.isoformat(),
                "ended_at": run.ended_at.isoformat(),
                "zones_requested": run.zones_requested,
                "aircraft_received": run.aircraft_received,
                "error_code": run.error_code or None,
                "error_message": run.error_message or None,
                "quota_remaining": run.quota_remaining,
            },
            status=status.HTTP_200_OK,
        )
