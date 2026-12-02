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
| `GET` | `/api/system/status/` | État global : version, heure serveur, fuseau, contrôles PostgreSQL et Redis. |
| `GET` | `/api/system/opensky/` | Configuration OpenSky et dernier quota connu. Aucun secret n'est renvoyé. |
| `GET` | `/api/sites/` | Liste des sites non archivés. |
| `POST` | `/api/sites/` | Création d'un site. |
| `GET` | `/api/sites/{id}/` | Détail d'un site, y compris archivé. |
| `PATCH` | `/api/sites/{id}/` | Modification partielle. |
| `DELETE` | `/api/sites/{id}/` | Archivage logique. Réponse `204`. |
| `POST` | `/api/geocoding/search/` | Recherche explicite d'adresses. |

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
