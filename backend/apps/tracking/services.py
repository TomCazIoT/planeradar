"""Application du moteur de détection à la base de données."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from django.contrib.gis.geos import Point
from django.utils import timezone as dj_timezone

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.tracking.engine import (
    DetectionConfig,
    LastObservation,
    OpenPassage,
    evaluate_observation,
)
from apps.tracking.models import Aircraft, AircraftLastState, AircraftMetadata, Passage, Position


def _to_last_observation(model: AircraftLastState | None, icao24: str) -> LastObservation | None:
    if model is None:
        return None
    position = None
    if model.last_position is not None:
        position = type("GeoPoint", (), {})()  # placeholder replaced below
    from apps.tracking.engine import GeoPoint

    position = None
    if model.last_position is not None:
        position = GeoPoint(latitude=model.last_position.y, longitude=model.last_position.x)
    observed_at = model.last_position_time or model.last_seen
    return LastObservation(
        icao24=icao24,
        position=position,
        observed_at=observed_at,
        state=model.state or "UNKNOWN",
        last_state_at=observed_at,
    )


def _to_open_passage(model: Passage) -> OpenPassage:
    avg = model.avg_velocity_mps
    count = model.position_count or 0
    velocity_sum = (avg or 0.0) * count
    return OpenPassage(
        id=model.id,
        started_at=model.started_at,
        entry_estimated=model.entry_time_estimated,
        min_distance_m=model.min_distance_m,
        min_altitude_m=model.min_altitude_m,
        max_altitude_m=model.max_altitude_m,
        velocity_sum=velocity_sum,
        velocity_count=count,
        entry_heading=model.entry_heading,
        exit_heading=model.exit_heading,
        position_count=count,
        last_position_time=None,
    )


def _store_positions(passage: Passage, positions: list) -> None:
    for record in positions:
        Position.objects.create(
            passage=passage,
            position=Point(record.longitude, record.latitude, srid=4326),
            observed_at=record.observed_at,
            altitude_baro_m=record.altitude_baro_m,
            altitude_geo_m=record.altitude_geo_m,
            velocity_mps=record.velocity_mps,
            heading_deg=record.heading_deg,
            vertical_rate_mps=record.vertical_rate_mps,
            source_timestamp=record.source_timestamp,
            is_interpolated=record.is_interpolated,
        )


def _apply_passage_stats(passage: Passage, action) -> None:
    if action.min_distance_m is not None:
        passage.min_distance_m = action.min_distance_m
    if action.min_altitude_m is not None:
        passage.min_altitude_m = action.min_altitude_m
    if action.max_altitude_m is not None:
        passage.max_altitude_m = action.max_altitude_m
    if action.avg_velocity_mps is not None:
        passage.avg_velocity_mps = action.avg_velocity_mps
    if action.entry_heading is not None:
        passage.entry_heading = action.entry_heading
    if action.exit_heading is not None:
        passage.exit_heading = action.exit_heading
    if action.position_count is not None:
        passage.position_count = (passage.position_count or 0) + len(action.positions_to_store)
    else:
        passage.position_count = (passage.position_count or 0) + len(action.positions_to_store)


def process_observation(
    *,
    site: Site,
    state: AircraftState,
    config: DetectionConfig | None = None,
) -> None:
    """Traite une observation pour un site et met à jour la base."""
    config = config or DetectionConfig()
    aircraft, _ = Aircraft.objects.get_or_create(
        icao24=state.icao24,
        defaults={"callsign": state.callsign or ""},
    )
    if state.callsign and aircraft.callsign != state.callsign:
        aircraft.callsign = state.callsign
        aircraft.save(update_fields=["callsign", "updated_at"])

    if not aircraft.model:
        metadata = AircraftMetadata.objects.filter(icao24=state.icao24.lower()).first()
        if metadata is not None:
            update_fields = []
            if metadata.registration and aircraft.registration != metadata.registration:
                aircraft.registration = metadata.registration
                update_fields.append("registration")
            if metadata.model and aircraft.model != metadata.model:
                aircraft.model = metadata.model
                update_fields.append("model")
            if metadata.aircraft_type and aircraft.aircraft_type != metadata.aircraft_type:
                aircraft.aircraft_type = metadata.aircraft_type
                update_fields.append("aircraft_type")
            if update_fields:
                update_fields.append("updated_at")
                aircraft.save(update_fields=update_fields)

    previous_model = AircraftLastState.objects.filter(icao24=state.icao24).first()
    open_passage_model = Passage.objects.filter(
        site=site, aircraft=aircraft, ended_at__isnull=True
    ).first()

    previous = _to_last_observation(previous_model, state.icao24)
    open_passage = _to_open_passage(open_passage_model) if open_passage_model else None

    outcome = evaluate_observation(
        site_id=site.id,
        site_latitude=site.location.y,
        site_longitude=site.location.x,
        radius_m=site.radius_m,
        config=config,
        current=state,
        previous=previous,
        open_passage=open_passage,
    )

    for action in outcome.actions:
        if action.kind == "open":
            passage = Passage.objects.create(
                site=site,
                aircraft=aircraft,
                started_at=action.started_at or dj_timezone.now(),
                status=Passage.STATUS_OPEN,
                entry_time_estimated=action.entry_estimated,
                entry_heading=action.entry_heading,
                position_count=0,
            )
            _store_positions(passage, action.positions_to_store)
            _apply_passage_stats(passage, action)
            passage.save()

        elif action.kind in ("close", "interrupt"):
            if action.passage_id is None:
                continue
            passage = Passage.objects.get(id=action.passage_id)
            passage.ended_at = action.ended_at
            passage.status = (
                Passage.STATUS_CLOSED if action.kind == "close" else Passage.STATUS_INTERRUPTED
            )
            passage.exit_time_estimated = action.exit_estimated
            _apply_passage_stats(passage, action)
            _store_positions(passage, action.positions_to_store)
            passage.save()

        elif action.kind == "update":
            if action.passage_id is None:
                continue
            passage = Passage.objects.get(id=action.passage_id)
            _apply_passage_stats(passage, action)
            _store_positions(passage, action.positions_to_store)
            passage.save()

    now = state.time_position or state.last_contact or dj_timezone.now()
    last_position = None
    if state.has_position():
        last_position = Point(state.longitude, state.latitude, srid=4326)  # type: ignore[arg-type]

    AircraftLastState.objects.update_or_create(
        icao24=state.icao24,
        defaults={
            "last_position": last_position
            if last_position is not None
            else (previous_model.last_position if previous_model else None),
            "last_seen": now,
            "last_position_time": state.time_position or state.last_contact,
            "state": outcome.new_state.state,
            "state_json": {
                "state": outcome.new_state.state,
                "observed_at": now.isoformat() if isinstance(now, datetime) else str(now),
            },
        },
    )


def process_collected(
    collected: Iterable[tuple[AircraftState, list[int]]],
    *,
    config: DetectionConfig | None = None,
) -> None:
    """Traite un lot d'observations collectées."""
    config = config or DetectionConfig()
    for state, site_ids in collected:
        for site_id in site_ids:
            try:
                site = Site.objects.get(id=site_id, is_active=True)
            except Site.DoesNotExist:
                continue
            process_observation(site=site, state=state, config=config)
