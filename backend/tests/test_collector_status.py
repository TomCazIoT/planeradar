"""Tests de l'endpoint de diagnostic du collecteur."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.collector.models import CollectionRun

pytestmark = pytest.mark.django_db


@pytest.fixture
def api_client(authenticated_api_client: APIClient) -> APIClient:
    return authenticated_api_client


def test_collector_status_never_run(api_client: APIClient) -> None:
    response = api_client.get(reverse("collector:status"))

    assert response.status_code == 200
    assert response.json()["status"] == "never_run"


def test_collector_status_with_run(api_client: APIClient) -> None:
    from django.utils import timezone

    CollectionRun.objects.create(
        started_at=timezone.now(),
        ended_at=timezone.now(),
        status=CollectionRun.STATUS_SUCCESS,
        zones_requested=2,
        aircraft_received=5,
        quota_remaining=99,
    )

    response = api_client.get(reverse("collector:status"))

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["zones_requested"] == 2
    assert payload["aircraft_received"] == 5
    assert payload["quota_remaining"] == 99


def test_collector_status_last_success_ignores_failed_and_running(api_client: APIClient) -> None:
    from datetime import timedelta

    from django.utils import timezone

    now = timezone.now()
    success_end = now - timedelta(minutes=10)
    CollectionRun.objects.create(
        started_at=success_end, ended_at=success_end, status=CollectionRun.STATUS_SUCCESS
    )
    CollectionRun.objects.create(
        started_at=now - timedelta(minutes=5), ended_at=now, status=CollectionRun.STATUS_FAILED
    )
    CollectionRun.objects.create(started_at=now, status=CollectionRun.STATUS_SUCCESS)

    payload = api_client.get(reverse("collector:status")).json()

    assert payload["last_success_at"] == success_end.isoformat()


def test_collector_status_ignores_running_collection(api_client: APIClient) -> None:
    from django.utils import timezone

    now = timezone.now()
    CollectionRun.objects.create(started_at=now, ended_at=now, status=CollectionRun.STATUS_FAILED)
    CollectionRun.objects.create(started_at=timezone.now(), status=CollectionRun.STATUS_SUCCESS)

    assert api_client.get(reverse("collector:status")).json()["status"] == "failed"
