"""Types normalisés pour les données OpenSky.

Les objets ici sont indépendants de Django et de ``requests`` : ils servent
de contrat entre le client HTTP et le futur collecteur.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from apps.opensky.errors import OpenSkyResponseError


@dataclass(frozen=True)
class BoundingBox:
    """Boîte géographique WGS84 utilisée pour interroger OpenSky."""

    lamin: float
    lomin: float
    lamax: float
    lomax: float

    def __post_init__(self) -> None:
        if self.lamin > self.lamax:
            raise ValueError("lamin doit être inférieur ou égal à lamax.")
        if self.lomin > self.lomax:
            raise ValueError("lomin doit être inférieur ou égal à lomax.")
        if not (-90 <= self.lamin <= 90 and -90 <= self.lamax <= 90):
            raise ValueError("Les latitudes doivent être comprises entre -90 et 90.")
        if not (-180 <= self.lomin <= 180 and -180 <= self.lomax <= 180):
            raise ValueError("Les longitudes doivent être comprises entre -180 et 180.")

    def as_params(self) -> list[tuple[str, float]]:
        """Paramètres de requête OpenSky pour cette boîte."""
        return [
            ("lamin", self.lamin),
            ("lomin", self.lomin),
            ("lamax", self.lamax),
            ("lomax", self.lomax),
        ]

    def area_sq_degrees(self) -> float:
        """Surface approximative en degrés carrés (utilisée pour le coût)."""
        return (self.lamax - self.lamin) * (self.lomax - self.lomin)


def bounding_box_for_site(latitude: float, longitude: float, radius_m: int) -> BoundingBox:
    """Calcule une boîte géographique autour d'un site.

    Approximation suffisante pour la collecte : 1 degré de latitude vaut
    environ 111 km. La conversion en longitude tient compte de la latitude.
    """
    if radius_m < 0:
        raise ValueError("Le rayon doit être positif ou nul.")
    lat_delta = radius_m / 111_000.0
    cos_latitude = math.cos(math.radians(latitude))
    if abs(cos_latitude) < 1e-9:
        cos_latitude = 1e-9
    lon_delta = radius_m / (111_000.0 * cos_latitude)
    return BoundingBox(
        lamin=latitude - lat_delta,
        lamax=latitude + lat_delta,
        lomin=longitude - lon_delta,
        lomax=longitude + lon_delta,
    )


def unix_to_datetime(value: Any) -> datetime | None:
    """Convertit un horodatage Unix (secondes) en datetime UTC conscient."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        timestamp = int(value)
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(timestamp, tz=UTC)


@dataclass
class AircraftState:
    """État normalisé d'un aéronef tel que fourni par OpenSky."""

    icao24: str
    callsign: str | None = None
    origin_country: str | None = None
    time_position: datetime | None = None
    last_contact: datetime | None = None
    longitude: float | None = None
    latitude: float | None = None
    baro_altitude: float | None = None
    on_ground: bool | None = None
    velocity: float | None = None
    true_track: float | None = None
    vertical_rate: float | None = None
    sensors: list[int] | None = None
    geo_altitude: float | None = None
    squawk: str | None = None
    spi: bool | None = None
    position_source: int | None = None
    category: int | None = None

    def has_position(self) -> bool:
        """Indique si l'état contient une position géographique complète."""
        return self.latitude is not None and self.longitude is not None


@dataclass
class StatesResponse:
    """Réponse normalisée de l'endpoint ``/states/all``."""

    time: datetime | None
    states: list[AircraftState]


@dataclass
class QuotaInfo:
    """Informations de quota extraites des en-têtes HTTP OpenSky."""

    remaining: int | None
    retry_after_seconds: int | None
    observed_at: datetime
    raw_headers: dict[str, str] = field(default_factory=dict)


def _optional_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _optional_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    return None


def _optional_int_list(value: Any) -> list[int] | None:
    if not isinstance(value, list):
        return None
    result: list[int] = []
    for item in value:
        if isinstance(item, bool):
            continue
        try:
            result.append(int(item))
        except (TypeError, ValueError):
            continue
    return result if result else None


def normalize_state_vector(raw: Any) -> AircraftState | None:
    """Convertit une ligne brute OpenSky en ``AircraftState``.

    Renvoie ``None`` si la ligne est inexploitable (pas d'ICAO24 valide).
    """
    if not isinstance(raw, (list, tuple)) or len(raw) < 1:
        return None

    icao24 = _optional_str(raw[0])
    if icao24 is None:
        return None
    icao24 = icao24.lower()

    def _field(index: int) -> Any:
        return raw[index] if index < len(raw) else None

    return AircraftState(
        icao24=icao24,
        callsign=_optional_str(_field(1)),
        origin_country=_optional_str(_field(2)),
        time_position=unix_to_datetime(_field(3)),
        last_contact=unix_to_datetime(_field(4)),
        longitude=_optional_float(_field(5)),
        latitude=_optional_float(_field(6)),
        baro_altitude=_optional_float(_field(7)),
        on_ground=_optional_bool(_field(8)),
        velocity=_optional_float(_field(9)),
        true_track=_optional_float(_field(10)),
        vertical_rate=_optional_float(_field(11)),
        sensors=_optional_int_list(_field(12)),
        geo_altitude=_optional_float(_field(13)),
        squawk=_optional_str(_field(14)),
        spi=_optional_bool(_field(15)),
        position_source=_optional_int(_field(16)),
        category=_optional_int(_field(17)),
    )


def normalize_states_payload(payload: Any) -> StatesResponse:
    """Valide et normalise la réponse JSON de ``/states/all``."""
    if not isinstance(payload, dict):
        raise OpenSkyResponseError("La réponse OpenSky doit être un objet JSON.")

    time_value = unix_to_datetime(payload.get("time"))

    raw_states = payload.get("states")
    if raw_states is None:
        raw_states = []
    if not isinstance(raw_states, list):
        raise OpenSkyResponseError("Le champ 'states' doit être un tableau ou null.")

    states: list[AircraftState] = []
    for raw in raw_states:
        normalized = normalize_state_vector(raw)
        if normalized is not None:
            states.append(normalized)
    return StatesResponse(time=time_value, states=states)
