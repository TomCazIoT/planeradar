"""Service de collecte mutualisée OpenSky."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from django.conf import settings
from django.utils import timezone

from apps.opensky.client import OpenSkyClient
from apps.opensky.errors import OpenSkyError
from apps.opensky.types import (
    AircraftState,
    BoundingBox,
    bounding_box_for_site,
)
from apps.sites.models import Site

DEFAULT_MAX_ZONE_AREA_SQ_DEG = 100.0
DEFAULT_MERGE_MARGIN_DEG = 2.0


@dataclass
class CollectionZone:
    """Zone géographique interrogée en une requête OpenSky."""

    sites: list[Site]
    bounding_box: BoundingBox

    @property
    def site_ids(self) -> list[int]:
        return [site.id for site in self.sites]


@dataclass
class CollectionResult:
    """Résultat d'une exécution de collecte."""

    run: Any
    zones: list[CollectionZone]
    states: list[tuple[AircraftState, list[int]]] = field(default_factory=list)
    observed_site_ids: list[int] = field(default_factory=list)  # zones ayant répondu


def _site_bounding_box(site: Site, margin_m: float) -> BoundingBox:
    return bounding_box_for_site(
        latitude=site.location.y,
        longitude=site.location.x,
        # Au-delà du rayon, pour observer les approches et les sorties.
        radius_m=site.radius_m + margin_m,
    )


def _merge_boxes(first: BoundingBox, second: BoundingBox) -> BoundingBox:
    return BoundingBox(
        lamin=min(first.lamin, second.lamin),
        lomin=min(first.lomin, second.lomin),
        lamax=max(first.lamax, second.lamax),
        lomax=max(first.lomax, second.lomax),
    )


def _boxes_close_or_overlap(first: BoundingBox, second: BoundingBox, margin_deg: float) -> bool:
    if (
        first.lamax + margin_deg >= second.lamin
        and second.lamax + margin_deg >= first.lamin
        and first.lomax + margin_deg >= second.lomin
        and second.lomax + margin_deg >= first.lomin
    ):
        return True

    center_first = (
        (first.lamin + first.lamax) / 2.0,
        (first.lomin + first.lomax) / 2.0,
    )
    center_second = (
        (second.lamin + second.lamax) / 2.0,
        (second.lomin + second.lomax) / 2.0,
    )
    distance = math.hypot(center_first[0] - center_second[0], center_first[1] - center_second[1])
    return distance <= margin_deg


def build_collection_zones(
    sites: Iterable[Site],
    *,
    max_area_sq_deg: float = DEFAULT_MAX_ZONE_AREA_SQ_DEG,
    merge_margin_deg: float = DEFAULT_MERGE_MARGIN_DEG,
    margin_m: float | None = None,
) -> list[CollectionZone]:
    """Regroupe les sites proches pour limiter le nombre de requêtes OpenSky.

    ``margin_m`` : distance interrogée au-delà du rayon de chaque site
    (par défaut ``COLLECTION_MARGIN_M``).
    """
    margin = settings.COLLECTION_MARGIN_M if margin_m is None else margin_m
    active_sites = [site for site in sites if getattr(site, "is_active", True)]
    zones: list[CollectionZone] = [
        CollectionZone(sites=[site], bounding_box=_site_bounding_box(site, margin))
        for site in active_sites
    ]

    changed = True
    while changed and len(zones) > 1:
        changed = False
        best_pair: tuple[int, int, BoundingBox] | None = None
        best_area_increase: float | None = None

        for i in range(len(zones)):
            for j in range(i + 1, len(zones)):
                try:
                    merged = _merge_boxes(zones[i].bounding_box, zones[j].bounding_box)
                except ValueError:
                    continue
                if merged.area_sq_degrees() > max_area_sq_deg:
                    continue
                if not _boxes_close_or_overlap(
                    zones[i].bounding_box, zones[j].bounding_box, merge_margin_deg
                ):
                    continue
                area_increase = (
                    merged.area_sq_degrees()
                    - zones[i].bounding_box.area_sq_degrees()
                    - zones[j].bounding_box.area_sq_degrees()
                )
                if best_area_increase is None or area_increase < best_area_increase:
                    best_area_increase = area_increase
                    best_pair = (i, j, merged)

        if best_pair is None:
            break

        i, j, merged = best_pair
        merged_sites = zones[i].sites + zones[j].sites
        # Supprimer j puis i (indices décroissants).
        for index in sorted((i, j), reverse=True):
            del zones[index]
        zones.append(CollectionZone(sites=merged_sites, bounding_box=merged))
        changed = True

    return zones


