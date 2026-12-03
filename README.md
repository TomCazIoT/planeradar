# AirTracker

Application web auto-hébergée de suivi des aéronefs passant près de sites
configurables, à partir des données OpenSky Network.

Fonctions disponibles : gestion des sites, détection des passages, tableau de
bord, journal (liste et carte des trajectoires), statistiques par catégorie
d'aéronef, configuration (réglages, export/import, réinitialisation).

## Pile technique

| Couche | Technologie |
| --- | --- |
| Frontend | React 19 + TypeScript + Vite |
| Cartographie | Leaflet + react-leaflet |
| Backend | Python 3.13 + Django 5.2 LTS + Django REST Framework |
| Collecte | Python + Celery |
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

Le compte administrateur crée les autres comptes dans la page **Utilisateurs**.
Chacun reçoit un mot de passe provisoire à changer à la première connexion.

## Commandes utiles

```sh
make help             # liste des commandes
make ps               # état des services
make logs             # journaux en direct
make down             # arrêt sans perte de données
make migrate          # migrations Django
make makemigrations   # nouvelles migrations, écrites dans backend/
make test-backend     # tests backend (image de test, service « tests »)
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
- `collector` : worker Celery de la collecte OpenSky et de la détection des passages (file `collector`).
- `worker` : worker Celery des tâches de fond (import de la base aéronefs, purges).
- `scheduler` : Celery Beat.
- `tests` : tests et lint backend, lancé uniquement par `make test-backend` / `make lint-backend` (profil `test`).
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
- [Déploiement sur Raspberry Pi](docs/deploiement-raspberry-pi.md)
- [Sécurité et confidentialité](docs/securite.md)
- [Cahier des charges](fonctions/AirTracker_Cahier_des_charges_MVP.md)
- [Direction artistique](DESIGN.md)
- [Règles de développement](AGENTS.md)

Site de présentation : `docs/index.html` et `docs/assets/` (HTML et CSS
statiques), publiés sur <https://tomcaziot.github.io/planeradar/> depuis la
branche `main` (GitHub Pages : Settings → Pages → Deploy from a branch →
`main`, dossier `/docs`). Tout push sur `main` qui modifie `docs/` met le
site à jour.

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

Évolutions suivantes : statistiques par catégorie d'aéronef (profils moyens
pondérés par la couverture de collecte), carte des trajectoires dans le
journal, page Configuration (réglages sans redémarrage, rétention, export et
import JSON, réinitialisation par catégorie). Un audit qualité et sécurité
(2026-12-02) et son plan d'actions sont décrits dans
[docs/securite.md](docs/securite.md).
