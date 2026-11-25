# Configuration

Toute la configuration passe par des variables d'environnement, regroupées
dans le fichier `.env` à la racine (non versionné). Le modèle se trouve dans
`.env.example`.

`make up` crée `.env` automatiquement avec une clé Django et un mot de passe
PostgreSQL aléatoires. Les autres variables sont à ajuster manuellement.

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
| `AIRTRACKER_PORT` | `8080` | Port HTTP publié par Nginx sur l'hôte. |

### Collecte (phases 3 à 5)

| Variable | Défaut | Description |
| --- | --- | --- |
| `OPENSKY_CLIENT_ID` | vide | Identifiant du compte OpenSky. |
| `OPENSKY_CLIENT_SECRET` | vide | Secret du compte OpenSky. Ne jamais versionner. |
| `COLLECTION_INTERVAL` | `60` | Intervalle cible de collecte en secondes. |
| `DEFAULT_RADIUS_M` | `1000` | Rayon par défaut des nouveaux sites, en mètres. |
| `POSITION_RETENTION_DAYS` | `90` | Rétention des positions de passage. |

Les modalités d'authentification et les quotas OpenSky doivent être vérifiés
dans la documentation officielle au moment de l'implémentation du client.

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
