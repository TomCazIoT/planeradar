"""Moteur de détection des passages (logique pure, sans Django)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from apps.opensky.types import AircraftState


@dataclass
class DetectionConfig:
    """Paramètres techniques de détection."""

    exit_tolerance_m: float = 100.0
    max_gap_seconds: int = 300
    min_gap_for_interpolation_seconds: int = 1


@dataclass
class GeoPoint:
    latitude: float
    longitude: float


@dataclass
class LastObservation:
    """Dernière observation connue pour un couple site/aéronef."""

    icao24: str
    position: GeoPoint | None = None
    observed_at: datetime | None = None
    state: str = "UNKNOWN"  # OUTSIDE / INSIDE / UNKNOWN
    last_state_at: datetime | None = None


@dataclass
class OpenPassage:
    """Passage actuellement ouvert, version légère pour le moteur."""

    id: int | None
    started_at: datetime
    entry_estimated: bool = False
    min_distance_m: float | None = None
    min_altitude_m: float | None = None
    max_altitude_m: float | None = None
    velocity_sum: float = 0.0
    velocity_count: int = 0
    entry_heading: float | None = None
    exit_heading: float | None = None
    position_count: int = 0
    last_position_time: datetime | None = None


@dataclass
class PositionRecord:
    """Position à persister."""

    latitude: float
    longitude: float
    observed_at: datetime
    altitude_baro_m: float | None = None
    altitude_geo_m: float | None = None
    velocity_mps: float | None = None
    heading_deg: float | None = None
    vertical_rate_mps: float | None = None
    source_timestamp: datetime | None = None
    is_interpolated: bool = False


@dataclass
class PassageAction:
    """Action demandée par le moteur à la couche de persistance."""

    kind: str  # "open", "close", "interrupt", "update", "traverse"
    passage_id: int | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    entry_estimated: bool = False
    exit_estimated: bool = False
    status: str | None = None
    min_distance_m: float | None = None
    min_altitude_m: float | None = None
    max_altitude_m: float | None = None
    avg_velocity_mps: float | None = None
    entry_heading: float | None = None
    exit_heading: float | None = None
    position_count: int | None = None
    positions_to_store: list[PositionRecord] = field(default_factory=list)


@dataclass
class DetectionOutcome:
    """Résultat de l'évaluation d'une observation."""

    new_state: LastObservation
    actions: list[PassageAction] = field(default_factory=list)
    should_store_current_position: bool = False


def haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance horizontale en mètres (formule de Haversine)."""
    radius_earth = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2.0) ** 2
    return 2.0 * radius_earth * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _interpolate_point(previous: GeoPoint, current: GeoPoint, fraction: float) -> GeoPoint:
    return GeoPoint(
        latitude=previous.latitude + (current.latitude - previous.latitude) * fraction,
        longitude=previous.longitude + (current.longitude - previous.longitude) * fraction,
    )


def _crossing_fraction(
    previous: GeoPoint,
    current: GeoPoint,
    center_lat: float,
    center_lon: float,
    threshold_m: float,
    steps: int = 24,
) -> float | None:
    """Fraction (0..1) où la distance au centre atteint threshold_m."""
    d_prev = haversine_distance_m(previous.latitude, previous.longitude, center_lat, center_lon)
    d_curr = haversine_distance_m(current.latitude, current.longitude, center_lat, center_lon)

    if (d_prev - threshold_m) * (d_curr - threshold_m) > 0:
        return None  # pas de croisement

    lo, hi = 0.0, 1.0
    for _ in range(steps):
        mid = (lo + hi) / 2.0
        point = _interpolate_point(previous, current, mid)
        d_mid = haversine_distance_m(point.latitude, point.longitude, center_lat, center_lon)
        if (d_prev - threshold_m) * (d_mid - threshold_m) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2.0


