"""Application du moteur de détection à la base de données."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime

from django.contrib.gis.geos import Point
from django.db import transaction
from django.db.models import Max
from django.utils import timezone as dj_timezone

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.system.app_settings import get_app_settings
from apps.tracking.aircraft_metadata import apply_metadata
from apps.tracking.engine import (
    DetectionConfig,
    GeoPoint,
    LastObservation,
    OpenPassage,
    evaluate_observation,
)
from apps.tracking.models import Aircraft, AircraftLastState, AircraftMetadata, Passage, Position
from apps.tracking.tracks import link_track_point, record_track_point


def _to_last_observation(
    model: AircraftLastState | None, icao24: str, *, inside: bool
) -> LastObservation | None:
    """Dernière position connue, vue d'un site (``inside`` : passage ouvert sur ce site)."""
    if model is None or model.last_position is None:
        return None
    return LastObservation(
        icao24=icao24,
        position=GeoPoint(latitude=model.last_position.y, longitude=model.last_position.x),
        observed_at=model.last_position_time,
        state="INSIDE" if inside else "OUTSIDE",
        last_state_at=model.last_position_time,
    )


def _last_observed_at(passage: Passage) -> datetime | None:
    """Horodatage de la dernière position réellement observée d'un passage."""
    return passage.positions.filter(is_interpolated=False).aggregate(last=Max("observed_at"))[
        "last"
    ]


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
        last_position_time=_last_observed_at(model),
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


def _complete_callsign(passage: Passage, state: AircraftState) -> None:
    """Complète un indicatif manquant ; le premier reçu pendant le passage est gardé."""
    if not passage.callsign and state.callsign:
        passage.callsign = state.callsign


def process_observation(
    *,
    site: Site,
    state: AircraftState,
    config: DetectionConfig | None = None,
) -> None:
    """Traite une observation pour un site et met à jour la base."""
    process_aircraft(sites=[site], state=state, config=config)


@transaction.atomic
def process_aircraft(
    *,
    sites: Iterable[Site],
    state: AircraftState,
    config: DetectionConfig | None = None,
    track_margin_m: float | None = None,
) -> None:
    """Traite l'observation d'un aéronef pour tous les sites concernés.

    ``track_margin_m`` : distance au-delà du rayon où les positions sont gardées
    comme points de trajectoire (par défaut, celle des réglages).
    """
    config = config or DetectionConfig()
    Aircraft.objects.get_or_create(
        icao24=state.icao24,
        defaults={"callsign": state.callsign or ""},
    )
    # Verrou par aéronef : deux workers ne traitent pas le même en parallèle.
    aircraft = Aircraft.objects.select_for_update().get(icao24=state.icao24)
    if state.callsign and aircraft.callsign != state.callsign:
        aircraft.callsign = state.callsign
        aircraft.save(update_fields=["callsign", "updated_at"])

    if not aircraft.model:
        metadata = AircraftMetadata.objects.filter(icao24=state.icao24.lower()).first()
        if metadata is not None:
            update_fields = apply_metadata(aircraft, metadata)
            if update_fields:
                aircraft.save(update_fields=[*update_fields, "updated_at"])

    # Lu une seule fois : tous les sites comparent avec la même position précédente.
    previous_model = AircraftLastState.objects.filter(icao24=state.icao24).first()
    new_states = []
    for site in sites:
        new_states.append(_process_site(site, aircraft, state, previous_model, config))
        # Après la détection : un passage tout juste ouvert peut réclamer le point.
        point = record_track_point(site, aircraft, state, margin_m=track_margin_m)
        if point is not None:
            link_track_point(point, max_gap_seconds=config.max_gap_seconds)

    observed_at = state.time_position or state.last_contact
    if not state.has_position() or observed_at is None or not new_states:
        return
    if (
        previous_model is not None
        and previous_model.last_position_time is not None
        and observed_at <= previous_model.last_position_time
    ):
        return

    inside = "INSIDE" in new_states
    AircraftLastState.objects.update_or_create(
        icao24=state.icao24,
        defaults={
            "last_position": Point(state.longitude, state.latitude, srid=4326),  # type: ignore[arg-type]
            "last_seen": observed_at,
            "last_position_time": observed_at,
            "state": "INSIDE" if inside else "OUTSIDE",
            "state_json": {
                "state": "INSIDE" if inside else "OUTSIDE",
                "observed_at": observed_at.isoformat(),
            },
        },
    )


