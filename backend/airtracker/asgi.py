"""Point d'entrée ASGI d'AirTracker."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "airtracker.settings")

application = get_asgi_application()
