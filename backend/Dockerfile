# Étape commune : bibliothèques système et dépendances de production.
FROM python:3.15-slim-trixie AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Bibliothèques nécessaires à GeoDjango (PostGIS) et à psycopg.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        binutils \
        gdal-bin \
        libgeos-c1t64 \
        libproj25 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && addgroup --system --gid 1000 app \
    && adduser --system --uid 1000 --ingroup app --home /app app

# Image de tests et de lint (service `tests`, profil Docker `test`) : ajoute
# pytest, ruff et coverage, absents de l'image de production.
FROM base AS test

COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY --chown=app:app . .
RUN mkdir -p /app/staticfiles /app/media \
    && chown app:app /app /app/staticfiles /app/media \
    && chmod +x /app/entrypoint.sh

USER app

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["pytest"]

# Image de production (dernière étape : cible par défaut).
FROM base AS runtime

COPY --chown=app:app . .
RUN mkdir -p /app/staticfiles /app/media \
    && chown app:app /app /app/staticfiles /app/media \
    && chmod +x /app/entrypoint.sh

USER app

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "airtracker.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--timeout", "60", "--access-logfile", "-"]
