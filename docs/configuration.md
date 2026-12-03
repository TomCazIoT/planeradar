# Configuration

Toute la configuration passe par des variables d'environnement, regroupées
dans le fichier `.env` à la racine (non versionné). Le modèle se trouve dans
`.env.example`.

`make up` crée `.env` automatiquement avec une clé Django, un mot de passe
PostgreSQL et un mot de passe admin aléatoires. Les autres variables sont à
ajuster manuellement. Sur un `.env` existant, `make env` ajoute les variables
admin manquantes sans remplacer un mot de passe déjà défini.

## Variables

### Application

| Variable | Défaut | Description |
| --- | --- | --- |
| `DEBUG` | `False` | Mode debug Django. Laisser `False` en exploitation. |
| `DJANGO_SECRET_KEY` | vide | Clé secrète Django. Obligatoire si `DEBUG=False`. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Hôtes HTTP autorisés, séparés par des virgules. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | vide | Origines de confiance CSRF si accès via un nom de domaine ou un proxy TLS. |
| `DJANGO_LOG_LEVEL` | `INFO` | Niveau des journaux Python. |
| `TIME_ZONE` | `Europe/Paris` | Fuseau d'affichage et d'exécution. |
| `SESSION_COOKIE_SECURE` | `False` | Envoie le cookie de session uniquement sur HTTPS. À activer dès que l'accès est servi en HTTPS. |
| `SESSION_COOKIE_AGE` | `1209600` | Durée, en secondes, d'une session ouverte avec « Rester connecté » (14 jours par défaut). Sans cette option, la session expire à la fermeture du navigateur. |
| `CSRF_COOKIE_SECURE` | `False` | Envoie le cookie CSRF uniquement sur HTTPS. À activer avec `SESSION_COOKIE_SECURE` derrière TLS. |
| `AIRTRACKER_ADMIN_USERNAME` | `admin` | Nom du superutilisateur initial, créé uniquement s'il n'existe pas. |
| `AIRTRACKER_ADMIN_EMAIL` | `admin@localhost` | Adresse du superutilisateur initial. |
| `AIRTRACKER_ADMIN_PASSWORD` | généré par `make env` | Secret aléatoire stocké uniquement dans `.env`; le bootstrap ne réinitialise pas un compte existant. |
| `AIRTRACKER_PORT` | `8090` | Port HTTP publié par Nginx sur l'hôte. |

### OpenSky Network (phase 3)

| Variable | Défaut | Description |
| --- | --- | --- |
| `OPENSKY_BASE_URL` | `https://opensky-network.org/api` | URL de base de l'API REST. |
| `OPENSKY_TOKEN_URL` | `https://auth.opensky-network.org/.../token` | Endpoint OAuth2 client-credentials. |
| `OPENSKY_CLIENT_ID` | vide | Identifiant du client API OpenSky. |
| `OPENSKY_CLIENT_SECRET` | vide | Secret du client API OpenSky. Ne jamais versionner. |
| `OPENSKY_TIMEOUT` | `10` | Délai maximal d'une requête, en secondes. |
| `OPENSKY_MAX_RETRIES` | `3` | Nombre de tentatives sur erreur réseau ou 5xx. |

OpenSky utilise exclusivement le flux OAuth2 client-credentials. Les jetons
expirent après 30 minutes ; un HTTP 401 provoque un renouvellement puis une
nouvelle tentative. Les quotas sont lus dans l'en-tête
`X-Rate-Limit-Remaining` ; un HTTP 429 expose `X-Rate-Limit-Retry-After-Seconds`.

Un administrateur peut aussi saisir le client ID et le client secret dans la page
Configuration. Cette saisie **prime** sur les deux variables et s'applique sans
redémarrage ; la supprimer fait revenir à `.env`. Le secret est chiffré en base
avec une clé dérivée de `DJANGO_SECRET_KEY` : si celle-ci change, il faut le
saisir de nouveau (sans quoi OpenSky reste non configuré). La saisie n'est ni
exportée ni effacée par la réinitialisation.

Sans identifiants, le client est marqué non configuré et aucune requête n'est
émise. Le diagnostic est disponible via `GET /api/system/opensky/`.

### Collecte et rétention

Ces variables ne fournissent que les **valeurs initiales** des réglages. Au
premier accès, elles sont copiées dans la table `AppSettings` ; ensuite, seule
la page Configuration (administrateurs) les modifie, sans redémarrage. Changer
la variable après coup n'a plus d'effet, sauf via « Réglages » dans la
réinitialisation, qui y revient.

