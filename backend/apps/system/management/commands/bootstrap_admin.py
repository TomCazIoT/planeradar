"""Crée le compte administrateur initial à partir des variables d'environnement."""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crée le superutilisateur initial sans modifier un compte existant."

    def handle(self, *args, **options) -> None:
        username = os.environ.get("AIRTRACKER_ADMIN_USERNAME", "admin").strip() or "admin"
        email = os.environ.get("AIRTRACKER_ADMIN_EMAIL", "admin@localhost").strip()
        password = os.environ.get("AIRTRACKER_ADMIN_PASSWORD", "")
        if not password:
            self.stdout.write("Création du compte admin ignorée : mot de passe absent.")
            return

        user_model = get_user_model()
        if user_model.objects.filter(username=username).exists():
            self.stdout.write(f"Compte admin {username!r} déjà présent, mot de passe inchangé.")
            return

        user_model.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        self.stdout.write(self.style.SUCCESS(f"Compte admin {username!r} créé."))
