"""API de consultation des passages, aéronefs et statistiques."""

from __future__ import annotations

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Prefetch, Q
from django.utils import timezone as dj_timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.sites.models import Site
from apps.tracking import statistics, tracks
from apps.tracking.models import Aircraft, Passage, Position
from apps.tracking.serializers import (
    AircraftSerializer,
    OpenPassageSerializer,
    PassageDetailSerializer,
    PassageSerializer,
    PositionSerializer,
    ProfileQuerySerializer,
    TimelineQuerySerializer,
    TracksQuerySerializer,
)


class PassageViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste et détail des passages."""

    serializer_class = PassageSerializer

    def get_queryset(self):
        queryset = Passage.objects.select_related("site", "aircraft").all()

        site = self.request.query_params.get("site")
        if site:
            queryset = queryset.filter(site_id=site)

        icao24 = self.request.query_params.get("icao24")
        if icao24:
            queryset = queryset.filter(aircraft__icao24__iexact=icao24)

        callsign = self.request.query_params.get("callsign")
        if callsign:
            queryset = queryset.filter(aircraft__callsign__icontains=callsign)

        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param.upper())
            if status_param.upper() == Passage.STATUS_OPEN:
                queryset = queryset.prefetch_related(
                    Prefetch(
                        "positions",
                        queryset=Position.objects.order_by("-observed_at")[:1],
                        to_attr="latest_positions",
                    )
                )

        date_from = self.request.query_params.get("date_from")
        if date_from:
            queryset = queryset.filter(started_at__date__gte=date_from)

        date_to = self.request.query_params.get("date_to")
        if date_to:
            queryset = queryset.filter(started_at__date__lte=date_to)

        min_altitude = self.request.query_params.get("min_altitude")
        if min_altitude:
            queryset = queryset.filter(max_altitude_m__gte=float(min_altitude))

        max_altitude = self.request.query_params.get("max_altitude")
        if max_altitude:
            queryset = queryset.filter(min_altitude_m__lte=float(max_altitude))

        min_duration = self.request.query_params.get("min_duration")
        if min_duration:
            queryset = queryset.annotate(
                _duration=ExpressionWrapper(
                    F("ended_at") - F("started_at"), output_field=DurationField()
                )
            ).filter(ended_at__isnull=False, _duration__gte=timedelta(seconds=int(min_duration)))

        ordering = self.request.query_params.get("ordering", "-started_at")
        allowed = {
            "started_at",
            "-started_at",
            "ended_at",
            "-ended_at",
            "min_distance_m",
            "-min_distance_m",
        }
        if ordering in allowed:
            queryset = queryset.order_by(ordering)

        return queryset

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
        serializer = PassageSerializer(passages, many=True)
        return Response(serializer.data)


class SitePassagesView(APIView):
    """Passages d'un site."""

    def get(self, request: Request, site_id: int) -> Response:
        try:
            Site.objects.get(id=site_id)
        except Site.DoesNotExist:
            return Response({"detail": "Site introuvable."}, status=status.HTTP_404_NOT_FOUND)
        passages = Passage.objects.filter(site_id=site_id).select_related("site", "aircraft")
        serializer = PassageSerializer(passages, many=True)
        return Response(serializer.data)


class SiteStatisticsView(APIView):
    """Statistiques de base d'un site."""

    def get(self, request: Request, site_id: int) -> Response:
        try:
            site = Site.objects.get(id=site_id)
        except Site.DoesNotExist:
            return Response({"detail": "Site introuvable."}, status=status.HTTP_404_NOT_FOUND)

        passages = Passage.objects.filter(site=site)
        today = dj_timezone.now().date()
        aggregates = passages.aggregate(
            total=Count("id"),
            open_count=Count("id", filter=Q(status=Passage.STATUS_OPEN)),
            closed_count=Count("id", filter=Q(status=Passage.STATUS_CLOSED)),
            interrupted_count=Count("id", filter=Q(status=Passage.STATUS_INTERRUPTED)),
            today_count=Count("id", filter=Q(started_at__date=today)),
            avg_distance=Avg("min_distance_m"),
            avg_velocity=Avg("avg_velocity_mps"),
        )

        # Durée moyenne des passages clôturés.
        closed = passages.filter(ended_at__isnull=False)
        durations = [(p.ended_at - p.started_at).total_seconds() for p in closed if p.ended_at]
        avg_duration = sum(durations) / len(durations) if durations else None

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