| Variable | Défaut | Bornes | Description |
| --- | --- | --- | --- |
| `COLLECTION_INTERVAL` | `60` | 10 à 3600 s | Intervalle entre deux collectes. |
| `COLLECTION_MARGIN_M` | `15000` | 0 à 50 000 m | Distance interrogée au-delà du rayon de chaque site. |
| `DEFAULT_RADIUS_M` | `1000` | 1 à 50 000 m | Rayon proposé aux nouveaux sites. |
| `POSITION_RETENTION_DAYS` | `90` | 1 à 3650 jours | Positions et trajectoires des passages terminés depuis plus longtemps : supprimées chaque nuit (3 h 30). Les passages sont conservés. « Conserver indéfiniment » dans l'interface désactive la purge. |
| `UNLINKED_TRACK_RETENTION_MINUTES` | `60` | 5 à 1440 min | Conservation des points de trajectoire jamais rattachés à un passage. |
| `MAX_SITES` | `2` | 1 à 500 | Nombre maximal de sites non archivés (actifs ou non), pour contenir la consommation du quota OpenSky. La baisser ne supprime aucun site. |
| `COLLECTOR_TICK_SECONDS` | `10` | — | Pas du planificateur : toutes les N secondes, la tâche de collecte vérifie si l'intervalle réglé est écoulé. Fixé au démarrage. |

Restent fixés par le code : tolérance de sortie (100 m) et délai avant
interruption d'un passage (300 s), affichés en lecture seule.

### Géocodage

| Variable | Défaut | Description |
| --- | --- | --- |
| `GEOCODER_URL` | `https://nominatim.openstreetmap.org` | URL de base du fournisseur. |
| `GEOCODER_USER_AGENT` | `AirTracker/0.1 (self-hosted application)` | User-Agent envoyé au fournisseur. Doit identifier l'application. |
| `GEOCODER_TIMEOUT` | `5` | Délai maximal d'une requête, en secondes. |
| `GEOCODER_CACHE_TIMEOUT` | `86400` | Durée du cache des résultats, en secondes. |

Le fournisseur par défaut est Nominatim. Sa politique d'utilisation impose un
User-Agent identifiable, au plus une requête par seconde, la mise en cache et
l'absence d'autocomplétion. Ces règles sont appliquées par le service de
géocodage. Une recherche ne part que sur action explicite de l'utilisateur.

Pour un usage intensif ou professionnel, configurer une instance Nominatim
dédiée ou un autre fournisseur compatible, et vérifier ses conditions
d'utilisation. Remplacer `GEOCODER_URL` ne demande aucune modification de code.

### Cartographie

| Variable | Défaut | Description |
| --- | --- | --- |
| `VITE_TILE_URL` | tuiles OpenStreetMap | Gabarit d'URL des tuiles. |
| `VITE_TILE_ATTRIBUTION` | attribution OpenStreetMap | Mention d'attribution affichée sur la carte. |

Ces variables sont intégrées au build du frontend : après modification,
reconstruire l'image avec `docker compose build frontend` puis relancer.

Les serveurs publics de tuiles OpenStreetMap ne sont pas une infrastructure
garantie. Pour un usage durable, prévoir un fournisseur de tuiles adapté et
respecter ses conditions.

### PostgreSQL / PostGIS

| Variable | Défaut | Description |
| --- | --- | --- |
| `POSTGRES_DB` | `airtracker` | Nom de la base. |
| `POSTGRES_USER` | `airtracker` | Utilisateur applicatif. |
| `POSTGRES_PASSWORD` | vide | Mot de passe. Obligatoire. |
| `POSTGRES_HOST` | `db` | Hôte PostgreSQL dans Docker. |
| `POSTGRES_PORT` | `5432` | Port PostgreSQL interne. |
| `POSTGRES_CONN_MAX_AGE` | `60` | Durée de réutilisation des connexions Django, en secondes. |

### Redis / Celery

| Variable | Défaut | Description |
| --- | --- | --- |
| `REDIS_URL` | `redis://redis:6379/0` | Cache applicatif. |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | File de tâches Celery. |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/2` | Résultats des tâches. |

## Principes

- Ne jamais committer `.env`, un secret ou un mot de passe.
- Ne pas exposer PostgreSQL ni Redis sur le réseau utilisateur : aucun port
  n'est publié par ces services.
- Utiliser `make env` plutôt que de recopier `.env.example` à la main, afin
  de générer des secrets robustes.
- Modifier `DJANGO_ALLOWED_HOSTS` si l'application est joignable par un nom
  d'hôte ou une adresse IP du réseau local autre que `localhost`.
- Les routes API métier et l'administration nécessitent une session utilisateur.
  En HTTPS, définir les deux options de cookie `Secure` à `True`; les réglages
  par défaut restent compatibles avec l'accès local HTTP.
