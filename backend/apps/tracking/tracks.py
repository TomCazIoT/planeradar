"""Trajectoires des aéronefs autour des sites.

La collecte interroge une zone plus large que le rayon de chaque site (marge
``COLLECTION_MARGIN_M``). Les positions reçues dans ``rayon + marge`` sont
conservées comme ``TrackPoint`` pour dessiner la trajectoire complète d'un
passage, et pas seulement sa traversée du rayon.

Rattachement d'un point à un passage (même site, même aéronef) :

- vers l'avant : un point suit le dernier passage commencé avant lui, tant que
  ce passage est ouvert ou que l'écart avec le point précédent du passage (ou sa
  fin) ne dépasse pas ``max_gap_seconds`` ;
- vers l'arrière : à son ouverture, un passage récupère les points non
  rattachés qui le précèdent, en remontant tant que deux points consécutifs
  sont séparés d'au plus ``max_gap_seconds``.

Un point appartient au premier passage qui le réclame. Les points jamais
rattachés (aéronef passé près du site sans y entrer) sont purgés après
``UNLINKED_RETENTION``.

La fréquence des points dépend de l'intervalle de collecte : avec une collecte
par minute, un jet ne laisse que quelques points dans la zone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.gis.geos import Point
from django.db.models import Max, Prefetch

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.system.app_settings import get_app_settings
from apps.tracking.aircraft_metadata import infer_classes
from apps.tracking.engine import haversine_distance_m
from apps.tracking.models import Aircraft, Passage, Position, TrackPoint
from apps.tracking.statistics import categories_payload, classify_aircraft

UNLINKED_RETENTION = timedelta(hours=1)
# Recherche des points antérieurs à une ouverture : borne de sécurité de la requête.
BACKWARD_LOOKUP = timedelta(hours=1)
# Une année au plus : au-delà, la réponse et le rendu deviennent trop lourds.
MAX_TRACK_PERIOD_DAYS = 366
MAX_TRACKS = 5000
# 5 décimales ≈ 1 m : précision bien supérieure à celle des positions reçues.
COORDINATE_DECIMALS = 5


# --- Enregistrement et rattachement ------------------------------------------------


def record_track_point(
    site: Site,
    aircraft: Aircraft,
    state: AircraftState,
    *,
    margin_m: float | None = None,
) -> TrackPoint | None:
    """Enregistre la position si elle est dans ``rayon + marge`` du site (idempotent)."""
    observed_at = state.time_position or state.last_contact
    if not state.has_position() or observed_at is None:
        return None
    if margin_m is None:
        margin_m = get_app_settings().collection_margin_m
    distance = haversine_distance_m(
        state.latitude,  # type: ignore[arg-type]
        state.longitude,  # type: ignore[arg-type]
        site.location.y,
        site.location.x,
    )
    if distance > site.radius_m + margin_m:
        return None
    point, _ = TrackPoint.objects.get_or_create(
        site=site,
        aircraft=aircraft,
        observed_at=observed_at,
        defaults={
            "position": Point(state.longitude, state.latitude, srid=4326),  # type: ignore[arg-type]
            "altitude_baro_m": state.baro_altitude,
            "altitude_geo_m": state.geo_altitude,
            "velocity_mps": state.velocity,
            "heading_deg": state.true_track,
        },
    )
    return point


def _last_linked_time(passage: Passage, before: datetime) -> datetime:
    """Dernier instant connu du passage avant ``before`` : point rattaché ou fin."""
    last_point = passage.track_points.filter(observed_at__lt=before).aggregate(
        last=Max("observed_at")
    )["last"]
    candidates = [value for value in (last_point, passage.ended_at, passage.started_at) if value]
    return max(candidates)


def _link_preceding_points(passage: Passage, max_gap: timedelta) -> int:
    """Rattache les points libres qui précèdent l'ouverture du passage, sans trou."""
    candidates = TrackPoint.objects.filter(
        site_id=passage.site_id,
        aircraft_id=passage.aircraft_id,
        passage__isnull=True,
        observed_at__lt=passage.started_at,
        observed_at__gte=passage.started_at - BACKWARD_LOOKUP,
    ).order_by("-observed_at")
    reference = passage.started_at
    linked: list[int] = []
    for point in candidates:
        if reference - point.observed_at > max_gap:
            break
        linked.append(point.id)
        reference = point.observed_at
    if linked:
        TrackPoint.objects.filter(id__in=linked).update(passage=passage)
    return len(linked)


