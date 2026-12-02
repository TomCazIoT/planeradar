"""Application Celery d'AirTracker."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "airtracker.settings")

app = Celery("airtracker")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
