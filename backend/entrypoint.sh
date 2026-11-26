#!/bin/sh
# Prépare le conteneur avant de lancer le processus principal.
set -eu

if [ "${WAIT_FOR_DB:-0}" = "1" ]; then
  echo "Attente de PostgreSQL..."
  python - <<'PY'
import os
import sys
import time

import psycopg

deadline = time.monotonic() + int(os.environ.get("DB_WAIT_TIMEOUT", "60"))
while True:
    try:
        with psycopg.connect(
            host=os.environ.get("POSTGRES_HOST", "db"),
            port=os.environ.get("POSTGRES_PORT", "5432"),
            dbname=os.environ.get("POSTGRES_DB", "airtracker"),
            user=os.environ.get("POSTGRES_USER", "airtracker"),
            password=os.environ.get("POSTGRES_PASSWORD", ""),
            connect_timeout=3,
        ):
            break
    except psycopg.OperationalError:
        if time.monotonic() >= deadline:
            print("PostgreSQL indisponible après le délai imparti.", file=sys.stderr)
            sys.exit(1)
        time.sleep(2)
PY
fi

if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  echo "Application des migrations..."
  python manage.py migrate --noinput
fi

if [ "${BOOTSTRAP_ADMIN:-0}" = "1" ]; then
  python manage.py bootstrap_admin
fi

if [ "${RUN_COLLECTSTATIC:-0}" = "1" ]; then
  echo "Collecte des fichiers statiques..."
  python manage.py collectstatic --noinput
fi

exec "$@"