def _process_site(
    site: Site,
    aircraft: Aircraft,
    state: AircraftState,
    previous_model: AircraftLastState | None,
    config: DetectionConfig,
) -> str:
    """Applique le moteur à un couple site/aéronef et renvoie le nouvel état."""
    open_passage_model = (
        Passage.objects.select_for_update()
        .filter(site=site, aircraft=aircraft, ended_at__isnull=True)
        .first()
    )
    previous = _to_last_observation(
        previous_model, state.icao24, inside=open_passage_model is not None
    )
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
                callsign=state.callsign or "",
                started_at=action.started_at or dj_timezone.now(),
                status=Passage.STATUS_OPEN,
                entry_time_estimated=action.entry_estimated,
                entry_heading=action.entry_heading,
                position_count=0,
            )
            _store_positions(passage, action.positions_to_store)
            _apply_passage_stats(passage, action)
            passage.save()

        elif action.kind == "traverse":
            passage = Passage.objects.create(
                site=site,
                aircraft=aircraft,
                callsign=state.callsign or "",
                started_at=action.started_at,
                ended_at=action.ended_at,
                status=Passage.STATUS_CLOSED,
                entry_time_estimated=True,
                exit_time_estimated=True,
                min_distance_m=action.min_distance_m,
                position_count=0,  # aucune position reçue dans le rayon
            )
            _store_positions(passage, action.positions_to_store)

        elif action.kind in ("close", "interrupt"):
            if action.passage_id is None:
                continue
            passage = Passage.objects.get(id=action.passage_id)
            passage.ended_at = action.ended_at
            passage.status = (
                Passage.STATUS_CLOSED if action.kind == "close" else Passage.STATUS_INTERRUPTED
            )
            passage.exit_time_estimated = action.exit_estimated
            # Une interruption suit une perte de données : l'observation courante
            # peut appartenir à un autre vol.
            if action.kind == "close":
                _complete_callsign(passage, state)
            _apply_passage_stats(passage, action)
            _store_positions(passage, action.positions_to_store)
            passage.save()

        elif action.kind == "update":
            if action.passage_id is None:
                continue
            passage = Passage.objects.get(id=action.passage_id)
            _complete_callsign(passage, state)
            _apply_passage_stats(passage, action)
            _store_positions(passage, action.positions_to_store)
            passage.save()

    return outcome.new_state.state


def process_collected(
    collected: Iterable[tuple[AircraftState, list[int]]],
    *,
    config: DetectionConfig | None = None,
    track_margin_m: float | None = None,
) -> None:
    """Traite un lot d'observations collectées."""
    config = config or DetectionConfig()
    if track_margin_m is None:
        track_margin_m = get_app_settings().collection_margin_m
    # Un aéronef vu par plusieurs zones : garder l'état le plus récent pour tous ses sites.
    latest: dict[str, tuple[AircraftState, set[int]]] = {}
    oldest = datetime.min.replace(tzinfo=UTC)
    for state, site_ids in collected:
        known = latest.get(state.icao24)
        if known is None:
            latest[state.icao24] = (state, set(site_ids))
            continue
        newer = (state.time_position or oldest) > (known[0].time_position or oldest)
        latest[state.icao24] = (state if newer else known[0], known[1] | set(site_ids))

    for state, site_ids in latest.values():
        sites = list(Site.objects.filter(id__in=site_ids, is_active=True).order_by("id"))
        process_aircraft(sites=sites, state=state, config=config, track_margin_m=track_margin_m)


@transaction.atomic
def interrupt_stale_passages(
    observed_site_ids: Iterable[int],
    *,
    now: datetime,
    config: DetectionConfig | None = None,
) -> int:
    """Interrompt les passages ouverts dont on n'attend plus de nouvelles.

    ``observed_site_ids`` désigne les sites dont la collecte a réussi : une
    collecte en échec ne ferme jamais un passage. Les passages des sites qui ne
    sont plus surveillés sont interrompus. Aucune heure de sortie n'est
    inventée : la fin est celle de la dernière observation.
    """
    config = config or DetectionConfig()
    observed = set(observed_site_ids)
    interrupted = 0
    open_passages = Passage.objects.select_for_update(of=("self",)).filter(ended_at__isnull=True)
    for passage in open_passages.select_related("site"):
        monitored = passage.site.is_active and passage.site.archived_at is None
        last_seen = _last_observed_at(passage) or passage.started_at
        if monitored and (
            passage.site_id not in observed
            or (now - last_seen).total_seconds() <= config.max_gap_seconds
        ):
            continue
        passage.ended_at = max(last_seen, passage.started_at)
        passage.status = Passage.STATUS_INTERRUPTED
        passage.save(update_fields=["ended_at", "status", "updated_at"])
        interrupted += 1
    return interrupted
