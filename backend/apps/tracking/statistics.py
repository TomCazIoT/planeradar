"""Statistiques temporelles des passages : évolution et profils moyens.

Principes :

- les passages sont rattachés à leur heure de début (``started_at``), exprimée
  dans le fuseau ``settings.TIME_ZONE`` ;
- les agrégats sont calculés par heure locale (heure « murale ») en base, puis
  regroupés en Python par jour, semaine ISO ou mois. Le jour du passage à
  l'heure d'hiver, les deux occurrences de 2 h sont donc fusionnées ; le jour du
  passage à l'heure d'été, 2 h n'existe pas ;
- une heure est « collectée » si au moins une collecte réussie ou partielle a
  démarré pendant cette heure. Une heure non collectée n'est jamais présentée
  comme une heure sans passage : les moyennes sont divisées par la couverture
  réelle, pas par la durée calendaire.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Count
from django.db.models.functions import TruncHour

from apps.collector.models import CollectionRun
from apps.sites.models import Site
from apps.tracking.aircraft_metadata import ICAO_AIRCRAFT_CLASS_PATTERN, infer_classes
from apps.tracking.models import Passage

MAX_BUCKETS = 1000
MAX_PERIOD_DAYS = 3660  # environ 10 ans
COLLECTED_RUN_STATUSES = (CollectionRun.STATUS_SUCCESS, CollectionRun.STATUS_PARTIAL)
HOURS_PER_DAY = 24


class AircraftCategory(StrEnum):
    JET = "jet"
    TURBOPROP = "turboprop"
    PISTON = "piston"
    HELICOPTER = "helicopter"
    OTHER = "other"
    UNKNOWN = "unknown"


CATEGORY_LABELS: dict[AircraftCategory, str] = {
    AircraftCategory.JET: "Jet",
    AircraftCategory.TURBOPROP: "Turbopropulseur",
    AircraftCategory.PISTON: "Piston",
    AircraftCategory.HELICOPTER: "Hélicoptère",
    AircraftCategory.OTHER: "Autre",
    AircraftCategory.UNKNOWN: "Inconnu",
}

_FIXED_WING = frozenset("LSA")  # avion terrestre, hydravion, amphibie
_ENGINE_CATEGORIES = {
    "J": AircraftCategory.JET,
    "T": AircraftCategory.TURBOPROP,
    "P": AircraftCategory.PISTON,
}


class Granularity(StrEnum):
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"


class ProfilePeriod(StrEnum):
    DAY = "day"  # moyenne par heure de la journée
    WEEK = "week"  # moyenne par jour de la semaine
    YEAR = "year"  # moyenne par jour, pour chaque mois


@dataclass(frozen=True)
class StatisticsQuery:
    """Période (jours locaux, bornes incluses) et site éventuel."""

    date_from: date
    date_to: date
    site: Site | None = None


def classify_aircraft(icao_class: str | None) -> AircraftCategory:
    """Catégorie d'un aéronef d'après son descripteur ICAO (ex. « L2J »)."""
    value = (icao_class or "").strip().upper()
    if not ICAO_AIRCRAFT_CLASS_PATTERN.fullmatch(value):
        return AircraftCategory.UNKNOWN
    if value[0] == "H":
        return AircraftCategory.HELICOPTER
    if value[0] in _FIXED_WING:
        return _ENGINE_CATEGORIES.get(value[2], AircraftCategory.OTHER)
    return AircraftCategory.OTHER


def categories_payload() -> list[dict[str, str]]:
    return [
        {"key": category.value, "label": CATEGORY_LABELS[category]} for category in AircraftCategory
    ]


# --- Découpage temporel -----------------------------------------------------


def _timezone() -> ZoneInfo:
    return ZoneInfo(settings.TIME_ZONE)


def _local_bounds(query: StatisticsQuery, tz: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(query.date_from, time.min, tzinfo=tz)
    end = datetime.combine(query.date_to + timedelta(days=1), time.min, tzinfo=tz)
    return start, end


def _wall_hour(moment: datetime, tz: ZoneInfo) -> datetime:
    """Heure locale tronquée, sans fuseau (clé de regroupement)."""
    return moment.astimezone(tz).replace(minute=0, second=0, microsecond=0, tzinfo=None)


def bucket_start(wall_hour: datetime, granularity: Granularity) -> datetime:
    """Début (heure locale sans fuseau) de la tranche contenant ``wall_hour``."""
    if granularity is Granularity.HOUR:
        return wall_hour
    day = wall_hour.replace(hour=0)
    if granularity is Granularity.DAY:
        return day
    if granularity is Granularity.WEEK:
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def count_buckets(date_from: date, date_to: date, granularity: Granularity) -> int:
    """Nombre de tranches couvrant la période (approché à l'heure près pour ``hour``)."""
    days = (date_to - date_from).days + 1
    if granularity is Granularity.HOUR:
        return days * HOURS_PER_DAY
    if granularity is Granularity.DAY:
        return days
    if granularity is Granularity.WEEK:
        first_monday = date_from - timedelta(days=date_from.weekday())
        return (date_to - first_monday).days // 7 + 1
    return (date_to.year - date_from.year) * 12 + date_to.month - date_from.month + 1


def _wall_hours(start: datetime, end: datetime, tz: ZoneInfo) -> list[datetime]:
    """Heures locales existantes dans [start, end), dans l'ordre, sans doublon."""
    hours: dict[datetime, None] = {}
    moment = start.astimezone(ZoneInfo("UTC"))
    end_utc = end.astimezone(ZoneInfo("UTC"))
    while moment < end_utc:
        hours[_wall_hour(moment, tz)] = None
        moment += timedelta(hours=1)
    return list(hours)


# --- Lecture des données -----------------------------------------------------


def _passage_counts(
    query: StatisticsQuery, start: datetime, end: datetime, tz: ZoneInfo
) -> dict[datetime, Counter[AircraftCategory]]:
    """Nombre de passages par heure locale et par catégorie."""
    passages = Passage.objects.filter(started_at__gte=start, started_at__lt=end)
    if query.site is not None:
        passages = passages.filter(site=query.site)
    rows = (
        passages.annotate(hour=TruncHour("started_at", tzinfo=tz))
        .values("hour", "aircraft__icao_aircraft_class", "aircraft__aircraft_type")
        .annotate(count=Count("id"))
        .order_by()
    )
    rows = list(rows)
    inferred = infer_classes(
        row["aircraft__aircraft_type"] for row in rows if not row["aircraft__icao_aircraft_class"]
    )
    counts: dict[datetime, Counter[AircraftCategory]] = defaultdict(Counter)
    for row in rows:
        category = classify_aircraft(
            row["aircraft__icao_aircraft_class"] or inferred.get(row["aircraft__aircraft_type"])
        )
        counts[_wall_hour(row["hour"], tz)][category] += row["count"]
    return counts


def _collected_hours(
    query: StatisticsQuery, start: datetime, end: datetime, tz: ZoneInfo
) -> set[datetime]:
    """Heures locales pendant lesquelles au moins une collecte a abouti."""
    if query.site is not None:
        # Avant sa création, le site n'était pas surveillé.
        start = max(start, query.site.created_at)
    if start >= end:
        return set()
    hours = (
        CollectionRun.objects.filter(
            status__in=COLLECTED_RUN_STATUSES, started_at__gte=start, started_at__lt=end
        )
        .annotate(hour=TruncHour("started_at", tzinfo=tz))
        .values_list("hour", flat=True)
        .distinct()
        .order_by()
    )
    return {_wall_hour(hour, tz) for hour in hours}


def _category_counts(counter: Counter[AircraftCategory]) -> dict[str, int]:
    return {category.value: counter[category] for category in AircraftCategory if counter[category]}


# --- Évolution -----------------------------------------------------------------


def build_timeline(query: StatisticsQuery, granularity: Granularity) -> dict[str, Any]:
    """Passages par tranche de temps, toutes tranches de la période incluses."""
    tz = _timezone()
    start, end = _local_bounds(query, tz)
    counts = _passage_counts(query, start, end, tz)
    collected = _collected_hours(query, start, end, tz)

    buckets: dict[datetime, dict[str, Any]] = {}
    for hour in _wall_hours(start, end, tz):
        key = bucket_start(hour, granularity)
        bucket = buckets.setdefault(key, {"counter": Counter(), "collected_hours": 0})
        bucket["counter"].update(counts.get(hour, Counter()))
        if hour in collected:
            bucket["collected_hours"] += 1

    return {
        "granularity": granularity.value,
        "timezone": settings.TIME_ZONE,
        "categories": categories_payload(),
        "buckets": [
            {
                "start": key.replace(tzinfo=tz).isoformat(),
                "total": sum(bucket["counter"].values()),
                "counts": _category_counts(bucket["counter"]),
                "collected_hours": bucket["collected_hours"],
            }
            for key, bucket in buckets.items()
        ],
    }


# --- Profils moyens ------------------------------------------------------------

_PROFILE_SLOTS: dict[ProfilePeriod, tuple[Iterable[int], Callable[[datetime], int]]] = {
    ProfilePeriod.DAY: (range(24), lambda hour: hour.hour),
    ProfilePeriod.WEEK: (range(1, 8), lambda hour: hour.isoweekday()),
    ProfilePeriod.YEAR: (range(1, 13), lambda hour: hour.month),
}


def _average(count: int, divisor: float) -> float | None:
    return round(count / divisor, 2) if divisor > 0 else None


def build_profile(query: StatisticsQuery, period: ProfilePeriod) -> dict[str, Any]:
    """Nombre moyen de passages par créneau, rapporté aux heures collectées.

    - ``day`` : passages par heure, pour chaque heure de la journée ;
    - ``week`` : passages par jour, pour chaque jour de la semaine ;
    - ``year`` : passages par jour, pour chaque mois.

    Pour ``week`` et ``year``, le diviseur est le nombre d'heures collectées
    divisé par 24 : une journée à moitié collectée compte pour une demi-journée.
    """
    tz = _timezone()
    start, end = _local_bounds(query, tz)
    counts = _passage_counts(query, start, end, tz)
    collected = _collected_hours(query, start, end, tz)
    slots, slot_of = _PROFILE_SLOTS[period]

    slot_counts: dict[int, Counter[AircraftCategory]] = defaultdict(Counter)
    for hour, counter in counts.items():
        slot_counts[slot_of(hour)].update(counter)
    slot_hours: Counter[int] = Counter(slot_of(hour) for hour in collected)

    hours_per_unit = 1 if period is ProfilePeriod.DAY else HOURS_PER_DAY
    result_slots = []
    for slot in slots:
        counter = slot_counts[slot]
        divisor = slot_hours[slot] / hours_per_unit
        result_slots.append(
            {
                "slot": slot,
                "total": sum(counter.values()),
                "counts": _category_counts(counter),
                "collected_hours": slot_hours[slot],
                "average": _average(sum(counter.values()), divisor),
                "averages": {
                    category: _average(count, divisor)
                    for category, count in _category_counts(counter).items()
                }
                if divisor > 0
                else {},
            }
        )

    return {
        "period": period.value,
        "unit": "per_hour" if period is ProfilePeriod.DAY else "per_day",
        "timezone": settings.TIME_ZONE,
        "collected_hours": len(collected),
        "categories": categories_payload(),
        "slots": result_slots,
    }


# --- Carte de chaleur jour de semaine × heure ----------------------------------


def build_heatmap(query: StatisticsQuery) -> dict[str, Any]:
    """Passages moyens par heure collectée, pour chaque jour de semaine et heure.

    Les 168 créneaux sont toujours présents. ``average`` vaut ``None`` pour un
    créneau jamais collecté, à distinguer d'une moyenne nulle.
    """
    tz = _timezone()
    start, end = _local_bounds(query, tz)
    counts = _passage_counts(query, start, end, tz)
    collected = _collected_hours(query, start, end, tz)

    totals: Counter[tuple[int, int]] = Counter()
    for hour, counter in counts.items():
        totals[hour.isoweekday(), hour.hour] += sum(counter.values())
    hours = Counter((hour.isoweekday(), hour.hour) for hour in collected)

    return {
        "unit": "per_hour",
        "timezone": settings.TIME_ZONE,
        "collected_hours": len(collected),
        "cells": [
            {
                "weekday": weekday,
                "hour": hour,
                "total": totals[weekday, hour],
                "collected_hours": hours[weekday, hour],
                "average": _average(totals[weekday, hour], hours[weekday, hour]),
            }
            for weekday in range(1, 8)
            for hour in range(HOURS_PER_DAY)
        ],
    }
