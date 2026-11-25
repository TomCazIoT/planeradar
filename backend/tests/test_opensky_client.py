"""Tests du client OpenSky (HTTP entièrement simulé)."""

from datetime import UTC, datetime, timedelta

import pytest
import requests

from apps.opensky.client import OpenSkyClient, reset_opensky_client
from apps.opensky.errors import (
    OpenSkyAuthenticationError,
    OpenSkyConfigurationError,
    OpenSkyRateLimited,
    OpenSkyRequestError,
    OpenSkyResponseError,
    OpenSkyUnavailable,
)
from apps.opensky.types import BoundingBox


class FakeResponse:
    def __init__(self, payload=None, status_code=200, headers=None, json_error=False):
        self.payload = payload
        self.status_code = status_code
        self.headers = headers or {}
        self._json_error = json_error

    def json(self):
        if self._json_error:
            raise ValueError("json invalide")
        return self.payload


class FakeSession:
    def __init__(self, post_responses=None, get_responses=None):
        self.post_responses = list(post_responses or [])
        self.get_responses = list(get_responses or [])
        self.posts = []
        self.gets = []

    def post(self, url, data=None, timeout=None, **kwargs):
        self.posts.append({"url": url, "data": data, "timeout": timeout})
        if not self.post_responses:
            raise AssertionError("Aucune réponse POST prévue")
        item = self.post_responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def request(self, method, url, params=None, headers=None, timeout=None, **kwargs):
        self.gets.append(
            {"method": method, "url": url, "params": params, "headers": headers, "timeout": timeout}
        )
        if not self.get_responses:
            raise AssertionError("Aucune réponse GET prévue")
        item = self.get_responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    # compatibilité si le code appelle .get directement
    def get(self, url, params=None, headers=None, timeout=None, **kwargs):
        return self.request("GET", url, params=params, headers=headers, timeout=timeout)


def make_client(**overrides):
    now = {"value": datetime(2026, 1, 1, 12, 0, tzinfo=UTC)}
    sleeps = []
    session = overrides.pop("session", None) or FakeSession()
    client = OpenSkyClient(
        base_url="https://opensky-network.org/api",
        token_url="https://auth.example/token",
        client_id="client-id",
        client_secret="client-secret",
        timeout=5,
        max_retries=overrides.pop("max_retries", 2),
        session=session,
        clock=lambda: now["value"],
        sleeper=lambda delay: sleeps.append(delay),
        **overrides,
    )
    return client, session, now, sleeps


def token_response(expires_in=1800):
    return FakeResponse({"access_token": "access-token", "expires_in": expires_in})


def states_payload(states=None, time=1700000000):
    return {"time": time, "states": states if states is not None else []}


# ------------------------------------------------------------------ #
# Configuration
# ------------------------------------------------------------------ #
def test_client_not_configured_raises() -> None:
    client = OpenSkyClient(
        base_url="https://opensky-network.org/api",
        token_url="https://auth.example/token",
        client_id="",
        client_secret="",
    )

    assert client.is_configured() is False
    with pytest.raises(OpenSkyConfigurationError):
        client.get_states()


def test_client_configured() -> None:
    client, *_ = make_client()
    assert client.is_configured() is True


# ------------------------------------------------------------------ #
# Authentification
# ------------------------------------------------------------------ #
def test_refresh_token_stores_token_and_expiry() -> None:
    client, session, now, _ = make_client()
    session.post_responses.append(token_response(1800))

    token = client._refresh_token()

    assert token == "access-token"
    assert client._token == "access-token"
    assert client._token_expires_at == now["value"] + timedelta(seconds=1770)
    assert len(session.posts) == 1
    assert session.posts[0]["data"]["grant_type"] == "client_credentials"
    assert session.posts[0]["data"]["client_id"] == "client-id"


def test_get_token_reuses_valid_token() -> None:
    client, session, now, _ = make_client()
    session.post_responses.append(token_response(1800))
    first = client._get_token()
    second = client._get_token()

    assert first == second == "access-token"
    assert len(session.posts) == 1


def test_get_token_refreshes_when_expired() -> None:
    client, session, now, _ = make_client()
    session.post_responses.append(token_response(1800))
    client._get_token()
    now["value"] = now["value"] + timedelta(hours=1)
    session.post_responses.append(token_response(1800))

    token = client._get_token()

    assert token == "access-token"
    assert len(session.posts) == 2


def test_refresh_token_authentication_failure() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(FakeResponse({"error": "invalid"}, status_code=401))

    with pytest.raises(OpenSkyAuthenticationError):
        client._refresh_token()


def test_refresh_token_server_error() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(FakeResponse({}, status_code=503))

    with pytest.raises(OpenSkyUnavailable):
        client._refresh_token()


def test_refresh_token_network_error() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(requests.ConnectionError("boom"))

    with pytest.raises(OpenSkyUnavailable):
        client._refresh_token()


def test_refresh_token_invalid_json() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(FakeResponse(None, status_code=200, json_error=True))

    with pytest.raises(OpenSkyResponseError):
        client._refresh_token()


def test_refresh_token_missing_access_token() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(FakeResponse({"expires_in": 1800}, status_code=200))

    with pytest.raises(OpenSkyAuthenticationError):
        client._refresh_token()


