"""Fiche d'un aéronef."""

import pytest
from rest_framework.test import APIClient

from apps.tracking.models import Aircraft, AircraftMetadata

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("own_class", "type_code", "expected"),
    [
        ("L2T", "A21N", {"key": "turboprop", "label": "Turbopropulseur", "inferred": False}),
        ("", "A21N", {"key": "jet", "label": "Jet", "inferred": True}),
        ("", "ZZZZ", {"key": "unknown", "label": "Inconnu", "inferred": False}),
        ("", "", {"key": "unknown", "label": "Inconnu", "inferred": False}),
    ],
)
def test_detail_gives_the_category(
    authenticated_api_client: APIClient, own_class: str, type_code: str, expected: dict
) -> None:
    AircraftMetadata.objects.create(
        icao24="a10000", aircraft_type="A21N", icao_aircraft_class="L2J"
    )
    Aircraft.objects.create(icao24="abc123", aircraft_type=type_code, icao_aircraft_class=own_class)

    response = authenticated_api_client.get("/api/aircraft/abc123/")

    assert response.status_code == 200
    assert response.json()["category"] == expected


def test_list_does_not_compute_categories(authenticated_api_client: APIClient) -> None:
    Aircraft.objects.create(icao24="abc123")

    body = authenticated_api_client.get("/api/aircraft/").json()

    assert "category" not in body["results"][0]
