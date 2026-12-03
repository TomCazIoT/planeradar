# Sécurité et confidentialité

AirTracker est conçu pour un réseau local (Raspberry Pi ou serveur
domestique), derrière un seul point d'entrée HTTP. Ce document décrit les
protections en place, les flux de données vers l'extérieur et le résultat du
dernier audit.

## Comptes et droits

| Rôle | Peut |
| --- | --- |
| Visiteur non connecté | Ouvrir la page de connexion ; appeler `/api/health/` et les routes de session. |
| Utilisateur connecté | Tout consulter ; créer, modifier et archiver des sites ; rechercher des adresses. |
| Superutilisateur | En plus : modifier les réglages, exporter et importer la configuration, réinitialiser les données, accéder à `/admin/`. |

- Authentification par session Django (cookie `HttpOnly`, `SameSite=Lax`) et
  jeton CSRF sur toutes les requêtes qui modifient des données.
- « Rester connecté » : cookie persistant `SESSION_COOKIE_AGE` (14 jours) ;
  sinon, cookie de session supprimé à la fermeture du navigateur.
- Connexion limitée deux fois : 10 tentatives par heure et par adresse côté
  Django (adresse réelle vue par Nginx, en-tête `X-Forwarded-For` falsifié
  ignoré), et 10 requêtes par minute (marge de 5) côté Nginx sur
  `/api/auth/login/` et `/admin/login/`. Au-delà : `429`.
- Le compte `admin` initial est créé avec un mot de passe aléatoire de
  64 caractères hexadécimaux (`make env`), jamais réinitialisé ensuite.

## Exposition réseau

- Seul Nginx publie un port (`AIRTRACKER_PORT`, 8090 par défaut).
- PostgreSQL et Redis n'ont aucun port publié ; Redis n'a pas de mot de passe
  et repose sur l'isolement du réseau Docker `data`.
- Pas de TLS intégré : en dehors du réseau local, placer un proxy TLS devant
  Nginx, puis activer `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` et
  renseigner `DJANGO_CSRF_TRUSTED_ORIGINS`.
- En-têtes envoyés par Nginx sur toutes les réponses : `Content-Security-Policy`
  (scripts du seul domaine de l'application, images `https:` pour les tuiles
  configurables ; version assouplie pour les styles de `/admin/`),
  `Permissions-Policy` (géolocalisation, caméra, micro, paiement, USB
  désactivés), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
  La version de Nginx n'est pas annoncée.
- Conteneurs lancés avec `no-new-privileges` ; backend et workers sous un
  utilisateur non privilégié ; l'image de production ne contient pas les
  outils de développement (image `test` séparée).

## Comptes et droits

Deux types de compte : **administrateur** (superutilisateur) et **utilisateur**.
La configuration et la gestion des comptes sont réservées aux administrateurs.
Un utilisateur a tous les droits sur les sites, communs à tous, **y compris la
suppression définitive** avec leur historique.

Un compte créé ou réinitialisé reçoit un mot de passe provisoire généré,
affiché une seule fois ; le serveur bloque l'API jusqu'à son remplacement. Ce
mot de passe n'expire pas tant qu'il n'est pas changé. Sans TLS, les mots de
passe circulent en clair sur le réseau local.

## Secrets

