"""Tests des endpoints de diagnostic."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.system import views


@pytest.fixture
def client(authenticated_api_client: APIClient) -> APIClient:
    return authenticated_api_client


@pytest.fixture
def checks_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(views, "check_database", lambda: True)
    monkeypatch.setattr(views, "check_cache", lambda: True)


@pytest.fixture
def checks_failing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(views, "check_database", lambda: False)
    monkeypatch.setattr(views, "check_cache", lambda: True)


def test_health_ok(client: APIClient, checks_ok: None) -> None:
    response = client.get(reverse("system:health"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": True, "cache": True}


def test_health_degraded_returns_503(client: APIClient, checks_failing: None) -> None:
    response = client.get(reverse("system:health"))

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["database"] is False


def test_system_status_contains_metadata(client: APIClient, checks_ok: None) -> None:
    response = client.get(reverse("system:status"))

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["version"]
    assert payload["timezone"] == "Europe/Paris"
    assert payload["checks"] == {"database": "ok", "cache": "ok"}


def test_system_status_degraded_returns_503(client: APIClient, checks_failing: None) -> None:
    response = client.get(reverse("system:status"))

    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "error"
