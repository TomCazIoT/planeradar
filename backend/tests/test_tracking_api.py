"""Tests des réponses de consultation des passages."""

from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.sites.models import Site
from apps.tracking.models import Aircraft, Passage, Position

pytestmark = pytest.mark.django_db


def test_open_passages_include_only_the_latest_position(
    authenticated_api_client: APIClient,
) -> None:
    site = Site.objects.create(
        name="Site",
        address="Adresse",
        location=Point(x=-0.59, y=44.806, srid=4326),
        radius_m=1000,
    )
    aircraft = Aircraft.objects.create(icao24="3c6444", callsign="DLH")
    passage = Passage.objects.create(
        site=site,
        aircraft=aircraft,
        started_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
        status=Passage.STATUS_OPEN,
    )
    first_time = passage.started_at
    latest_time = first_time + timedelta(seconds=30)
    Position.objects.create(
        passage=passage,
        position=Point(x=-0.60, y=44.80, srid=4326),
        observed_at=first_time,
    )
    Position.objects.create(
        passage=passage,
        position=Point(x=-0.58, y=44.81, srid=4326),
        observed_at=latest_time,
        heading_deg=90,
    )

    response = authenticated_api_client.get("/api/passages/?status=OPEN")

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["id"] == passage.id
    actual_time = datetime.fromisoformat(result["latest_position"]["observed_at"])
    assert actual_time.astimezone(UTC) == latest_time
    assert result["latest_position"]["latitude"] == pytest.approx(44.81)
    assert result["latest_position"]["longitude"] == pytest.approx(-0.58)


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("site=abc", "site"),
        ("min_altitude=abc", "min_altitude"),
        ("max_altitude=abc", "max_altitude"),
        ("min_duration=abc", "min_duration"),
        ("min_duration=-5", "min_duration"),
        ("date_from=hier", "date_from"),
        ("date_from=2026-12-02&date_to=2026-12-01", "date_to"),
        ("status=PERDU", "status"),
        ("ordering=password", "ordering"),
    ],
)
def test_passage_list_rejects_invalid_filters(
    authenticated_api_client: APIClient, query: str, field: str
) -> None:
    response = authenticated_api_client.get(f"/api/passages/?{query}")

    assert response.status_code == 400
    assert field in response.json()


def test_passage_list_filters_status_case_insensitively(
    authenticated_api_client: APIClient,
) -> None:
    site = Site.objects.create(
        name="Site", address="Adresse", location=Point(x=-0.59, y=44.806, srid=4326)
    )
    aircraft = Aircraft.objects.create(icao24="3c6444")
    Passage.objects.create(
        site=site, aircraft=aircraft, started_at=datetime(2026, 1, 1, tzinfo=UTC), status="CLOSED"
    )

    response = authenticated_api_client.get(f"/api/passages/?status=closed&site={site.id}")

    assert response.status_code == 200
    assert response.json()["count"] == 1
