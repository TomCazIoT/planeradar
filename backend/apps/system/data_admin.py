"""Export, import et réinitialisation des données de l'application.

L'export ne contient que les réglages et les sites (fichier JSON léger). La
sauvegarde complète de l'historique passe par PostgreSQL (``pg_dump``).

Import :

- ``merge`` (ajouter) : crée les sites absents ; un site existant de même nom
  est laissé tel quel ;
- ``replace`` (remplacer) : met à jour les sites de même nom, crée les autres,
  et **archive** les sites actuels absents du fichier. Rien n'est supprimé :
  l'historique des sites archivés reste consultable.

Les sites sont rapprochés par leur nom, sans tenir compte de la casse.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.contrib.gis.geos import Point
from django.db import transaction
from django.utils import timezone

from apps.collector.models import CollectionRun
from apps.sites.models import Site
from apps.sites.services import SiteLimitExceeded
from apps.system.app_settings import (
    EDITABLE_FIELDS,
    get_app_settings,
    reset_app_settings,
    settings_values,
)
from apps.tracking.models import AircraftLastState, Passage, TrackPoint

logger = logging.getLogger(__name__)

EXPORT_FORMAT = "airtracker-config"
EXPORT_VERSION = 1

RESET_HISTORY = "history"
RESET_COLLECTIONS = "collections"
RESET_SITES = "sites"
RESET_SETTINGS = "settings"
RESET_CATEGORIES = (RESET_HISTORY, RESET_COLLECTIONS, RESET_SITES, RESET_SETTINGS)
RESET_CONFIRMATION = "SUPPRIMER"

IMPORT_MERGE = "merge"
IMPORT_REPLACE = "replace"


# --- Export --------------------------------------------------------------------------


def _site_payload(site: Site) -> dict[str, Any]:
    return {
        "name": site.name,
        "address": site.address,
        "latitude": site.location.y,
        "longitude": site.location.x,
        "radius_m": site.radius_m,
        "is_active": site.is_active,
        "archived": site.archived_at is not None,
    }


def export_configuration() -> dict[str, Any]:
    """Réglages et sites, dans un format versionné."""
    return {
        "format": EXPORT_FORMAT,
        "version": EXPORT_VERSION,
        "exported_at": timezone.now().isoformat(),
        "app_version": settings.APP_VERSION,
        "settings": settings_values(get_app_settings()),
        "sites": [_site_payload(site) for site in Site.objects.order_by("name", "id")],
    }


# --- Import --------------------------------------------------------------------------


@dataclass
class ImportPlan:
    """Changements qu'un import appliquerait (aperçu) ou a appliqués."""

    settings_changes: list[dict[str, Any]] = field(default_factory=list)
    sites_created: list[str] = field(default_factory=list)
    sites_updated: list[str] = field(default_factory=list)
    sites_unchanged: list[str] = field(default_factory=list)
    sites_archived: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "settings_changes": self.settings_changes,
            "sites_created": self.sites_created,
            "sites_updated": self.sites_updated,
            "sites_unchanged": self.sites_unchanged,
            "sites_archived": self.sites_archived,
        }


def _site_differs(site: Site, data: dict[str, Any]) -> bool:
    return (
        site.address != data["address"]
        or abs(site.location.y - data["latitude"]) > 1e-7
        or abs(site.location.x - data["longitude"]) > 1e-7
        or site.radius_m != data["radius_m"]
        or site.is_active != data["is_active"]
        or (site.archived_at is not None) != data["archived"]
    )


def _existing_sites_by_name() -> dict[str, Site]:
    """Sites actuels indexés par nom ; à nom égal, un site non archivé est préféré."""
    by_name: dict[str, Site] = {}
    for site in Site.objects.order_by("archived_at", "id"):  # non archivés d'abord
        by_name.setdefault(site.name.casefold(), site)
    return by_name


def plan_import(
    payload: dict[str, Any], *, mode: str, include_settings: bool, include_sites: bool
) -> ImportPlan:
    """Calcule les changements d'un import déjà validé, sans rien modifier."""
    plan = ImportPlan()
    if include_settings:
        current = settings_values(get_app_settings())
        for name in EDITABLE_FIELDS:
            if name in payload["settings"] and current[name] != payload["settings"][name]:
                plan.settings_changes.append(
                    {"field": name, "current": current[name], "new": payload["settings"][name]}
                )
    if include_sites:
        existing = _existing_sites_by_name()
        seen: set[str] = set()
        for data in payload["sites"]:
            key = data["name"].casefold()
            seen.add(key)
            site = existing.get(key)
            if site is None:
                plan.sites_created.append(data["name"])
            elif mode == IMPORT_REPLACE and _site_differs(site, data):
                plan.sites_updated.append(data["name"])
            else:
                plan.sites_unchanged.append(data["name"])
        if mode == IMPORT_REPLACE:
            plan.sites_archived = [
                site.name
                for key, site in existing.items()
                if key not in seen and site.archived_at is None
            ]
        _check_site_limit(payload, plan, include_settings=include_settings)
    return plan