def _segment_circle_crossing(
    previous: GeoPoint,
    current: GeoPoint,
    center_lat: float,
    center_lon: float,
    radius_m: float,
) -> tuple[float, float, float] | None:
    """Fractions d'entrée et de sortie du segment dans le cercle, et distance minimale (m).

    Projection plane locale autour du site, suffisante à l'échelle d'un rayon.
    """
    metres_per_deg = 6_371_000.0 * math.pi / 180.0
    cos_lat = math.cos(math.radians(center_lat))
    x0 = (previous.longitude - center_lon) * metres_per_deg * cos_lat
    y0 = (previous.latitude - center_lat) * metres_per_deg
    dx = (current.longitude - previous.longitude) * metres_per_deg * cos_lat
    dy = (current.latitude - previous.latitude) * metres_per_deg
    a = dx * dx + dy * dy
    if a == 0:
        return None
    b = 2.0 * (x0 * dx + y0 * dy)
    discriminant = b * b - 4.0 * a * (x0 * x0 + y0 * y0 - radius_m**2)
    if discriminant <= 0:
        return None
    entry = (-b - math.sqrt(discriminant)) / (2.0 * a)
    leave = (-b + math.sqrt(discriminant)) / (2.0 * a)
    if not (0.0 <= entry < leave <= 1.0):
        return None
    closest = -b / (2.0 * a)
    return entry, leave, math.hypot(x0 + closest * dx, y0 + closest * dy)


def _traversal_action(
    previous: GeoPoint,
    current: GeoPoint,
    previous_time: datetime,
    now: datetime,
    site_latitude: float,
    site_longitude: float,
    radius_m: float,
    exit_radius_m: float,
) -> PassageAction | None:
    """Passage complet entre deux observations hors du rayon : tout y est estimé."""
    crossing = _segment_circle_crossing(previous, current, site_latitude, site_longitude, radius_m)
    if crossing is None:
        return None
    entry, leave, min_distance = crossing
    wide = _segment_circle_crossing(previous, current, site_latitude, site_longitude, exit_radius_m)
    if wide is not None:
        leave = wide[1]

    duration = now - previous_time
    records = []
    for fraction in (entry, leave):
        point = _interpolate_point(previous, current, fraction)
        records.append(
            PositionRecord(
                latitude=point.latitude,
                longitude=point.longitude,
                observed_at=previous_time + duration * fraction,
                is_interpolated=True,
            )
        )
    return PassageAction(
        kind="traverse",
        started_at=records[0].observed_at,
        ended_at=records[1].observed_at,
        entry_estimated=True,
        exit_estimated=True,
        status="CLOSED",
        min_distance_m=min_distance,
        positions_to_store=records,
    )


def _update_passage_stats(passage: OpenPassage, state: AircraftState, distance_m: float) -> None:
    passage.position_count += 1
    passage.last_position_time = (
        state.time_position or state.last_contact or passage.last_position_time
    )
    if passage.min_distance_m is None or distance_m < passage.min_distance_m:
        passage.min_distance_m = distance_m
    altitude = state.baro_altitude if state.baro_altitude is not None else state.geo_altitude
    if altitude is not None:
        if passage.min_altitude_m is None or altitude < passage.min_altitude_m:
            passage.min_altitude_m = altitude
        if passage.max_altitude_m is None or altitude > passage.max_altitude_m:
            passage.max_altitude_m = altitude
    if state.velocity is not None:
        passage.velocity_sum += state.velocity
        passage.velocity_count += 1
    if True:
        passage.exit_heading = state.true_track


def _avg_velocity(passage: OpenPassage) -> float | None:
    if passage.velocity_count == 0:
        return None
    return passage.velocity_sum / passage.velocity_count