def link_track_point(point: TrackPoint, *, max_gap_seconds: int) -> Passage | None:
    """Rattache ``point`` au passage qu'il prolonge, puis complète ce passage en amont."""
    if point.passage_id is not None:
        return point.passage
    passage = (
        Passage.objects.filter(
            site_id=point.site_id,
            aircraft_id=point.aircraft_id,
            started_at__lte=point.observed_at,
        )
        .order_by("-started_at")
        .first()
    )
    if passage is None:
        return None
    max_gap = timedelta(seconds=max_gap_seconds)
    # Passage clôturé : le point ne le prolonge que s'il suit sans trou.
    if (
        passage.ended_at is not None
        and point.observed_at - _last_linked_time(passage, point.observed_at) > max_gap
    ):
        return None
    point.passage = passage
    point.save(update_fields=["passage"])
    _link_preceding_points(passage, max_gap)
    return passage


def purge_unlinked_track_points(
    *, now: datetime, older_than: timedelta = UNLINKED_RETENTION
) -> int:
    """Supprime les points jamais rattachés à un passage. Renvoie leur nombre."""
    deleted, _ = TrackPoint.objects.filter(
        passage__isnull=True, observed_at__lt=now - older_than
    ).delete()
    return deleted


# --- Lecture -------------------------------------------------------------------------


@dataclass(frozen=True)
class TrackQuery:
    """Passages d'un site commencés entre deux jours locaux (bornes incluses)."""

    site: Site
    date_from: date
    date_to: date


def _merge_points(passage: Passage) -> list[dict[str, Any]]:
    """Points du passage et de ses abords, dans l'ordre, sans doublon d'observation."""
    by_time: dict[datetime, dict[str, Any]] = {}
    for point in passage.track_points.all():
        by_time[point.observed_at] = _point_payload(point.position, point.observed_at, False)
    for position in passage.positions.all():
        known = by_time.get(position.observed_at)
        # Une position du passage et un point de trajectoire pour la même
        # observation : une seule entrée, mesurée.
        if known is None or not position.is_interpolated:
            by_time[position.observed_at] = _point_payload(
                position.position, position.observed_at, position.is_interpolated
            )
    return [by_time[key] for key in sorted(by_time)]


def _point_payload(point: Point, observed_at: datetime, interpolated: bool) -> dict[str, Any]:
    return {
        "latitude": round(point.y, COORDINATE_DECIMALS),
        "longitude": round(point.x, COORDINATE_DECIMALS),
        "observed_at": observed_at.isoformat(),
        "interpolated": interpolated,
    }


def build_site_tracks(query: TrackQuery, *, limit: int = MAX_TRACKS) -> dict[str, Any]:
    """Trajectoires des passages d'un site sur une période."""
    tz = ZoneInfo(settings.TIME_ZONE)
    start = datetime.combine(query.date_from, time.min, tzinfo=tz)
    end = datetime.combine(query.date_to + timedelta(days=1), time.min, tzinfo=tz)
    passages = (
        Passage.objects.filter(site=query.site, started_at__gte=start, started_at__lt=end)
        .select_related("aircraft")
        .prefetch_related(
            Prefetch("track_points", queryset=TrackPoint.objects.order_by("observed_at")),
            Prefetch("positions", queryset=Position.objects.order_by("observed_at")),
        )
        .order_by("started_at")
    )
    total = passages.count()
    selected = list(passages[:limit])
    inferred = infer_classes(
        passage.aircraft.aircraft_type
        for passage in selected
        if not passage.aircraft.icao_aircraft_class
    )
    site = query.site
    return {
        "site": {
            "id": site.id,
            "name": site.name,
            "latitude": site.location.y,
            "longitude": site.location.x,
            "radius_m": site.radius_m,
        },
        "timezone": settings.TIME_ZONE,
        "categories": categories_payload(),
        "passage_count": total,
        "truncated": total > limit,
        "tracks": [
            {
                "passage_id": passage.id,
                "icao24": passage.aircraft.icao24,
                "callsign": passage.aircraft.callsign,
                "category": classify_aircraft(
                    passage.aircraft.icao_aircraft_class
                    or inferred.get(passage.aircraft.aircraft_type)
                ).value,
                "status": passage.status,
                "started_at": passage.started_at.isoformat(),
                "ended_at": passage.ended_at.isoformat() if passage.ended_at else None,
                "points": _merge_points(passage),
            }
            for passage in selected
        ],
    }


def purge_expired_trajectories(*, now: datetime, retention_days: int | None) -> dict[str, int]:
    """Supprime positions et points de trajectoire des passages terminés depuis plus de N jours.

    Les passages eux-mêmes (heures, statistiques) sont conservés. ``None`` :
    conservation illimitée.
    """
    if retention_days is None:
        return {"positions": 0, "track_points": 0}
    expired = Passage.objects.filter(ended_at__lt=now - timedelta(days=retention_days))
    positions, _ = Position.objects.filter(passage__in=expired).delete()
    track_points, _ = TrackPoint.objects.filter(passage__in=expired).delete()
    return {"positions": positions, "track_points": track_points}
