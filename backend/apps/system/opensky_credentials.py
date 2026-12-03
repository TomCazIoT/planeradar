"""Identifiants OpenSky : saisie dans l'interface ou variables d'environnement.

La saisie dans l'interface prime ; sans elle, ``OPENSKY_CLIENT_ID`` et
``OPENSKY_CLIENT_SECRET`` s'appliquent. Le secret saisi est chiffré en base avec
une clé dérivée de ``DJANGO_SECRET_KEY``.
"""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass, field

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser

from apps.system.models import OpenSkyCredentials

logger = logging.getLogger(__name__)

SOURCE_INTERFACE = "interface"
SOURCE_ENVIRONMENT = "environment"
SOURCE_NONE = "none"

# Sépare cette clé des autres usages de SECRET_KEY. La changer rend illisibles
# les secrets déjà enregistrés.
_KEY_CONTEXT = b"airtracker.opensky.client-secret.v1"


@dataclass(frozen=True)
class ResolvedCredentials:
    """Identifiants effectivement utilisés par le client OpenSky."""

    client_id: str
    client_secret: str = field(repr=False)
    source: str
    # Un secret est enregistré mais ne peut plus être déchiffré.
    unreadable: bool = False

    @property
    def configured(self) -> bool:
        return bool(self.client_id.strip() and self.client_secret.strip())


def _cipher() -> Fernet:
    derivation = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=_KEY_CONTEXT)
    key = derivation.derive(settings.SECRET_KEY.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def get_stored_credentials() -> OpenSkyCredentials | None:
    """Identifiants saisis dans l'interface, le cas échéant."""
    return (
        OpenSkyCredentials.objects.select_related("updated_by")
        .filter(id=OpenSkyCredentials.SINGLETON_ID)
        .first()
    )


def resolve_credentials() -> ResolvedCredentials:
    """Identifiants à utiliser, relus à chaque appel."""
    stored = get_stored_credentials()
    if stored is None:
        client_id = settings.OPENSKY_CLIENT_ID
        client_secret = settings.OPENSKY_CLIENT_SECRET
        configured = bool(client_id.strip() and client_secret.strip())
        source = SOURCE_ENVIRONMENT if configured else SOURCE_NONE
        return ResolvedCredentials(client_id, client_secret, source)
    try:
        secret = _cipher().decrypt(stored.client_secret_encrypted.encode()).decode()
    except InvalidToken:
        # Pas de repli sur l'environnement : on utiliserait un autre compte à
        # l'insu de l'administrateur.
        logger.error(
            "Secret OpenSky enregistré illisible (DJANGO_SECRET_KEY modifiée ?) : "
            "saisissez-le de nouveau dans la page Configuration."
        )
        return ResolvedCredentials(stored.client_id, "", SOURCE_INTERFACE, unreadable=True)
    return ResolvedCredentials(stored.client_id, secret, SOURCE_INTERFACE)


def save_credentials(
    client_id: str, client_secret: str, *, user: AbstractBaseUser | None = None
) -> OpenSkyCredentials:
    """Enregistre (ou remplace) les identifiants saisis."""
    instance, _ = OpenSkyCredentials.objects.update_or_create(
        id=OpenSkyCredentials.SINGLETON_ID,
        defaults={
            "client_id": client_id,
            "client_secret_encrypted": _cipher().encrypt(client_secret.encode()).decode(),
            "updated_by": user,
        },
    )
    logger.warning("Identifiants OpenSky enregistrés par %s", getattr(user, "username", "?"))
    return instance


def delete_credentials(*, user: AbstractBaseUser | None = None) -> bool:
    """Supprime la saisie ; l'environnement s'applique de nouveau."""
    count, _ = OpenSkyCredentials.objects.filter(id=OpenSkyCredentials.SINGLETON_ID).delete()
    if count:
        logger.warning("Identifiants OpenSky supprimés par %s", getattr(user, "username", "?"))
    return bool(count)