def evaluate_observation(
    *,
    site_id: int,
    site_latitude: float,
    site_longitude: float,
    radius_m: float,
    config: DetectionConfig,
    current: AircraftState,
    previous: LastObservation | None,
    open_passage: OpenPassage | None,
) -> DetectionOutcome:
    """Évalue une observation et renvoie les actions à effectuer."""
    exit_radius_m = radius_m + config.exit_tolerance_m
    now = current.time_position or current.last_contact
    if now is None:
        now = datetime.now(UTC)

    actions: list[PassageAction] = []

    # Pas de position exploitable : on ne crée rien, état inconnu si déjà connu.
    if not current.has_position():
        new_state = LastObservation(
            icao24=current.icao24,
            position=previous.position if previous else None,
            observed_at=now,
            state=previous.state if previous else "UNKNOWN",
            last_state_at=previous.last_state_at if previous else None,
        )
        return DetectionOutcome(new_state=new_state, actions=actions)

    current_point = GeoPoint(latitude=current.latitude, longitude=current.longitude)  # type: ignore[arg-type]
    distance_now = haversine_distance_m(
        current.latitude,
        current.longitude,
        site_latitude,
        site_longitude,  # type: ignore[arg-type]
    )
    currently_inside = distance_now <= radius_m
    currently_outside_exit = distance_now > exit_radius_m

    # Observation déjà traitée ou plus ancienne : le traitement reste idempotent.
    known_times = [
        value
        for value in (
            previous.observed_at if previous else None,
            open_passage.last_position_time if open_passage else None,
        )
        if value is not None
    ]
    if known_times and now <= max(known_times):
        unchanged = previous or LastObservation(icao24=current.icao24)
        return DetectionOutcome(new_state=unchanged, actions=actions)

    # Passage ouvert resté trop longtemps sans nouvelles : on l'interrompt à la
    # dernière observation, puis l'observation courante est traitée comme neuve.
    if open_passage is not None and known_times:
        last_seen = open_passage.last_position_time or max(known_times)
        if (now - last_seen).total_seconds() > config.max_gap_seconds:
            actions.append(
                PassageAction(
                    kind="interrupt",
                    passage_id=open_passage.id,
                    ended_at=last_seen,
                    status="INTERRUPTED",
                )
            )
            open_passage = None
            previous = None

    # État précédent
    prev_state = previous.state if previous else "UNKNOWN"
    prev_point = previous.position if previous else None
    prev_time = previous.observed_at if previous else None
    gap_seconds = None
    if prev_time is not None:
        gap_seconds = (now - prev_time).total_seconds()

    too_old = gap_seconds is None or gap_seconds > config.max_gap_seconds

    # Mise à jour d'un passage ouvert
    if open_passage is not None:
        # Position dans la bande d'hystérésis ou à l'intérieur : on maintient.
        if not currently_outside_exit:
            _update_passage_stats(open_passage, current, distance_now)
            if open_passage.entry_heading is None:
                open_passage.entry_heading = current.true_track
            # action de mise à jour
            actions.append(
                PassageAction(
                    kind="update",
                    passage_id=open_passage.id,
                    min_distance_m=open_passage.min_distance_m,
                    min_altitude_m=open_passage.min_altitude_m,
                    max_altitude_m=open_passage.max_altitude_m,
                    avg_velocity_mps=_avg_velocity(open_passage),
                    entry_heading=open_passage.entry_heading,
                    exit_heading=current.true_track,
                    position_count=open_passage.position_count,
                    positions_to_store=[
                        PositionRecord(
                            latitude=current.latitude,  # type: ignore[arg-type]
                            longitude=current.longitude,  # type: ignore[arg-type]
                            observed_at=now,
                            altitude_baro_m=current.baro_altitude,
                            altitude_geo_m=current.geo_altitude,
                            velocity_mps=current.velocity,
                            heading_deg=current.true_track,
                            vertical_rate_mps=current.vertical_rate,
                            source_timestamp=current.time_position or current.last_contact,
                            is_interpolated=False,
                        )
                    ],
                )
            )
            new_state = LastObservation(
                icao24=current.icao24,
                position=current_point,
                observed_at=now,
                state="INSIDE",
                last_state_at=now,
            )
            return DetectionOutcome(
                new_state=new_state, actions=actions, should_store_current_position=True
            )

        # Sortie au-delà du seuil d'hystérésis : clôture.
        exit_estimated = False
        ended_at = now
        if prev_point is not None and not too_old and prev_state == "INSIDE":
            fraction = _crossing_fraction(
                prev_point, current_point, site_latitude, site_longitude, exit_radius_m
            )
            if (
                fraction is not None
                and gap_seconds
                and gap_seconds >= config.min_gap_for_interpolation_seconds
            ):
                ended_at = prev_time + timedelta(seconds=gap_seconds * fraction)  # type: ignore[operator]
                exit_estimated = True
        actions.append(
            PassageAction(
                kind="close",
                passage_id=open_passage.id,
                ended_at=ended_at,
                exit_estimated=exit_estimated,
                status="CLOSED",
                min_distance_m=open_passage.min_distance_m,
                min_altitude_m=open_passage.min_altitude_m,
                max_altitude_m=open_passage.max_altitude_m,
                avg_velocity_mps=_avg_velocity(open_passage),
                entry_heading=open_passage.entry_heading,
                exit_heading=current.true_track,
                position_count=open_passage.position_count,
                positions_to_store=[
                    PositionRecord(
                        latitude=current.latitude,  # type: ignore[arg-type]
                        longitude=current.longitude,  # type: ignore[arg-type]
                        observed_at=now,
                        altitude_baro_m=current.baro_altitude,
                        altitude_geo_m=current.geo_altitude,
                        velocity_mps=current.velocity,
                        heading_deg=current.true_track,
                        vertical_rate_mps=current.vertical_rate,
                        source_timestamp=current.time_position or current.last_contact,
                        is_interpolated=False,
                    )
                ],
            )
        )
        new_state = LastObservation(
            icao24=current.icao24,
            position=current_point,
            observed_at=now,
            state="OUTSIDE",
            last_state_at=now,
        )
        return DetectionOutcome(
            new_state=new_state, actions=actions, should_store_current_position=True
        )

    # Pas de passage ouvert.
    if currently_inside:
        # Ouverture, avec interpolation éventuelle de l'entrée.
        entry_estimated = False
        started_at = now
        if prev_point is not None and not too_old and prev_state != "INSIDE":
            fraction = _crossing_fraction(
                prev_point, current_point, site_latitude, site_longitude, radius_m
            )
            if (
                fraction is not None
                and gap_seconds
                and gap_seconds >= config.min_gap_for_interpolation_seconds
            ):
                started_at = prev_time + timedelta(seconds=gap_seconds * fraction)  # type: ignore[operator]
                entry_estimated = True
        # Si déjà à l'intérieur précédemment mais pas de passage ouvert (incohérence),
        # on ouvre quand même au temps courant.
        if prev_state == "INSIDE":
            started_at = now
            entry_estimated = False

        new_passage = OpenPassage(
            id=None,
            started_at=started_at,
            entry_estimated=entry_estimated,
            entry_heading=current.true_track,
        )
        _update_passage_stats(new_passage, current, distance_now)
        actions.append(
            PassageAction(
                kind="open",
                started_at=started_at,
                entry_estimated=entry_estimated,
                min_distance_m=new_passage.min_distance_m,
                min_altitude_m=new_passage.min_altitude_m,
                max_altitude_m=new_passage.max_altitude_m,
                avg_velocity_mps=_avg_velocity(new_passage),
                entry_heading=new_passage.entry_heading,
                exit_heading=current.true_track,
                position_count=new_passage.position_count,
                positions_to_store=[
                    PositionRecord(
                        latitude=current.latitude,  # type: ignore[arg-type]
                        longitude=current.longitude,  # type: ignore[arg-type]
                        observed_at=now,
                        altitude_baro_m=current.baro_altitude,
                        altitude_geo_m=current.geo_altitude,
                        velocity_mps=current.velocity,
                        heading_deg=current.true_track,
                        vertical_rate_mps=current.vertical_rate,
                        source_timestamp=current.time_position or current.last_contact,
                        is_interpolated=False,
                    )
                ],
            )
        )
        new_state = LastObservation(
            icao24=current.icao24,
            position=current_point,
            observed_at=now,
            state="INSIDE",
            last_state_at=now,
        )
        return DetectionOutcome(
            new_state=new_state, actions=actions, should_store_current_position=True
        )

    # En dehors et pas de passage ouvert : le segment a pu traverser le cercle.
    if prev_point is not None and prev_time is not None and not too_old and prev_state != "INSIDE":
        traversal = _traversal_action(
            prev_point,
            current_point,
            prev_time,
            now,
            site_latitude,
            site_longitude,
            radius_m,
            exit_radius_m,
        )
        if traversal is not None:
            actions.append(traversal)
    new_state = LastObservation(
        icao24=current.icao24,
        position=current_point,
        observed_at=now,
        state="OUTSIDE",
        last_state_at=now,
    )
    return DetectionOutcome(
        new_state=new_state, actions=actions, should_store_current_position=False
    )
