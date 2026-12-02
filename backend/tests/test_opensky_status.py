"""Tests de l'endpoint de diagnostic OpenSky."""

from datetime import UTC, datetime

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.opensky import views as views_module
from apps.opensky.client import OpenSkyClient
from apps.opensky.types import QuotaInfo


@pytest.fixture
def api_client(authenticated_api_client: APIClient) -> APIClient:
    return authenticated_api_client


def test_opensky_status_unconfigured(
    api_client: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = OpenSkyClient(
        base_url="https://opensky-network.org/api",
        token_url="https://auth.example/token",
        client_id="",
        client_secret="",
    )
    monkeypatch.setattr(views_module, "get_opensky_client", lambda: fake)

    response = api_client.get(reverse("opensky:status"))

    assert response.status_code == 200
    payload = response.json()
    assert payload["configured"] is False
    assert payload["quota"] is None
    assert payload["last_error"] is None
    # Aucun secret dans la réponse
    assert "client_secret" not in payload
    assert "client_id" not in payload


def test_opensky_status_with_quota(api_client: APIClient, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = OpenSkyClient(
        base_url="https://opensky-network.org/api",
        token_url="https://auth.example/token",
        client_id="id",
        client_secret="secret",
    )
    fake.last_quota = QuotaInfo(
        remaining=1234,
        retry_after_seconds=None,
        observed_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    fake.last_error = "boom"
    monkeypatch.setattr(views_module, "get_opensky_client", lambda: fake)

    response = api_client.get(reverse("opensky:status"))

    assert response.status_code == 200
    payload = response.json()
    assert payload["configured"] is True
    assert payload["quota"]["remaining"] == 1234
    assert payload["quota"]["observed_at"].startswith("2026-01-01")
    assert payload["last_error"] == "boom"
