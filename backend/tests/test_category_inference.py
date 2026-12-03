"""Catégorie déduite du code type et filtre horaire du journal."""

from datetime import UTC, datetime

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.sites.models import Site
from apps.tracking.aircraft_metadata import infer_classes
from apps.tracking.models import Aircraft, AircraftMetadata, Passage

pytestmark = pytest.mark.django_db


def _metadata(type_code: str, icao_class: str, count: int, prefix: str) -> None:
    AircraftMetadata.objects.bulk_create(
        AircraftMetadata(
            icao24=f"{prefix}{index:04x}", aircraft_type=type_code, icao_aircraft_class=icao_class
        )
        for index in range(count)
    )


def _passage(icao24: str, started_at: datetime, **aircraft: str) -> Passage:
    site, _ = Site.objects.get_or_create(
        name="A", defaults={"address": "x", "location": Point(-0.59, 44.8, srid=4326)}
    )
    plane = Aircraft.objects.create(icao24=icao24, **aircraft)
    return Passage.objects.create(
        site=site, aircraft=plane, started_at=started_at, ended_at=started_at
    )


def test_inference_requires_agreement() -> None:
    _metadata("A21N", "L2J", 19, "a1")
    _metadata("A21N", "L2T", 1, "a2")  # 95 % : retenu
    _metadata("MIXD", "L2J", 9, "b1")
    _metadata("MIXD", "L2T", 1, "b2")  # 90 % : écarté
    _metadata("E295", "L2J", 1, "c1")
    _metadata("E295", "", 30, "c2")  # les classes vides ne comptent pas
    _metadata("NONE", "", 3, "d1")

    assert infer_classes(["A21N", "MIXD", "E295", "NONE", "ZZZZ", ""]) == {
        "A21N": "L2J",
        "E295": "L2J",
    }


def test_statistics_and_tracks_use_the_inferred_class(authenticated_api_client: APIClient) -> None:
    _metadata("A21N", "L2J", 3, "a1")
    when = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
    first = _passage("000001", when, aircraft_type="A21N")
    _passage("000002", when, aircraft_type="A21N", icao_aircraft_class="L2T")  # prioritaire
    _passage("000003", when)
    period = "date_from=2026-12-02&date_to=2026-12-02"

    timeline = authenticated_api_client.get(
        f"/api/statistics/timeline/?{period}&granularity=day"
    ).json()
    tracks = authenticated_api_client.get(f"/api/sites/{first.site_id}/tracks/?{period}").json()

    assert timeline["buckets"][0]["counts"] == {"jet": 1, "turboprop": 1, "unknown": 1}
    assert sorted(t["category"] for t in tracks["tracks"]) == ["jet", "turboprop", "unknown"]
    assert Aircraft.objects.get(icao24="000001").icao_aircraft_class == ""


def test_journal_filters_by_local_hour(authenticated_api_client: APIClient) -> None:
    # Europe/Paris, hiver : UTC+1.
    _passage("000001", datetime(2026, 12, 2, 9, 59, tzinfo=UTC))  # 10 h 59
    _passage("000002", datetime(2026, 12, 2, 10, 0, tzinfo=UTC))  # 11 h
    _passage("000003", datetime(2026, 12, 1, 23, 30, tzinfo=UTC))  # le 2 à 0 h 30

    def seen(hour: int) -> list[str]:
        response = authenticated_api_client.get(
            f"/api/passages/?date_from=2026-12-02&date_to=2026-12-02&hour={hour}"
        )
        return [item["icao24"] for item in response.json()["results"]]

    assert seen(10) == ["000001"]
    assert seen(11) == ["000002"]
    assert seen(0) == ["000003"]
    for invalid in ("24", "-1", "x"):
        assert authenticated_api_client.get(f"/api/passages/?hour={invalid}").status_code == 400
