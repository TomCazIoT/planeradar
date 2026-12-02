"""Tests des réglages, de l'export/import et de la réinitialisation."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.contrib.auth.models import User
from django.contrib.gis.geos import Point
from django.test import override_settings
from rest_framework.test import APIClient

from apps.collector import tasks as collector_tasks
from apps.collector.models import CollectionRun
from apps.collector.services import build_collection_zones, is_collection_due
from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.system.app_settings import default_values, get_app_settings
from apps.system.data_admin import export_configuration
from apps.system.models import AppSettings
from apps.tracking.models import Aircraft, AircraftLastState, Passage, Position, TrackPoint
from apps.tracking.tracks import purge_expired_trajectories, record_track_point

pytestmark = pytest.mark.django_db

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)


@pytest.fixture
def admin_client() -> APIClient:
    user = User.objects.create_superuser(username="admin-test", password="admin-password")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_site(name: str = "Domicile", **kwargs: Any) -> Site:
    return Site.objects.create(
        name=name,
        address=kwargs.pop("address", "1 rue du Ciel"),
        location=Point(x=kwargs.pop("lon", -0.59), y=kwargs.pop("lat", 44.806), srid=4326),
        radius_m=kwargs.pop("radius_m", 1000),
        **kwargs,
    )


def make_passage(site: Site, ended_at: datetime | None, icao24: str = "3c6444") -> Passage:
    aircraft, _ = Aircraft.objects.get_or_create(icao24=icao24)
    passage = Passage.objects.create(
        site=site,
        aircraft=aircraft,
        started_at=(ended_at or NOW) - timedelta(minutes=2),
        ended_at=ended_at,
        status=Passage.STATUS_CLOSED if ended_at else Passage.STATUS_OPEN,
    )
    point = Point(-0.59, 44.806, srid=4326)
    Position.objects.create(passage=passage, position=point, observed_at=passage.started_at)
    TrackPoint.objects.create(
        site=site,
        aircraft=aircraft,
        passage=passage,
        position=point,
        observed_at=passage.started_at,
    )
    return passage


# --- Réglages ------------------------------------------------------------------------


@override_settings(COLLECTION_INTERVAL=5, COLLECTION_MARGIN_M=12_000)
def test_settings_are_created_from_environment_within_bounds() -> None:
    config = get_app_settings()

    assert config.collection_interval_s == 10  # 5 s ramené au minimum
    assert config.collection_margin_m == 12_000
    assert config.position_retention_days == 90
    assert AppSettings.objects.count() == 1


def test_settings_are_readable_by_users_but_editable_by_admins_only(
    authenticated_api_client: APIClient,
) -> None:
    response = authenticated_api_client.get("/api/system/settings/")

    assert response.status_code == 200
    body = response.json()
    assert body["can_edit"] is False
    assert body["bounds"]["collection_interval_s"] == {"min": 10, "max": 3600, "unit": "s"}
    assert body["system"]["exit_tolerance_m"] == 100.0
    assert "OPENSKY_CLIENT_SECRET" not in str(body)
    patch = authenticated_api_client.patch(
        "/api/system/settings/", {"collection_interval_s": 30}, format="json"
    )
    assert patch.status_code == 403


def test_admin_updates_settings(admin_client: APIClient) -> None:
    response = admin_client.patch(
        "/api/system/settings/",
        {"collection_interval_s": 30, "position_retention_days": None},
        format="json",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["can_edit"] is True
    assert body["settings"]["collection_interval_s"] == 30
    assert body["settings"]["position_retention_days"] is None
    assert body["settings"]["updated_by"] == "admin-test"


@pytest.mark.parametrize(
    "payload",
    [
        {"collection_interval_s": 5},
        {"collection_margin_m": 60_000},
        {"default_site_radius_m": 0},
        {"unlinked_track_retention_minutes": 1},
        {"position_retention_days": 0},
    ],
)
def test_settings_reject_out_of_bounds_values(admin_client: APIClient, payload: dict) -> None:
    response = admin_client.patch("/api/system/settings/", payload, format="json")

    assert response.status_code == 400
    assert next(iter(payload)) in response.json()


# --- Collecte ------------------------------------------------------------------------


def test_collection_is_due_only_after_the_interval() -> None:
    last = NOW - timedelta(seconds=55)

    assert is_collection_due(now=NOW, last_started_at=None, interval_s=60, tolerance_s=5)
    assert is_collection_due(now=NOW, last_started_at=last, interval_s=60, tolerance_s=5)
    assert not is_collection_due(now=NOW, last_started_at=last, interval_s=120, tolerance_s=5)


def test_collection_task_skips_until_the_configured_interval(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = get_app_settings()
    config.collection_interval_s = 300
    config.save()
    CollectionRun.objects.create(
        started_at=datetime.now(UTC) - timedelta(seconds=60), status=CollectionRun.STATUS_SUCCESS
    )

    def fail(**kwargs: Any) -> None:
        raise AssertionError("aucune collecte attendue")

    monkeypatch.setattr(collector_tasks, "collect_once", fail)

    assert collector_tasks.run_collection.run() == {"skipped": True}


def test_collection_margin_widens_the_queried_zone() -> None:
    site = make_site()

    narrow = build_collection_zones([site], margin_m=0)[0].bounding_box
    wide = build_collection_zones([site], margin_m=15_000)[0].bounding_box

    assert wide.lamax - wide.lamin > narrow.lamax - narrow.lamin


def test_track_points_use_the_configured_margin() -> None:
    site = make_site()
    aircraft = Aircraft.objects.create(icao24="3c6444")
    state = AircraftState(
        icao24="3c6444", latitude=44.806, longitude=-0.54, time_position=NOW
    )  # ≈ 4 km du site
    config = get_app_settings()
    config.collection_margin_m = 0
    config.save()

    assert record_track_point(site, aircraft, state) is None

    config.collection_margin_m = 15_000
    config.save()
    assert record_track_point(site, aircraft, state) is not None


# --- Rétention -----------------------------------------------------------------------


def test_retention_removes_old_positions_but_keeps_passages() -> None:
    site = make_site()
    old = make_passage(site, ended_at=NOW - timedelta(days=100), icao24="000001")
    recent = make_passage(site, ended_at=NOW - timedelta(days=10), icao24="000002")
    ongoing = make_passage(site, ended_at=None, icao24="000003")

    assert purge_expired_trajectories(now=NOW, retention_days=None) == {
        "positions": 0,
        "track_points": 0,
    }
    deleted = purge_expired_trajectories(now=NOW, retention_days=90)

    assert deleted == {"positions": 1, "track_points": 1}
    assert Passage.objects.count() == 3
    assert not old.positions.exists() and not old.track_points.exists()
    assert recent.positions.exists() and ongoing.track_points.exists()


# --- Export / import -----------------------------------------------------------------


def test_export_contains_settings_and_sites(admin_client: APIClient) -> None:
    make_site("Domicile")
    make_site("Bureau", archived_at=NOW, is_active=False)

    response = admin_client.get("/api/system/export/")

    assert response.status_code == 200
    assert "attachment" in response["Content-Disposition"]
    body = response.json()
    assert body["format"] == "airtracker-config"
    assert body["version"] == 1
    assert body["settings"]["collection_interval_s"] == get_app_settings().collection_interval_s
    assert [(site["name"], site["archived"]) for site in body["sites"]] == [
        ("Bureau", True),
        ("Domicile", False),
    ]


def test_export_import_and_reset_are_reserved_to_admins(
    authenticated_api_client: APIClient,
) -> None:
    assert authenticated_api_client.get("/api/system/export/").status_code == 403
    assert (
        authenticated_api_client.post("/api/system/import/", {}, format="json").status_code == 403
    )
    assert authenticated_api_client.post("/api/system/reset/", {}, format="json").status_code == 403


def import_file(**changes: Any) -> dict[str, Any]:
    payload = export_configuration()
    payload.update(changes)
    return payload


def test_import_preview_does_not_change_anything(admin_client: APIClient) -> None:
    make_site("Domicile")
    data = import_file(
        sites=[
            {
                "name": "domicile",
                "address": "Nouvelle adresse",
                "latitude": 44.9,
                "longitude": -0.6,
                "radius_m": 2000,
            },
            {
                "name": "Chalet",
                "address": "Montagne",
                "latitude": 45.9,
                "longitude": 6.8,
                "radius_m": 3000,
            },
        ]
    )

    response = admin_client.post(
        "/api/system/import/", {"data": data, "mode": "merge"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["applied"] is False
    assert response.json()["sites_created"] == ["Chalet"]
    assert response.json()["sites_unchanged"] == ["domicile"]
    assert Site.objects.count() == 1


def test_import_replace_updates_creates_and_archives(admin_client: APIClient) -> None:
    home = make_site("Domicile")
    office = make_site("Bureau")
    make_passage(office, ended_at=NOW)
    initial_interval = get_app_settings().collection_interval_s
    settings_data = {**export_configuration()["settings"], "collection_interval_s": 120}
    data = import_file(
        settings=settings_data,
        sites=[
            {
                "name": "Domicile",
                "address": "Nouvelle adresse",
                "latitude": 44.9,
                "longitude": -0.6,
                "radius_m": 2000,
            },
            {
                "name": "Chalet",
                "address": "Montagne",
                "latitude": 45.9,
                "longitude": 6.8,
                "radius_m": 3000,
            },
        ],
    )

    response = admin_client.post(
        "/api/system/import/",
        {"data": data, "mode": "replace", "dry_run": False},
        format="json",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["applied"] is True
    assert body["sites_updated"] == ["Domicile"]
    assert body["sites_created"] == ["Chalet"]
    assert body["sites_archived"] == ["Bureau"]
    assert body["settings_changes"] == [
        {"field": "collection_interval_s", "current": initial_interval, "new": 120}
    ]
    home.refresh_from_db()
    office.refresh_from_db()
    assert (home.address, home.radius_m) == ("Nouvelle adresse", 2000)
    assert office.archived_at is not None and office.is_active is False
    assert office.passages.count() == 1  # l'historique d'un site archivé est conservé
    assert Site.objects.get(name="Chalet").location.x == 6.8
    assert get_app_settings().collection_interval_s == 120


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"format": "autre"}, "format"),
        ({"version": 2}, "version"),
        (
            {
                "sites": [
                    {"name": "A", "address": "x", "latitude": 1, "longitude": 1, "radius_m": 10},
                    {"name": "a", "address": "y", "latitude": 2, "longitude": 2, "radius_m": 10},
                ]
            },
            "sites",
        ),
        (
            {
                "sites": [
                    {"name": "A", "address": "x", "latitude": 95, "longitude": 1, "radius_m": 10}
                ]
            },
            "sites",
        ),
    ],
)
def test_import_rejects_invalid_files(
    admin_client: APIClient, changes: dict[str, Any], field: str
) -> None:
    response = admin_client.post(
        "/api/system/import/", {"data": import_file(**changes), "mode": "merge"}, format="json"
    )

    assert response.status_code == 400
    assert field in response.json()["data"]


# --- Réinitialisation ----------------------------------------------------------------


def test_reset_requires_the_confirmation_word(admin_client: APIClient) -> None:
    make_passage(make_site(), ended_at=NOW)

    response = admin_client.post(
        "/api/system/reset/", {"categories": ["history"], "confirmation": "oui"}, format="json"
    )

    assert response.status_code == 400
    assert Passage.objects.count() == 1


def test_reset_of_sites_requires_history(admin_client: APIClient) -> None:
    response = admin_client.post(
        "/api/system/reset/", {"categories": ["sites"], "confirmation": "SUPPRIMER"}, format="json"
    )

    assert response.status_code == 400
    assert "categories" in response.json()


def test_reset_history_keeps_sites_and_settings(admin_client: APIClient) -> None:
    site = make_site()
    make_passage(site, ended_at=NOW)
    AircraftLastState.objects.create(icao24="3c6444")
    CollectionRun.objects.create(started_at=NOW, status=CollectionRun.STATUS_SUCCESS)
    config = get_app_settings()
    config.collection_interval_s = 120
    config.save()

    response = admin_client.post(
        "/api/system/reset/",
        {"categories": ["history"], "confirmation": "SUPPRIMER"},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["deleted"]["passages"] >= 1
    assert not Passage.objects.exists() and not TrackPoint.objects.exists()
    assert not AircraftLastState.objects.exists()
    assert Site.objects.count() == 1
    assert CollectionRun.objects.count() == 1
    assert get_app_settings().collection_interval_s == 120


def test_reset_everything(admin_client: APIClient) -> None:
    make_passage(make_site(), ended_at=NOW)
    CollectionRun.objects.create(started_at=NOW, status=CollectionRun.STATUS_SUCCESS)
    config = get_app_settings()
    config.collection_interval_s = 120
    config.save()

    response = admin_client.post(
        "/api/system/reset/",
        {
            "categories": ["history", "collections", "sites", "settings"],
            "confirmation": "SUPPRIMER",
        },
        format="json",
    )

    assert response.status_code == 200
    assert not Site.objects.exists() and not CollectionRun.objects.exists()
    assert get_app_settings().collection_interval_s == default_values()["collection_interval_s"]
    assert User.objects.filter(username="admin-test").exists()


def test_session_reports_admin_rights(admin_client: APIClient) -> None:
    # force_authenticate ne crée pas de session : on vérifie la connexion réelle.
    client = APIClient()
    client.login(username="admin-test", password="admin-password")

    assert client.get("/api/auth/session/").json()["is_superuser"] is True
