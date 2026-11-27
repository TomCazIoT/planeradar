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
    state = make_state(44.806, -0.59, ts + timedelta(seconds=60))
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


def evaluate(state, previous=None, open_passage=None):
    return evaluate_observation(
        site_id=1,
        site_latitude=44.806,
        site_longitude=-0.59,
        radius_m=1000.0,
        config=DetectionConfig(),
        current=state,
        previous=previous,
        open_passage=open_passage,
    )


T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def seen(lat, lon, ts=T0, state="OUTSIDE"):
    return LastObservation(
        icao24="3c6444", position=GeoPoint(lat, lon), observed_at=ts, state=state
    )


def test_duplicate_observation_is_ignored() -> None:
    outcome = evaluate(
        make_state(44.806, -0.59, T0),
        previous=seen(44.806, -0.59, state="INSIDE"),
        open_passage=OpenPassage(id=1, started_at=T0, last_position_time=T0),
    )

    assert outcome.actions == []


def test_return_after_long_gap_interrupts_then_opens() -> None:
    outcome = evaluate(
        make_state(44.806, -0.59, T0 + timedelta(hours=2)),
        previous=seen(44.806, -0.59, state="INSIDE"),
        open_passage=OpenPassage(id=1, started_at=T0, last_position_time=T0),
    )

    assert [action.kind for action in outcome.actions] == ["interrupt", "open"]
    assert outcome.actions[0].ended_at == T0
    assert outcome.actions[1].entry_estimated is False


def test_complete_crossing_between_observations() -> None:
    end = T0 + timedelta(seconds=60)

    outcome = evaluate(make_state(44.806, -0.56, end), previous=seen(44.806, -0.62))

    (action,) = outcome.actions
    assert action.kind == "traverse"
    assert T0 < action.started_at < action.ended_at < end
    assert action.entry_estimated and action.exit_estimated
    assert action.min_distance_m == pytest.approx(0.0, abs=1.0)
    assert all(record.is_interpolated for record in action.positions_to_store)


@pytest.mark.parametrize(
    ("latitude", "elapsed"),
    [(44.826, 60), (44.806, 600)],  # segment hors du cercle ; positions trop espacées
)
def test_no_crossing_is_invented(latitude: float, elapsed: int) -> None:
    outcome = evaluate(
        make_state(latitude, -0.56, T0 + timedelta(seconds=elapsed)),
        previous=seen(latitude, -0.62),
    )

    assert outcome.actions == []
