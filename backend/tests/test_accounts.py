"""Comptes utilisateurs : droits, mot de passe provisoire, gestion par l'admin."""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from apps.system.accounts import create_user, must_change_password

pytestmark = pytest.mark.django_db

NEW_PASSWORD = "Nuage-Altitude-4821"
ADMIN_ONLY = [
    "/api/users/",
    "/api/system/settings/",
    "/api/system/export/",
    "/api/system/opensky-credentials/",
]
SHARED = [
    "/api/sites/",
    "/api/sites/options/",
    "/api/passages/",
    "/api/system/status/",
    "/api/system/collector/",
]


@pytest.fixture(autouse=True)
def _fresh_throttle(clear_cache):
    yield


@pytest.fixture
def admin() -> User:
    return User.objects.create_superuser(username="chef", password="Mot-de-passe-admin-9")


def _session(username: str, password: str) -> APIClient:
    """Vraie session : le middleware ne voit pas ``force_authenticate``."""
    client = APIClient()
    assert client.login(username=username, password=password)
    return client


def _admin_client(admin: User) -> APIClient:
    client = APIClient()
    client.force_login(admin)
    return client


def _change(client: APIClient, current: str, new: str = NEW_PASSWORD):
    return client.post(
        "/api/auth/password/", {"current_password": current, "new_password": new}, format="json"
    )


def _ready_user(admin: User) -> tuple[User, APIClient]:
    user, password = create_user("pilote", "", by=admin)
    client = _session("pilote", password)
    assert _change(client, password).status_code == 204
    return user, client


def test_rights_of_each_account_type(admin: User) -> None:
    _, user_client = _ready_user(admin)
    admin_client = _admin_client(admin)

    for url in ADMIN_ONLY:
        assert APIClient().get(url).status_code == 403, url
        assert user_client.get(url).status_code == 403, url
        assert admin_client.get(url).status_code == 200, url
    for url in SHARED:
        assert APIClient().get(url).status_code == 403, url
        assert user_client.get(url).status_code == 200, url
    assert user_client.post("/api/users/", {"username": "x"}, format="json").status_code == 403


def test_admin_creates_a_user_with_a_temporary_password(admin: User) -> None:
    client = _admin_client(admin)

    response = client.post("/api/users/", {"username": "pilote"}, format="json")

    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    password = response.json()["temporary_password"]
    assert len(password) == 16
    user = User.objects.get(username="pilote")
    assert (user.is_superuser, user.is_staff) == (False, False)
    assert user.check_password(password)
    assert must_change_password(user)
    assert password not in client.get("/api/users/").content.decode()


@pytest.mark.parametrize("username", ["", "CHEF", "nom avec espace", "x" * 151])
def test_invalid_username_is_rejected(admin: User, username: str) -> None:
    response = _admin_client(admin).post("/api/users/", {"username": username}, format="json")

    assert response.status_code == 400
    assert User.objects.count() == 1


def test_temporary_password_blocks_everything_but_its_change(admin: User) -> None:
    _, password = create_user("pilote", "", by=admin)
    client = _session("pilote", password)

    for url in SHARED:
        response = client.get(url)
        assert response.status_code == 403, url
        assert response.json()["code"] == "password_change_required"
    assert client.get("/api/auth/session/").json()["must_change_password"] is True

    assert _change(client, password).status_code == 204

    # La session reste ouverte et l'accès est rendu.
    assert client.get("/api/sites/").status_code == 200
    assert client.get("/api/auth/session/").json()["must_change_password"] is False


@pytest.mark.parametrize(
    ("current", "new", "field"),
    [
        ("faux", NEW_PASSWORD, "current_password"),
        (None, "court", "new_password"),
        (None, "12345678901", "new_password"),
        (None, None, "new_password"),
    ],
)
def test_rejected_password_change(admin: User, current, new, field: str) -> None:
    user, password = create_user("pilote", "", by=admin)
    client = _session("pilote", password)

    response = _change(client, current or password, new or password)

    assert response.status_code == 400
    assert field in response.json()
    assert must_change_password(user)


def test_reset_closes_sessions_and_requires_a_new_change(admin: User) -> None:
    user, client = _ready_user(admin)

    response = _admin_client(admin).post(f"/api/users/{user.id}/reset-password/")

    assert response.status_code == 200
    assert client.get("/api/sites/").status_code == 403
    fresh = _session("pilote", response.json()["temporary_password"])
    assert fresh.get("/api/sites/").json()["code"] == "password_change_required"


def test_deactivate_reactivate_and_delete(admin: User) -> None:
    user, client = _ready_user(admin)
    manager = _admin_client(admin)
    url = f"/api/users/{user.id}/"

    assert manager.patch(url, {"is_active": False}, format="json").status_code == 200
    assert client.get("/api/sites/").status_code == 403
    assert not APIClient().login(username="pilote", password=NEW_PASSWORD)
    assert manager.patch(url, {"is_active": True}, format="json").status_code == 200
    assert APIClient().login(username="pilote", password=NEW_PASSWORD)

    assert manager.delete(url).status_code == 204
    assert not User.objects.filter(username="pilote").exists()


def test_admin_accounts_cannot_be_managed(admin: User) -> None:
    client = _admin_client(admin)
    url = f"/api/users/{admin.id}/"

    assert client.patch(url, {"is_active": False}, format="json").status_code == 403
    assert client.delete(url).status_code == 403
    assert client.post(f"{url}reset-password/").status_code == 403
    admin.refresh_from_db()
    assert admin.is_active


def test_password_change_attempts_are_limited(admin: User) -> None:
    _, password = create_user("pilote", "", by=admin)
    client = _session("pilote", password)

    codes = [_change(client, "faux").status_code for _ in range(11)]

    assert codes[-1] == 429
