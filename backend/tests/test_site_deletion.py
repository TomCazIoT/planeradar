"""Suppression définitive d'un site."""

import pytest
from django.contrib.auth.models import User
from django.contrib.gis.geos import Point
from django.utils import timezone
from rest_framework.test import APIClient

from apps.sites.models import Site
from apps.tracking.models import Aircraft, Passage, Position, TrackPoint

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client() -> APIClient:
    user = User.objects.create_superuser(username="deletion-admin", password="test-password")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def _site_with_history(name: str, icao24: str) -> Site:
    location = Point(-0.59, 44.8, srid=4326)
    site = Site.objects.create(name=name, address="1 rue de Test", location=location)
    aircraft = Aircraft.objects.create(icao24=icao24)
    now = timezone.now()
    passage = Passage.objects.create(site=site, aircraft=aircraft, started_at=now)
    Position.objects.create(passage=passage, position=location, observed_at=now)
    TrackPoint.objects.create(site=site, aircraft=aircraft, position=location, observed_at=now)
    return site


def _url(site: Site) -> str:
    return f"/api/sites/{site.id}/permanent/"


@pytest.mark.parametrize("method", ["get", "delete"])
def test_reserved_to_signed_in_accounts(method: str) -> None:
    site = _site_with_history("A", "aaaaaa")

    assert getattr(APIClient(), method)(_url(site)).status_code == 403
    assert Passage.objects.count() == 1


def test_a_regular_user_can_delete(authenticated_api_client: APIClient) -> None:
    site = _site_with_history("A", "aaaaaa")

    assert authenticated_api_client.delete(_url(site)).status_code == 200
    assert not Site.objects.exists()


def test_preview_deletes_nothing(admin_client: APIClient) -> None:
    site = _site_with_history("A", "aaaaaa")

    response = admin_client.get(_url(site))

    assert response.json() == {"passages": 1, "track_points": 1}
    assert Site.objects.filter(id=site.id).exists()


@pytest.mark.parametrize("archived", [False, True])
def test_deletes_the_site_and_only_its_history(admin_client: APIClient, archived: bool) -> None:
    site = _site_with_history("A", "aaaaaa")
    other = _site_with_history("B", "bbbbbb")
    if archived:
        site.archive()

    response = admin_client.delete(_url(site))

    assert response.status_code == 200
    assert response.json() == {"passages": 1, "track_points": 1}
    assert list(Site.objects.all()) == [other]
    assert list(Passage.objects.values_list("site_id", flat=True)) == [other.id]
    assert Position.objects.count() == 1
    assert TrackPoint.objects.count() == 1
    assert Aircraft.objects.count() == 2


def test_unknown_site(admin_client: APIClient) -> None:
    assert admin_client.delete("/api/sites/999999/permanent/").status_code == 404
