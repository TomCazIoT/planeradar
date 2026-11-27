# AirTracker

Application web auto-hébergée de suivi des aéronefs passant près de sites
configurables, à partir des données OpenSky Network.

Ce dépôt contient le socle technique du MVP (phase 1 du cahier des charges).
Les fonctionnalités métier sont ajoutées progressivement, phase par phase.

## Pile technique

| Couche | Technologie |
| --- | --- |
| Frontend | React 19 + TypeScript + Vite |
| Cartographie | Leaflet + react-leaflet |
| Backend | Python 3.13 + Django 5.2 LTS + Django REST Framework |
| Collecte | Python + Celery (phase 3/4) |
| Planification | Celery Beat |
| Broker / cache | Redis 8 |
| Base de données | PostgreSQL 17 + PostGIS 3.7 |
| Reverse proxy | Nginx |
| Déploiement | Docker Compose (amd64 et arm64) |

## Démarrage rapide

Prérequis : Docker Engine 24+ et le plugin Docker Compose v2.

```sh
make up
```

La commande crée ou complète un fichier `.env` avec des secrets aléatoires,
construit les images et démarre tous les services. Au premier démarrage, un
compte administrateur `admin` est créé; son mot de passe aléatoire est stocké
dans `.env` sous `AIRTRACKER_ADMIN_PASSWORD`. L'application est ensuite accessible sur :

- <http://localhost:8090> : interface web
- <http://localhost:8090/api/system/status/> : état du service
- <http://localhost:8090/api/health/> : sonde de disponibilité
- <http://localhost:8090/admin/> : administration Django

Le modèle des aéronefs vient de la base OpenSky, importée automatiquement
quelques minutes après le démarrage (voir `docs/exploitation.md`).

Pour changer le port, modifier `AIRTRACKER_PORT` dans `.env` puis relancer
`make up`.

### Compte administrateur

Le nom du compte est `admin`. Consulte la valeur locale de
`AIRTRACKER_ADMIN_PASSWORD` dans `.env` pour te connecter. `make env` complète
également un `.env` existant si cette variable manque. Le bootstrap ne change
jamais le mot de passe d'un compte déjà créé; pour un compte oublié, utilise
la procédure Django habituelle de réinitialisation.

## Commandes utiles

```sh
make help             # liste des commandes
make ps               # état des services
make logs             # journaux en direct
make down             # arrêt sans perte de données
make migrate          # migrations Django
make test-backend     # tests backend dans les conteneurs
make test-frontend    # tests frontend (Node 24 requis)
make check            # lint + tests backend et frontend
```

`make down` conserve les volumes PostgreSQL et Redis. La suppression des
données se fait avec `docker compose down -v` : opération irréversible à
n'utiliser qu'en connaissance de cause.

## Structure du dépôt

```text
backend/            API Django, application Celery, tests
frontend/           Application React + TypeScript
docker/db/          Image PostgreSQL + PostGIS compatible ARM64
docker/nginx/       Configuration du reverse proxy
docs/               Architecture, configuration et exploitation
docker-compose.yml  Définition des services
Makefile            Commandes de développement et d'exploitation
```

## Services Docker

- `nginx` : point d'entrée HTTP, sert l'interface et relaie `/api/` et `/admin/`.
- `frontend` : build React servi par Nginx.
- `backend` : API Django via Gunicorn.
- `collector` : worker Celery dédié à la collecte OpenSky (file `collector`).
- `worker` : worker Celery des traitements et de la détection.
- `scheduler` : Celery Beat.
- `db` : PostgreSQL + PostGIS, sans port publié.
- `redis` : broker Celery et cache, sans port publié.

PostgreSQL et Redis ne sont accessibles que sur le réseau Docker interne.
Seul Nginx publie un port.

## Configuration

Toutes les variables sont documentées dans [docs/configuration.md](docs/configuration.md).
Le fichier `.env.example` sert de modèle et ne contient aucun secret.

## Documentation

- [Architecture](docs/architecture.md)
- [API](docs/api.md)
- [Configuration](docs/configuration.md)
- [Exploitation et diagnostic](docs/exploitation.md)
- [Cahier des charges](fonctions/AirTracker_Cahier_des_charges_MVP.md)
- [Direction artistique](DESIGN.md)
- [Règles de développement](AGENTS.md)

## État du projet

Phase 1 (socle technique) terminée : tous les services démarrent, l'API
expose les diagnostics, l'interface affiche l'état du service, les tests et
le linting sont en place.

Phase 2 (gestion des sites) terminée : modèle PostGIS, API CRUD avec
archivage logique, géocodage Nominatim, écran de gestion et carte des sites
avec leurs rayons.

Phase 3 (client OpenSky) terminée : client HTTP isolé, authentification
OAuth2 client-credentials, gestion des quotas et des erreurs HTTP, normalisation
des états d'aéronefs, diagnostic `/api/system/opensky/`.

Phase 4 (collecte mutualisée) terminée : regroupement géographique des sites,
exécution planifiée via Celery Beat, déduplication des aéronefs, diagnostic
`/api/system/collector/`, gestion résiliente des erreurs OpenSky.

Phase 5 (moteur de détection) terminée : machine à états par couple
site/aéronef, hystérésis, interpolation estimée des entrées/sorties,
persistance des passages et positions, contrainte d'unicité du passage ouvert.

Phase 6 (interface de consultation) terminée : API passages/aéronefs/statistiques,
journal filtrable, fiche de passage avec trajectoire, tableau de bord avec carte de
surveillance et derniers passages.

Phase 7 (stabilisation) terminée : guide de déploiement Raspberry Pi (ARM64),
vérification des images et des ressources, documentation de sauvegarde et de
diagnostic.