- Tous les secrets sont dans `.env` (jamais commité, ignoré par git) :
  `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `AIRTRACKER_ADMIN_PASSWORD`,
  `OPENSKY_CLIENT_ID`/`OPENSKY_CLIENT_SECRET`.
- `make env` les génère avec `openssl rand`. Restreindre les droits du
  fichier : `chmod 600 .env`.
- Les identifiants OpenSky peuvent aussi être saisis par un administrateur dans
  la page Configuration : le secret est chiffré en base (Fernet, clé dérivée de
  `DJANGO_SECRET_KEY`) et jamais renvoyé par l'API. Ce chiffrement protège les
  sauvegardes de la base, pas un accès à la machine qui détient `.env`. Sans
  proxy TLS, le secret circule en clair sur le réseau local au moment de la
  saisie.
- L'API n'expose aucun secret : `/api/system/opensky/` et la page
  Configuration indiquent seulement si OpenSky est configuré.
- Le jeton OAuth2 OpenSky n'est conservé qu'en mémoire du processus.

## Données personnelles et flux vers l'extérieur

L'adresse des sites est la donnée la plus sensible : elle reste dans la base
locale. Elle apparaît aussi dans le fichier d'export de configuration, à
conserver en lieu sûr.

| Destination | Données envoyées | Quand |
| --- | --- | --- |
| OpenSky Network (`OPENSKY_BASE_URL`) | Rectangle géographique autour de chaque zone (rayon + marge), identifiants OAuth2 | À chaque collecte |
| Nominatim (`GEOCODER_URL`) | Texte de l'adresse recherchée, User-Agent de l'application | Sur clic « Rechercher » dans le formulaire de site |
| Serveur de tuiles (`VITE_TILE_URL`, OpenStreetMap par défaut) | Coordonnées des tuiles affichées (donc la zone consultée), adresse IP du navigateur | À l'affichage d'une carte |
| Fichier aéronefs OpenSky (`AIRCRAFT_DB_URL`) | Simple téléchargement | Au démarrage puis chaque lundi |

Les journaux ne contiennent ni adresse de site ni secret. Les opérations
d'administration (import, réinitialisation) sont journalisées avec le nom du
compte, au niveau `WARNING`.

## Audit du 2026-12-02

Contrôles exécutés :

- `python manage.py check --deploy` (avec `DEBUG=False`) ;
- `pip-audit` sur `requirements.txt` ; `npm audit` sur le frontend ;
- `ruff` avec les règles de sécurité (bandit `S`, `BLE`, `DTZ`, `T20`) ;
- couverture des tests backend (`coverage`) : 91 % ;
- requêtes réelles sur une base de test (filtres invalides, limite de connexion) ;
- revue manuelle : permissions de chaque vue, entrées utilisateur, rendu HTML,
  configuration Docker et Nginx, CI, historique git (aucun secret trouvé).

Points solides : permissions par défaut `IsAuthenticated`, actions sensibles
réservées aux superutilisateurs, CSRF actif, aucun rendu HTML non échappé dans
le frontend, backend et workers Celery sous un utilisateur non privilégié,
bases de données non exposées,
secrets générés aléatoirement, TypeScript strict, tests déterministes sans
réseau.

### Constats et actions

Toutes les actions du plan ont été réalisées le 2026-12-02, sauf mention
contraire.

| # | Constat | Action réalisée |
| --- | --- | --- |
| 1 | Django 5.2.9 : 51 vulnérabilités connues. | Django 5.2.19 ; `pip-audit` : aucune vulnérabilité connue. |
| 2 | Limite de connexion contournable via `X-Forwarded-For` (15 essais sans blocage). | `NUM_PROXIES = 1` ; test de non-régression (blocage au 11e essai même en changeant l'en-tête). |
| 3 | CI en échec : migrations non formatées vérifiées par la CI, exclues par le Makefile. | Exclusion dans `pyproject.toml` (règle unique CI et local). |
| 4 | `GET /api/passages/` : `500` sur filtres invalides. | Filtres validés (`PassageFilterSerializer`) : `400` structuré ; tests. |
| 5 | `/admin/` sans limite de tentatives. | Limite Nginx sur `/admin/login/` (et `/api/auth/login/`), vérifiée : `429` après 6 requêtes. |
| 6 | Pas de CSP ; en-têtes perdus sur `/static/`. | CSP et `Permissions-Policy` ; en-têtes sur tous les blocs ; `X-Frame-Options` en un seul exemplaire. Aucune violation de CSP sur les 7 pages vérifiées dans Chromium. |
| 7 | Listes non paginées ; journal limité à 2 000 passages ; statistiques de site calculées en mémoire. | `/api/sites/{id}/passages/` et `/api/aircraft/{icao24}/passages/` paginés ; journal paginé côté serveur (25 par page) ; durée moyenne calculée en SQL. Corrigé au passage : « aujourd'hui » des statistiques de site calculé en heure locale. |
| 8 | Outils de développement dans l'image de production. | Dockerfile en étapes : `runtime` (production) et `test` (service `tests`, profil `test`). |
| 9 | Conteneurs sans `no-new-privileges`. | Ajouté à tous les services. Système de fichiers en lecture seule : non fait (volumes et fichiers temporaires à recenser d'abord). |
| 10 | `.env` en droits `664`. | `make env` (donc `make up`) applique `chmod 600`. |
| 11 | `cross-spawn` 7.0.6 (outil de dev). | 7.1.2 ; `npm audit` : aucune vulnérabilité. |
| 12 | CI incomplète. | Ajout : `makemigrations --check`, couverture minimale 90 %, `pip-audit`, `npm audit --omit=dev`, build des images. |
| 13 | Tâches Celery et vues de consultation peu couvertes. | Tests des tâches de purge et d'import, des vues aéronefs, passages et statistiques de site. |
| 14 | Doublons frontend, code mort. | Journal sur les formats et badges partagés ; `PlaceholderPage` et fonctions d'API inutilisées supprimées ; pages secondaires chargées à la demande (bundle principal sous 450 Ko). Corrigés au passage dans le journal : erreur qui restait affichée, chargement non signalé, statut sans style, requête à chaque frappe. |
| 15 | Moteur : `evaluate_observation` trop long. | Découpé en fonctions par cas, comportement inchangé (tests du moteur inchangés et verts). |

Également corrigé : `make makemigrations` écrivait les migrations dans le
conteneur, sans les ramener dans le dépôt.

### Reste à faire

- Système de fichiers des conteneurs en lecture seule (`read_only`).
- Avec un futur proxy TLS : HSTS, cookies `Secure`, et limite Nginx basée sur
  l'adresse transmise par ce proxy.

Avertissements de `check --deploy` non retenus : HSTS, redirection HTTPS et
cookies `Secure` dépendent d'un déploiement TLS, absent en réseau local (voir
« Exposition réseau »).
