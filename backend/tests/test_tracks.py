"""Tests des trajectoires autour des sites (sans réseau)."""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.opensky.types import AircraftState
from apps.sites.models import Site
from apps.tracking.models import Passage, Position, TrackPoint
from apps.tracking.services import process_aircraft, process_observation
from apps.tracking.tracks import (
    TrackQuery,
    build_site_tracks,
    purge_unlinked_track_points,
)

pytestmark = pytest.mark.django_db

SITE_LAT, SITE_LON = 44.806, -0.59
START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)  # 10 h à Paris
# À cette latitude, 0,01° de longitude ≈ 790 m.
LON_STEP_M = 790


def make_site(name: str = "Domicile", lat: float = SITE_LAT, lon: float = SITE_LON) -> Site:
    return Site.objects.create(
        name=name, address="Adresse", location=Point(x=lon, y=lat, srid=4326), radius_m=1000
    )


def state(minute: float, lon_offset: float, lat_offset: float = 0.0, icao24: str = "3c6444"):
    return AircraftState(
        icao24=icao24,
        callsign="AFR123",
        latitude=SITE_LAT + lat_offset,
        longitude=SITE_LON + lon_offset,
        time_position=START + timedelta(minutes=minute),
        baro_altitude=1500.0,
        velocity=150.0,
        true_track=90.0,
    )


def fly(site: Site, path: list[tuple[float, float]], **kwargs) -> None:
    for minute, lon_offset in path:
        process_observation(site=site, state=state(minute, lon_offset, **kwargs))


# Ouest -> est, une observation par minute : 7,9 km et 4 km avant, au-dessus du
# site, 4 km et 7,9 km après, puis 23,7 km (hors marge de 15 km).
CROSSING = [(0, -0.10), (1, -0.05), (2, 0.0), (3, 0.05), (4, 0.10), (5, 0.30)]


def test_points_before_and_after_a_passage_are_linked_to_it() -> None:
    site = make_site()

    fly(site, CROSSING)

    passage = Passage.objects.get()
    assert passage.status == Passage.STATUS_CLOSED
    points = list(TrackPoint.objects.order_by("observed_at"))
    assert len(points) == 5  # le dernier point est hors de la marge
    assert all(point.passage_id == passage.id for point in points)
    assert points[0].observed_at == START


def test_aircraft_passing_nearby_leaves_unlinked_points_that_are_purged() -> None:
    site = make_site()
    # 3,3 km au nord du site : jamais dans le rayon de 1 km.
    fly(site, [(0, -0.05), (1, 0.0), (2, 0.05)], lat_offset=0.03)

    assert Passage.objects.count() == 0
    assert TrackPoint.objects.filter(passage__isnull=True).count() == 3

    assert purge_unlinked_track_points(now=START + timedelta(minutes=30)) == 0
    assert purge_unlinked_track_points(now=START + timedelta(hours=2)) == 3
    assert not TrackPoint.objects.exists()


def test_purge_keeps_linked_points() -> None:
    site = make_site()
    fly(site, CROSSING)

    assert purge_unlinked_track_points(now=START + timedelta(days=1)) == 0
    assert TrackPoint.objects.count() == 5


def test_point_after_a_long_gap_is_not_linked() -> None:
    site = make_site()
    fly(site, [(0, -0.05), (1, 0.0), (2, 0.05)])
    # Retour 10 minutes plus tard, à l'écart du rayon : nouvel épisode.
    fly(site, [(12, 0.10)])

    passage = Passage.objects.get()
    assert TrackPoint.objects.filter(passage=passage).count() == 3
    assert TrackPoint.objects.get(observed_at=START + timedelta(minutes=12)).passage is None


def test_points_before_a_gap_are_not_linked_backwards() -> None:
    site = make_site()
    fly(site, [(0, -0.10)])
    # Dix minutes sans nouvelles, puis approche et entrée dans le rayon.
    fly(site, [(10, -0.05), (11, 0.0)])

    passage = Passage.objects.get()
    assert TrackPoint.objects.get(observed_at=START).passage is None
    assert TrackPoint.objects.filter(passage=passage).count() == 2


