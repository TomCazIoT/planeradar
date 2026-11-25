"""Configuration des tests backend."""

import os

import pytest
from django.core.cache import cache

os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("POSTGRES_HOST", "localhost")


@pytest.fixture
def clear_cache():
    """Vide le cache Redis avant et après chaque test qui en dépend."""
    cache.clear()
    yield
    cache.clear()
