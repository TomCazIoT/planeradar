# Architecture

## Vue d'ensemble

AirTracker suit une architecture en couches, déployée par Docker Compose.
Chaque responsabilité est isolée pour rester testable sans réseau ni
interface web.

```text
Navigateur
    │
    ▼
Nginx (port publié 8090)
    ├── /            → frontend (build React statique)
    ├── /api/        → backend Django (Gunicorn)
    ├── /admin/      → backend Django
    └── /static/     → fichiers statiques Django (volume partagé)

Celery Beat ──déclenche──▶ Redis ──file "collector"──▶ worker collector
                                └──file "celery"──────▶ worker traitements

backend / workers ──▶ PostgreSQL + PostGIS
                  ──▶ Redis (broker + cache)
```

## Images et durcissement

- Backend : un seul Dockerfile en étapes. `runtime` (production) ne contient
  que `requirements.txt` ; `test` y ajoute pytest, ruff et coverage, et sert au
  service `tests` (profil Docker `test`), lancé par `make test-backend`.
- Tous les conteneurs : `no-new-privileges`. Backend et workers sous
  l'utilisateur `app` (uid 1000).
- Nginx : en-têtes de sécurité (CSP, `Permissions-Policy`…) sur toutes les
  réponses, limite de fréquence sur les pages de connexion. Détail dans
  [securite.md](securite.md).
- Frontend : pages secondaires chargées à la demande (`React.lazy`).

## Réseaux Docker

- `edge` : Nginx, frontend et backend. Aucun autre service n'y accède.
- `data` : backend, PostgreSQL, Redis et workers Celery.

Les services `db` et `redis` ne publient aucun port. Le réseau `data` reste
une passerelle Docker classique (et non `internal`) afin de laisser au
collecteur l'accès sortant nécessaire à OpenSky.

## Séparation des responsabilités

| Composant | Rôle |
| --- | --- |
| `frontend` | Présentation, interactions et état d'interface React |
| `backend` | Validation, sérialisation et orchestration API |
| Services métier Python | Géométrie, machine à états, trajectoires, statistiques |
| Client OpenSky | HTTP, authentification, erreurs, normalisation |
| `collector` | Collecte planifiée, mutualisation géographique, puis détection et persistance des passages et trajectoires (même tâche, file `collector`) |
| `worker` | Import de la base aéronefs, purges (points non rattachés, rétention) |
| `scheduler` | Déclenchement périodique : vérification de l'intervalle de collecte toutes les 10 s, purges, import hebdomadaire |

La logique de détection ne doit jamais être placée dans les vues Django,
les serializers, les tâches Celery ou les composants React. Ces couches
appellent des services dédiés.

## Organisation du backend

```text
backend/
├── airtracker/
│   ├── settings.py      Configuration par variables d'environnement
│   ├── urls.py          Routage racine (/api/, /admin/)
│   ├── pagination.py    Pagination commune de l'API
│   ├── celery.py        Application Celery
│   └── wsgi.py
├── apps/
│   ├── system/          Diagnostics, session, réglages (AppSettings), export/import, réinitialisation
│   ├── sites/           Sites, API CRUD, géocodage
│   ├── opensky/         Client HTTP OpenSky, normalisation, diagnostic
│   ├── collector/       Collecte mutualisée, regroupement, suivi des runs
│   └── tracking/        Détection, passages, positions, trajectoires, statistiques
├── tests/               Tests pytest
├── entrypoint.sh        Attente PostgreSQL, migrations, collectstatic
└── Dockerfile
```

### Application `sites`

- `models.py` : modèle `Site` PostGIS, archivage logique, contraintes.
- `serializers.py` : coordonnées exposées à plat (`latitude`, `longitude`).
- `views.py` : CRUD, filtres, archivage, endpoint de géocodage.
- `geocoding.py` : client Nominatim isolé, cache et limite de fréquence.

### Application `opensky`

- `errors.py` : hiérarchie d'erreurs OpenSky.
- `types.py` : `AircraftState`, `StatesResponse`, `QuotaInfo`, `BoundingBox`,
  normalisation des vecteurs d'état et conversion des horodatages.
- `client.py` : client HTTP, jeton OAuth2, retry/backoff, quotas, singleton.
- `views.py` : diagnostic `GET /api/system/opensky/`.

### Application `collector`

- `models.py` : `CollectionRun`, suivi des exécutions.
- `services.py` : regroupement géographique, déduplication, orchestration.
- `tasks.py` : tâche Celery `collector.run_collection`.
- `views.py` : diagnostic `GET /api/system/collector/`.

### Application `tracking`

- `models.py` : `Aircraft`, `Passage`, `Position`, `TrackPoint`, `AircraftLastState`.
- `engine.py` : moteur pur de détection (hystérésis, interpolation).
- `services.py` : persistance des passages et mise à jour des états.
- `tracks.py` : points de trajectoire autour des sites (enregistrement,
  rattachement aux passages, purge, lecture pour la carte).
- `statistics.py` : statistiques temporelles (évolution, profils moyens).

### Application `system`

- `models.py` : `AppSettings`, ligne unique des réglages modifiables.
- `app_settings.py` : lecture, valeurs initiales (environnement) et bornes.
- `data_admin.py` : export, import (aperçu puis application) et réinitialisation.
- `auth_views.py`, `settings_views.py`, `views.py` : session, réglages, diagnostics.
- `permissions.py` : `IsSuperUser`, `ReadOnlyOrSuperUser`.

### Cycle de vie d'un passage

- **Collecte** : chaque site est interrogé sur son rayon augmenté de
  `COLLECTION_MARGIN_M` (15 000 m).
