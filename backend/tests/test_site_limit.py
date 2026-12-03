"""Limite du nombre de sites."""

from typing import Any

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from apps.sites.models import Site
from apps.system.app_settings import get_app_settings
from apps.system.data_admin import export_configuration

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client() -> APIClient:
    user = User.objects.create_superuser(username="limit-admin", password="test-password")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _site(name: str) -> dict[str, Any]:
    return {
        "name": name,
        "address": "1 rue de Test",
        "latitude": 44.8,
        "longitude": -0.59,
        "radius_m": 1000,
    }


def _create(client: APIClient, name: str):
    return client.post("/api/sites/", _site(name), format="json")


def _import(client: APIClient, data: dict[str, Any], **options: Any):
    body = {"data": data, "mode": "merge", "dry_run": False, **options}
    return client.post("/api/system/import/", body, format="json")


def _set_limit(value: int) -> None:
    config = get_app_settings()
    config.max_sites = value
    config.save()


def test_default_limit_is_two_sites(authenticated_api_client: APIClient) -> None:
    assert get_app_settings().max_sites == 2
    assert _create(authenticated_api_client, "A").status_code == 201
    assert _create(authenticated_api_client, "B").status_code == 201

    response = _create(authenticated_api_client, "C")

    assert response.status_code == 400
    assert "Limite de 2 site(s)" in response.json()["detail"]
    assert Site.objects.count() == 2


def test_inactive_sites_count_but_archived_do_not(authenticated_api_client: APIClient) -> None:
    first = _create(authenticated_api_client, "A").json()["id"]
    _create(authenticated_api_client, "B")
    authenticated_api_client.patch(f"/api/sites/{first}/", {"is_active": False}, format="json")
    assert _create(authenticated_api_client, "C").status_code == 400

    authenticated_api_client.delete(f"/api/sites/{first}/")

    assert _create(authenticated_api_client, "C").status_code == 201


def test_lowering_the_limit_keeps_existing_sites(authenticated_api_client: APIClient) -> None:
    first = _create(authenticated_api_client, "A").json()["id"]
    _create(authenticated_api_client, "B")
    _set_limit(1)

    patch = authenticated_api_client.patch(f"/api/sites/{first}/", {"name": "A2"}, format="json")

    assert patch.status_code == 200
    assert Site.objects.not_archived().count() == 2


def test_admin_raises_the_limit(admin_client: APIClient) -> None:
    response = admin_client.patch("/api/system/settings/", {"max_sites": 3}, format="json")

    assert response.status_code == 200
    for name in "ABC":
        assert _create(admin_client, name).status_code == 201
    for invalid in (0, 501):
        patch = admin_client.patch("/api/system/settings/", {"max_sites": invalid}, format="json")
        assert patch.status_code == 400


@pytest.mark.parametrize("dry_run", [True, False])
def test_import_cannot_exceed_the_limit(admin_client: APIClient, dry_run: bool) -> None:
    data = export_configuration()
    data["sites"] = [_site(name) for name in "ABC"]

    response = _import(admin_client, data, include_settings=False, dry_run=dry_run)

    assert response.status_code == 400
    assert "limite de 2" in response.json()["detail"]
    assert not Site.objects.exists()


def test_import_may_raise_the_limit(admin_client: APIClient) -> None:
    data = export_configuration()
    data["settings"]["max_sites"] = 3
    data["sites"] = [_site(name) for name in "ABC"]

    assert _import(admin_client, data).status_code == 200
    assert Site.objects.count() == 3


def test_older_export_without_limit_is_accepted(admin_client: APIClient) -> None:
    _set_limit(7)
    data = export_configuration()
    del data["settings"]["max_sites"]

    assert _import(admin_client, data).status_code == 200
    assert get_app_settings().max_sites == 7
