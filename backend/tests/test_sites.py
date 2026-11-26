"""Tests du modèle et de l'API des sites."""

import pytest
from django.contrib.gis.geos import Point
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.sites.models import Site

pytestmark = pytest.mark.django_db


@pytest.fixture
def client(authenticated_api_client: APIClient) -> APIClient:
    return authenticated_api_client


@pytest.fixture
def site() -> Site:
    return Site.objects.create(
        name="Site de test",
        address="Adresse de test",
        location=Point(x=-0.59, y=44.806, srid=4326),
        radius_m=1000,
    )


def site_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Domicile",
        "address": "Adresse de test",
        "latitude": 44.806,
        "longitude": -0.59,
        "radius_m": 1000,
        "is_active": True,
    }
    payload.update(overrides)
    return payload


def test_create_site_stores_point(client: APIClient) -> None:
    response = client.post(reverse("site-list"), site_payload(), format="json")

    assert response.status_code == 201
    created = Site.objects.get()
    assert created.location.x == pytest.approx(-0.59)
    assert created.location.y == pytest.approx(44.806)
    assert created.location.srid == 4326
    assert response.json()["latitude"] == pytest.approx(44.806)
    assert response.json()["longitude"] == pytest.approx(-0.59)


def test_create_site_requires_coordinates(client: APIClient) -> None:
    payload = site_payload()
    del payload["latitude"]
    del payload["longitude"]

    response = client.post(reverse("site-list"), payload, format="json")

    assert response.status_code == 400
    assert "latitude" in str(response.json()) or "non_field_errors" in response.json()


@pytest.mark.parametrize("latitude", [-91, 91])
def test_create_site_rejects_invalid_latitude(client: APIClient, latitude: float) -> None:
    response = client.post(reverse("site-list"), site_payload(latitude=latitude), format="json")

    assert response.status_code == 400
    assert "latitude" in response.json()


def test_create_site_rejects_zero_radius(client: APIClient) -> None:
    response = client.post(reverse("site-list"), site_payload(radius_m=0), format="json")

    assert response.status_code == 400
    assert "radius_m" in response.json()


def test_model_rejects_zero_radius(site: Site) -> None:
    site.radius_m = 0

    with pytest.raises(IntegrityError), transaction.atomic():
        site.save()
    site.refresh_from_db()


def test_list_excludes_archived_by_default(client: APIClient, site: Site) -> None:
    archived = Site.objects.create(
        name="Ancien site",
        address="Adresse archivée",
        location=Point(x=1, y=45, srid=4326),
        radius_m=500,
        archived_at=timezone.now(),
        is_active=False,
    )

    response = client.get(reverse("site-list"))

    assert response.status_code == 200
    names = [item["name"] for item in response.json()["results"]]
    assert names == [site.name]
    assert archived.name not in names


def test_list_can_include_archived(client: APIClient, site: Site) -> None:
    Site.objects.create(
        name="Ancien site",
        address="Adresse archivée",
        location=Point(x=1, y=45, srid=4326),
        radius_m=500,
        archived_at=timezone.now(),
        is_active=False,
    )

    response = client.get(reverse("site-list"), {"include_archived": "true"})

    assert response.status_code == 200
    assert len(response.json()["results"]) == 2


def test_list_filters_active_sites(client: APIClient, site: Site) -> None:
    Site.objects.create(
        name="Inactif",
        address="Adresse inactive",
        location=Point(x=1, y=45, srid=4326),
        radius_m=500,
        is_active=False,
    )

    response = client.get(reverse("site-list"), {"is_active": "true"})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()["results"]] == [site.name]


def test_list_rejects_invalid_boolean_filter(client: APIClient) -> None:
    response = client.get(reverse("site-list"), {"is_active": "peut-etre"})

    assert response.status_code == 400
    assert "is_active" in response.json()


def test_list_rejects_unknown_ordering(client: APIClient) -> None:
    response = client.get(reverse("site-list"), {"ordering": "location"})

    assert response.status_code == 400
    assert "ordering" in response.json()


def test_update_site_moves_point(client: APIClient, site: Site) -> None:
    response = client.patch(
        reverse("site-detail", args=[site.id]),
        {"latitude": 45.0, "longitude": 1.5, "radius_m": 2000},
        format="json",
    )

    assert response.status_code == 200
    site.refresh_from_db()
    assert site.location.x == pytest.approx(1.5)
    assert site.location.y == pytest.approx(45.0)
    assert site.radius_m == 2000


def test_update_site_rejects_partial_coordinates(client: APIClient, site: Site) -> None:
    response = client.patch(
        reverse("site-detail", args=[site.id]),
        {"latitude": 45.0},
        format="json",
    )

    assert response.status_code == 400
    assert "non_field_errors" in response.json()


def test_delete_archives_without_removing(client: APIClient, site: Site) -> None:
    response = client.delete(reverse("site-detail", args=[site.id]))

    assert response.status_code == 204
    site.refresh_from_db()
    assert site.archived_at is not None
    assert site.is_active is False
    assert Site.objects.count() == 1


def test_archived_site_remains_readable(client: APIClient, site: Site) -> None:
    client.delete(reverse("site-detail", args=[site.id]))

    response = client.get(reverse("site-detail", args=[site.id]))

    assert response.status_code == 200
    assert response.json()["archived_at"] is not None
