"""Tests des vues de consultation et des tâches Celery de ``tracking``."""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.contrib.gis.geos import Point
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.sites.models import Site
from apps.system.app_settings import get_app_settings
from apps.tracking import tasks, views
from apps.tracking.models import Aircraft, Passage, Position, TrackPoint

pytestmark = pytest.mark.django_db

START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def make_site(name: str = "Domicile") -> Site:
    return Site.objects.create(
        name=name, address="Adresse", location=Point(x=-0.59, y=44.806, srid=4326)
    )


def make_passage(site: Site, aircraft: Aircraft, started_at: datetime, minutes: int | None = 2):
    return Passage.objects.create(
        site=site,
        aircraft=aircraft,
        started_at=started_at,
        ended_at=started_at + timedelta(minutes=minutes) if minutes is not None else None,
        status=Passage.STATUS_CLOSED if minutes is not None else Passage.STATUS_OPEN,
        min_distance_m=500,
        avg_velocity_mps=100,
    )


# --- Aéronefs ------------------------------------------------------------------------


def test_aircraft_list_search_and_detail(authenticated_api_client: APIClient) -> None:
    Aircraft.objects.create(icao24="3c6444", callsign="DLH123")
    Aircraft.objects.create(icao24="abcdef", callsign="AFR456")

    found = authenticated_api_client.get("/api/aircraft/?search=dlh")
    detail = authenticated_api_client.get("/api/aircraft/abcdef/")

    assert [item["icao24"] for item in found.json()["results"]] == ["3c6444"]
    assert detail.status_code == 200
    assert detail.json()["callsign"] == "AFR456"


def test_aircraft_passages_are_paginated(authenticated_api_client: APIClient) -> None:
    site = make_site()
    aircraft = Aircraft.objects.create(icao24="3c6444")
    for index in range(3):
        make_passage(site, aircraft, START + timedelta(hours=index))

    response = authenticated_api_client.get("/api/aircraft/3c6444/passages/?page_size=2")

    body = response.json()
    assert body["count"] == 3
    assert len(body["results"]) == 2
    assert body["results"][0]["started_at"] > body["results"][1]["started_at"]


# --- Sites -----------------------------------------------------------------------


def test_site_passages_are_paginated_and_scoped(authenticated_api_client: APIClient) -> None:
    site, other = make_site(), make_site("Bureau")
    aircraft = Aircraft.objects.create(icao24="3c6444")
    make_passage(site, aircraft, START)
    make_passage(other, aircraft, START + timedelta(hours=1))

    response = authenticated_api_client.get(f"/api/sites/{site.id}/passages/")

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert authenticated_api_client.get("/api/sites/999999/passages/").status_code == 404


def test_site_statistics(authenticated_api_client: APIClient, monkeypatch) -> None:
    site = make_site()
    aircraft = Aircraft.objects.create(icao24="3c6444")
    make_passage(site, aircraft, START, minutes=2)
    make_passage(site, aircraft, START + timedelta(hours=1), minutes=4)
    # 0 h 30 à Paris le 2 décembre, mais encore le 1er en UTC.
    make_passage(site, aircraft, datetime(2026, 12, 1, 23, 30, tzinfo=UTC), minutes=None)
    monkeypatch.setattr(views.dj_timezone, "localdate", lambda: date(2026, 12, 2))

    body = authenticated_api_client.get(f"/api/sites/{site.id}/statistics/").json()

    assert body["total_passages"] == 3
    assert (body["open_passages"], body["closed_passages"]) == (1, 2)
    assert body["average_duration_seconds"] == 180.0
    assert body["today_passages"] == 1
    assert authenticated_api_client.get("/api/sites/999999/statistics/").status_code == 404


# --- Passages ------------------------------------------------------------------------


def test_passage_detail_and_positions(authenticated_api_client: APIClient) -> None:
    passage = make_passage(make_site(), Aircraft.objects.create(icao24="3c6444"), START)
    for offset in (30, 0):
        Position.objects.create(
            passage=passage,
            position=Point(-0.59, 44.806, srid=4326),
            observed_at=START + timedelta(seconds=offset),
        )

    detail = authenticated_api_client.get(f"/api/passages/{passage.id}/")
    positions = authenticated_api_client.get(f"/api/passages/{passage.id}/positions/").json()

    assert detail.status_code == 200
    assert [item["observed_at"] for item in positions] == sorted(
        item["observed_at"] for item in positions
    )
    assert authenticated_api_client.get("/api/passages/999999/").status_code == 404


# --- Tâches Celery ---------------------------------------------------------------------


def test_purge_tasks_use_configured_retention() -> None:
    site = make_site()
    aircraft = Aircraft.objects.create(icao24="3c6444")
    old = make_passage(site, aircraft, datetime.now(UTC) - timedelta(days=40))
    point = Point(-0.59, 44.806, srid=4326)
    Position.objects.create(passage=old, position=point, observed_at=old.started_at)
    TrackPoint.objects.create(
        site=site,
        aircraft=aircraft,
        position=point,
        observed_at=datetime.now(UTC) - timedelta(minutes=20),
    )
    config = get_app_settings()
    config.unlinked_track_retention_minutes = 10
    config.position_retention_days = 30
    config.save()

    assert tasks.purge_track_points.run() == 1
    assert tasks.purge_old_trajectories.run() == {"positions": 1, "track_points": 0}
    assert Passage.objects.filter(id=old.id).exists()


def test_aircraft_import_task_runs_once_at_a_time(clear_cache, monkeypatch) -> None:
    calls = []
    monkeypatch.setattr(tasks, "import_from_url", lambda: calls.append("import"))

    cache.add(tasks.LOCK_KEY, True, timeout=60)
    tasks.import_aircraft_metadata.run()
    assert calls == []

    cache.delete(tasks.LOCK_KEY)
    tasks.import_aircraft_metadata.run()
    assert calls == ["import"]
    assert cache.get(tasks.LOCK_KEY) is None
