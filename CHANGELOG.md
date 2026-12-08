# Journal des versions

Toutes les évolutions notables d'AirTracker sont décrites ici. Le format suit
[Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et la numérotation
[SemVer](https://semver.org/lang/fr/).

## [Non publié]

### Modifications

- **Frontend** : passage à Node 26 pour l'image Docker (`node:26.14.0-bookworm-slim`)
  et la CI, qui utilisaient jusqu'ici Node 24. Les types `@types/node` suivent
  (24.10.1 → 26.6.11).
- **Dépendances** du frontend : passage à Vite 8 (`vite` 7.3.8 → 8.4.1) et
  mises à jour mineures (`lucide-react` 1.88.0, `@testing-library/user-event`
  14.6.14, `prettier` 3.10.2).
- **Dépendances** du backend : mises à jour correctives (Django 5.2.20,
  `cryptography` 51.0.1, `coverage` 7.18.0).

## [1.0.0] - 2026-12-03

### Ajouts

- **Utilisateurs** : comptes utilisateurs gérés par l'administrateur (création,
  réinitialisation, désactivation, suppression), mot de passe provisoire à
  changer à la première connexion, page « Mon mot de passe ». Les utilisateurs
  ont accès à tout sauf à la configuration et à la gestion des comptes, y compris
  la suppression définitive d'un site. La lecture des réglages devient réservée
  aux administrateurs. Migration `system.0005`.
- **Configuration** : saisie du client ID et du client secret OpenSky par un
  administrateur, sans redémarrage. Secret chiffré en base (nouvelle dépendance
  `cryptography`), prioritaire sur `.env`. Migration `system.0003`.
- **Sites** : nombre maximal de sites non archivés, 2 par défaut, réglable dans
  la Configuration. Les sites existants au-delà sont conservés. Migration
  `system.0004`.
- **Sites** : liste des sites archivés, désarchivage dans la limite du nombre de
  sites, et suppression définitive d'un site avec son historique après
  confirmation.
- **Fiche aéronef** : caractéristiques et passages d'un avion, accessible depuis
  le tableau de bord, le journal et la fiche d'un passage.
- **Statistiques** : calendrier annuel des passages (un clic ouvre le jour) et
  carte de chaleur jour de semaine × heure. Les créneaux non collectés sont
  distingués des créneaux sans passage.

### Améliorations

- **Statistiques** : en vue jour, un clic sur une barre ouvre le journal filtré
  sur cette heure (nouveau paramètre `hour` de `/api/passages/`).
- **Catégories d'aéronefs** : quand la base OpenSky donne le code type sans la
  classe OACI, la classe est déduite des appareils du même type (concordance de
  95 % au moins). La donnée importée n'est pas modifiée. Migration
  `tracking.0007`.
- **Dépendances** du frontend : mises à jour mineures (`lucide-react`, `eslint`,
  `eslint-plugin-react-refresh`, `@types/react`).

### Corrections

- **Indicatif des passages** : il est enregistré sur chaque passage. Les passages
  affichaient jusque-là le dernier indicatif reçu de l'avion, qui change d'un vol
  à l'autre. Les passages antérieurs n'ont pas d'indicatif, faute de pouvoir le
  reconstituer : leur code ICAO24 est affiché à la place. Migration
  `tracking.0008`.

### Mise à niveau depuis 0.1.0

Sauvegarder la base ([docs/exploitation.md](docs/exploitation.md)), mettre le
code à jour puis lancer `docker compose up -d --build`. Les migrations
s'appliquent au démarrage du backend. Ne pas changer `DJANGO_SECRET_KEY` : le
secret OpenSky saisi dans l'interface deviendrait illisible.

### Limites connues

- Compatibilité Raspberry Pi (ARM64) : pas encore validée sur matériel réel.
- Pas de TLS intégré : sans proxy TLS, mots de passe et secrets circulent en
  clair sur le réseau local.
- Sauvegarde non automatisée, alors que tout compte connecté peut supprimer
  définitivement un site et son historique.
- Une position par collecte (60 s par défaut) : trajectoires en lignes
  brisées, heures d'entrée et de sortie souvent estimées.

## [0.1.0] - Première publication

Première version publique du MVP.

### Fonctionnalités

- **Sites** : création, modification et archivage de lieux surveillés avec un
  rayon en mètres ; recherche d'adresse explicite (Nominatim) et ajustement
  sur carte.
- **Collecte** : interrogation planifiée d'OpenSky Network (authentification
  OAuth2), regroupement des sites proches pour économiser le quota, gestion des
  erreurs et des limites de fréquence.
- **Détection des passages** : machine à états par couple site/aéronef,
  hystérésis de sortie, traversées entre deux observations, interruptions ;
  heures interpolées toujours marquées comme estimées.
- **Base aéronefs** : import local de la base OpenSky (constructeur, modèle,
  immatriculation, classe OACI), mise à jour hebdomadaire.
- **Tableau de bord** : indicateurs du jour, carte des passages en cours,
  derniers passages paginés.
- **Journal** : liste filtrable et paginée ; carte des trajectoires par jour,
  semaine, mois ou année, colorée par catégorie d'aéronef.
- **Statistiques** : évolution par heure, jour, semaine ou mois, et profils
  moyens (journée, semaine, année type) calculés sur les heures réellement
  collectées.
- **Configuration** : réglages sans redémarrage (intervalle de collecte, marge,
  rétention, rayon par défaut), export et import JSON, réinitialisation par
  catégorie ; réservée aux administrateurs.
- **Connexion** : session Django avec option « Rester connecté ».

### Sécurité

- Audit qualité et sécurité du 2026-12-02 et corrections associées : Django
  5.2.19, limite de connexion non contournable, filtres validés, en-têtes de
  sécurité (CSP), limites Nginx sur les pages de connexion, conteneurs durcis,
  image de production sans outils de développement. Détail dans
  [docs/securite.md](docs/securite.md).

### Exploitation

- Déploiement Docker Compose (Nginx, Django/Gunicorn, Celery, Redis,
  PostgreSQL + PostGIS), images multi-architecture.
- Intégration continue : lint, tests, couverture minimale de 90 %, audit des
  dépendances, build des images.
- Site de présentation publié par GitHub Pages.

### Limites connues

- Compatibilité Raspberry Pi (ARM64) : images multi-architecture, mais build
  et fonctionnement pas encore validés sur matériel réel.
- Une position par collecte (60 s par défaut) : trajectoires en lignes
  brisées, heures d'entrée et de sortie souvent estimées.
- Pas de TLS intégré : prévu pour un réseau local, ou derrière un proxy TLS.

[1.0.0]: https://github.com/TomCazIoT/planeradar/releases/tag/v1.0.0
[0.1.0]: https://github.com/TomCazIoT/planeradar/releases/tag/v0.1.0
