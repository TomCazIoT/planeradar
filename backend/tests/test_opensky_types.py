"""Tests de normalisation des données OpenSky."""

from datetime import UTC, datetime

import pytest

from apps.opensky.errors import OpenSkyResponseError
from apps.opensky.types import (
    AircraftState,
    BoundingBox,
    bounding_box_for_site,
    normalize_state_vector,
    normalize_states_payload,
    unix_to_datetime,
)


def test_unix_to_datetime_converts_seconds() -> None:
    result = unix_to_datetime(1700000000)

    assert result == datetime(2023, 11, 14, 22, 13, 20, tzinfo=UTC)


def test_unix_to_datetime_handles_none_and_invalid() -> None:
    assert unix_to_datetime(None) is None
    assert unix_to_datetime("abc") is None
    assert unix_to_datetime(True) is None


def test_normalize_state_vector_full() -> None:
    raw = [
        "3c6444",
        "DLH123  ",
        "Germany",
        1700000000,
        1700000010,
        10.5,
        47.8,
        10000.0,
        False,
        250.0,
        90.0,
        5.0,
        [1, 2],
        10100.0,
        "7700",
        True,
        0,
        4,
    ]

    state = normalize_state_vector(raw)

    assert isinstance(state, AircraftState)
    assert state is not None
    assert state.icao24 == "3c6444"
    assert state.callsign == "DLH123"
    assert state.origin_country == "Germany"
    assert state.longitude == 10.5
    assert state.latitude == 47.8
    assert state.on_ground is False
    assert state.sensors == [1, 2]
    assert state.spi is True
    assert state.position_source == 0
    assert state.category == 4
    assert state.has_position() is True


def test_normalize_state_vector_trims_empty_callsign_to_none() -> None:
    raw = ["abc9f3", "   ", None, None, None, None, None, None, None]

    state = normalize_state_vector(raw)

    assert state is not None
    assert state.callsign is None
    assert state.origin_country is None


def test_normalize_state_vector_icao_lowercased() -> None:
    raw = ["ABC9F3"]

    state = normalize_state_vector(raw)

    assert state is not None
    assert state.icao24 == "abc9f3"


def test_normalize_state_vector_returns_none_without_icao() -> None:
    assert normalize_state_vector([]) is None
    assert normalize_state_vector([None]) is None
    assert normalize_state_vector([42]) is None
    assert normalize_state_vector("not-a-list") is None


def test_normalize_state_vector_handles_short_row() -> None:
    state = normalize_state_vector(["aabbcc"])

    assert state is not None
    assert state.icao24 == "aabbcc"
    assert state.callsign is None
    assert state.latitude is None


def test_normalize_states_payload_empty_states() -> None:
    result = normalize_states_payload({"time": 1700000000, "states": None})

    assert result.time is not None
    assert result.states == []


def test_normalize_states_payload_skips_invalid_rows() -> None:
    payload = {
        "time": 1700000000,
        "states": [
            ["3c6444", "DLH", "Germany"],
            [None, "X", "Y"],
            "garbage",
            ["aabbcc"],
        ],
    }

    result = normalize_states_payload(payload)

    assert len(result.states) == 2
    assert result.states[0].icao24 == "3c6444"
    assert result.states[1].icao24 == "aabbcc"


def test_normalize_states_payload_rejects_invalid() -> None:
    with pytest.raises(OpenSkyResponseError):
        normalize_states_payload("not-an-object")
    with pytest.raises(OpenSkyResponseError):
        normalize_states_payload({"time": 1, "states": "bad"})


def test_bounding_box_validation() -> None:
    box = BoundingBox(lamin=45.0, lomin=5.0, lamax=47.0, lomax=10.0)

    assert box.area_sq_degrees() == pytest.approx(10.0)
    params = dict(box.as_params())
    assert params == {"lamin": 45.0, "lomin": 5.0, "lamax": 47.0, "lomax": 10.0}

    with pytest.raises(ValueError):
        BoundingBox(lamin=10.0, lomin=0.0, lamax=5.0, lomax=1.0)
    with pytest.raises(ValueError):
        BoundingBox(lamin=0.0, lomin=0.0, lamax=1.0, lomax=200.0)


def test_bounding_box_for_site() -> None:
    box = bounding_box_for_site(44.806, -0.59, 1000)

    assert box.lamin < 44.806 < box.lamax
    assert box.lomin < -0.59 < box.lomax
    assert box.area_sq_degrees() < 25.0
