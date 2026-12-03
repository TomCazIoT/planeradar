"""Tests de l'authentification par session et de la protection CSRF."""

import pytest
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_business_api_rejects_anonymous_requests() -> None:
    response = APIClient().get(reverse("site-list"))

    assert response.status_code == 403


def test_session_endpoint_is_public_and_sets_csrf_token() -> None:
    response = APIClient().get(reverse("system:session"))

    assert response.status_code == 200
    assert response.json()["authenticated"] is False
    assert response.json()["csrf_token"]


def test_login_requires_csrf_and_authenticates_user() -> None:
    user = User.objects.create_user(username="pilot", password="correct-password")
    client = APIClient(enforce_csrf_checks=True)
    csrf_response = client.get(reverse("system:csrf"))
    csrf_token = csrf_response.json()["csrf_token"]

    denied = client.post(
        reverse("system:login"),
        {"username": user.username, "password": "correct-password"},
        format="json",
    )
    assert denied.status_code == 403

    response = client.post(
        reverse("system:login"),
        {"username": user.username, "password": "correct-password"},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 200
    assert response.json() == {
        "authenticated": True,
        "username": "pilot",
        "is_superuser": False,
        "must_change_password": False,
    }
    assert client.get(reverse("site-list")).status_code == 200


def test_login_accepts_local_browser_origin() -> None:
    user = User.objects.create_user(username="pilot", password="correct-password")
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("system:csrf")).json()["csrf_token"]

    response = client.post(
        reverse("system:login"),
        {"username": user.username, "password": "correct-password"},
        format="json",
        HTTP_ORIGIN="http://localhost:8090",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    assert response.status_code == 200


@pytest.mark.parametrize("remember_me", [False, True])
def test_session_endpoint_reports_logged_in_user(remember_me: bool) -> None:
    User.objects.create_user(username="pilot", password="correct-password")
    client = APIClient(enforce_csrf_checks=True)
    csrf_token = client.get(reverse("system:csrf")).json()["csrf_token"]
    client.post(
        reverse("system:login"),
        {"username": "pilot", "password": "correct-password", "remember_me": remember_me},
        format="json",
        HTTP_X_CSRFTOKEN=csrf_token,
    )

    response = client.get(reverse("system:session"))

    assert response.status_code == 200
    assert response.json()["authenticated"] is True
    assert response.json()["username"] == "pilot"


def test_login_without_remember_me_expires_at_browser_close() -> None:
    User.objects.create_user(username="pilot", password="correct-password")
    client = APIClient()

    response = client.post(
        reverse("system:login"),
        {"username": "pilot", "password": "correct-password"},
        format="json",
    )

    assert response.status_code == 200
    assert client.session.get_expire_at_browser_close() is True
    session_cookie = response.cookies[settings.SESSION_COOKIE_NAME]
    assert session_cookie["max-age"] == ""
    assert session_cookie["expires"] == ""


@override_settings(SESSION_COOKIE_AGE=3600)
def test_login_with_remember_me_sets_persistent_session_cookie() -> None:
    User.objects.create_user(username="pilot", password="correct-password")
    client = APIClient()

    response = client.post(
        reverse("system:login"),
        {"username": "pilot", "password": "correct-password", "remember_me": True},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["authenticated"] is True
    assert client.session.get_expire_at_browser_close() is False
    assert response.cookies[settings.SESSION_COOKIE_NAME]["max-age"] == 3600


def test_login_rejects_invalid_remember_me_value() -> None:
    User.objects.create_user(username="pilot", password="correct-password")

    response = APIClient().post(
        reverse("system:login"),
        {"username": "pilot", "password": "correct-password", "remember_me": "peut-être"},
        format="json",
    )

    assert response.status_code == 400
    assert "remember_me" in response.json()


def test_logout_requires_authenticated_session_and_csrf() -> None:
    user = User.objects.create_user(username="pilot", password="correct-password")
    client = APIClient(enforce_csrf_checks=True)
    client.force_login(user)
    csrf_token = client.get(reverse("system:csrf")).json()["csrf_token"]

    response = client.post(reverse("system:logout"), HTTP_X_CSRFTOKEN=csrf_token)

    assert response.status_code == 204
    assert client.get(reverse("site-list")).status_code == 403


def test_bootstrap_admin_creates_superuser_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AIRTRACKER_ADMIN_USERNAME", "bootstrap-admin")
    monkeypatch.setenv("AIRTRACKER_ADMIN_EMAIL", "admin@example.test")
    monkeypatch.setenv("AIRTRACKER_ADMIN_PASSWORD", "initial-random-secret")

    call_command("bootstrap_admin")

    admin = User.objects.get(username="bootstrap-admin")
    assert admin.is_superuser is True
    assert admin.email == "admin@example.test"
    assert admin.check_password("initial-random-secret")

    monkeypatch.setenv("AIRTRACKER_ADMIN_PASSWORD", "replacement-secret")
    call_command("bootstrap_admin")

    admin.refresh_from_db()
    assert admin.check_password("initial-random-secret")
    assert not admin.check_password("replacement-secret")


def test_bootstrap_admin_skips_when_password_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AIRTRACKER_ADMIN_USERNAME", "unbootstrapped-admin")
    monkeypatch.delenv("AIRTRACKER_ADMIN_PASSWORD", raising=False)

    call_command("bootstrap_admin")

    assert not User.objects.filter(username="unbootstrapped-admin").exists()


def test_login_throttle_cannot_be_bypassed_with_forwarded_header(clear_cache) -> None:
    """Changer X-Forwarded-For ne doit pas remettre le compteur à zéro."""
    User.objects.create_user(username="pilot", password="correct-password")
    codes = [
        APIClient()
        .post(
            reverse("system:login"),
            {"username": "pilot", "password": "wrong"},
            format="json",
            REMOTE_ADDR="172.18.0.5",
            # Nginx ajoute l'adresse réelle en dernier ; le début vient du client.
            HTTP_X_FORWARDED_FOR=f"10.0.0.{index}, 203.0.113.9",
        )
        .status_code
        for index in range(12)
    ]

    assert codes[:10] == [401] * 10
    assert codes[10:] == [429, 429]
