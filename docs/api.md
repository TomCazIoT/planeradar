# API

Préfixe : `/api/`. Les réponses sont en JSON. Les listes sont paginées
(`page_size` jusqu'à 100, 25 par défaut).

## Endpoints disponibles

| Méthode | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health/` | Sonde de disponibilité : PostgreSQL et Redis. `200` si tout répond, `503` sinon. |
| `GET` | `/api/auth/session/` | État de la session et jeton CSRF; public. |
| `GET` | `/api/auth/csrf/` | Initialise un cookie et un jeton CSRF; public. |
| `POST` | `/api/auth/login/` | Ouvre une session Django; CSRF requis, limité à 10 tentatives par heure. Corps : `username`, `password`, `remember_me` (booléen optionnel, `false` par défaut). |
| `POST` | `/api/auth/logout/` | Ferme la session; authentification et CSRF requis. |
| `GET` | `/api/system/settings/` | Réglages, valeurs initiales, bornes, paramètres système en lecture seule, `can_edit`. |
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
| `POST` | `/api/geocoding/search/` | Recherche explicite d'adresses. |
| `GET` | `/api/sites/{id}/tracks/` | Trajectoires des passages d'un site sur une période (366 jours au plus). |
| `GET` | `/api/statistics/timeline/` | Passages par tranche (heure, jour, semaine, mois) et par catégorie d'aéronef. |
| `GET` | `/api/statistics/profile/` | Nombre moyen de passages par heure, jour de la semaine ou mois. |

Toutes les routes API, sauf `/api/health/` et les routes de session, CSRF et
connexion, exigent une session authentifiée. La connexion utilise les comptes
Django; créer le premier compte avec `python manage.py createsuperuser`.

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
  liste par défaut.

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

`configured` vaut `false` si `OPENSKY_CLIENT_ID` ou `OPENSKY_CLIENT_SECRET` est
vide ; dans ce cas aucune requête n'est émise. `quota` vaut `null` tant qu'aucune
requête OpenSky n'a été effectuée par le processus courant.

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

`average` vaut `null` (et `averages` `{}`) quand le créneau n'a aucune heure
collectée : la moyenne est indisponible, elle n'est pas nulle.

## Endpoints prévus

- `GET /api/sites/{id}/statistics/`, `GET /api/sites/{id}/passages/` ;
- `GET /api/passages/`, `GET /api/passages/{id}/`, `GET /api/passages/{id}/positions/` ;
- `GET /api/aircraft/`, `GET /api/aircraft/{icao24}/`,
  `GET /api/aircraft/{icao24}/passages/` ;
  les passages exposent `aircraft_manufacturer`, `aircraft_model`,
  `aircraft_type` (code OACI) et `aircraft_registration`, vides si inconnus ;
- `GET /api/system/collector/` (phase 4) : dernière exécution terminée, et
  `last_success_at` (fin ISO 8601 de la dernière collecte réussie, ou `null`).

Ils seront ajoutés aux phases 3 à 6, avec validation des filtres et erreurs
structurées.
