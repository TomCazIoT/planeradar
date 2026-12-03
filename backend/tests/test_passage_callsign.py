"""Indicatif enregistré sur chaque passage."""

from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.tracking.models import Aircraft, Passage
from apps.tracking.services import process_observation

pytestmark = pytest.mark.django_db

SITE_LAT, SITE_LON = 44.806, -0.59
START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
INSIDE, OUTSIDE = 0.0, 0.10  # écart en longitude au centre du site


@pytest.fixture
def site() -> Site:
    return Site.objects.create(
        name="Site",
        address="Adresse",
        location=Point(x=SITE_LON, y=SITE_LAT, srid=4326),
        radius_m=1000,
    )


def observe(site: Site, minute: float, lon_offset: float, callsign: str | None) -> None:
    process_observation(
        site=site,
        state=AircraftState(
            icao24="3c6444",
            callsign=callsign,
            latitude=SITE_LAT,
            longitude=SITE_LON + lon_offset,
            time_position=START + timedelta(minutes=minute),
        ),
    )


def callsigns() -> list[str]:
    return list(Passage.objects.order_by("started_at").values_list("callsign", flat=True))


def test_each_passage_keeps_its_own_callsign(site: Site) -> None:
    observe(site, 0, INSIDE, "AFR100")
    observe(site, 1, OUTSIDE, "AFR100")
    observe(site, 120, INSIDE, "AFR200")

    assert callsigns() == ["AFR100", "AFR200"]
    assert Aircraft.objects.get().callsign == "AFR200"


def test_callsign_received_after_the_entry_completes_the_passage(site: Site) -> None:
    observe(site, 0, INSIDE, None)
    observe(site, 1, INSIDE, "AFR100")

    assert callsigns() == ["AFR100"]


def test_first_callsign_of_a_passage_is_kept(site: Site) -> None:
    observe(site, 0, INSIDE, "AFR100")
    observe(site, 1, INSIDE, "AFR200")
    observe(site, 2, OUTSIDE, "AFR300")

    assert callsigns() == ["AFR100"]


def test_callsign_of_an_earlier_flight_is_not_reused(site: Site) -> None:
    observe(site, 0, OUTSIDE, "AFR100")
    observe(site, 120, INSIDE, None)

    assert callsigns() == [""]


def test_observation_after_a_long_gap_does_not_name_the_interrupted_passage(site: Site) -> None:
    observe(site, 0, INSIDE, None)
    observe(site, 120, INSIDE, "AFR200")

    assert callsigns() == ["", "AFR200"]


def test_traversal_between_two_observations_keeps_the_callsign(site: Site) -> None:
    observe(site, 0, -0.05, "AFR100")
    observe(site, 1, 0.05, "AFR100")

    assert callsigns() == ["AFR100"]


def test_api_returns_and_filters_the_callsign_of_the_passage(
    site: Site, authenticated_api_client: APIClient
) -> None:
    observe(site, 0, INSIDE, "AFR100")
    observe(site, 1, OUTSIDE, "AFR100")
    observe(site, 120, INSIDE, "AFR200")

    body = authenticated_api_client.get("/api/passages/?callsign=afr100").json()
    history = authenticated_api_client.get("/api/aircraft/3c6444/passages/").json()
    tracks = authenticated_api_client.get(
        f"/api/sites/{site.id}/tracks/?date_from=2026-12-01&date_to=2026-12-01"
    ).json()

    assert [item["callsign"] for item in body["results"]] == ["AFR100"]
    assert [item["callsign"] for item in history["results"]] == ["AFR200", "AFR100"]
    assert [track["callsign"] for track in tracks["tracks"]] == ["AFR100", "AFR200"]
