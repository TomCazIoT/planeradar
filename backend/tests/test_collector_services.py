"""Tests du service de collecte mutualisée."""

from datetime import UTC, datetime

import pytest
from django.contrib.gis.geos import Point

from apps.collector.services import (
    build_collection_zones,
    collect_once,
    deduplicate_states,
)
from apps.opensky.types import AircraftState
from apps.sites.models import Site

pytestmark = pytest.mark.django_db


def make_site(name: str, lat: float, lon: float, radius: int = 1000) -> Site:
    return Site.objects.create(
        name=name,
        address="Adresse",
        location=Point(x=lon, y=lat, srid=4326),
        radius_m=radius,
    )


def test_build_collection_zones_merges_nearby_sites() -> None:
    near_a = make_site("A", 44.80, -0.59, 1000)
    near_b = make_site("B", 44.81, -0.58, 1000)
    far = make_site("C", 50.0, 10.0, 1000)

    zones = build_collection_zones([near_a, near_b, far])

    assert len(zones) == 2
    merged = next(zone for zone in zones if len(zone.sites) == 2)
    assert {site.id for site in merged.sites} == {near_a.id, near_b.id}
    solo = next(zone for zone in zones if len(zone.sites) == 1)
    assert solo.sites[0].id == far.id


def test_build_collection_zones_ignores_inactive_sites() -> None:
    active = make_site("Actif", 44.80, -0.59, 1000)
    inactive = make_site("Inactif", 44.81, -0.58, 1000)
    inactive.is_active = False
    inactive.save()

    zones = build_collection_zones([active, inactive])

    assert len(zones) == 1
    assert zones[0].sites[0].id == active.id


def test_build_collection_zones_respects_max_area() -> None:
    # Deux sites très éloignés ne peuvent pas fusionner.
    a = make_site("A", 0.0, 0.0, 1000)
    b = make_site("B", 40.0, 40.0, 1000)

    zones = build_collection_zones([a, b], max_area_sq_deg=10.0)

    assert len(zones) == 2


def test_deduplicate_states_merges_site_ids() -> None:
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = AircraftState(icao24="3c6444", time_position=ts)

    entries = [(state, [1]), (state, [2, 3])]

    result = deduplicate_states(entries)

    assert len(result) == 1
    assert result[0][1] == [1, 2, 3]


def test_deduplicate_states_keeps_distinct_timestamps() -> None:
    ts1 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    ts2 = datetime(2026, 1, 1, 12, 1, tzinfo=UTC)
    state1 = AircraftState(icao24="3c6444", time_position=ts1)
    state2 = AircraftState(icao24="3c6444", time_position=ts2)

    result = deduplicate_states([(state1, [1]), (state2, [1])])

    assert len(result) == 2


def test_collect_once_records_run_and_dedups(monkeypatch: pytest.MonkeyPatch) -> None:
    site_a = make_site("A", 44.80, -0.59, 1000)
    site_b = make_site("B", 44.81, -0.58, 1000)

    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = AircraftState(
        icao24="3c6444", callsign="DLH", time_position=ts, latitude=44.805, longitude=-0.585
    )

    # Client simulé : renvoie le même état pour chaque zone.
    class FakeClient:
        def get_states(self, bounding_box=None):
            from apps.opensky.types import QuotaInfo, StatesResponse

            response = StatesResponse(time=ts, states=[state])
            quota = QuotaInfo(remaining=100, retry_after_seconds=None, observed_at=ts)
            return response, quota

    result = collect_once(client=FakeClient(), sites=[site_a, site_b])

    assert result.run.status == "SUCCESS"
    assert result.run.zones_requested == 1  # fusionnés
    assert result.run.aircraft_received == 1
    assert result.run.quota_remaining == 100
    assert len(result.states) == 1
    assert set(result.states[0][1]) == {site_a.id, site_b.id}


def test_collect_once_partial_on_zone_error(monkeypatch: pytest.MonkeyPatch) -> None:
    site_a = make_site("A", 44.80, -0.59, 1000)
    site_b = make_site("B", 50.0, 10.0, 1000)

    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = AircraftState(icao24="abcd", time_position=ts)

    calls = {"n": 0}

    class FakeClient:
        def get_states(self, bounding_box=None):
            calls["n"] += 1
            if calls["n"] == 1:
                from apps.opensky.errors import OpenSkyUnavailable

                raise OpenSkyUnavailable("boom")
            from apps.opensky.types import QuotaInfo, StatesResponse

            return StatesResponse(time=ts, states=[state]), QuotaInfo(
                remaining=50, retry_after_seconds=None, observed_at=ts
            )

    result = collect_once(client=FakeClient(), sites=[site_a, site_b])

    assert result.run.status == "PARTIAL"
    assert result.observed_site_ids == [site_b.id]
    assert result.run.aircraft_received == 1
    assert "boom" in (result.run.error_message or "")


def test_collect_once_failed_when_no_data(monkeypatch: pytest.MonkeyPatch) -> None:
    site_a = make_site("A", 44.80, -0.59, 1000)

    class FakeClient:
        def get_states(self, bounding_box=None):
            from apps.opensky.errors import OpenSkyUnavailable

            raise OpenSkyUnavailable("down")

    result = collect_once(client=FakeClient(), sites=[site_a])

    assert result.run.status == "FAILED"
    assert result.observed_site_ids == []
    assert result.run.aircraft_received == 0
    assert result.run.error_code == "OPENSKY_ERROR"


def test_collect_once_uses_site_loader() -> None:
    site = make_site("A", 44.80, -0.59, 1000)

    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    class FakeClient:
        def get_states(self, bounding_box=None):
            from apps.opensky.types import QuotaInfo, StatesResponse

            return StatesResponse(time=ts, states=[]), QuotaInfo(
                remaining=10, retry_after_seconds=None, observed_at=ts
            )

    result = collect_once(client=FakeClient(), site_loader=lambda: [site])

    assert result.run.zones_requested == 1
    assert Site.objects.filter(is_active=True).count() == 1


def test_collection_zone_extends_beyond_site_radius(settings) -> None:
    settings.COLLECTION_MARGIN_M = 15_000
    site = make_site("A", 44.80, -0.59, 1000)

    box = build_collection_zones([site])[0].bounding_box

    assert (box.lamax - 44.80) * 111_000 == pytest.approx(16_000)
    assert box.area_sq_degrees() < 25  # tranche à 1 crédit OpenSky
