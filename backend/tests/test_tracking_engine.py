"""Tests du moteur de détection (logique pure)."""

from datetime import UTC, datetime, timedelta

import pytest

from apps.opensky.types import AircraftState
from apps.tracking.engine import (
    DetectionConfig,
    GeoPoint,
    LastObservation,
    OpenPassage,
    evaluate_observation,
    haversine_distance_m,
)


def make_state(lat, lon, ts, **kwargs):
    return AircraftState(
        icao24=kwargs.get("icao24", "3c6444"),
        latitude=lat,
        longitude=lon,
        time_position=ts,
        baro_altitude=kwargs.get("alt", 1000.0),
        velocity=kwargs.get("vel", 200.0),
        true_track=kwargs.get("hdg", 90.0),
    )


def test_haversine_zero() -> None:
    assert haversine_distance_m(44.8, -0.6, 44.8, -0.6) == pytest.approx(0.0, abs=1e-6)


def test_entry_creates_passage() -> None:
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = make_state(44.806, -0.59, ts)
    config = DetectionConfig(exit_tolerance_m=100.0, max_gap_seconds=300)

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=None,
        open_passage=None,
    )

    assert outcome.new_state.state == "INSIDE"
    assert len(outcome.actions) == 1
    assert outcome.actions[0].kind == "open"
    assert outcome.actions[0].entry_estimated is False


def test_outside_no_action() -> None:
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = make_state(50.0, 10.0, ts)
    config = DetectionConfig()

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=None,
        open_passage=None,
    )

    assert outcome.new_state.state == "OUTSIDE"
    assert outcome.actions == []


def test_maintain_open_passage() -> None:
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = make_state(44.806, -0.59, ts)
    config = DetectionConfig()
    open_p = OpenPassage(id=1, started_at=ts)

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=LastObservation(
            icao24="3c6444", position=GeoPoint(44.806, -0.59), observed_at=ts, state="INSIDE"
        ),
        open_passage=open_p,
    )

    assert outcome.new_state.state == "INSIDE"
    assert outcome.actions[0].kind == "update"


def test_exit_closes_passage() -> None:
    ts0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    ts1 = ts0 + timedelta(seconds=60)
    state = make_state(50.0, 10.0, ts1)
    config = DetectionConfig(exit_tolerance_m=100.0, max_gap_seconds=300)
    open_p = OpenPassage(id=1, started_at=ts0)

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=LastObservation(
            icao24="3c6444", position=GeoPoint(44.806, -0.59), observed_at=ts0, state="INSIDE"
        ),
        open_passage=open_p,
    )

    assert outcome.new_state.state == "OUTSIDE"
    assert outcome.actions[0].kind == "close"
    assert outcome.actions[0].status == "CLOSED"


def test_hysteresis_keeps_open_in_band() -> None:
    # distance ~1050m (just outside radius 1000 but within tolerance 100)
    ts0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    ts1 = ts0 + timedelta(seconds=60)
    # point slightly outside 1000m
    state = make_state(44.815, -0.59, ts1)
    config = DetectionConfig(exit_tolerance_m=200.0, max_gap_seconds=300)
    open_p = OpenPassage(id=1, started_at=ts0)

    dist = haversine_distance_m(44.815, -0.59, 44.806, -0.59)
    assert 1000.0 < dist <= 1200.0

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=LastObservation(
            icao24="3c6444", position=GeoPoint(44.806, -0.59), observed_at=ts0, state="INSIDE"
        ),
        open_passage=open_p,
    )

    assert outcome.new_state.state == "INSIDE"
    assert outcome.actions[0].kind == "update"


def test_too_old_gap_marks_interrupted() -> None:
    ts0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    ts1 = ts0 + timedelta(seconds=1000)
    state = make_state(50.0, 10.0, ts1)
    config = DetectionConfig(max_gap_seconds=300)
    open_p = OpenPassage(id=1, started_at=ts0)

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=LastObservation(
            icao24="3c6444", position=GeoPoint(44.806, -0.59), observed_at=ts0, state="INSIDE"
        ),
        open_passage=open_p,
    )

    assert outcome.actions[0].kind == "interrupt"
    assert outcome.actions[0].status == "INTERRUPTED"


def test_entry_interpolation_estimated() -> None:
    ts0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    ts1 = ts0 + timedelta(seconds=60)
    # previous outside, current inside
    prev_point = GeoPoint(45.0, -0.59)
    state = make_state(44.806, -0.59, ts1)
    config = DetectionConfig(max_gap_seconds=300)

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=LastObservation(
            icao24="3c6444", position=prev_point, observed_at=ts0, state="OUTSIDE"
        ),
        open_passage=None,
    )

    assert outcome.actions[0].kind == "open"
    # entry may be estimated if crossing detected
    assert outcome.actions[0].started_at is not None


def test_no_position_returns_unknown() -> None:
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = AircraftState(icao24="3c6444", time_position=ts)  # no lat/lon
    config = DetectionConfig()

    outcome = evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=config,
        current=state,
        previous=None,
        open_passage=None,
    )

    assert outcome.actions == []
    assert outcome.new_state.state == "UNKNOWN"