def deduplicate_states(
    entries: list[tuple[AircraftState, list[int]]],
) -> list[tuple[AircraftState, list[int]]]:
    """Déduplique par ICAO24 et horodatage de position, en fusionnant les sites."""
    grouped: dict[tuple[str, datetime | None], tuple[AircraftState, set[int]]] = {}
    for state, site_ids in entries:
        timestamp = state.time_position or state.last_contact
        key = (state.icao24, timestamp)
        if key in grouped:
            grouped[key][1].update(site_ids)
        else:
            grouped[key] = (state, set(site_ids))

    return [(state, sorted(site_ids)) for state, site_ids in grouped.values()]


def collect_once(
    *,
    client: OpenSkyClient | None = None,
    sites: Iterable[Site] | None = None,
    now: datetime | None = None,
    site_loader: Callable[[], Iterable[Site]] | None = None,
    margin_m: float | None = None,
) -> CollectionResult:
    """Exécute une collecte complète et enregistre une ``CollectionRun``."""
    from apps.collector.models import CollectionRun

    if client is None:
        from apps.opensky.client import get_opensky_client

        client = get_opensky_client()

    if sites is None:
        sites = site_loader() if site_loader is not None else Site.objects.filter(is_active=True)

    site_list = list(sites)
    zones = build_collection_zones(site_list, margin_m=margin_m)
    started_at = now or timezone.now()

    run = CollectionRun.objects.create(
        started_at=started_at,
        status=CollectionRun.STATUS_SUCCESS,
        zones_requested=len(zones),
    )

    entries: list[tuple[AircraftState, list[int]]] = []
    errors: list[str] = []
    observed_site_ids: list[int] = []
    last_quota = None

    for zone in zones:
        try:
            response, quota = client.get_states(bounding_box=zone.bounding_box)
            last_quota = quota
            observed_site_ids.extend(zone.site_ids)
            for state in response.states:
                entries.append((state, list(zone.site_ids)))
        except OpenSkyError as exc:
            errors.append(str(exc))
            if isinstance(exc, Exception) and exc.__class__.__name__ == "OpenSkyConfigurationError":
                # configuration manquante : inutile de continuer
                pass

    deduped = deduplicate_states(entries)

    ended_at = timezone.now()
    if errors and not entries:
        status_value = CollectionRun.STATUS_FAILED
    elif errors:
        status_value = CollectionRun.STATUS_PARTIAL
    else:
        status_value = CollectionRun.STATUS_SUCCESS

    run.ended_at = ended_at
    run.status = status_value
    run.aircraft_received = len(deduped)
    run.quota_remaining = last_quota.remaining if last_quota is not None else None
    run.error_message = "\n".join(errors)
    if errors:
        run.error_code = "OPENSKY_ERROR"
    run.save(
        update_fields=[
            "ended_at",
            "status",
            "aircraft_received",
            "quota_remaining",
            "error_message",
            "error_code",
        ]
    )

    return CollectionResult(
        run=run, zones=zones, states=deduped, observed_site_ids=observed_site_ids
    )


def is_collection_due(
    *,
    now: datetime,
    last_started_at: datetime | None,
    interval_s: int,
    tolerance_s: float,
) -> bool:
    """Indique si l'intervalle de collecte est écoulé depuis la dernière exécution.

    Le planificateur déclenche la tâche à pas fixe ; ``tolerance_s`` (en
    général un demi-pas) évite de sauter une collecte à cause de la gigue.
    """
    if last_started_at is None:
        return True
    return (now - last_started_at).total_seconds() >= interval_s - tolerance_s
