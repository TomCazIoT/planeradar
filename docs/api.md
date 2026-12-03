# API

Préfixe : `/api/`. Les réponses sont en JSON. Les listes sont paginées
(`page_size` jusqu'à 100, 25 par défaut).

## Endpoints disponibles

| Méthode | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health/` | Sonde de disponibilité : PostgreSQL et Redis. `200` si tout répond, `503` sinon. |
| `GET` | `/api/auth/session/` | État de la session et jeton CSRF; public. |
| `GET` | `/api/auth/csrf/` | Initialise un cookie et un jeton CSRF; public. |
| `POST` | `/api/auth/login/` | Ouvre une session Django; CSRF requis, limité à 10 tentatives par heure et par adresse, et à 10 requêtes par minute par Nginx. Corps : `username`, `password`, `remember_me` (booléen optionnel, `false` par défaut). |
| `POST` | `/api/auth/logout/` | Ferme la session; authentification et CSRF requis. |
| `GET` | `/api/system/settings/` | Réglages, valeurs initiales, bornes, paramètres système ; superutilisateur. |
| `PATCH` | `/api/system/settings/` | Modification partielle des réglages ; superutilisateur. |
| `GET` | `/api/system/export/` | Export JSON des réglages et des sites ; superutilisateur. |
| `POST` | `/api/system/import/` | Aperçu (`dry_run`) ou application d'un export ; superutilisateur. |
| `POST` | `/api/system/reset/` | Réinitialisation par catégorie ; superutilisateur. |
| `GET` | `/api/system/status/` | État global : version, heure serveur, fuseau, contrôles PostgreSQL et Redis. |
| `GET` | `/api/system/opensky/` | Configuration OpenSky et dernier quota connu. Aucun secret n'est renvoyé. |
| `GET` | `/api/sites/` | Liste des sites non archivés. |
| `POST` | `/api/sites/` | Création d'un site. |
| `GET` | `/api/sites/{id}/` | Détail d'un site, y compris archivé. |
| `PATCH` | `/api/sites/{id}/` | Modification partielle. |
| `DELETE` | `/api/sites/{id}/` | Archivage logique. Réponse `204`. |
| `POST` | `/api/sites/{id}/restore/` | Désarchive le site et le remet actif ; `400` si la limite est atteinte ou s'il n'est pas archivé. |
| `GET` | `/api/sites/{id}/permanent/` | Historique qui serait effacé (`passages`, `track_points`). |
| `DELETE` | `/api/sites/{id}/permanent/` | Suppression définitive du site et de son historique. |
| `POST` | `/api/geocoding/search/` | Recherche explicite d'adresses. |
| `GET` | `/api/system/collector/` | Dernière collecte terminée (statut, zones, quota restant) et `last_success_at`. |
| `GET` | `/api/passages/` | Liste paginée des passages, filtrable (voir ci-dessous). |
| `GET` | `/api/passages/{id}/` | Détail d'un passage, avec ses positions. |
| `GET` | `/api/passages/{id}/positions/` | Positions d'un passage, dans l'ordre chronologique. |
| `GET` | `/api/aircraft/` | Liste paginée des aéronefs (`search` sur ICAO24 ou indicatif). |
| `GET` | `/api/aircraft/{icao24}/` | Détail d'un aéronef, avec `category` (`key`, `label`, `inferred` : déduite du code type). |
| `GET` | `/api/aircraft/{icao24}/passages/` | Passages d'un aéronef, paginés, du plus récent au plus ancien. |
| `GET` | `/api/sites/{id}/passages/` | Passages d'un site, paginés, du plus récent au plus ancien. |
| `GET` | `/api/sites/{id}/statistics/` | Statistiques de base d'un site. |
| `GET` | `/api/sites/{id}/tracks/` | Trajectoires des passages d'un site sur une période (366 jours au plus). |
| `GET` | `/api/statistics/timeline/` | Passages par tranche (heure, jour, semaine, mois) et par catégorie d'aéronef. |
| `GET` | `/api/statistics/profile/` | Nombre moyen de passages par heure, jour de la semaine ou mois. |
| `GET` | `/api/statistics/heatmap/` | Nombre moyen de passages par heure, pour chaque jour de semaine et heure. |

Toutes les routes API, sauf `/api/health/` et les routes de session, CSRF et
connexion, exigent une session authentifiée. La connexion utilise les comptes
Django; créer le premier compte avec `python manage.py createsuperuser`.

La configuration (lecture et modification des réglages, identifiants OpenSky,
export, import, réinitialisation) et la gestion des comptes sont réservées aux
superutilisateurs. Les autres routes sont ouvertes à tout compte connecté, y
compris la gestion et la suppression des sites.

Erreurs : `400` avec un objet `{champ: [messages]}` (éventuellement imbriqué),
`401`/`403` sans session ou sans droits, `404` pour une ressource inconnue,
`429` au-delà d'une limite de fréquence. Les réponses d'erreur ne contiennent ni
trace interne ni secret.

### Passages

Filtres de `GET /api/passages/` : `site`, `icao24`, `callsign`, `status`
(`OPEN`, `CLOSED`, `INTERRUPTED`), `date_from`, `date_to` (jours `AAAA-MM-JJ`), `hour` (heure locale du début, 0 à 23),
`min_altitude`, `max_altitude` (mètres), `min_duration` (secondes), `ordering`
(`started_at`, `ended_at`, `min_distance_m`, préfixés ou non de `-` ; défaut
`-started_at`), `page`, `page_size`.

`callsign` est l'indicatif reçu pendant le passage, et le filtre du même nom porte
sur lui. Il est vide s'il n'a pas été reçu, ainsi que pour les passages
enregistrés avant la migration `tracking.0008`. Le `callsign` d'un aéronef
(`/api/aircraft/`) est le dernier reçu.

Avec `status=OPEN`, chaque résultat inclut `latest_position`. Les passages
exposent aussi `aircraft_manufacturer`, `aircraft_model`, `aircraft_type`
(code OACI) et `aircraft_registration`, vides si inconnus.

Une valeur invalide (nombre ou date mal formés, `min_duration` négative,
`date_from` postérieure à `date_to`, statut ou tri inconnu) renvoie `400` avec
le champ en erreur.

> Changement du 2026-12-02 : `/api/sites/{id}/passages/` et
> `/api/aircraft/{icao24}/passages/` renvoient désormais une page
> (`count`, `next`, `previous`, `results`) au lieu d'une liste complète.

Avec `remember_me=false`, le cookie de session expire à la fermeture du
navigateur. Avec `remember_me=true`, il persiste `SESSION_COOKIE_AGE` secondes
(14 jours par défaut). Dans les deux cas, la session côté serveur expire au
plus tard après `SESSION_COOKIE_AGE`.

### Sites

Filtres de liste :

- `is_active` : `true` ou `false` ;
- `include_archived` : `true` pour inclure les sites archivés ;
- `ordering` : `name`, `-name`, `created_at` ou `-created_at` ;
- `page_size` : 1 à 100.

Lorsque `status=OPEN` est utilisé, chaque résultat inclut également
`latest_position` (dernière position observée, ou `null` si aucune position
n'est enregistrée). Les autres statuts ne renvoient pas ce champ.

Création :

```json
{
  "name": "Domicile",
  "address": "Adresse saisie par l'utilisateur",
  "latitude": 44.806,
  "longitude": -0.59,
  "radius_m": 1000,
  "is_active": true
}
```

Réponse :

```json
{
  "id": 1,
  "name": "Domicile",
  "address": "Adresse saisie par l'utilisateur",
  "latitude": 44.806,
  "longitude": -0.59,
  "radius_m": 1000,
  "is_active": true,
  "archived_at": null,
  "created_at": "2026-11-25T12:00:00+00:00",
  "updated_at": "2026-11-25T12:00:00+00:00"
}
```

Règles :

- `latitude` et `longitude` sont obligatoires ensemble à la création ;
- une modification partielle ne peut pas fournir une seule des deux
  coordonnées ;
- `radius_m` doit être un entier supérieur ou égal à 1 ;
- `DELETE` archive le site (`archived_at`, `is_active=false`) sans supprimer
  son historique ;
- les sites archivés restent consultables en détail mais sont exclus de la
  liste par défaut ;
- `DELETE …/permanent/` efface irréversiblement le site, ses passages, leurs
  positions et ses points de trajectoire. Les aéronefs sont conservés.

### Géocodage

```http
POST /api/geocoding/search/
Content-Type: application/json

{"query": "1 rue de Test, Bordeaux"}
```

```json
{
  "results": [
    {
      "label": "1 Rue de Test, 33000 Bordeaux, France",
      "latitude": 44.806,
      "longitude": -0.59
    }
  ]
}
```

Codes d'erreur :

- `400` : requête courte ou refusée par le fournisseur ;
- `429` : limite de fréquence atteinte (au plus une recherche par seconde) ;
- `502` : fournisseur injoignable ou réponse illisible.

Le service applique la politique du fournisseur : User-Agent explicite,
cache, et aucune autocomplétion.

### OpenSky

```http
GET /api/system/opensky/
```

```json
{
  "configured": true,
  "base_url": "https://opensky-network.org/api",
  "quota": {
    "remaining": 3999,
    "retry_after_seconds": null,
    "observed_at": "2026-01-01T12:00:00+00:00"
  },
  "last_error": null
}
```

`configured` vaut `false` sans identifiants complets (saisis dans la page
Configuration, ou à défaut `OPENSKY_CLIENT_ID` et `OPENSKY_CLIENT_SECRET`) ; dans ce cas aucune requête n'est émise. `quota` vaut `null` tant qu'aucune
requête OpenSky n'a été effectuée par le processus courant.

### Comptes

`GET /api/auth/session/` et la connexion renvoient `is_superuser` et
`must_change_password`. Tant que ce dernier vaut `true`, le reste de l'API
répond `403` avec `code: "password_change_required"`.

| Méthode | Chemin | Accès | Rôle |
| --- | --- | --- | --- |
| `POST` | `/api/auth/password/` | connecté | `current_password`, `new_password` ; `204`. 10 essais par heure. |
| `GET` | `/api/users/` | administrateur | Liste paginée. |
| `POST` | `/api/users/` | administrateur | `username`, `email` facultatif ; renvoie `temporary_password`, une seule fois. |
| `POST` | `/api/users/{id}/reset-password/` | administrateur | Nouveau mot de passe provisoire ; ferme les sessions. |
| `PATCH` | `/api/users/{id}/` | administrateur | `is_active`. |
| `DELETE` | `/api/users/{id}/` | administrateur | Suppression du compte. |
| `GET` | `/api/sites/options/` | connecté | `default_site_radius_m`, `max_sites`, `can_change_limit`. |

Les comptes administrateur ne peuvent pas être modifiés par cette API (`403`).

### Identifiants OpenSky

Réservés aux administrateurs (`403` sinon).

```http
GET    /api/system/opensky-credentials/
PUT    /api/system/opensky-credentials/   {"client_id": "…", "client_secret": "…"}
DELETE /api/system/opensky-credentials/
```

Les trois renvoient le même état. Le secret n'est jamais renvoyé.

```json
{
  "source": "interface",
  "configured": true,
  "unreadable": false,
  "client_id": "mon-client",
  "secret_set": true,
  "updated_at": "2026-01-01T12:00:00+00:00",
  "updated_by": "admin"
}
```

`source` vaut `interface`, `environment` ou `none`. `unreadable` signale un
secret enregistré qui ne peut plus être déchiffré. `PUT` exige les deux champs
(255 caractères au plus), sinon `400`. L'enregistrement ne vérifie pas les
identifiants auprès d'OpenSky.

### Configuration

`GET /api/auth/session/` renvoie aussi `is_superuser`. Les réglages modifiables
et leurs bornes :

| Champ | Bornes |
| --- | --- |
| `collection_interval_s` | 10 à 3600 |
| `collection_margin_m` | 0 à 50 000 |
| `default_site_radius_m` | 1 à 50 000 |
| `position_retention_days` | 1 à 3650, ou `null` (conservation illimitée) |
| `unlinked_track_retention_minutes` | 5 à 1440 |
| `max_sites` | 1 à 500 (2 par défaut) |

`POST /api/sites/` et l'import renvoient `400` avec `detail` si la limite
`max_sites` serait dépassée. Les sites non archivés comptent, actifs ou non.
`max_sites` est facultatif dans un fichier importé.

Hors bornes : `400` avec le champ en erreur. Sans droits : `403`.

Export (`GET /api/system/export/`, en-tête `Content-Disposition: attachment`) :

```json
{
  "format": "airtracker-config",
  "version": 1,
  "exported_at": "2026-12-02T10:00:00+00:00",
  "app_version": "0.1.0",
  "settings": { "collection_interval_s": 60, "…": "…" },
  "sites": [
    {
      "name": "Domicile",
      "address": "…",
      "latitude": 44.8,
      "longitude": -0.59,
      "radius_m": 2000,
      "is_active": true,
      "archived": false
    }
  ]
}
```

Import (`POST /api/system/import/`) :

```json
{ "data": { "…": "contenu d'export" }, "mode": "merge", "include_settings": true, "include_sites": true, "dry_run": true }
```

`mode` : `merge` (ajouter) ou `replace` (remplacer, archive les sites absents).
`dry_run` vaut `true` par défaut : rien n'est modifié. Format ou version
inconnus, noms de sites en double (sans tenir compte de la casse), plus de 500
sites ou coordonnées invalides : `400`. Réponse : `applied`,
`settings_changes`, `sites_created`, `sites_updated`, `sites_unchanged`,
`sites_archived`.

Réinitialisation (`POST /api/system/reset/`) :

```json
{ "categories": ["history", "collections", "sites", "settings"], "confirmation": "SUPPRIMER" }
```

`sites` sans `history` : `400`. Réponse : `{"deleted": {"passages": 12, "…": 0}}`.
La base aéronefs et les comptes ne sont jamais effacés.

### Trajectoires

```http
GET /api/sites/1/tracks/?date_from=2026-11-30&date_to=2026-12-06
```

`date_from`, `date_to` : jours locaux inclus, obligatoires, 366 jours au plus
(`400` sinon). `404` si le site n'existe pas. Les passages sont ceux commencés
dans la période, du plus ancien au plus récent ; au-delà de 5000, seuls les
5000 premiers sont renvoyés et `truncated` vaut `true`. Les coordonnées sont
arrondies à 5 décimales (environ 1 m).

```json
{
  "site": { "id": 1, "name": "Domicile", "latitude": 44.8, "longitude": -0.59, "radius_m": 2000 },
  "timezone": "Europe/Paris",
  "categories": [{ "key": "jet", "label": "Jet" }, "…"],
  "passage_count": 24,
  "truncated": false,
  "tracks": [
    {
      "passage_id": 42,
      "icao24": "3c6444",
      "callsign": "AFR123",
      "category": "jet",
      "status": "CLOSED",
      "started_at": "2026-12-01T10:02:31+01:00",
      "ended_at": "2026-12-01T10:03:10+01:00",
      "points": [
        {
          "latitude": 44.75,
          "longitude": -0.70,
          "observed_at": "2026-12-01T10:01:00+01:00",
          "interpolated": false
        }
      ]
    }
  ]
}
```

`points` fusionne, dans l'ordre chronologique, les points de trajectoire
autour du site et les positions du passage ; une même observation n'apparaît
qu'une fois. `interpolated` marque une position estimée (entrée ou sortie du
rayon), jamais mesurée. `points` peut être vide.

### Statistiques

Paramètres communs :

- `date_from`, `date_to` : jours locaux `AAAA-MM-JJ`, bornes incluses,
  obligatoires ; période de 3660 jours au plus ;
- `site` : identifiant de site, optionnel. Sans site, les passages de tous les
  sites s'additionnent : un aéronef passant près de deux sites compte deux fois.

Règles de calcul :

- fuseau `TIME_ZONE` (`Europe/Paris` par défaut) ; un passage est rattaché à son
  heure de début ;
- catégorie déduite de la classe ICAO de l'aéronef (`L2J`, `H1T`…) : `jet`,
  `turboprop`, `piston`, `helicopter`, `other` (autre descripteur valide :
  autogire, convertible, moteur électrique…) ou `unknown` (classe absente) ;
  si la classe manque mais que le code type est connu, elle est déduite des
  appareils du même type dans la base locale, quand au moins 95 % des classés
  concordent (un seul exemple suffit) ; les trajectoires suivent la même règle ;
- une heure est **collectée** si au moins une collecte `SUCCESS` ou `PARTIAL` a
  démarré pendant cette heure. Avec `site`, les heures antérieures à la
  création du site ne sont pas collectées. Une tranche sans heure collectée ne
  signifie pas « aucun avion » mais « pas de donnée » ;
- les agrégats sont calculés par heure locale : le jour du passage à l'heure
  d'hiver, les deux occurrences de 2 h sont fusionnées.

```http
GET /api/statistics/timeline/?granularity=day&date_from=2026-12-01&date_to=2026-12-03
```

`granularity` : `hour`, `day`, `week` (semaine ISO, du lundi au dimanche) ou
`month`. Au plus 1000 tranches (vue par heure : 41 jours), sinon `400`.
Toutes les tranches de la période sont renvoyées, y compris vides.

```json
{
  "granularity": "day",
  "timezone": "Europe/Paris",
  "categories": [{ "key": "jet", "label": "Jet" }, "…"],
  "buckets": [
    {
      "start": "2026-12-01T00:00:00+01:00",
      "total": 4,
      "counts": { "jet": 3, "unknown": 1 },
      "collected_hours": 9
    }
  ]
}
```

```http
GET /api/statistics/profile/?period=week&date_from=2026-11-01&date_to=2026-11-30
```

`period` :

- `day` : 24 créneaux (heure 0 à 23), moyenne **par heure** = passages ÷ heures
  collectées sur ce créneau ;
- `week` : 7 créneaux (1 = lundi), moyenne **par jour** = passages ÷ (heures
  collectées ÷ 24) ;
- `year` : 12 créneaux (mois), moyenne **par jour**, même calcul.

```json
{
  "period": "week",
  "unit": "per_day",
  "timezone": "Europe/Paris",
  "collected_hours": 312,
  "categories": ["…"],
  "slots": [
    {
      "slot": 2,
      "total": 4,
      "counts": { "jet": 4 },
      "collected_hours": 12,
      "average": 8.0,
      "averages": { "jet": 8.0 }
    }
  ]
}
```

```http
GET /api/statistics/heatmap/?date_from=2026-11-01&date_to=2026-11-30
```

Mêmes paramètres que les profils, sans `period`. La réponse contient toujours
168 créneaux (jour de semaine 1 = lundi, heure locale 0 à 23). `average` =
passages ÷ heures collectées du créneau ; `null` si le créneau n'a jamais été
collecté, `0` s'il l'a été sans passage.

```json
{
  "unit": "per_hour",
  "timezone": "Europe/Paris",
  "collected_hours": 312,
  "cells": [
    { "weekday": 2, "hour": 10, "total": 3, "collected_hours": 2, "average": 1.5 }
  ]
}
```

`average` vaut `null` (et `averages` `{}`) quand le créneau n'a aucune heure
collectée : la moyenne est indisponible, elle n'est pas nulle.
