# Architecture

## Vue d'ensemble

AirTracker suit une architecture en couches, déployée par Docker Compose.
Chaque responsabilité est isolée pour rester testable sans réseau ni
interface web.

```text
Navigateur
    │
    ▼
Nginx (port publié 8080)
    ├── /            → frontend (build React statique)
    ├── /api/        → backend Django (Gunicorn)
    ├── /admin/      → backend Django
    └── /static/     → fichiers statiques Django (volume partagé)

Celery Beat ──déclenche──▶ Redis ──file "collector"──▶ worker collector
                                └──file "default"─────▶ worker traitements

backend / workers ──▶ PostgreSQL + PostGIS
                  ──▶ Redis (broker + cache)
```

## Réseaux Docker

- `edge` : Nginx, frontend et backend. Aucun autre service n'y accède.
- `data` : backend, PostgreSQL, Redis et workers Celery.

Les services `db` et `redis` ne publient aucun port. Le réseau `data` reste
une passerelle Docker classique (et non `internal`) afin de laisser au
collecteur l'accès sortant nécessaire à OpenSky.

## Séparation des responsabilités (cible)

| Composant | Rôle |
| --- | --- |
| `frontend` | Présentation, interactions et état d'interface React |
| `backend` | Validation, sérialisation et orchestration API |
| Services métier Python | Géométrie, machine à états, trajectoires (phases 4-5) |
| Client OpenSky | HTTP, authentification, erreurs, normalisation (phase 3) |
| `collector` | Collecte planifiée, mutualisation géographique (phase 4) |
| `worker` | Détection et persistance des passages (phase 5) |
| `scheduler` | Déclenchement périodique des collectes |

La logique de détection ne doit jamais être placée dans les vues Django,
les serializers, les tâches Celery ou les composants React. Ces couches
appellent des services dédiés.

## Organisation du backend

```text
backend/
├── airtracker/
│   ├── settings.py      Configuration par variables d'environnement
│   ├── urls.py          Routage racine (/api/, /admin/)
│   ├── celery.py        Application Celery
│   └── wsgi.py
├── apps/
│   └── system/          Diagnostics : /api/health/, /api/system/status/
├── tests/               Tests pytest
├── entrypoint.sh        Attente PostgreSQL, migrations, collectstatic
└── Dockerfile
```

Les applications métier (`sites`, `aircraft`, `passages`) seront ajoutées
aux phases 2 et 5, avec leurs propres modèles, services et tests.

### File d'attente Celery

- `collector` : réservée au service `collector`, pour que la collecte ne soit
  jamais bloquée par un traitement long.
- `default` : tâches de détection et d'entretien exécutées par `worker`.

## Modèle de données (prévu)

Le modèle cible du cahier des charges reste la référence : `Site`,
`Aircraft`, `Passage`, `Position`, `CollectionRun` et `AircraftLastState`.
La phase 1 n'ajoute volontairement aucun modèle métier afin de livrer un
socle vérifiable. La migration `system.0001_enable_postgis` active
l'extension PostGIS en amont de la phase 2.

## Choix techniques de la phase 1

1. **Django 5.2 LTS** plutôt que la version courante : support long et
   stabilité pour un déploiement auto-hébergé.
2. **Image PostgreSQL + PostGIS construite localement** : l'image officielle
   `postgis/postgis` n'est publiée que pour amd64. L'image dérivée de
   `postgres:17.12-bookworm` installe PostGIS depuis le dépôt PGDG et reste
   compatible arm64.
3. **Frontend servi par son propre Nginx** : le reverse proxy principal ne
   dépend pas du processus de build Node.
4. **Migrations et `collectstatic` au démarrage du seul service backend** :
   les workers ne lancent pas de migrations concurrentes.
5. **Sonde `/api/health/`** : vérifie réellement PostgreSQL et Redis, et sert
   de healthcheck Docker.
6. **API versionnée par préfixe `/api/`** : les futurs endpoints du cahier
   des charges s'y ajouteront sans casser le routage Nginx.
7. **Pas de dépendance cartographique avant la carte** : Leaflet sera ajouté
   lors de l'implémentation de la carte, afin d'éviter du code mort.

## Compatibilité ARM64

Toutes les images de base sont multi-architectures :

- `python:3.13-slim-trixie`
- `postgres:17.12-bookworm` (dérivée avec PostGIS)
- `redis:8.2.11-bookworm`
- `nginx:1.30.8-alpine`
- `node:24.22.3-bookworm-slim`

Le build doit être validé sur ARM64 avant de déclarer le MVP compatible
Raspberry Pi. La phase 7 couvre ce test sur matériel réel ou via QEMU.