def _check_site_limit(payload: dict[str, Any], plan: ImportPlan, *, include_settings: bool) -> None:
    """Refuse un import qui ajouterait des sites au-delà de la limite.

    Un import qui n'augmente pas le nombre de sites reste permis, même si la
    limite est déjà dépassée.
    """
    limit = get_app_settings().max_sites
    if include_settings:
        limit = payload["settings"].get("max_sites", limit)
    existing = _existing_sites_by_name()
    incoming: dict[str, dict[str, Any]] = {}
    for data in payload["sites"]:
        incoming.setdefault(data["name"].casefold(), data)
    created = {name.casefold() for name in plan.sites_created}
    updated = {name.casefold() for name in plan.sites_updated}

    added = sum(1 for key in created if not incoming[key]["archived"])
    removed = len(plan.sites_archived)
    for key in updated:
        was_archived = existing[key].archived_at is not None
        if was_archived and not incoming[key]["archived"]:
            added += 1
        elif not was_archived and incoming[key]["archived"]:
            removed += 1

    total = Site.objects.not_archived().count() + added - removed
    if added > removed and total > limit:
        raise SiteLimitExceeded(
            f"Import refusé : il porterait le nombre de sites à {total}, "
            f"au-delà de la limite de {limit}."
        )


def _apply_site(site: Site, data: dict[str, Any], now: Any) -> None:
    site.address = data["address"]
    site.location = Point(data["longitude"], data["latitude"], srid=4326)
    site.radius_m = data["radius_m"]
    site.is_active = data["is_active"] and not data["archived"]
    if data["archived"] and site.archived_at is None:
        site.archived_at = now
    elif not data["archived"]:
        site.archived_at = None


@transaction.atomic
def apply_import(
    payload: dict[str, Any],
    *,
    mode: str,
    include_settings: bool,
    include_sites: bool,
    user: AbstractBaseUser | None = None,
) -> ImportPlan:
    """Applique un import déjà validé (tout ou rien)."""
    plan = plan_import(
        payload, mode=mode, include_settings=include_settings, include_sites=include_sites
    )
    now = timezone.now()
    if include_settings:
        instance = get_app_settings()
        for name, value in payload["settings"].items():
            setattr(instance, name, value)
        instance.updated_by = user if user is not None and user.is_authenticated else None
        instance.save()
    if include_sites:
        existing = _existing_sites_by_name()
        created = set(plan.sites_created)
        updated = set(plan.sites_updated)
        for data in payload["sites"]:
            if data["name"] in created:
                site = Site(name=data["name"])
                _apply_site(site, data, now)
                site.save()
                created.discard(data["name"])  # un seul site par nom
            elif data["name"] in updated:
                site = existing[data["name"].casefold()]
                _apply_site(site, data, now)
                site.save()
        if plan.sites_archived:
            Site.objects.filter(name__in=plan.sites_archived, archived_at__isnull=True).update(
                archived_at=now, is_active=False
            )
    logger.warning(
        "Import de configuration (%s) par %s : %s", mode, getattr(user, "username", "?"), plan
    )
    return plan


# --- Réinitialisation ----------------------------------------------------------------


@transaction.atomic
def reset_data(categories: set[str], *, user: AbstractBaseUser | None = None) -> dict[str, int]:
    """Efface les catégories demandées et renvoie le nombre d'éléments supprimés.

    - ``history`` : passages (et leurs positions), points de trajectoire, derniers
      états des aéronefs ;
    - ``collections`` : journal des collectes (les moyennes des statistiques
      repartent de zéro) ;
    - ``sites`` : sites ; exige ``history``, leurs passages étant supprimés avec eux ;
    - ``settings`` : réglages remis aux valeurs initiales.

    La base des aéronefs OpenSky et les comptes utilisateurs ne sont jamais touchés.
    """
    unknown = categories - set(RESET_CATEGORIES)
    if unknown:
        raise ValueError(f"Catégories inconnues : {', '.join(sorted(unknown))}.")
    if RESET_SITES in categories and RESET_HISTORY not in categories:
        raise ValueError("Supprimer les sites efface aussi leur historique.")

    deleted: dict[str, int] = {}
    if RESET_HISTORY in categories:
        deleted["track_points"] = TrackPoint.objects.all().delete()[0]
        deleted["passages"] = Passage.objects.all().delete()[0]
        deleted["aircraft_states"] = AircraftLastState.objects.all().delete()[0]
    if RESET_COLLECTIONS in categories:
        deleted["collection_runs"] = CollectionRun.objects.all().delete()[0]
    if RESET_SITES in categories:
        deleted["sites"] = Site.objects.all().delete()[0]
    if RESET_SETTINGS in categories:
        reset_app_settings(user)
        deleted["settings"] = 1
    logger.warning(
        "Réinitialisation des données (%s) par %s : %s",
        ", ".join(sorted(categories)),
        getattr(user, "username", "?"),
        deleted,
    )
    return deleted
