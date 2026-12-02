"""Tests du service de détection persistant."""

from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.gis.geos import Point

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.tracking.models import Aircraft, AircraftLastState, Passage, Position
from apps.tracking.services import (
    interrupt_stale_passages,
    process_collected,
    process_observation,
)

pytestmark = pytest.mark.django_db


def make_site() -> Site:
    return Site.objects.create(
        name="Site",
        address="Adresse",
        location=Point(x=-0.59, y=44.806, srid=4326),
        radius_m=1000,
    )


def make_state(lat=44.806, lon=-0.59, ts=None, **kw) -> AircraftState:
    if ts is None:
        ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    return AircraftState(
        icao24=kw.get("icao24", "3c6444"),
        callsign=kw.get("callsign", "DLH"),
        latitude=lat,
        longitude=lon,
        time_position=ts,
        baro_altitude=kw.get("alt", 1000.0),
        velocity=kw.get("vel", 200.0),
        true_track=kw.get("hdg", 90.0),
    )


def test_process_observation_opens_passage() -> None:
    site = make_site()
    state = make_state()

    process_observation(site=site, state=state)

    assert Passage.objects.count() == 1
    passage = Passage.objects.first()
    assert passage is not None
    assert passage.status == Passage.STATUS_OPEN
    assert passage.aircraft.icao24 == "3c6444"
    assert passage.position_count == 1
    assert Position.objects.filter(passage=passage).count() == 1
    assert AircraftLastState.objects.filter(icao24="3c6444").exists()


def test_process_observation_closes_passage() -> None:
    site = make_site()
    ts0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    ts1 = ts0 + timedelta(minutes=2)

    process_observation(site=site, state=make_state(ts=ts0))
    process_observation(site=site, state=make_state(lat=50.0, lon=10.0, ts=ts1))

    passages = Passage.objects.all()
    assert passages.count() == 1
    passage = passages.first()
    assert passage is not None
    assert passage.status == Passage.STATUS_CLOSED
    assert passage.ended_at is not None
    assert passage.position_count >= 2


def test_process_collected_batch() -> None:
    site = make_site()
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    state = make_state(ts=ts)

    process_collected([(state, [site.id])])

    assert Passage.objects.count() == 1
    assert Aircraft.objects.filter(icao24="3c6444").exists()


def test_one_open_passage_constraint() -> None:
    site = make_site()
    ts = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    aircraft = Aircraft.objects.create(icao24="3c6444")
    Passage.objects.create(
        site=site,
        aircraft=aircraft,
        started_at=ts,
        status=Passage.STATUS_OPEN,
    )

    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        Passage.objects.create(
            site=site,
            aircraft=aircraft,
            started_at=ts,
            status=Passage.STATUS_OPEN,
        )


T0 = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def after(**delta) -> datetime:
    return T0 + timedelta(**delta)


def test_disappeared_aircraft_is_interrupted_at_last_observation() -> None:
    site = make_site()
    process_observation(site=site, state=make_state(ts=T0))

    assert interrupt_stale_passages([site.id], now=after(minutes=5)) == 0
    assert interrupt_stale_passages([site.id], now=after(minutes=6)) == 1

    passage = Passage.objects.get()
    assert passage.status == Passage.STATUS_INTERRUPTED
    assert passage.ended_at == T0
    assert passage.exit_time_estimated is False
    assert interrupt_stale_passages([site.id], now=after(minutes=7)) == 0


def test_failed_collection_does_not_close_passage() -> None:
    site = make_site()
    process_observation(site=site, state=make_state(ts=T0))

    assert interrupt_stale_passages([], now=after(hours=2)) == 0
    assert Passage.objects.get().status == Passage.STATUS_OPEN


def test_passage_of_disabled_site_is_interrupted() -> None:
    site = make_site()
    process_observation(site=site, state=make_state(ts=T0))
    site.is_active = False
    site.save()

    assert interrupt_stale_passages([], now=after(seconds=30)) == 1


def test_same_position_is_stored_once() -> None:
    site = make_site()

    process_observation(site=site, state=make_state(ts=T0))
    process_observation(site=site, state=make_state(ts=T0))

    assert Position.objects.count() == 1
    assert Passage.objects.get().position_count == 1


def test_same_aircraft_on_two_sites_keeps_independent_history() -> None:
    first, second = make_site(), make_site()
    ids = [first.id, second.id]

    process_collected([(make_state(lat=44.83, ts=T0), ids)])
    process_collected([(make_state(ts=after(seconds=60)), ids)])

    passages = Passage.objects.all()
    assert passages.count() == 2
    assert all(passage.entry_time_estimated for passage in passages)


def test_oscillation_at_the_limit_keeps_one_passage() -> None:
    site = make_site()
    # environ 990 m puis 1 050 m du centre : dans la bande d'hystérésis
    for index, lat in enumerate([44.8149, 44.81545, 44.8149, 44.81545]):
        process_observation(site=site, state=make_state(lat=lat, ts=after(minutes=index)))

    assert Passage.objects.get().status == Passage.STATUS_OPEN


def test_complete_crossing_is_persisted_as_estimated() -> None:
    site = make_site()

    process_observation(site=site, state=make_state(lon=-0.62, ts=T0))
    process_observation(site=site, state=make_state(lon=-0.56, ts=after(seconds=60)))

    passage = Passage.objects.get()
    assert passage.status == Passage.STATUS_CLOSED
    assert passage.entry_time_estimated and passage.exit_time_estimated
    assert passage.position_count == 0
    assert passage.positions.filter(is_interpolated=True).count() == 2