def test_traversal_between_two_observations_gets_both_points() -> None:
    site = make_site()
    # 4 km à l'ouest puis 4 km à l'est : traversée complète entre deux observations.
    fly(site, [(0, -0.05), (1, 0.05)])

    passage = Passage.objects.get()
    assert passage.entry_time_estimated and passage.exit_time_estimated
    assert TrackPoint.objects.filter(passage=passage).count() == 2


def test_same_observation_twice_is_stored_once() -> None:
    site = make_site()
    fly(site, [(0, -0.05), (0, -0.05)])

    assert TrackPoint.objects.count() == 1


def test_points_are_kept_per_site_within_its_margin_only() -> None:
    near = make_site()
    far = make_site("Loin", lon=SITE_LON + 1.0)  # environ 79 km à l'est

    process_aircraft(sites=[near, far], state=state(0, -0.05))

    assert TrackPoint.objects.filter(site=near).count() == 1
    assert TrackPoint.objects.filter(site=far).count() == 0


# --- Lecture et API ----------------------------------------------------------------


def test_build_site_tracks_merges_points_in_order() -> None:
    site = make_site()
    fly(site, CROSSING)

    result = build_site_tracks(TrackQuery(site, date(2026, 12, 1), date(2026, 12, 1)))

    assert result["passage_count"] == 1
    assert result["truncated"] is False
    track = result["tracks"][0]
    assert track["category"] == "unknown"
    assert track["callsign"] == "AFR123"
    times = [point["observed_at"] for point in track["points"]]
    assert times == sorted(times)
    # Une observation à la fois point de trajectoire et position du passage : une seule entrée.
    observed = [point for point in track["points"] if not point["interpolated"]]
    assert len(observed) == 5
    assert (
        len(track["points"])
        == len(observed) + Position.objects.filter(is_interpolated=True).count()
    )
    assert result["site"]["radius_m"] == 1000


def test_build_site_tracks_limits_the_number_of_tracks() -> None:
    site = make_site()
    for index in range(3):
        process_observation(site=site, state=state(index * 20, 0.0, icao24=f"00000{index}"))

    result = build_site_tracks(TrackQuery(site, date(2026, 12, 1), date(2026, 12, 1)), limit=2)

    assert result["passage_count"] == 3
    assert result["truncated"] is True
    assert len(result["tracks"]) == 2


def test_tracks_endpoint_accepts_a_full_year(authenticated_api_client: APIClient) -> None:
    site = make_site()
    fly(site, CROSSING)

    response = authenticated_api_client.get(
        f"/api/sites/{site.id}/tracks/?date_from=2026-01-01&date_to=2026-12-31"
    )

    assert response.status_code == 200
    point = response.json()["tracks"][0]["points"][0]
    assert point == {
        "latitude": 44.806,
        "longitude": -0.69,
        "observed_at": "2026-12-01T09:00:00+00:00",
        "interpolated": False,
    }


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("date_from=2026-01-01&date_to=2027-01-02", "date_from"),
        ("date_from=2026-12-02&date_to=2026-12-01", "date_to"),
        ("date_to=2026-12-01", "date_from"),
    ],
)
def test_tracks_endpoint_rejects_invalid_period(
    authenticated_api_client: APIClient, query: str, field: str
) -> None:
    site = make_site()

    response = authenticated_api_client.get(f"/api/sites/{site.id}/tracks/?{query}")

    assert response.status_code == 400
    assert field in response.json()


def test_tracks_endpoint_unknown_site_and_anonymous(authenticated_api_client: APIClient) -> None:
    query = "date_from=2026-12-01&date_to=2026-12-01"
    assert authenticated_api_client.get(f"/api/sites/999999/tracks/?{query}").status_code == 404
    assert APIClient().get(f"/api/sites/1/tracks/?{query}").status_code == 403
