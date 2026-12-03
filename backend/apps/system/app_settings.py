"""Lecture et mise à jour des réglages modifiables (``AppSettings``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser

from apps.system.models import AppSettings


@dataclass(frozen=True)
class Bounds:
    minimum: int
    maximum: int
    unit: str


# Bornes des réglages : identiques aux contraintes en base.
BOUNDS: dict[str, Bounds] = {
    "collection_interval_s": Bounds(10, 3600, "s"),
    "collection_margin_m": Bounds(0, 50_000, "m"),
    "default_site_radius_m": Bounds(1, 50_000, "m"),
    "position_retention_days": Bounds(1, 3650, "jours"),
    "unlinked_track_retention_minutes": Bounds(5, 1440, "min"),
    "max_sites": Bounds(1, 500, "sites"),
}

EDITABLE_FIELDS = tuple(BOUNDS)


def default_values() -> dict[str, Any]:
    """Valeurs initiales, issues des variables d'environnement."""
    return {
        "collection_interval_s": settings.COLLECTION_INTERVAL,
        "collection_margin_m": settings.COLLECTION_MARGIN_M,
        "default_site_radius_m": settings.DEFAULT_SITE_RADIUS_M,
        "position_retention_days": settings.POSITION_RETENTION_DAYS,
        "unlinked_track_retention_minutes": settings.UNLINKED_TRACK_RETENTION_MINUTES,
        "max_sites": settings.MAX_SITES,
    }


def _clamped_defaults() -> dict[str, Any]:
    """Valeurs initiales ramenées dans les bornes (une variable aberrante ne bloque rien)."""
    values = default_values()
    for name, bounds in BOUNDS.items():
        value = values[name]
        if value is not None:
            values[name] = min(max(int(value), bounds.minimum), bounds.maximum)
    return values


def get_app_settings() -> AppSettings:
    """Réglages courants ; créés avec les valeurs initiales au premier accès."""
    instance, _ = AppSettings.objects.get_or_create(
        id=AppSettings.SINGLETON_ID, defaults=_clamped_defaults()
    )
    return instance


def reset_app_settings(user: AbstractBaseUser | None = None) -> AppSettings:
    """Remet les réglages aux valeurs initiales."""
    instance = get_app_settings()
    for name, value in _clamped_defaults().items():
        setattr(instance, name, value)
    instance.updated_by = user if user is not None and user.is_authenticated else None
    instance.save()
    return instance


def settings_values(instance: AppSettings) -> dict[str, Any]:
    return {name: getattr(instance, name) for name in EDITABLE_FIELDS}
