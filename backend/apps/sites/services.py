"""Règles métier des sites."""

from __future__ import annotations

import logging

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.sites.models import Site
from apps.system.app_settings import get_app_settings
from apps.system.models import AppSettings

logger = logging.getLogger(__name__)


class SiteLimitExceeded(Exception):
    """La limite réglée du nombre de sites serait dépassée."""


def ensure_site_can_be_created() -> None:
    """Vérifie qu'un site de plus reste dans la limite.

    Tous les sites non archivés comptent, actifs ou non. À appeler dans une
    transaction : la ligne des réglages est verrouillée jusqu'à sa fin, ce qui
    empêche deux créations simultanées de dépasser la limite.
    """
    get_app_settings()  # crée la ligne au premier accès
    config = AppSettings.objects.select_for_update().get(id=AppSettings.SINGLETON_ID)
    if Site.objects.not_archived().count() >= config.max_sites:
        raise SiteLimitExceeded(
            f"Limite de {config.max_sites} site(s) atteinte. Archivez un site ou "
            "demandez à un administrateur d'augmenter la limite dans la Configuration."
        )


def site_history_counts(site: Site) -> dict[str, int]:
    """Historique qui disparaîtrait avec le site."""
    return {"passages": site.passages.count(), "track_points": site.track_points.count()}


@transaction.atomic
def delete_site(site: Site, *, user: AbstractBaseUser | None = None) -> dict[str, int]:
    """Supprime définitivement un site et tout son historique. Irréversible.

    La ligne du site est verrouillée d'abord : le collecteur ne peut pas y
    rattacher un passage pendant la suppression.
    """
    locked = Site.objects.select_for_update().get(pk=site.pk)
    deleted = site_history_counts(locked)
    site_id = locked.pk
    locked.delete()
    # Ni nom ni adresse dans les journaux.
    logger.warning(
        "Site %s supprimé définitivement par %s : %s",
        site_id,
        getattr(user, "username", "?"),
        deleted,
    )
    return deleted
