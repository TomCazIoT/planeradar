"""API des sites et du géocodage."""

import logging
from typing import Any

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.sites.geocoding import (
    GeocodingError,
    GeocodingRateLimited,
    GeocodingUnavailable,
    search_addresses,
)
from apps.sites.models import Site
from apps.sites.serializers import GeocodingQuerySerializer, SiteSerializer
from apps.sites.services import (
    SiteLimitExceeded,
    SiteNotArchived,
    delete_site,
    ensure_site_can_be_created,
    restore_site,
    site_history_counts,
)
from apps.system.app_settings import get_app_settings

logger = logging.getLogger(__name__)

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off"}


def _parse_boolean(name: str, value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES:
        return False
    raise ValidationError({name: "Valeur booléenne attendue (true ou false)."})


class SiteViewSet(viewsets.ModelViewSet):
    """CRUD des sites. La suppression est un archivage logique."""

    serializer_class = SiteSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        queryset = Site.objects.all()

        include_archived_param = self.request.query_params.get("include_archived")
        include_archived = (
            _parse_boolean("include_archived", include_archived_param)
            if include_archived_param is not None
            else False
        )
        if self.action == "list" and not include_archived:
            queryset = queryset.not_archived()

        is_active_param = self.request.query_params.get("is_active")
        if is_active_param is not None:
            queryset = queryset.filter(is_active=_parse_boolean("is_active", is_active_param))

        ordering = self.request.query_params.get("ordering")
        allowed_ordering = {"name", "-name", "created_at", "-created_at"}
        if ordering is not None:
            if ordering not in allowed_ordering:
                raise ValidationError(
                    {
                        "ordering": (
                            "Tri non pris en charge. Valeurs acceptées : "
                            + ", ".join(sorted(allowed_ordering))
                            + "."
                        )
                    }
                )
            queryset = queryset.order_by(ordering)

        return queryset

    @transaction.atomic
    def perform_create(self, serializer: SiteSerializer) -> None:
        try:
            ensure_site_can_be_created()
        except SiteLimitExceeded as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        serializer.save()

    def perform_destroy(self, instance: Site) -> None:
        instance.archive()

    @action(detail=False, methods=["get"], url_path="options")
    def site_options(self, request: Request) -> Response:
        """Réglages utiles à la page Sites, sans ouvrir la configuration."""
        config = get_app_settings()
        return Response(
            {
                "default_site_radius_m": config.default_site_radius_m,
                "max_sites": config.max_sites,
                "can_change_limit": bool(request.user.is_superuser),
            }
        )

    @action(detail=True, methods=["post"])
    def restore(self, request: Request, pk: str | None = None) -> Response:
        """Désarchive un site et le remet actif."""
        try:
            site = restore_site(self.get_object())
        except (SiteLimitExceeded, SiteNotArchived) as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(self.get_serializer(site).data)

    @action(detail=True, methods=["get", "delete"])
    def permanent(self, request: Request, pk: str | None = None) -> Response:
        """Suppression définitive ; ``GET`` annonce ce qui serait perdu."""
        site = self.get_object()
        if request.method == "DELETE":
            return Response(delete_site(site, user=request.user))
        return Response(site_history_counts(site))


class GeocodingSearchView(APIView):
    """Recherche explicite d'adresses, sans autocomplétion."""

    def post(self, request: Request) -> Response:
        serializer = GeocodingQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        query: str = serializer.validated_data["query"]

        try:
            results = search_addresses(query)
        except GeocodingRateLimited as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        except GeocodingUnavailable as exc:
            logger.warning("Géocodage indisponible : %s", exc)
            return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except GeocodingError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        payload: dict[str, Any] = {
            "results": [result.as_dict() for result in results],
        }
        return Response(payload)