# ------------------------------------------------------------------ #
# get_states
# ------------------------------------------------------------------ #
def test_get_states_success_parses_and_quota() -> None:
    client, session, now, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(
        FakeResponse(
            states_payload([["3c6444", "DLH123", "Germany", 1700000000, 1700000010, 10.5, 47.8]]),
            status_code=200,
            headers={"X-Rate-Limit-Remaining": "3999"},
        )
    )

    response, quota = client.get_states()

    assert len(response.states) == 1
    assert response.states[0].icao24 == "3c6444"
    assert response.states[0].callsign == "DLH123"
    assert quota.remaining == 3999
    assert client.last_quota is quota
    assert client.last_error is None
    # Vérifie l'en-tête Authorization
    assert session.gets[0]["headers"]["Authorization"] == "Bearer access-token"
    assert session.gets[0]["url"].endswith("/states/all")


def test_get_states_empty_states() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse(states_payload(None), status_code=200))

    response, _ = client.get_states()

    assert response.states == []


def test_get_states_with_bounding_box_params() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse(states_payload(), status_code=200))
    box = BoundingBox(lamin=45.0, lomin=5.0, lamax=47.0, lomax=10.0)

    client.get_states(bounding_box=box)

    params = session.gets[0]["params"]
    as_dict = dict(params)
    assert as_dict["lamin"] == 45.0
    assert as_dict["lamax"] == 47.0
    assert as_dict["lomin"] == 5.0
    assert as_dict["lomax"] == 10.0


def test_get_states_with_icao24_repeated() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse(states_payload(), status_code=200))

    client.get_states(icao24=["3c6444", "abc9f3"])

    params = session.gets[0]["params"]
    icao_values = [value for key, value in params if key == "icao24"]
    assert icao_values == ["3c6444", "abc9f3"]


def test_get_states_with_time_and_extended() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse(states_payload(), status_code=200))

    client.get_states(time=1700000000, extended=True)

    params = dict(session.gets[0]["params"])
    assert params["time"] == 1700000000
    assert params["extended"] == 1


def test_get_states_401_refreshes_token_and_retries() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.post_responses.append(token_response())  # refresh
    session.get_responses.append(FakeResponse({"detail": "unauthorized"}, status_code=401))
    session.get_responses.append(FakeResponse(states_payload(), status_code=200))

    response, _ = client.get_states()

    assert response.states == []
    assert len(session.posts) == 2
    assert len(session.gets) == 2


def test_get_states_401_twice_raises_auth() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse({}, status_code=401))
    session.get_responses.append(FakeResponse({}, status_code=401))

    with pytest.raises(OpenSkyAuthenticationError):
        client.get_states()


def test_get_states_429_raises_rate_limited() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(
        FakeResponse(
            {},
            status_code=429,
            headers={"X-Rate-Limit-Remaining": "0", "X-Rate-Limit-Retry-After-Seconds": "60"},
        )
    )

    with pytest.raises(OpenSkyRateLimited) as exc_info:
        client.get_states()

    assert exc_info.value.retry_after_seconds == 60
    assert client.last_quota is not None
    assert client.last_quota.remaining == 0
    assert client.last_quota.retry_after_seconds == 60


def test_get_states_400_raises_request_error() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse({}, status_code=400))

    with pytest.raises(OpenSkyRequestError):
        client.get_states()


def test_get_states_5xx_retries_then_raises() -> None:
    client, session, _, sleeps = make_client(max_retries=2)
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse({}, status_code=503))
    session.get_responses.append(FakeResponse({}, status_code=503))
    session.get_responses.append(FakeResponse({}, status_code=503))

    with pytest.raises(OpenSkyUnavailable):
        client.get_states()

    assert len(session.gets) == 3
    assert len(sleeps) == 2


def test_get_states_5xx_then_success() -> None:
    client, session, _, sleeps = make_client(max_retries=2)
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse({}, status_code=503))
    session.get_responses.append(FakeResponse(states_payload(), status_code=200))

    response, _ = client.get_states()

    assert response.states == []
    assert len(session.gets) == 2
    assert len(sleeps) == 1


def test_get_states_network_error_retries() -> None:
    client, session, _, sleeps = make_client(max_retries=1)
    session.post_responses.append(token_response())
    session.get_responses.append(requests.Timeout("timeout"))
    session.get_responses.append(FakeResponse(states_payload(), status_code=200))

    response, _ = client.get_states()

    assert response.states == []
    assert len(sleeps) == 1


def test_get_states_network_error_exhausted() -> None:
    client, session, _, _ = make_client(max_retries=1)
    session.post_responses.append(token_response())
    session.get_responses.append(requests.Timeout("timeout"))
    session.get_responses.append(requests.Timeout("timeout"))

    with pytest.raises(OpenSkyUnavailable):
        client.get_states()


def test_get_states_invalid_json_raises() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse(None, status_code=200, json_error=True))

    with pytest.raises(OpenSkyResponseError):
        client.get_states()


def test_get_states_invalid_payload_raises() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    session.get_responses.append(FakeResponse("not-an-object", status_code=200))

    with pytest.raises(OpenSkyResponseError):
        client.get_states()


def test_invalidate_token() -> None:
    client, session, _, _ = make_client()
    session.post_responses.append(token_response())
    client._get_token()
    client.invalidate_token()

    assert client._token is None
    assert client._token_expires_at is None


def test_reset_opensky_client() -> None:
    reset_opensky_client()
