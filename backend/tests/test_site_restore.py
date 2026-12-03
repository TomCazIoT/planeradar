"""Désarchivage d'un site."""

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.sites.models import Site

pytestmark = pytest.mark.django_db


def _site(name: str, *, archived: bool = False) -> Site:
    site = Site.objects.create(
        name=name, address="1 rue de Test", location=Point(-0.59, 44.8, srid=4326)
    )
    if archived:
        site.archive()
    return site


def _url(site: Site) -> str:
    return f"/api/sites/{site.id}/restore/"


def test_requires_a_signed_in_account() -> None:
    site = _site("A", archived=True)

    assert APIClient().post(_url(site)).status_code == 403


def test_restored_site_is_active_again(authenticated_api_client: APIClient) -> None:
    site = _site("A", archived=True)

    response = authenticated_api_client.post(_url(site))

    assert response.status_code == 200
    assert response.json()["archived_at"] is None
    assert response.json()["is_active"] is True
    assert list(Site.objects.active()) == [site]


def test_restore_respects_the_site_limit(authenticated_api_client: APIClient) -> None:
    _site("A")
    _site("B")
    site = _site("C", archived=True)

    response = authenticated_api_client.post(_url(site))

    assert response.status_code == 400
    assert "Limite de 2 site(s)" in response.json()["detail"]
    site.refresh_from_db()
    assert site.archived_at is not None


def test_only_archived_sites_can_be_restored(authenticated_api_client: APIClient) -> None:
    site = _site("A")

    assert authenticated_api_client.post(_url(site)).status_code == 400
    assert authenticated_api_client.post("/api/sites/999999/restore/").status_code == 404
