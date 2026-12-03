"""Vues des réglages, de l'export/import et de la réinitialisation."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.sites.services import SiteLimitExceeded
from apps.system import data_admin
from apps.system.app_settings import BOUNDS, default_values, get_app_settings
from apps.system.opensky_credentials import (
    delete_credentials,
    get_stored_credentials,
    resolve_credentials,
    save_credentials,
)
from apps.system.permissions import IsSuperUser, ReadOnlyOrSuperUser
from apps.system.serializers import (
    AppSettingsSerializer,
    ImportRequestSerializer,
    OpenSkyCredentialsSerializer,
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
            "opensky_configured": resolve_credentials().configured,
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


def _credentials_payload() -> dict[str, Any]:
    """État des identifiants OpenSky ; le secret n'est jamais renvoyé."""
    resolved = resolve_credentials()
    stored = get_stored_credentials()
    return {
        "source": resolved.source,
        "configured": resolved.configured,
        "unreadable": resolved.unreadable,
        # Détails de la seule saisie dans l'interface.
        "client_id": stored.client_id if stored else "",
        "secret_set": stored is not None,
        "updated_at": stored.updated_at.isoformat() if stored else None,
        "updated_by": stored.updated_by.get_username() if stored and stored.updated_by else None,
    }


@method_decorator(sensitive_post_parameters("client_secret"), name="dispatch")
class OpenSkyCredentialsView(APIView):
    """Saisie, remplacement et suppression des identifiants OpenSky (administrateurs)."""

    permission_classes = [IsSuperUser]

    def get(self, request: Request) -> Response:
        return Response(_credentials_payload())

    def put(self, request: Request) -> Response:
        serializer = OpenSkyCredentialsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_credentials(**serializer.validated_data, user=request.user)
        return Response(_credentials_payload())

    def delete(self, request: Request) -> Response:
        delete_credentials(user=request.user)
        return Response(_credentials_payload())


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
        try:
            if options["dry_run"]:
                plan = data_admin.plan_import(options["data"], **kwargs)
            else:
                plan = data_admin.apply_import(options["data"], user=request.user, **kwargs)
        except SiteLimitExceeded as exc:
            raise ValidationError({"detail": str(exc)}) from exc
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
