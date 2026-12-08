# Déploiement sur Raspberry Pi (ARM64)

## Prérequis

- Raspberry Pi 4 ou 5 avec Raspberry Pi OS 64 bits.
- Docker et Docker Compose installés.
- Au moins 4 Go de RAM recommandés (2 Go minimum avec swap).
- Espace disque suffisant pour PostgreSQL et les sauvegardes.

## Vérification ARM64 avant déploiement

Les images sont basées sur des bases multi-architecture :

- backend : `python:3.13-slim-trixie`
- frontend : `node:26.14.0-bookworm-slim` puis `nginx:1.30.8-alpine`
- base de données : `postgres:17.12-bookworm` + PostGIS
- cache : `redis:8.2.11-bookworm`

Sur une machine amd64 disposant de QEMU, la validation peut être faite avec :

```bash
docker buildx build --platform linux/arm64 -t airtracker-backend:arm64 ./backend
docker buildx build --platform linux/arm64 -t airtracker-db:arm64 ./docker/db
docker buildx build --platform linux/arm64 -t airtracker-frontend:arm64 ./frontend
```

Sur le Raspberry Pi, la validation définitive consiste à lancer :

```bash
docker compose build
docker compose up -d
docker compose ps
```

Tous les services doivent passer à l'état `healthy`.

## Configuration initiale

```bash
cp .env.example .env
# Renseigner DJANGO_SECRET_KEY, POSTGRES_PASSWORD et, si souhaité, OPENSKY_CLIENT_ID/SECRET
docker compose up -d --build
```

Les migrations sont appliquées automatiquement par le service `backend`.

## Ressources et performances

- `backend` : 512 Mo, 2 workers Gunicorn.
- `collector` : 384 Mo, concurrence 1.
- `worker` : 512 Mo, concurrence 2.
- `scheduler` : 192 Mo.
- `db` : 1 Go.
- `redis` : 256 Mo.

Sur un Raspberry Pi à 2 Go, réduire `COLLECTION_INTERVAL` à 120 ou 300 secondes et
désactiver l'interface web lourde si nécessaire. Le swap doit être activé.

## Sauvegarde et restauration

Sauvegarder le volume PostgreSQL :

```bash
docker compose exec db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > backup.sql
```

Restaurer :

```bash
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"' < backup.sql
```

## Diagnostic

- `docker compose ps` : état des services.
- `docker compose logs -f backend collector worker scheduler` : journaux.
- `curl http://localhost:8090/api/health/` : santé globale.
- `curl http://localhost:8090/api/system/status/` : version et contrôles.
- `curl http://localhost:8090/api/system/collector/` : dernière collecte.
- `curl http://localhost:8090/api/system/opensky/` : configuration OpenSky.

## Limitations connues

- La validation ARM64 complète n'a pas pu être exécutée dans cet environnement
  sans QEMU ou Raspberry Pi physique.
- Les serveurs publics de tuiles OpenStreetMap ne sont pas garantis ; configurer
  `VITE_TILE_URL` pour un fournisseur durable.