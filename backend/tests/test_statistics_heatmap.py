"""Carte de chaleur jour de semaine × heure."""

import pytest
from rest_framework.test import APIClient

from tests.test_statistics import make_passage, make_run, make_site, utc

pytestmark = pytest.mark.django_db

URL = "/api/statistics/heatmap/?date_from=2026-11-01&date_to=2026-11-30"


def cells(body: dict) -> dict[tuple[int, int], dict]:
    return {(cell["weekday"], cell["hour"]): cell for cell in body["cells"]}


def test_heatmap_averages_per_collected_hour(authenticated_api_client: APIClient) -> None:
    site = make_site()
    # Mardis 3 et 10 novembre, 10 h à Paris (9 h UTC) : deux heures collectées.
    for day in (3, 10):
        make_run(utc(2026, 11, day, 9, 5))
    make_run(utc(2026, 11, 3, 9, 30))  # même heure : comptée une fois
    for minute in (10, 20, 30):
        make_passage(site, utc(2026, 11, 3, 9, minute))
    # Mercredi 11 h : collecté sans passage.
    make_run(utc(2026, 11, 4, 10, 0))

    body = authenticated_api_client.get(URL).json()

    assert body["unit"] == "per_hour"
    assert body["collected_hours"] == 3
    assert len(body["cells"]) == 168
    assert cells(body)[2, 10] == {
        "weekday": 2,
        "hour": 10,
        "total": 3,
        "collected_hours": 2,
        "average": 1.5,
    }
    assert cells(body)[3, 11]["average"] == 0
    assert cells(body)[4, 12]["average"] is None


def test_heatmap_filters_by_site(authenticated_api_client: APIClient) -> None:
    home, office = make_site(), make_site("Bureau")
    make_run(utc(2026, 11, 3, 9, 0))
    make_passage(home, utc(2026, 11, 3, 9, 10))
    make_passage(office, utc(2026, 11, 3, 9, 20))

    body = authenticated_api_client.get(f"{URL}&site={office.id}").json()

    assert cells(body)[2, 10]["total"] == 1


def test_heatmap_requires_authentication() -> None:
    assert APIClient().get(URL).status_code in (401, 403)


def test_heatmap_rejects_a_reversed_period(authenticated_api_client: APIClient) -> None:
    response = authenticated_api_client.get(
        "/api/statistics/heatmap/?date_from=2026-11-30&date_to=2026-11-01"
    )

    assert response.status_code == 400
