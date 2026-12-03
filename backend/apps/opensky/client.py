"""Client HTTP OpenSky Network.

Ce module centralise toute communication avec OpenSky : authentification
OAuth2, requêtes d'états, gestion des quotas et des erreurs. Aucune autre
couche ne doit appeler ``requests`` directement pour OpenSky.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import requests
from django.conf import settings

from apps.opensky.errors import (
    OpenSkyAuthenticationError,
    OpenSkyConfigurationError,
    OpenSkyError,
    OpenSkyRateLimited,
    OpenSkyRequestError,
    OpenSkyResponseError,
    OpenSkyUnavailable,
)
from apps.opensky.types import (
    BoundingBox,
    QuotaInfo,
    StatesResponse,
    normalize_states_payload,
)
from apps.system.opensky_credentials import resolve_credentials

DEFAULT_TIMEOUT = 10
TOKEN_REFRESH_MARGIN_SECONDS = 30
AUTH_HEADER = "Authorization"


def _header(headers: Any, name: str) -> str | None:
    """Lit un en-tête de façon insensible à la casse."""
    if headers is None:
        return None
    if hasattr(headers, "get"):
        value = headers.get(name)
        if value is None:
            # certains objets de test sont sensibles à la casse
            for key, candidate in getattr(headers, "items", lambda: [])():
                if str(key).lower() == name.lower():
                    return candidate
        return value
    return None


def _parse_int_header(headers: Any, name: str) -> int | None:
    raw = _header(headers, name)
    if raw is None:
        return None
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return None


class OpenSkyClient:
    """Client OpenSky avec gestion de jeton et de quotas."""

    def __init__(
        self,
        *,
        base_url: str,
        token_url: str,
        client_id: str = "",
        client_secret: str = "",
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        session: Any = None,
        clock: Callable[[], datetime] | None = None,
        sleeper: Callable[[float], None] | None = None,
        random_source: random.Random | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token_url = token_url
        self.client_id = client_id or ""
        self.client_secret = client_secret or ""
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self._session = session if session is not None else requests
        self._clock = clock if clock is not None else (lambda: datetime.now(UTC))
        self._sleep = sleeper if sleeper is not None else time.sleep
        self._random = random_source if random_source is not None else random.Random()

        self._token: str | None = None
        self._token_expires_at: datetime | None = None
        self._auth_retried: bool = False

        self.last_quota: QuotaInfo | None = None
        self.last_error: str | None = None

    # ------------------------------------------------------------------ #
    # Configuration
    # ------------------------------------------------------------------ #
    def is_configured(self) -> bool:
        """Indique si les identifiants sont renseignés."""
        return bool(self.client_id.strip() and self.client_secret.strip())

    def _require_configured(self) -> None:
        if not self.is_configured():
            raise OpenSkyConfigurationError(
                "Les identifiants OpenSky ne sont pas configurés (page "
                "Configuration, ou OPENSKY_CLIENT_ID et OPENSKY_CLIENT_SECRET)."
            )

    def _now(self) -> datetime:
        return self._clock()

    # ------------------------------------------------------------------ #
    # Authentification
    # ------------------------------------------------------------------ #
    def _refresh_token(self) -> str:
        self._require_configured()
        try:
            response = self._session.post(
                self.token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise OpenSkyUnavailable(
                "Impossible de contacter le serveur d'authentification OpenSky."
            ) from exc

        if response.status_code >= 400:
            if 400 <= response.status_code < 500:
                raise OpenSkyAuthenticationError(
                    f"Authentification OpenSky refusée (HTTP {response.status_code})."
                )
            raise OpenSkyUnavailable(
                f"Serveur d'authentification OpenSky indisponible (HTTP {response.status_code})."
            )

        try:
            payload = response.json()
        except (ValueError, AttributeError) as exc:
            raise OpenSkyResponseError("Réponse d'authentification OpenSky illisible.") from exc

        if not isinstance(payload, dict):
            raise OpenSkyResponseError("Réponse d'authentification OpenSky invalide.")
        token = payload.get("access_token")
        if not isinstance(token, str) or not token.strip():
            raise OpenSkyAuthenticationError("Jeton d'accès absent dans la réponse OpenSky.")

        expires_in_raw = payload.get("expires_in", 1800)
        try:
            expires_in = int(expires_in_raw)
        except (TypeError, ValueError):
            expires_in = 1800
        if expires_in < TOKEN_REFRESH_MARGIN_SECONDS:
            expires_in = TOKEN_REFRESH_MARGIN_SECONDS

        self._token = token.strip()
        self._token_expires_at = self._now() + timedelta(
            seconds=expires_in - TOKEN_REFRESH_MARGIN_SECONDS
        )
        return self._token

    def _get_token(self) -> str:
        if (
            self._token is None
            or self._token_expires_at is None
            or self._now() >= self._token_expires_at
        ):
            return self._refresh_token()
        return self._token

    def invalidate_token(self) -> None:
        """Force le renouvellement du jeton lors de la prochaine requête."""
        self._token = None
        self._token_expires_at = None

    # ------------------------------------------------------------------ #
    # Requête HTTP avec retry
    # ------------------------------------------------------------------ #
    def _backoff_delay(self, attempt: int) -> float:
        base = min(2.0**attempt, 8.0)
        jitter = self._random.uniform(0.0, 0.5)
        return base + jitter

    def _request_with_retry(
        self,
        method: str,
        url: str,
        *,
        params: list[tuple[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Exécute une requête avec retry sur erreurs réseau et 5xx."""
        headers = dict(headers or {})
        last_exception: Exception | None = None
        auth_retry_done = False

        for attempt in range(self.max_retries + 1):
            try:
                response = self._session.request(
                    method,
                    url,
                    params=params,
                    headers=headers,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                last_exception = exc
                if attempt < self.max_retries:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                self.last_error = str(exc)
                raise OpenSkyUnavailable(
                    "OpenSky est injoignable (erreur réseau ou timeout)."
                ) from exc

            # 401 : renouveler le jeton une fois puis réessayer.
            if response.status_code == 401 and not auth_retry_done:
                auth_retry_done = True
                self.invalidate_token()
                try:
                    token = self._refresh_token()
                except OpenSkyError as exc:
                    self.last_error = str(exc)
                    raise
                headers[AUTH_HEADER] = f"Bearer {token}"
                continue

            if response.status_code == 429:
                retry_after = _parse_int_header(
                    response.headers, "X-Rate-Limit-Retry-After-Seconds"
                )
                remaining = _parse_int_header(response.headers, "X-Rate-Limit-Remaining")
                self.last_quota = QuotaInfo(
                    remaining=remaining,
                    retry_after_seconds=retry_after,
                    observed_at=self._now(),
                    raw_headers=dict(response.headers)
                    if hasattr(response.headers, "items")
                    else {},
                )
                self.last_error = "Quota OpenSky épuisé (HTTP 429)."
                raise OpenSkyRateLimited(
                    "Quota OpenSky épuisé. Réessayez plus tard.",
                    retry_after_seconds=retry_after,
                )

            if 500 <= response.status_code < 600:
                if attempt < self.max_retries:
                    self._sleep(self._backoff_delay(attempt))
                    continue
                self.last_error = f"Erreur serveur OpenSky (HTTP {response.status_code})."
                raise OpenSkyUnavailable(f"OpenSky est indisponible (HTTP {response.status_code}).")

            if 400 <= response.status_code < 500:
                self.last_error = f"Requête refusée par OpenSky (HTTP {response.status_code})."
                if response.status_code == 401:
                    raise OpenSkyAuthenticationError(
                        "Authentification OpenSky invalide (HTTP 401)."
                    )
                raise OpenSkyRequestError(
                    f"OpenSky a refusé la requête (HTTP {response.status_code})."
                )

            # Succès.
            return response

        if last_exception is not None:
            self.last_error = str(last_exception)
            raise OpenSkyUnavailable("OpenSky est injoignable.") from last_exception
        raise OpenSkyUnavailable("OpenSky est indisponible.")

    # ------------------------------------------------------------------ #
    # API publique
    # ------------------------------------------------------------------ #
    def get_states(
        self,
        *,
        bounding_box: BoundingBox | None = None,
        time: int | None = None,
        icao24: str | list[str] | tuple[str, ...] | None = None,
        extended: bool = False,
    ) -> tuple[StatesResponse, QuotaInfo]:
        """Récupère les états d'aéronefs, éventuellement filtrés par boîte."""
        self._require_configured()

        params: list[tuple[str, Any]] = []
        if time is not None:
            params.append(("time", int(time)))
        if icao24 is not None:
            values = [icao24] if isinstance(icao24, str) else list(icao24)
            for value in values:
                if isinstance(value, str) and value.strip():
                    params.append(("icao24", value.strip().lower()))
        if bounding_box is not None:
            params.extend(bounding_box.as_params())
        if extended:
            params.append(("extended", 1))

        url = f"{self.base_url}/states/all"
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

        response = self._request_with_retry("GET", url, params=params, headers=headers)

        try:
            payload = response.json()
        except (ValueError, AttributeError) as exc:
            self.last_error = "Réponse OpenSky illisible."
            raise OpenSkyResponseError("Réponse OpenSky illisible.") from exc

        try:
            states_response = normalize_states_payload(payload)
        except OpenSkyResponseError as exc:
            self.last_error = str(exc)
            raise

        remaining = _parse_int_header(response.headers, "X-Rate-Limit-Remaining")
        retry_after = _parse_int_header(response.headers, "X-Rate-Limit-Retry-After-Seconds")
        quota = QuotaInfo(
            remaining=remaining,
            retry_after_seconds=retry_after,
            observed_at=self._now(),
            raw_headers=dict(response.headers) if hasattr(response.headers, "items") else {},
        )
        self.last_quota = quota
        self.last_error = None
        return states_response, quota


# ---------------------------------------------------------------------- #
# Singleton pratique pour l'application
# ---------------------------------------------------------------------- #
_client: OpenSkyClient | None = None


def get_opensky_client() -> OpenSkyClient:
    """Renvoie le client OpenSky partagé (créé à la demande).

    Les identifiants sont relus à chaque appel : chaque processus (API,
    collecteur) prend en compte une saisie sans redémarrage. Le client n'est
    recréé, et son jeton oublié, que s'ils ont changé.
    """
    global _client
    credentials = resolve_credentials()
    if _client is None or (_client.client_id, _client.client_secret) != (
        credentials.client_id,
        credentials.client_secret,
    ):
        _client = OpenSkyClient(
            base_url=getattr(settings, "OPENSKY_BASE_URL", "https://opensky-network.org/api"),
            token_url=getattr(
                settings,
                "OPENSKY_TOKEN_URL",
                "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token",
            ),
            client_id=credentials.client_id,
            client_secret=credentials.client_secret,
            timeout=getattr(settings, "OPENSKY_TIMEOUT", DEFAULT_TIMEOUT),
            max_retries=getattr(settings, "OPENSKY_MAX_RETRIES", 3),
        )
    return _client


def reset_opensky_client() -> None:
    """Réinitialise le client partagé (utile pour les tests)."""
    global _client
    _client = None
