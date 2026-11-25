"""Tests du service de détection persistant."""

from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.gis.geos import Point

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.tracking.models import Aircraft, AircraftLastState, Passage, Position
from apps.tracking.services import process_collected, process_observation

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
