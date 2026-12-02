"""Tests des statistiques temporelles des passages (sans réseau)."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.collector.models import CollectionRun
from apps.sites.models import Site
from apps.tracking import aircraft_metadata
from apps.tracking import statistics as stats
from apps.tracking.models import Aircraft, AircraftMetadata, Passage
from apps.tracking.statistics import AircraftCategory, Granularity, ProfilePeriod

pytestmark = pytest.mark.django_db

LONG_AGO = datetime(2020, 1, 1, tzinfo=UTC)


def make_site(name: str = "Domicile", created_at: datetime = LONG_AGO) -> Site:
    site = Site.objects.create(
        name=name, address="Adresse", location=Point(x=-0.59, y=44.8, srid=4326), radius_m=1000
    )
    Site.objects.filter(pk=site.pk).update(created_at=created_at)
    site.refresh_from_db()
    return site


def make_passage(
    site: Site, started_at: datetime, icao_class: str = "", icao24: str = ""
) -> Passage:
    icao24 = icao24 or f"{Passage.objects.count():06x}"
    aircraft, _ = Aircraft.objects.get_or_create(
        icao24=icao24, defaults={"icao_aircraft_class": icao_class}
    )
    return Passage.objects.create(
        site=site, aircraft=aircraft, started_at=started_at, status=Passage.STATUS_CLOSED
    )


def make_run(started_at: datetime, status: str = CollectionRun.STATUS_SUCCESS) -> CollectionRun:
    return CollectionRun.objects.create(started_at=started_at, status=status)


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=UTC)


# --- Catégories ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("icao_class", "expected"),
    [
        ("L2J", AircraftCategory.JET),
        ("L4J", AircraftCategory.JET),
        ("L2T", AircraftCategory.TURBOPROP),
        ("L1P", AircraftCategory.PISTON),
        ("A1P", AircraftCategory.PISTON),
        ("H1T", AircraftCategory.HELICOPTER),
        ("H2T", AircraftCategory.HELICOPTER),
        ("G1P", AircraftCategory.OTHER),
        ("L1E", AircraftCategory.OTHER),
        ("l2j", AircraftCategory.JET),
        ("", AircraftCategory.UNKNOWN),
        (None, AircraftCategory.UNKNOWN),
        ("B738", AircraftCategory.UNKNOWN),
        ("L-J", AircraftCategory.UNKNOWN),
    ],
)
def test_classify_aircraft(icao_class: str | None, expected: AircraftCategory) -> None:
    assert stats.classify_aircraft(icao_class) is expected


# --- Import de la classe ICAO ------------------------------------------------------


def test_import_reads_icao_aircraft_class_and_ignores_invalid_values(tmp_path: Path) -> None:
    Aircraft.objects.create(icao24="abc123")
    path = tmp_path / "aircraft.csv"
    path.write_text(
        "'icao24','manufacturerName','model','registration','typecode','icaoAircraftClass'\n"
        "'abc123','Airbus','A320','F-HBNA','A320','l2j'\n"
        "'def456','','','','','B738'\n",
        encoding="utf-8",
    )

    report = aircraft_metadata.import_file(path)

    assert report.ignored_values == 1
    assert AircraftMetadata.objects.get(icao24="abc123").icao_aircraft_class == "L2J"
    assert AircraftMetadata.objects.get(icao24="def456").icao_aircraft_class == ""
    assert Aircraft.objects.get(icao24="abc123").icao_aircraft_class == "L2J"


# --- Découpage -------------------------------------------------------------------


def test_count_buckets() -> None:
    assert stats.count_buckets(date(2026, 12, 1), date(2026, 12, 1), Granularity.HOUR) == 24
    assert stats.count_buckets(date(2026, 11, 1), date(2026, 12, 11), Granularity.HOUR) == 984
    assert stats.count_buckets(date(2026, 11, 1), date(2026, 11, 30), Granularity.DAY) == 30
    # Mercredi 25/11 -> mercredi 02/12 : deux semaines ISO entamées.
    assert stats.count_buckets(date(2026, 11, 25), date(2026, 12, 2), Granularity.WEEK) == 2
    assert stats.count_buckets(date(2025, 11, 15), date(2026, 2, 1), Granularity.MONTH) == 4


# --- Évolution -------------------------------------------------------------------


def test_timeline_by_day_uses_local_days_and_reports_coverage() -> None:
    site = make_site()
    make_passage(site, utc(2026, 12, 1, 9, 0), "L2J")  # 10 h à Paris
    make_passage(site, utc(2026, 12, 1, 22, 30))  # 23 h 30 à Paris, sans classe
    make_passage(site, utc(2026, 12, 1, 23, 30), "H1T")  # 0 h 30 le 02/12 à Paris
    make_run(utc(2026, 12, 1, 9, 10))
    make_run(utc(2026, 12, 1, 9, 40))  # même heure : comptée une fois
    make_run(utc(2026, 12, 1, 10, 10), CollectionRun.STATUS_FAILED)  # non collectée
    make_run(utc(2026, 12, 2, 5, 0), CollectionRun.STATUS_PARTIAL)

    result = stats.build_timeline(
        stats.StatisticsQuery(date(2026, 12, 1), date(2026, 12, 3)), Granularity.DAY
    )

    assert [bucket["start"] for bucket in result["buckets"]] == [
        "2026-12-01T00:00:00+01:00",
        "2026-12-02T00:00:00+01:00",
        "2026-12-03T00:00:00+01:00",
    ]
    first, second, third = result["buckets"]
    assert first == {
        "start": "2026-12-01T00:00:00+01:00",
        "total": 2,
        "counts": {"jet": 1, "unknown": 1},
        "collected_hours": 1,
    }
    assert (second["total"], second["counts"], second["collected_hours"]) == (
        1,
        {"helicopter": 1},
        1,
    )
    assert (third["total"], third["counts"], third["collected_hours"]) == (0, {}, 0)
    assert [item["key"] for item in result["categories"]] == [c.value for c in AircraftCategory]


@pytest.mark.parametrize(
    ("day", "expected_hours"),
    [(date(2026, 3, 29), 23), (date(2026, 10, 25), 24), (date(2026, 12, 1), 24)],
)
def test_timeline_by_hour_handles_daylight_saving_changes(day: date, expected_hours: int) -> None:
    result = stats.build_timeline(stats.StatisticsQuery(day, day), Granularity.HOUR)

    assert len(result["buckets"]) == expected_hours
    assert result["buckets"][0]["start"].startswith(f"{day.isoformat()}T00:00:00")


def test_timeline_by_week_and_month() -> None:
    site = make_site()
    make_passage(site, utc(2026, 11, 25, 12, 0), "L2T")
    make_passage(site, utc(2026, 12, 2, 12, 0), "L1P")
    query = stats.StatisticsQuery(date(2026, 11, 25), date(2026, 12, 2))

    weeks = stats.build_timeline(query, Granularity.WEEK)["buckets"]
    months = stats.build_timeline(query, Granularity.MONTH)["buckets"]

    assert [(b["start"][:10], b["counts"]) for b in weeks] == [
        ("2026-11-23", {"turboprop": 1}),
        ("2026-11-30", {"piston": 1}),
    ]
    assert [(b["start"][:10], b["total"]) for b in months] == [
        ("2026-11-01", 1),
        ("2026-12-01", 1),
    ]


def test_timeline_filters_site_and_ignores_coverage_before_site_creation() -> None:
    site = make_site(created_at=utc(2026, 12, 1, 12, 0))
    other = make_site("Bureau")
    make_passage(site, utc(2026, 12, 1, 13, 0), "L2J")
    make_passage(other, utc(2026, 12, 1, 13, 5), "L2J")
    make_run(utc(2026, 12, 1, 8, 0))  # avant la création du site
    make_run(utc(2026, 12, 1, 13, 0))

    result = stats.build_timeline(
        stats.StatisticsQuery(date(2026, 12, 1), date(2026, 12, 1), site), Granularity.DAY
    )

    assert result["buckets"][0]["total"] == 1
    assert result["buckets"][0]["collected_hours"] == 1


# --- Profils moyens --------------------------------------------------------------


def test_daily_profile_averages_per_collected_hour() -> None:
    site = make_site()
    # 10 h à Paris (UTC+1) les 01/12 et 02/12 : 3 passages pour 2 heures collectées.
    make_passage(site, utc(2026, 12, 1, 9, 5), "L2J")
    make_passage(site, utc(2026, 12, 1, 9, 30), "H1T")
    make_passage(site, utc(2026, 12, 2, 9, 5), "L2J")
    make_run(utc(2026, 12, 1, 9, 0))
    make_run(utc(2026, 12, 2, 9, 0))
    make_run(utc(2026, 12, 2, 10, 0))  # 11 h collectée, sans passage

    result = stats.build_profile(
        stats.StatisticsQuery(date(2026, 12, 1), date(2026, 12, 2)), ProfilePeriod.DAY
    )

    slots = {slot["slot"]: slot for slot in result["slots"]}
    assert len(slots) == 24
    assert result["unit"] == "per_hour"
    assert result["collected_hours"] == 3
    assert slots[10]["average"] == 1.5
    assert slots[10]["averages"] == {"jet": 1.0, "helicopter": 0.5}
    assert slots[10]["collected_hours"] == 2
    assert (slots[11]["average"], slots[11]["total"]) == (0.0, 0)
    # Aucune collecte à midi : moyenne indisponible, pas 0.
    assert (slots[12]["average"], slots[12]["averages"]) == (None, {})


def test_weekly_profile_weights_partially_collected_days() -> None:
    site = make_site()
    tuesday = utc(2026, 12, 1, 0, 0)  # mardi 01/12, 1 h à Paris
    for index in range(3):
        make_passage(site, tuesday + timedelta(hours=index), "L2J")
    for hour in range(12):  # 12 heures collectées : une demi-journée
        make_run(tuesday + timedelta(hours=hour))

    result = stats.build_profile(
        stats.StatisticsQuery(date(2026, 11, 30), date(2026, 12, 6)), ProfilePeriod.WEEK
    )

    slots = {slot["slot"]: slot for slot in result["slots"]}
    assert list(slots) == [1, 2, 3, 4, 5, 6, 7]
    assert result["unit"] == "per_day"
    assert slots[2]["average"] == 6.0
    assert slots[1]["average"] is None


def test_yearly_profile_has_twelve_months() -> None:
    result = stats.build_profile(
        stats.StatisticsQuery(date(2026, 1, 1), date(2026, 12, 31)), ProfilePeriod.YEAR
    )

    assert [slot["slot"] for slot in result["slots"]] == list(range(1, 13))
    assert all(slot["average"] is None for slot in result["slots"])


# --- API ---------------------------------------------------------------------------


def test_statistics_endpoints_require_authentication() -> None:
    client = APIClient()
    params = "date_from=2026-12-01&date_to=2026-12-02"

    assert client.get(f"/api/statistics/timeline/?granularity=day&{params}").status_code == 403
    assert client.get(f"/api/statistics/profile/?period=day&{params}").status_code == 403


def test_timeline_endpoint_returns_buckets(authenticated_api_client: APIClient) -> None:
    site = make_site()
    make_passage(site, utc(2026, 12, 1, 9, 0), "L2J")

    response = authenticated_api_client.get(
        f"/api/statistics/timeline/?granularity=day&date_from=2026-12-01&date_to=2026-12-02&site={site.id}"
    )

    assert response.status_code == 200
    body = response.json()
    assert body["granularity"] == "day"
    assert body["timezone"] == "Europe/Paris"
    assert [bucket["total"] for bucket in body["buckets"]] == [1, 0]


def test_profile_endpoint_returns_slots(authenticated_api_client: APIClient) -> None:
    response = authenticated_api_client.get(
        "/api/statistics/profile/?period=week&date_from=2026-11-01&date_to=2026-11-30"
    )

    assert response.status_code == 200
    assert len(response.json()["slots"]) == 7


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("granularity=minute&date_from=2026-12-01&date_to=2026-12-02", "granularity"),
        ("granularity=day&date_from=2026-12-03&date_to=2026-12-02", "date_to"),
        ("granularity=day&date_from=hier&date_to=2026-12-02", "date_from"),
        ("granularity=day&date_to=2026-12-02", "date_from"),
        ("granularity=hour&date_from=2026-10-01&date_to=2026-11-30", "granularity"),
        ("granularity=month&date_from=2000-01-01&date_to=2026-12-02", "date_from"),
        ("granularity=day&date_from=2026-12-01&date_to=2026-12-02&site=999999", "site"),
    ],
)
def test_timeline_endpoint_rejects_invalid_parameters(
    authenticated_api_client: APIClient, query: str, field: str
) -> None:
    response = authenticated_api_client.get(f"/api/statistics/timeline/?{query}")

    assert response.status_code == 400
    assert field in response.json()


def test_profile_endpoint_rejects_unknown_period(authenticated_api_client: APIClient) -> None:
    response = authenticated_api_client.get(
        "/api/statistics/profile/?period=month&date_from=2026-12-01&date_to=2026-12-02"
    )

    assert response.status_code == 400
    assert "period" in response.json()
