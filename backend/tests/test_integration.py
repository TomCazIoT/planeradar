"""Test d'intégration du socle : PostgreSQL et Redis réels."""

import pytest
from django.urls import reverse
from rest_framework.test import APIClient


@pytest.mark.integration
@pytest.mark.django_db
def test_health_with_real_services() -> None:
    response = APIClient().get(reverse("system:health"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": True, "cache": True}


@pytest.mark.integration
@pytest.mark.django_db
def test_system_status_with_real_services(authenticated_api_client: APIClient) -> None:
    response = authenticated_api_client.get(reverse("system:status"))

    assert response.status_code == 200
    assert response.json()["checks"] == {"database": "ok", "cache": "ok"}
