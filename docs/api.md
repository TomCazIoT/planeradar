# API

Préfixe : `/api/`. Les réponses sont en JSON. Les listes seront paginées
(page par défaut : 25 éléments) dès l'ajout des endpoints métier.

## Endpoints disponibles (phase 1)

| Méthode | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health/` | Sonde de disponibilité : PostgreSQL et Redis. `200` si tout répond, `503` sinon. |
| `GET` | `/api/system/status/` | État global : version, heure serveur, fuseau, contrôles PostgreSQL et Redis. |

Exemple de réponse de `/api/system/status/` :

```json
{
  "status": "ok",
  "version": "0.1.0",
  "server_time": "2026-11-25T13:17:01.419753+00:00",
  "timezone": "Europe/Paris",
  "checks": {
    "database": "ok",
    "cache": "ok"
  }
}
```

En cas d'échec, `status` vaut `degraded` et le code HTTP est `503`.

## Endpoints prévus

Les contrats détaillés figurent dans le cahier des charges, section 8 :

- `GET/POST /api/sites/`, `GET/PATCH/DELETE /api/sites/{id}/` ;
- `GET /api/sites/{id}/statistics/`, `GET /api/sites/{id}/passages/` ;
- `GET /api/passages/`, `GET /api/passages/{id}/`, `GET /api/passages/{id}/positions/` ;
- `GET /api/aircraft/`, `GET /api/aircraft/{icao24}/`,
  `GET /api/aircraft/{icao24}/passages/` ;
- `GET /api/system/collector/`, `GET /api/system/opensky/`.

Ils seront ajoutés aux phases 2 à 6, avec validation des filtres et erreurs
structurées.
