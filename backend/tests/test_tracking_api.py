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
