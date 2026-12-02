"""Tests du service et de l'endpoint de géocodage."""

from typing import Any

import pytest
from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APIClient

from apps.sites import geocoding, views
from apps.sites.geocoding import (
    GeocodingRateLimited,
    GeocodingUnavailable,
    search_addresses,
)

pytestmark = pytest.mark.django_db


class FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    def json(self) -> Any:
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


@pytest.fixture(autouse=True)
def clear_cache_before_test() -> None:
    cache.clear()
    yield
    cache.clear()


def test_search_addresses_parses_valid_results(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = [
        {"display_name": "1 rue de Test, 33000 Bordeaux", "lat": "44.806", "lon": "-0.59"},
        {"display_name": "Adresse invalide", "lat": "inconnu", "lon": "1"},
    ]
    monkeypatch.setattr(geocoding.requests, "get", lambda *args, **kwargs: FakeResponse(payload))

    results = search_addresses("1 rue de Test")

    assert len(results) == 1
    assert results[0].label.startswith("1 rue de Test")
    assert results[0].latitude == pytest.approx(44.806)


def test_search_addresses_uses_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_get(*args: Any, **kwargs: Any) -> FakeResponse:
        calls.append(kwargs)
        return FakeResponse([{"display_name": "Adresse", "lat": "44.8", "lon": "-0.5"}])

    monkeypatch.setattr(geocoding.requests, "get", fake_get)

    first = search_addresses("adresse")
    second = search_addresses("adresse")

    assert first == second
    assert len(calls) == 1


def test_search_addresses_rate_limits_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def fake_get(*args: Any, **kwargs: Any) -> FakeResponse:
        nonlocal calls
        calls += 1
        return FakeResponse([{"display_name": "Adresse", "lat": "44.8", "lon": "-0.5"}])

    monkeypatch.setattr(geocoding.requests, "get", fake_get)

    search_addresses("premiere adresse")
    with pytest.raises(GeocodingRateLimited):
        search_addresses("seconde adresse")

    assert calls == 1


def test_search_addresses_handles_http_429(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        geocoding.requests, "get", lambda *args, **kwargs: FakeResponse([], status_code=429)
    )

    with pytest.raises(GeocodingRateLimited):
        search_addresses("adresse")


def test_search_addresses_handles_provider_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        geocoding.requests, "get", lambda *args, **kwargs: FakeResponse([], status_code=503)
    )

    with pytest.raises(GeocodingUnavailable):
        search_addresses("adresse")


def test_search_addresses_handles_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        geocoding.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(ValueError("json invalide")),
    )

    with pytest.raises(GeocodingUnavailable):
        search_addresses("adresse")


def test_empty_query_returns_no_results(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("aucune requête HTTP attendue")

    monkeypatch.setattr(geocoding.requests, "get", fail)

    assert search_addresses("   ") == []


def test_geocoding_endpoint_returns_results(
    monkeypatch: pytest.MonkeyPatch, authenticated_api_client: APIClient
) -> None:
    monkeypatch.setattr(
        views,
        "search_addresses",
        lambda query: [
            geocoding.GeocodingResult(
                label="1 rue de Test, 33000 Bordeaux",
                latitude=44.806,
                longitude=-0.59,
            )
        ],
    )

    response = authenticated_api_client.post(
        reverse("geocoding-search"), {"query": "1 rue de Test"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["results"][0]["label"].startswith("1 rue de Test")


def test_geocoding_endpoint_rejects_short_query(authenticated_api_client: APIClient) -> None:
    response = authenticated_api_client.post(
        reverse("geocoding-search"), {"query": "ab"}, format="json"
    )

    assert response.status_code == 400
    assert "query" in response.json()


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (GeocodingRateLimited("limite"), 429),
        (GeocodingUnavailable("indisponible"), 502),
    ],
)
def test_geocoding_endpoint_maps_service_errors(
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    expected_status: int,
    authenticated_api_client: APIClient,
) -> None:
    def raise_error(query: str) -> None:
        raise error

    monkeypatch.setattr(views, "search_addresses", raise_error)

    response = authenticated_api_client.post(
        reverse("geocoding-search"), {"query": "adresse"}, format="json"
    )

    assert response.status_code == expected_status
    assert "detail" in response.json()