- **`OPEN`** : ouverture à une distance inférieure ou égale au rayon.
- **`CLOSED`** : sortie observée au-delà du rayon + 100 m (heure interpolée si
  possible), ou traversée complète entre deux observations, entrée et sortie
  alors marquées estimées.
- **`INTERRUPTED`** : aucune nouvelle position depuis plus de 300 s alors que la
  collecte du site réussit, ou site désactivé ou archivé. `ended_at` est la
  dernière observation ; aucune sortie n'est inventée. Une collecte en échec
  n'interrompt rien.
- Une observation déjà traitée ou plus ancienne est ignorée.

### Trajectoires (`TrackPoint`)

`Position` ne contient que les positions utiles au passage (dans le rayon,
plus l'observation de sortie et les points interpolés) : elle alimente les
statistiques du passage et la détection d'interruption. Pour dessiner la
trajectoire complète, chaque observation à moins de `rayon + COLLECTION_MARGIN_M`
d'un site est aussi enregistrée comme `TrackPoint`, sans passer par le moteur
de détection :

- unicité (site, aéronef, heure d'observation) : un traitement répété ne crée
  pas de doublon ;
- rattachement au passage du même site et du même aéronef : en amont à son
  ouverture, en aval après sa sortie, tant que deux points consécutifs sont
  séparés d'au plus 300 s (`max_gap_seconds`). Un point appartient au premier
  passage qui le réclame ;
- les points jamais rattachés (aéronef passé près du site sans entrer) sont
  supprimés au bout d'une heure par la tâche `tracking.purge_track_points`
  (toutes les 15 minutes). Les points rattachés suivent le passage.

Précision : une position par collecte (60 s par défaut). Un jet traverse la
zone de ~34 km en environ deux minutes et ne laisse que quelques points ; les
tracés sont des lignes brisées. Seuls les passages postérieurs à la mise en
service (décembre 2026) ont des points de trajectoire.

### Modèle `Site`

| Champ | Type | Remarque |
| --- | --- | --- |
| `name` | texte (120) | Nom libre. |
| `address` | texte (255) | Adresse saisie. |
| `location` | `PointField` géographique, SRID 4326 | Index spatial GiST automatique. |
| `radius_m` | entier positif | Contrainte `> 0`. |
| `is_active` | booléen | Seuls les sites actifs seront collectés. |
| `archived_at` | date/heure nullable | Archivage logique, historique conservé. |
| `created_at`, `updated_at` | dates automatiques | Traçabilité. |

Les distances métriques utiliseront le type `geography` de PostGIS, adapté
aux calculs en mètres. Le rayon reste stocké séparément en mètres.

### File d'attente Celery

- `collector` : réservée au service `collector`, pour que la collecte ne soit
  jamais bloquée par un traitement long.
- `celery` (file par défaut) : tâches d'entretien exécutées par `worker`. La
  détection s'exécute à la suite de la collecte, dans la même tâche.

## Modèle de données

| Modèle | Application | Rôle | Conservation |
| --- | --- | --- | --- |
| `Site` | `sites` | Lieu surveillé (point PostGIS, rayon en mètres) | Archivage logique ; suppression seulement par réinitialisation |
| `Aircraft` | `tracking` | Aéronef vu (ICAO24, indicatif, métadonnées copiées) | Illimitée |
| `AircraftMetadata` | `tracking` | Copie locale de la base aéronefs OpenSky | Remplacée à chaque import |
| `AircraftLastState` | `tracking` | Dernière position connue, pour l'interpolation | Écrasée à chaque observation |
| `Passage` | `tracking` | Passage dans le rayon d'un site (indicatif, heures, statistiques) | Illimitée |
| `Position` | `tracking` | Positions d'un passage (dans le rayon, sortie, points interpolés) | Rétention réglable (90 j par défaut) après la fin du passage |
| `TrackPoint` | `tracking` | Positions autour du site (rayon + marge) pour la carte | Comme `Position` si rattaché ; 1 h sinon |
| `CollectionRun` | `collector` | Journal des collectes (statut, zones, quota) | Illimitée : sert au calcul des moyennes |
| `AppSettings` | `system` | Réglages modifiables (ligne unique) | — |

Invariants garantis en base : au plus un passage ouvert par couple
site/aéronef, un seul point de trajectoire par (site, aéronef, heure), rayon
strictement positif, réglages dans leurs bornes.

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

## Choix techniques de la phase 2

1. **Archivage logique** : `DELETE` renseigne `archived_at` et désactive le
   site. Les passages historiques restent rattachables au site.
2. **Géocodage explicite** : Nominatim est appelé uniquement sur action de
   l'utilisateur, avec User-Agent, cache et limite d'une requête par seconde.
   Le fournisseur est remplaçable par configuration.
3. **Coordonnées à plat dans l'API** : le client React n'a pas besoin de
   connaître le format GeoJSON ou PostGIS. La conversion est faite par le
   serializer.
4. **Carte en lecture et sélecteur de position séparés** : la carte de liste
   affiche tous les sites ; le sélecteur du formulaire permet un ajustement
   précis par clic ou glisser-déposer.
5. **Tuiles configurables au build** : changer de fournisseur de tuiles ne
   demande aucune réécriture des composants.
7. **Pas de dépendance cartographique avant la carte** : Leaflet sera ajouté
   lors de l'implémentation de la carte, afin d'éviter du code mort.

## Compatibilité ARM64

Toutes les images de base sont multi-architectures :

- `python:3.13-slim-trixie`
- `postgres:17.12-bookworm` (dérivée avec PostGIS)
- `redis:8.2.11-bookworm`
- `nginx:1.30.8-alpine`
- `node:26.14.0-bookworm-slim`

Le build doit être validé sur ARM64 avant de déclarer le MVP compatible
Raspberry Pi. La phase 7 couvre ce test sur matériel réel ou via QEMU.
