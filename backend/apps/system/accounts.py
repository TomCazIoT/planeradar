"""Gestion des comptes utilisateurs.

Le type de compte tient au drapeau ``is_superuser`` : les comptes créés ici sont
toujours de simples utilisateurs. Les administrateurs ne se gèrent pas depuis
l'application, ce qui exclut de perdre le dernier.
"""

from __future__ import annotations

import logging
import secrets

from django.contrib.auth.models import AbstractBaseUser, User
from django.db import transaction

from apps.system.models import UserProfile

logger = logging.getLogger(__name__)

# Sans caractères ambigus (0/O, 1/l/I) : le mot de passe est recopié à la main.
TEMPORARY_PASSWORD_ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
TEMPORARY_PASSWORD_LENGTH = 16


def generate_temporary_password() -> str:
    return "".join(
        secrets.choice(TEMPORARY_PASSWORD_ALPHABET) for _ in range(TEMPORARY_PASSWORD_LENGTH)
    )


def must_change_password(user: AbstractBaseUser) -> bool:
    return UserProfile.objects.filter(user_id=user.pk, must_change_password=True).exists()


def _require_change(user: User, required: bool) -> None:
    profile, _ = UserProfile.objects.update_or_create(
        user=user, defaults={"must_change_password": required}
    )
    user.airtracker_profile = profile


@transaction.atomic
def create_user(username: str, email: str, *, by: User) -> tuple[User, str]:
    """Crée un utilisateur ; renvoie le compte et son mot de passe provisoire."""
    password = generate_temporary_password()
    user = User.objects.create_user(username=username, email=email, password=password)
    _require_change(user, True)
    logger.warning("Compte %s créé par le compte %s", user.pk, by.pk)
    return user, password


@transaction.atomic
def reset_password(user: User, *, by: User) -> str:
    """Nouveau mot de passe provisoire ; les sessions ouvertes du compte tombent."""
    password = generate_temporary_password()
    user.set_password(password)
    user.save(update_fields=["password"])
    _require_change(user, True)
    logger.warning("Mot de passe du compte %s réinitialisé par le compte %s", user.pk, by.pk)
    return password


def set_active(user: User, active: bool, *, by: User) -> None:
    user.is_active = active
    user.save(update_fields=["is_active"])
    state = "réactivé" if active else "désactivé"
    logger.warning("Compte %s %s par le compte %s", user.pk, state, by.pk)


def delete_user(user: User, *, by: User) -> None:
    user_id = user.pk
    user.delete()
    logger.warning("Compte %s supprimé par le compte %s", user_id, by.pk)


@transaction.atomic
def change_own_password(user: User, new_password: str) -> None:
    """Enregistre le mot de passe choisi par le titulaire (déjà validé)."""
    user.set_password(new_password)
    user.save(update_fields=["password"])
    UserProfile.objects.filter(user=user).update(must_change_password=False)
