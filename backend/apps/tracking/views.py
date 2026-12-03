"""API de consultation des passages, aéronefs et statistiques."""

from __future__ import annotations

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone as dj_timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.sites.models import Site
from apps.tracking import statistics, tracks
from apps.tracking.models import Aircraft, Passage, Position
from apps.tracking.serializers import (
    AircraftDetailSerializer,
    AircraftSerializer,
    OpenPassageSerializer,
    PassageDetailSerializer,
    PassageFilterSerializer,
    PassageSerializer,
    PositionSerializer,
    ProfileQuerySerializer,
    StatisticsQuerySerializer,
    TimelineQuerySerializer,
    TracksQuerySerializer,
)


class PassageViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des passages."""

    serializer_class = PassageSerializer

    def get_queryset(self):
        queryset = Passage.objects.select_related("site", "aircraft").all()
        if self.action != "list":
            return queryset

        filters = PassageFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        params = filters.validated_data

        if "site" in params:
            queryset = queryset.filter(site_id=params["site"])
        if params.get("icao24"):
            queryset = queryset.filter(aircraft__icao24__iexact=params["icao24"])
        if params.get("callsign"):
            queryset = queryset.filter(callsign__icontains=params["callsign"])
        if "status" in params:
            queryset = queryset.filter(status=params["status"])
            if params["status"] == Passage.STATUS_OPEN:
                queryset = queryset.prefetch_related(
                    Prefetch(
                        "positions",
                        queryset=Position.objects.order_by("-observed_at")[:1],
                        to_attr="latest_positions",
                    )
                )
        if "date_from" in params:
            queryset = queryset.filter(started_at__date__gte=params["date_from"])
        if "date_to" in params:
            queryset = queryset.filter(started_at__date__lte=params["date_to"])
        if "hour" in params:
            queryset = queryset.filter(started_at__hour=params["hour"])
        if "min_altitude" in params:
            queryset = queryset.filter(max_altitude_m__gte=params["min_altitude"])
        if "max_altitude" in params:
            queryset = queryset.filter(min_altitude_m__lte=params["max_altitude"])
        if "min_duration" in params:
            queryset = queryset.annotate(
                _duration=ExpressionWrapper(
                    F("ended_at") - F("started_at"), output_field=DurationField()
                )
            ).filter(
                ended_at__isnull=False, _duration__gte=timedelta(seconds=params["min_duration"])
            )
        return queryset.order_by(params["ordering"])

    def get_serializer_class(self):
        if self.action == "retrieve":
            return PassageDetailSerializer
        if self.request.query_params.get("status", "").upper() == Passage.STATUS_OPEN:
            return OpenPassageSerializer
        return PassageSerializer

    @action(detail=True, methods=["get"], url_path="positions")
    def positions(self, request: Request, pk: str | None = None) -> Response:
        passage = self.get_object()
        positions = passage.positions.all()
        serializer = PositionSerializer(positions, many=True)
        return Response(serializer.data)


class AircraftViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des aéronefs."""

    queryset = Aircraft.objects.all()
    serializer_class = AircraftSerializer
    lookup_field = "icao24"

    def get_serializer_class(self):
        return AircraftDetailSerializer if self.action == "retrieve" else AircraftSerializer

    def get_queryset(self):
        queryset = Aircraft.objects.all()
        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(Q(icao24__icontains=search) | Q(callsign__icontains=search))
        return queryset.order_by("-updated_at")

    @action(detail=True, methods=["get"], url_path="passages")
    def passages(self, request: Request, icao24: str | None = None) -> Response:
        aircraft = self.get_object()
        passages = Passage.objects.filter(aircraft=aircraft).select_related("site", "aircraft")
        page = self.paginate_queryset(passages.order_by("-started_at"))
        return self.get_paginated_response(PassageSerializer(page, many=True).data)


class SitePassagesView(generics.ListAPIView):
    """Passages d'un site, paginés, du plus récent au plus ancien."""

    serializer_class = PassageSerializer

    def get_queryset(self):
        site = get_object_or_404(Site, id=self.kwargs["site_id"])
        return (
            Passage.objects.filter(site=site)
            .select_related("site", "aircraft")
            .order_by("-started_at")
        )


class SiteStatisticsView(APIView):
    """Statistiques de base d'un site."""

    def get(self, request: Request, site_id: int) -> Response:
        try:
            site = Site.objects.get(id=site_id)
        except Site.DoesNotExist:
            return Response({"detail": "Site introuvable."}, status=status.HTTP_404_NOT_FOUND)

        passages = Passage.objects.filter(site=site)
        # Jour local (TIME_ZONE), comme la conversion faite par le filtre __date.
        today = dj_timezone.localdate()
        aggregates = passages.aggregate(
            total=Count("id"),
            open_count=Count("id", filter=Q(status=Passage.STATUS_OPEN)),
            closed_count=Count("id", filter=Q(status=Passage.STATUS_CLOSED)),
            interrupted_count=Count("id", filter=Q(status=Passage.STATUS_INTERRUPTED)),
            today_count=Count("id", filter=Q(started_at__date=today)),
            avg_distance=Avg("min_distance_m"),
            avg_velocity=Avg("avg_velocity_mps"),
        )

        # Durée moyenne des passages terminés, calculée en base.
        average = passages.filter(ended_at__isnull=False).aggregate(
            duration=Avg(
                ExpressionWrapper(F("ended_at") - F("started_at"), output_field=DurationField())
            )
        )["duration"]
        avg_duration = average.total_seconds() if average is not None else None

        return Response(
            {
                "site_id": site.id,
                "site_name": site.name,
                "total_passages": aggregates["total"] or 0,
                "open_passages": aggregates["open_count"] or 0,
                "closed_passages": aggregates["closed_count"] or 0,
                "interrupted_passages": aggregates["interrupted_count"] or 0,
                "today_passages": aggregates["today_count"] or 0,
                "average_min_distance_m": aggregates["avg_distance"],
                "average_velocity_mps": aggregates["avg_velocity"],
                "average_duration_seconds": avg_duration,
            }
        )


class TimelineStatisticsView(APIView):
    """Nombre de passages par tranche de temps et par catégorie d'aéronef."""

    def get(self, request: Request) -> Response:
        serializer = TimelineQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        granularity = statistics.Granularity(serializer.validated_data["granularity"])
        return Response(statistics.build_timeline(serializer.to_query(), granularity))


class ProfileStatisticsView(APIView):
    """Nombre moyen de passages par heure, jour de la semaine ou mois."""

    def get(self, request: Request) -> Response:
        serializer = ProfileQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        period = statistics.ProfilePeriod(serializer.validated_data["period"])
        return Response(statistics.build_profile(serializer.to_query(), period))


class HeatmapStatisticsView(APIView):
    """Passages moyens par jour de semaine et heure de la journée."""

    def get(self, request: Request) -> Response:
        serializer = StatisticsQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return Response(statistics.build_heatmap(serializer.to_query()))


class SiteTracksView(APIView):
    """Trajectoires des passages d'un site sur une période (une année au plus)."""

    def get(self, request: Request, site_id: int) -> Response:
        try:
            site = Site.objects.get(id=site_id)
        except Site.DoesNotExist:
            return Response({"detail": "Site introuvable."}, status=status.HTTP_404_NOT_FOUND)
        serializer = TracksQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        query = tracks.TrackQuery(
            site=site,
            date_from=serializer.validated_data["date_from"],
            date_to=serializer.validated_data["date_to"],
        )
        return Response(tracks.build_site_tracks(query))
