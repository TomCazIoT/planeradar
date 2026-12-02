"""Vues des réglages, de l'export/import et de la réinitialisation."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.system import data_admin
from apps.system.app_settings import BOUNDS, default_values, get_app_settings
from apps.system.permissions import IsSuperUser, ReadOnlyOrSuperUser
from apps.system.serializers import (
    AppSettingsSerializer,
    ImportRequestSerializer,
    ResetRequestSerializer,
)
from apps.tracking.engine import DetectionConfig


def _settings_payload(request: Request) -> dict[str, Any]:
    detection = DetectionConfig()
    return {
        "settings": AppSettingsSerializer(get_app_settings()).data,
        "defaults": default_values(),
        "bounds": {
            name: {"min": bounds.minimum, "max": bounds.maximum, "unit": bounds.unit}
            for name, bounds in BOUNDS.items()
        },
        "can_edit": bool(request.user.is_superuser),
        # Réglages fixés par l'environnement ou le code : affichés, jamais modifiables ici.
        "system": {
            "timezone": settings.TIME_ZONE,
            "app_version": settings.APP_VERSION,
            "opensky_configured": bool(
                settings.OPENSKY_CLIENT_ID and settings.OPENSKY_CLIENT_SECRET
            ),
            "aircraft_db_url": settings.AIRCRAFT_DB_URL,
            "collector_tick_s": settings.COLLECTOR_TICK_SECONDS,
            "exit_tolerance_m": detection.exit_tolerance_m,
            "max_gap_seconds": detection.max_gap_seconds,
        },
    }


class AppSettingsView(APIView):
    """Réglages courants (lecture) et modification (administrateurs)."""

    permission_classes = [ReadOnlyOrSuperUser]

    def get(self, request: Request) -> Response:
        return Response(_settings_payload(request))

    def patch(self, request: Request) -> Response:
        serializer = AppSettingsSerializer(get_app_settings(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        return Response(_settings_payload(request))


class ExportView(APIView):
    """Fichier JSON des réglages et des sites."""

    permission_classes = [IsSuperUser]

    def get(self, request: Request) -> Response:
        filename = f"airtracker-config-{timezone.localdate().isoformat()}.json"
        return Response(
            data_admin.export_configuration(),
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )


class ImportView(APIView):
    """Aperçu (``dry_run``) puis application d'un export."""

    permission_classes = [IsSuperUser]

    def post(self, request: Request) -> Response:
        serializer = ImportRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        options = serializer.validated_data
        kwargs = {
            "mode": options["mode"],
            "include_settings": options["include_settings"],
            "include_sites": options["include_sites"],
        }
        if options["dry_run"]:
            plan = data_admin.plan_import(options["data"], **kwargs)
        else:
            plan = data_admin.apply_import(options["data"], user=request.user, **kwargs)
        return Response({"applied": not options["dry_run"], **plan.as_dict()})


class ResetView(APIView):
    """Réinitialisation des données, par catégorie."""

    permission_classes = [IsSuperUser]

    def post(self, request: Request) -> Response:
        serializer = ResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deleted = data_admin.reset_data(
            set(serializer.validated_data["categories"]), user=request.user
        )
        return Response({"deleted": deleted})
