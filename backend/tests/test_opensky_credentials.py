"""Identifiants OpenSky saisis dans l'interface."""

import pytest
from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework.test import APIClient

from apps.opensky.client import get_opensky_client, reset_opensky_client
from apps.system.data_admin import RESET_SETTINGS, export_configuration, reset_data
from apps.system.models import OpenSkyCredentials
from apps.system.opensky_credentials import resolve_credentials, save_credentials

URL = "/api/system/opensky-credentials/"
SECRET = "super-secret-value"
PAYLOAD = {"client_id": "ui-client", "client_secret": SECRET}

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def environment_credentials():
    reset_opensky_client()
    with override_settings(OPENSKY_CLIENT_ID="env-client", OPENSKY_CLIENT_SECRET="env-secret"):
        yield
    reset_opensky_client()


@pytest.fixture
def superuser_client() -> APIClient:
    user = User.objects.create_superuser(username="credentials-admin", password="test-password")
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_endpoint_is_reserved_to_admins(authenticated_api_client: APIClient, method: str) -> None:
    for client in (APIClient(), authenticated_api_client):
        response = getattr(client, method)(URL, PAYLOAD, format="json")
        assert response.status_code == 403
    assert not OpenSkyCredentials.objects.exists()


def test_environment_applies_without_saved_credentials(superuser_client: APIClient) -> None:
    body = superuser_client.get(URL).json()

    assert body["source"] == "environment"
    assert body["configured"] is True
    assert body["client_id"] == ""
    assert body["secret_set"] is False


def test_saved_credentials_take_priority_and_stay_secret(superuser_client: APIClient) -> None:
    response = superuser_client.put(URL, PAYLOAD, format="json")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "interface"
    assert body["client_id"] == "ui-client"
    assert body["updated_by"] == "credentials-admin"
    assert SECRET not in response.content.decode()
    assert SECRET not in superuser_client.get(URL).content.decode()
    assert SECRET not in superuser_client.get("/api/system/settings/").content.decode()
    assert SECRET not in str(export_configuration())
    assert SECRET not in OpenSkyCredentials.objects.get().client_secret_encrypted
    assert resolve_credentials().client_secret == SECRET
    assert SECRET not in repr(resolve_credentials())


def test_delete_returns_to_environment(superuser_client: APIClient) -> None:
    superuser_client.put(URL, PAYLOAD, format="json")

    body = superuser_client.delete(URL).json()

    assert body["source"] == "environment"
    assert resolve_credentials().client_id == "env-client"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"client_id": "id"},
        {"client_secret": "secret"},
        {"client_id": "   ", "client_secret": "secret"},
        {"client_id": "id", "client_secret": ""},
        {"client_id": "x" * 256, "client_secret": "secret"},
    ],
)
def test_invalid_input_is_rejected(superuser_client: APIClient, payload: dict[str, str]) -> None:
    assert superuser_client.put(URL, payload, format="json").status_code == 400
    assert not OpenSkyCredentials.objects.exists()


def test_changed_secret_key_makes_saved_secret_unreadable(superuser_client: APIClient) -> None:
    save_credentials("ui-client", SECRET)

    with override_settings(SECRET_KEY="another-secret-key"):
        resolved = resolve_credentials()
        body = superuser_client.get(URL).json()

    assert resolved.unreadable is True
    assert resolved.configured is False  # pas de repli sur l'environnement
    assert body["unreadable"] is True


def test_shared_client_follows_credential_changes() -> None:
    first = get_opensky_client()
    assert first.client_id == "env-client"
    assert get_opensky_client() is first

    save_credentials("ui-client", SECRET)
    second = get_opensky_client()

    assert second is not first
    assert (second.client_id, second.client_secret) == ("ui-client", SECRET)
    assert get_opensky_client() is second


def test_settings_reset_keeps_credentials() -> None:
    save_credentials("ui-client", SECRET)

    reset_data({RESET_SETTINGS})

    assert resolve_credentials().client_id == "ui-client"
