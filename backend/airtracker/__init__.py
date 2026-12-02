"""Initialisation du paquet projet.

Importe l'application Celery au démarrage de Django afin que les tâches
partagées soient disponibles dans tous les processus.
"""

from airtracker.celery import app as celery_app

__all__ = ("celery_app",)
