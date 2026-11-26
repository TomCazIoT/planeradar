"""Configuration des tests backend."""

import os

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APIClient

os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("POSTGRES_HOST", "localhost")


@pytest.fixture
def clear_cache():
    """Vide le cache Redis avant et après chaque test qui en dépend."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def authenticated_api_client(db: None) -> APIClient:
    user = User.objects.create_user(username="api-test-user", password="test-password")
    client = APIClient()
    client.force_authenticate(user=user)
    return client
