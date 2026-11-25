FROM postgres:17.12-bookworm

# L'image officielle postgis/postgis n'est publiée que pour amd64.
# Cette image dérivée reste compatible amd64 et arm64 (Raspberry Pi).
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-17-postgis-3 \
    && rm -rf /var/lib/apt/lists/*
