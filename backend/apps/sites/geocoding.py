"""Client de géocodage.

Le fournisseur est configurable via ``GEOCODER_URL``. L'implémentation par
défaut cible Nominatim, dont la politique d'utilisation impose :

- un User-Agent identifiant l'application ;
- au plus une requête par seconde ;
- la mise en cache des résultats ;
- des recherches déclenchées explicitement, sans autocomplétion.

Ces contraintes sont appliquées ici, pas dans les vues.
"""

import hashlib
import logging
from dataclasses import asdict, dataclass

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

RATE_LIMIT_CACHE_KEY = "geocoding:rate-limit"
RATE_LIMIT_SECONDS = 1


class GeocodingError(Exception):
    """Erreur de géocodage exploitable par l'API."""


class GeocodingRateLimited(GeocodingError):
    """Le fournisseur ou la protection locale limite la fréquence."""


class GeocodingUnavailable(GeocodingError):
    """Le fournisseur est injoignable ou renvoie une réponse inutilisable."""


@dataclass(frozen=True)
class GeocodingResult:
    """Adresse candidate renvoyée par le géocodeur."""

    label: str
    latitude: float
    longitude: float

    def as_dict(self) -> dict[str, str | float]:
        return asdict(self)


def _cache_key(query: str) -> str:
    digest = hashlib.sha256(query.lower().encode("utf-8")).hexdigest()
    return f"geocoding:result:{digest}"


def _consume_rate_limit() -> None:
    """Autorise au plus une requête sortante par seconde, tous workers confondus."""
    try:
        allowed = cache.add(RATE_LIMIT_CACHE_KEY, "1", timeout=RATE_LIMIT_SECONDS)
    except Exception:  # noqa: BLE001 - le cache ne doit pas bloquer le géocodage
        logger.warning("Cache indisponible pour la limite de géocodage", exc_info=True)
        return

    if not allowed:
        raise GeocodingRateLimited(
            "Trop de recherches d'adresse. Réessayez dans quelques instants."
        )


def _read_cache(query: str) -> list[GeocodingResult] | None:
    try:
        cached = cache.get(_cache_key(query))
    except Exception:  # noqa: BLE001
        logger.warning("Cache indisponible pour la lecture du géocodage", exc_info=True)
        return None

    if cached is None:
        return None
    return [GeocodingResult(**item) for item in cached]


def _write_cache(query: str, results: list[GeocodingResult]) -> None:
    try:
        cache.set(
            _cache_key(query),
            [result.as_dict() for result in results],
            timeout=settings.GEOCODER_CACHE_TIMEOUT,
        )
    except Exception:  # noqa: BLE001
        logger.warning("Cache indisponible pour l'écriture du géocodage", exc_info=True)


def _parse_results(payload: object, limit: int) -> list[GeocodingResult]:
    if not isinstance(payload, list):
        raise GeocodingUnavailable("Le service de géocodage a renvoyé une réponse inattendue.")

    results: list[GeocodingResult] = []
    for item in payload[:limit]:
        if not isinstance(item, dict):
            continue
        try:
            latitude = float(item["lat"])
            longitude = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        label = str(item.get("display_name", "")).strip()
        if not label:
            continue
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            continue
        results.append(GeocodingResult(label=label, latitude=latitude, longitude=longitude))
    return results


def search_addresses(query: str, limit: int = 5) -> list[GeocodingResult]:
    """Recherche des adresses candidates pour une saisie utilisateur explicite."""
    normalized = " ".join(query.split())
    if not normalized:
        return []

    cached = _read_cache(normalized)
    if cached is not None:
        return cached

    _consume_rate_limit()

    try:
        response = requests.get(
            f"{settings.GEOCODER_URL.rstrip('/')}/search",
            params={
                "q": normalized,
                "format": "jsonv2",
                "limit": limit,
                "addressdetails": 0,
            },
            headers={
                "User-Agent": settings.GEOCODER_USER_AGENT,
                "Accept": "application/json",
            },
            timeout=settings.GEOCODER_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise GeocodingUnavailable("Le service de géocodage est injoignable.") from exc

    if response.status_code == 429:
        raise GeocodingRateLimited(
            "Le service de géocodage limite les requêtes. Réessayez dans quelques instants."
        )
    if response.status_code >= 500:
        raise GeocodingUnavailable("Le service de géocodage est temporairement indisponible.")
    if response.status_code >= 400:
        raise GeocodingError("La recherche d'adresse a été refusée.")

    try:
        payload = response.json()
    except ValueError as exc:
        raise GeocodingUnavailable(
            "Le service de géocodage a renvoyé une réponse illisible."
        ) from exc

    results = _parse_results(payload, limit)
    _write_cache(normalized, results)
    return results
