"""Exceptions spécifiques au client OpenSky."""


class OpenSkyError(Exception):
    """Erreur générique du client OpenSky."""


class OpenSkyConfigurationError(OpenSkyError):
    """Les identifiants OpenSky ne sont pas configurés."""


class OpenSkyAuthenticationError(OpenSkyError):
    """L'authentification OpenSky a échoué ou le jeton est invalide."""


class OpenSkyRateLimited(OpenSkyError):
    """Le quota OpenSky est épuisé ou la fréquence est limitée."""

    def __init__(self, message: str, retry_after_seconds: int | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class OpenSkyUnavailable(OpenSkyError):
    """OpenSky est injoignable ou renvoie une erreur serveur."""


class OpenSkyRequestError(OpenSkyError):
    """OpenSky a refusé la requête (erreur client autre qu'authentification)."""


class OpenSkyResponseError(OpenSkyError):
    """La réponse OpenSky est illisible ou structurellement invalide."""
