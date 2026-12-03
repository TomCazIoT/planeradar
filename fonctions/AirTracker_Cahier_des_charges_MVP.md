# AirTracker --- Cahier des charges fonctionnel et technique

**Version :** 1.0\
**Date :** 25 novembre 2026\
**Statut :** Document de référence pour la conception et le
développement du MVP\
**Nom du projet :** AirTracker

------------------------------------------------------------------------

## 1. Présentation du projet

### 1.1 Objectif

AirTracker est une application web auto-hébergée permettant de
surveiller les aéronefs qui passent à proximité de plusieurs lieux
géographiques configurés par l'utilisateur.

L'utilisateur peut créer plusieurs sites de surveillance en renseignant
une adresse. Pour chaque site, il définit un rayon de surveillance (1
000 mètres par défaut, configurable).

L'application récupère périodiquement les positions des aéronefs depuis
OpenSky Network, détecte les entrées et sorties dans les zones
surveillées, puis conserve un historique des passages et des positions
utiles à la reconstitution des trajectoires.

Les informations sont consultables dans une interface web comprenant
notamment une carte, un journal des passages et des informations
détaillées sur les aéronefs.

L'application doit pouvoir fonctionner en autonomie sur un Raspberry Pi,
sur le réseau local.

### 1.2 Objectifs du MVP

Le MVP doit permettre de :

-   gérer plusieurs sites de surveillance ;
-   géocoder une adresse et associer des coordonnées géographiques au
    site ;
-   configurer le rayon de surveillance de chaque site ;
-   récupérer les états des aéronefs depuis OpenSky ;
-   mutualiser les collectes lorsque plusieurs sites sont
    géographiquement proches ;
-   détecter les entrées et sorties des aéronefs dans les zones ;
-   enregistrer les événements de passage et les positions associées ;
-   afficher les sites, les avions et les trajectoires sur une carte ;
-   consulter et filtrer l'historique des passages ;
-   surveiller l'état du collecteur et les erreurs de collecte ;
-   déployer l'ensemble avec Docker Compose sur un Raspberry Pi.

### 1.3 Principes directeurs

-   **Local-first :** l'application et sa base de données sont hébergées
    localement.
-   **Collecte mutualisée :** un seul système de collecte alimente tous
    les sites.
-   **Historisation ciblée :** ne pas conserver durablement toutes les
    positions reçues d'OpenSky ; conserver les positions associées aux
    passages détectés.
-   **Séparation des responsabilités :** le collecteur, le moteur de
    détection, l'API et l'interface doivent être indépendants.
-   **Évolutivité :** l'architecture doit permettre d'ajouter
    ultérieurement d'autres sources, des notifications, des statistiques
    avancées et des prévisions statistiques.
-   **Traçabilité :** les erreurs, indisponibilités et limites de
    couverture doivent être visibles.

------------------------------------------------------------------------

## 2. Périmètre fonctionnel

### 2.1 Gestion des sites

L'application doit permettre de créer et gérer plusieurs sites de
surveillance.

Chaque site comporte au minimum :

  Champ                  Description
  ---------------------- --------------------------------------------
  Identifiant            Identifiant unique
  Nom                    Nom libre donné au site
  Adresse                Adresse saisie par l'utilisateur
  Latitude               Latitude géographique
  Longitude              Longitude géographique
  Rayon                  Rayon de surveillance en mètres
  Actif                  Indique si le site participe à la collecte
  Date de création       Date de création du site
  Date de modification   Dernière modification

Exemples de sites :

  Nom                    Rayon État
  ------------------ --------- ---------
  Domicile             1 000 m Actif
  Bureau               1 500 m Actif
  Maison familiale     2 000 m Inactif

Fonctionnalités attendues :

-   créer un site à partir d'une adresse ;
-   géocoder l'adresse pour obtenir latitude et longitude ;
-   permettre de vérifier et, si nécessaire, ajuster le positionnement
    sur une carte ;
-   modifier le nom, l'adresse et le rayon ;
-   activer ou désactiver un site ;
-   supprimer un site ;
-   afficher tous les sites sur une carte ;
-   afficher le cercle correspondant au rayon de chaque site.

La suppression d'un site ne doit pas entraîner automatiquement la
suppression de son historique. Le comportement de suppression ou
d'archivage devra être défini explicitement ; le choix recommandé est
l'archivage logique afin de préserver les événements historiques.

Décision : l'archivage reste le retrait normal d'un site et conserve son
historique. Une suppression définitive, réservée aux administrateurs et
confirmée explicitement, efface le site **et** son historique.

### 2.2 Paramètres de surveillance

Paramètres globaux initiaux :

  ------------------------------------------------------------------------
  Paramètre                        Valeur par défaut Description
  --------------------- ---------------------------- ---------------------
  Intervalle de                          60 secondes Fréquence cible des
  collecte                                           interrogations
                                                     OpenSky

  Rayon par défaut                      1 000 mètres Rayon appliqué aux
                                                     nouveaux sites

  Fuseau horaire                        Europe/Paris Fuseau utilisé pour
                                                     l'affichage

  Rétention des                             90 jours Durée indicative de
  positions                                          conservation des
                                                     positions de passage

  Source                             OpenSky Network Source aéronautique
                                                     du MVP
  ------------------------------------------------------------------------

L'intervalle doit être configurable. La fréquence réelle devra tenir
compte des quotas OpenSky, des superficies interrogées, du nombre de
zones géographiques et de la fraîcheur des données disponibles.

### 2.3 Surveillance des aéronefs

L'application doit :

-   récupérer les états des aéronefs visibles dans les zones
    géographiques surveillées ;
-   normaliser les données reçues ;
-   identifier les aéronefs par leur identifiant ICAO24 ;
-   comparer les positions aux sites actifs ;
-   détecter les entrées et sorties des rayons ;
-   créer un événement de passage par couple site/aéronef ;
-   enregistrer les positions utiles pendant le passage ;
-   clôturer le passage lorsque l'aéronef quitte la zone ;
-   gérer les pertes de données et les positions trop anciennes sans
    créer de faux passages.

Un même aéronef peut générer plusieurs passages sur un même site et des
passages indépendants sur plusieurs sites.

### 2.4 Journal des passages

Le journal doit afficher les passages enregistrés, avec au minimum :

-   site surveillé ;
-   date et heure d'entrée ;
-   date et heure de sortie ;
-   indicatif de vol, s'il est disponible ;
-   identifiant ICAO24 ;
-   durée du passage ;
-   altitude minimale et maximale ;
-   vitesse moyenne ;
-   distance minimale au centre du site ;
-   état du passage.

Filtres attendus :

-   site ;
-   période ;
-   identifiant ICAO24 ;
-   indicatif de vol ;
-   altitude ;
-   durée ;
-   état du passage.

Un clic sur un passage ouvre sa fiche détaillée.

### 2.5 Fiche détaillée d'un passage

La fiche doit présenter :

-   les informations du site ;
-   les informations disponibles sur l'aéronef ;
-   les heures d'entrée et de sortie ;
-   la durée calculée ;
-   la distance minimale ;
-   les statistiques d'altitude et de vitesse ;
-   le cap à l'entrée et à la sortie, si disponible ;
-   la trajectoire reconstituée à partir des positions enregistrées ;
-   l'indication des données interpolées ou estimées.

Les informations de type constructeur, modèle, immatriculation ou
compagnie sont facultatives : elles ne doivent pas être inventées
lorsque la source ne les fournit pas.

### 2.6 Cartographie

L'interface cartographique doit utiliser Leaflet et un fond de carte
compatible, par exemple OpenStreetMap dans le respect de ses conditions
d'utilisation.

Fonctionnalités :

-   afficher les sites de surveillance ;
-   centrer la carte sur un site sélectionné ;
-   afficher le cercle de surveillance ;
-   afficher les aéronefs détectés dans la zone ;
-   représenter leur cap lorsque cette information est disponible ;
-   afficher les trajectoires des passages ;
-   permettre de sélectionner un avion ou un passage ;
-   afficher les détails associés ;
-   consulter une trajectoire historique.

La carte doit distinguer visuellement les passages en cours des passages
clôturés.

### 2.7 Tableau de bord

Le tableau de bord doit présenter une synthèse :

-   nombre de sites actifs ;
-   nombre de passages du jour ;
-   nombre de passages en cours ;
-   derniers passages détectés ;
-   état du collecteur ;
-   date de dernière collecte réussie ;
-   éventuelles erreurs ou limitations de collecte.

### 2.8 Statistiques de base

Les statistiques P1 du MVP peuvent inclure :

-   nombre de passages par jour ;
-   nombre de passages par site ;
-   répartition horaire ;
-   altitude moyenne ;
-   durée moyenne ;
-   aéronefs les plus fréquemment observés.

Les statistiques avancées et les prévisions sont hors périmètre initial.

------------------------------------------------------------------------

## 3. Fonctionnalités hors périmètre du MVP

Les fonctionnalités suivantes sont prévues comme évolutions possibles,
mais ne doivent pas retarder la livraison du MVP :

-   calendrier prévisionnel des vols ;
-   prévisions statistiques avancées ;
-   prédiction de trajectoires futures ;
-   intelligence artificielle pour classifier ou analyser les
    trajectoires ;
-   notifications par e-mail, Telegram ou autre canal ;
-   récepteur ADS-B local RTL-SDR ;
-   intégration d'autres fournisseurs de données ;
-   enrichissement aéronautique avancé ;
-   gestion multi-utilisateurs et permissions complexes (décision
    ultérieure : deux types de compte, administrateur et utilisateur, avec
    des données communes) ;
-   application mobile native ;
-   export avancé et rapports personnalisés.

Le calendrier pourra être ajouté ultérieurement sous la forme d'un
calendrier historique et d'une visualisation des tendances statistiques.
Il ne faut pas présenter ces estimations comme des horaires réels de
vols : OpenSky ne fournit pas à lui seul un calendrier prévisionnel des
survols d'une adresse.

------------------------------------------------------------------------

## 4. Architecture technique cible

### 4.1 Technologies retenues

  -----------------------------------------------------------------------
  Couche                  Technologie             Responsabilité
  ----------------------- ----------------------- -----------------------
  Frontend                React + TypeScript      Interface web

  Cartographie            Leaflet                 Carte et trajectoires

  Backend                 Python + Django REST    API et logique
                          Framework               applicative

  Collecteur              Python                  Interrogation OpenSky

  Traitement asynchrone   Celery                  Exécution des
                                                  traitements

  Planification           Celery Beat ou          Déclenchement
                          scheduler équivalent    périodique

  Broker/cache            Redis                   File de tâches et état
                                                  temporaire

  Base de données         PostgreSQL + PostGIS    Données métier et
                                                  géographiques

  Reverse proxy           Nginx                   Point d'entrée HTTP

  Conteneurisation        Docker Compose          Déploiement
  -----------------------------------------------------------------------

Les versions des dépendances devront être fixées dans les fichiers de
dépendances et les images Docker. Les images utilisées devront être
compatibles avec l'architecture matérielle du Raspberry Pi (ARM64).

### 4.2 Services Docker

  Service       Responsabilité
  ------------- ----------------------------------------------
  `nginx`       Reverse proxy et exposition de l'application
  `frontend`    Application React compilée
  `backend`     API Django
  `collector`   Collecte périodique auprès d'OpenSky
  `worker`      Exécution des traitements et détection
  `scheduler`   Planification des tâches
  `db`          PostgreSQL avec PostGIS
  `redis`       Broker Celery et cache temporaire

Le collecteur ne doit pas dépendre de la présence d'un utilisateur sur
l'interface. Il doit fonctionner en arrière-plan de manière autonome.

Le backend web ne doit pas exécuter directement les interrogations
périodiques OpenSky dans le processus de requête HTTP.

### 4.3 Architecture logique

Flux principal :

1.  Le scheduler déclenche une collecte.
2.  Le collecteur charge les sites actifs.
3.  Le collecteur construit des zones géographiques de recherche.
4.  Le collecteur interroge OpenSky.
5.  Les réponses sont normalisées.
6.  Les aéronefs reçus sont dédupliqués.
7.  Le moteur de détection compare les positions aux sites concernés.
8.  Les passages sont créés, enrichis ou clôturés.
9.  Les positions utiles sont enregistrées en base.
10. Le frontend consulte les données par l'intermédiaire de l'API
    Django.

### 4.4 Séparation du moteur métier

Le moteur de détection doit être un module Python indépendant des vues
et des serializers Django autant que possible.

Il doit pouvoir être testé avec des données simulées, sans accès réseau
et sans démarrer l'interface.

Les responsabilités doivent être séparées :

-   client OpenSky ;
-   normalisation des données ;
-   calcul géographique ;
-   sélection des sites candidats ;
-   machine à états de détection ;
-   gestion des trajectoires ;
-   persistance des événements.

------------------------------------------------------------------------

## 5. Intégration OpenSky Network

### 5.1 Source

Source du MVP : OpenSky Network.

Documentation de référence :

-   Site : https://opensky-network.org/
-   Documentation API : https://openskynetwork.github.io/opensky-api/
-   REST API : https://openskynetwork.github.io/opensky-api/rest.html

Endpoint principal :

``` http
GET https://opensky-network.org/api/states/all
```

L'API permet notamment de limiter la recherche à une boîte géographique
à l'aide des paramètres :

-   `lamin` : latitude minimale ;
-   `lamax` : latitude maximale ;
-   `lomin` : longitude minimale ;
-   `lomax` : longitude maximale.

OpenSky ne fournit pas directement une recherche circulaire de rayon
donné. La sélection précise dans le cercle est effectuée par AirTracker.

### 5.2 Données normalisées

Le collecteur doit convertir les réponses OpenSky en objets internes
homogènes.

Structure indicative :

``` python
AircraftState:
    icao24
    callsign
    latitude
    longitude
    altitude_baro
    altitude_geo
    velocity
    heading
    vertical_rate
    on_ground
    last_contact
    position_time
```

Les champs peuvent être absents ou nuls. Le code doit gérer
explicitement ces situations.

L'identifiant `icao24` est l'identifiant technique de référence de
l'aéronef. Le callsign est facultatif et ne doit pas être utilisé comme
clé unique.

### 5.3 Authentification et quotas

L'authentification OpenSky doit être implémentée conformément à la
documentation officielle en vigueur, en utilisant les mécanismes
d'authentification pris en charge par le compte.

Les identifiants doivent être stockés dans des variables d'environnement
ou un mécanisme de secrets, jamais dans le code source.

Le système doit :

-   respecter les quotas applicables au compte ;
-   lire et exploiter les informations de quota fournies par l'API
    lorsqu'elles sont disponibles ;
-   gérer les réponses HTTP 429 ;
-   appliquer un délai d'attente progressif en cas d'erreur ;
-   enregistrer les erreurs et les dates de collecte ;
-   ne pas multiplier les requêtes inutilement ;
-   permettre de modifier l'intervalle de collecte.

L'intervalle initial visé est de 60 secondes. Un intervalle de 30
secondes pourra être testé ultérieurement, après vérification des quotas
et de la qualité des données.

**Important :** les quotas, tarifs, modalités d'authentification et
conditions d'utilisation OpenSky peuvent évoluer. Ils doivent être
vérifiés dans la documentation officielle au moment de l'implémentation.
Ne pas coder en dur des quotas supposés.

### 5.4 Mutualisation géographique

Le collecteur ne doit pas effectuer une requête indépendante pour chaque
site sans chercher à mutualiser.

Algorithme attendu :

1.  Charger les sites actifs.
2.  Calculer une bounding box autour de chaque site, en tenant compte du
    rayon.
3.  Regrouper les bounding boxes proches ou qui se chevauchent lorsque
    cela réduit le coût de collecte.
4.  Interroger chaque zone regroupée.
5.  Dédupliquer les aéronefs par ICAO24 et horodatage de position.
6.  Distribuer les positions aux sites candidats.
7.  Effectuer le filtrage circulaire précis dans le moteur de détection.

Les sites très éloignés doivent rester dans des groupes distincts. Il ne
faut pas créer une immense bounding box couvrant des zones sans rapport,
car cela augmente le volume de données et peut dégrader l'efficacité de
la collecte.

Le regroupement doit prendre en compte les limites de taille des zones
et les quotas OpenSky.

### 5.5 Résilience

Le collecteur doit gérer :

-   indisponibilité réseau ;
-   timeout ;
-   erreurs HTTP ;
-   réponse vide ;
-   données incomplètes ;
-   quota épuisé ;
-   authentification invalide ;
-   données trop anciennes.

Une collecte échouée ne doit jamais être interprétée comme une absence
d'avion ni provoquer la clôture artificielle de passages.

------------------------------------------------------------------------

## 6. Moteur de détection des passages

### 6.1 Principe

Le moteur traite chaque position d'aéronef et détermine si elle concerne
un ou plusieurs sites actifs.

La distance utilisée pour le rayon est la distance horizontale entre les
coordonnées du site et celles de l'aéronef. L'altitude est conservée
séparément.

### 6.2 Calcul de distance

Utiliser la formule de Haversine ou les fonctions géographiques PostGIS
adaptées.

Exemple Python :

``` python
from math import radians, sin, cos, sqrt, atan2

def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371000

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    return 2 * earth_radius * atan2(
        sqrt(a),
        sqrt(1 - a)
    )
```

Pour les recherches en base, utiliser les capacités spatiales de PostGIS
et un index spatial. Le moteur doit éviter de calculer la distance avec
tous les sites si une présélection géographique est possible.

### 6.3 Machine à états

Chaque couple `site + aircraft` possède un état de détection
indépendant.

États recommandés :

-   `OUTSIDE` : aéronef hors du rayon ;
-   `INSIDE` : passage en cours ;
-   `UNKNOWN` : état indéterminé, par exemple données trop anciennes ou
    discontinuité de collecte.

Lorsqu'un aéronef entre dans la zone, créer un passage avec le statut
`OPEN`.

Lorsqu'il sort de la zone, clôturer le passage avec le statut `CLOSED`.

En cas de perte de données ou de disparition de l'aéronef sans position
de sortie fiable, ne pas inventer une heure de sortie. Le passage peut
être marqué `INTERRUPTED` ou clôturé avec une indication explicite de
sortie estimée, selon la règle métier retenue.

### 6.4 Hystérésis

Pour éviter les ouvertures et clôtures répétées à proximité de la limite
du cercle, utiliser deux seuils :

-   seuil d'entrée : rayon configuré ;
-   seuil de sortie : rayon configuré augmenté d'une tolérance.

Exemple pour un rayon de 1 000 m :

-   entrée à 1 000 m ou moins ;
-   sortie au-delà de 1 100 m.

La tolérance doit être configurable ou définie comme un paramètre
technique documenté.

### 6.5 Positions entre deux collectes

Un aéronef peut entrer et sortir du rayon entre deux observations.

Le moteur doit donc :

-   conserver temporairement la dernière position exploitable de chaque
    aéronef ;
-   comparer les positions successives ;
-   analyser le segment reliant les deux positions ;
-   détecter si ce segment traverse le cercle ;
-   interpoler une heure d'entrée ou de sortie lorsque cela est
    géométriquement et temporellement justifié ;
-   marquer les heures interpolées comme estimées.

Ne jamais présenter une heure interpolée comme une mesure exacte.

Si les positions sont trop éloignées dans le temps, la transition doit
être considérée comme incertaine. Une règle de durée maximale entre
observations doit être définie et testée.

### 6.6 Gestion des doublons et concurrence

Le traitement doit être idempotent : traiter deux fois la même position
ne doit pas créer deux passages ou deux positions identiques.

Prévoir :

-   une contrainte garantissant au plus un passage ouvert pour un couple
    site/aéronef ;
-   des transactions lors de la création ou clôture d'un passage ;
-   une clé d'idempotence ou une règle de déduplication des positions ;
-   une gestion des traitements concurrents ;
-   des tests de redémarrage du worker.

### 6.7 Statistiques du passage

Pendant le passage, calculer ou mettre à jour :

-   heure d'entrée ;
-   heure de sortie ;
-   durée ;
-   distance minimale au centre ;
-   altitude minimale ;
-   altitude maximale ;
-   vitesse moyenne ;
-   cap à l'entrée ;
-   cap à la sortie ;
-   nombre de positions reçues.

Les statistiques doivent tenir compte des valeurs absentes et des
unités.

------------------------------------------------------------------------

## 7. Modèle de données

Le modèle métier minimal comporte les entités suivantes.

### 7.1 Site

Champs recommandés :

-   `id`
-   `name`
-   `address`
-   `location` : point géographique PostGIS, SRID 4326
-   `radius_m`
-   `is_active`
-   `created_at`
-   `updated_at`
-   `archived_at` facultatif

### 7.2 Aircraft

Champs recommandés :

-   `id`
-   `icao24` : unique
-   `callsign` : facultatif, dernière valeur connue ou valeur liée au
    passage selon la conception retenue
-   `registration` : facultatif
-   `aircraft_type` : facultatif
-   `created_at`
-   `updated_at`

Ne pas supposer que toutes les données d'identification sont disponibles
dans OpenSky.

### 7.3 Passage

Champs recommandés :

-   `id`
-   `site_id`
-   `aircraft_id`
-   `started_at`
-   `ended_at` nullable
-   `status` : `OPEN`, `CLOSED`, `INTERRUPTED`
-   `entry_time_estimated`
-   `exit_time_estimated`
-   `min_distance_m`
-   `min_altitude_m`
-   `max_altitude_m`
-   `avg_velocity_mps`
-   `entry_heading`
-   `exit_heading`
-   `position_count`
-   `created_at`
-   `updated_at`

Un passage appartient à un site et à un aéronef. Un aéronef peut avoir
plusieurs passages sur plusieurs sites.

### 7.4 Position

Champs recommandés :

-   `id`
-   `passage_id`
-   `position` : point géographique PostGIS, SRID 4326
-   `observed_at`
-   `altitude_baro_m`
-   `altitude_geo_m`
-   `velocity_mps`
-   `heading_deg`
-   `vertical_rate_mps`
-   `source_timestamp`
-   `is_interpolated`

Ne conserver que les positions utiles aux passages, selon les règles de
détection. Une position interpolée doit être identifiable comme telle.

### 7.5 CollectionRun

Permet de suivre l'exécution des collectes :

-   `id`
-   `started_at`
-   `ended_at`
-   `status`
-   `zones_requested`
-   `aircraft_received`
-   `error_code`
-   `error_message`
-   `quota_remaining` nullable
-   `created_at`

### 7.6 AircraftLastState

État temporaire utilisé pour comparer les observations successives :

-   `icao24` : clé unique ;
-   `last_position` ;
-   `last_seen` ;
-   `last_position_time` ;
-   `state_json` ou champs normalisés utiles ;
-   `updated_at`.

Cette table ou ce cache ne constitue pas un historique durable. Les
données doivent être purgées après une durée adaptée.

### 7.7 Index et contraintes

Prévoir :

-   index unique sur `Aircraft.icao24` ;
-   index spatial GiST sur `Site.location` ;
-   index spatial GiST sur `Position.position` ;
-   index sur `Passage.site_id` ;
-   index sur `Passage.aircraft_id` ;
-   index sur `Passage.started_at` ;
-   index sur `Position.passage_id` et `Position.observed_at` ;
-   contrainte ou mécanisme garantissant un seul passage ouvert par site
    et aéronef.

Les migrations doivent être versionnées et exécutées au démarrage ou
lors d'une étape explicite de déploiement.

------------------------------------------------------------------------

## 8. API REST

Préfixe : `/api/`

### 8.1 Sites

  Méthode   Endpoint                        Description
  --------- ------------------------------- --------------------------
  GET       `/api/sites/`                   Liste des sites
  POST      `/api/sites/`                   Création d'un site
  GET       `/api/sites/{id}/`              Détail d'un site
  PATCH     `/api/sites/{id}/`              Modification
  DELETE    `/api/sites/{id}/`              Suppression ou archivage
  GET       `/api/sites/{id}/statistics/`   Statistiques du site
  GET       `/api/sites/{id}/passages/`     Passages du site

Exemple de création :

``` json
{
  "name": "Domicile",
  "address": "Adresse renseignée par l'utilisateur",
  "latitude": 44.806,
  "longitude": -0.590,
  "radius_m": 1000,
  "is_active": true
}
```

Les coordonnées ci-dessus sont illustratives et ne correspondent pas à
une adresse réelle à utiliser par défaut.

### 8.2 Passages

  Méthode   Endpoint                          Description
  --------- --------------------------------- --------------------------
  GET       `/api/passages/`                  Liste des passages
  GET       `/api/passages/{id}/`             Détail d'un passage
  GET       `/api/passages/{id}/positions/`   Positions et trajectoire

Filtres :

-   `site`
-   `date_from`
-   `date_to`
-   `icao24`
-   `callsign`
-   `min_altitude`
-   `max_altitude`
-   `status`
-   `min_duration`

Exemple :

``` http
GET /api/passages/?site=1&date_from=2026-11-25&date_to=2026-11-26
```

### 8.3 Aéronefs

  Méthode   Endpoint                             Description
  --------- ------------------------------------ -------------------------
  GET       `/api/aircraft/`                     Liste des aéronefs
  GET       `/api/aircraft/{icao24}/`            Détail d'un aéronef
  GET       `/api/aircraft/{icao24}/passages/`   Historique des passages

### 8.4 Système

  Méthode   Endpoint                   Description
  --------- -------------------------- ------------------------------------
  GET       `/api/system/status/`      État global
  GET       `/api/system/collector/`   État du collecteur
  GET       `/api/system/opensky/`     État OpenSky et quotas disponibles

Les endpoints doivent renvoyer des erreurs structurées, des codes HTTP
cohérents et des réponses paginées pour les listes potentiellement
volumineuses.

------------------------------------------------------------------------

## 9. Interface utilisateur

### 9.1 Navigation

Prévoir un menu principal :

-   Tableau de bord ;
-   Sites ;
-   Journal des passages ;
-   Configuration.

### 9.2 Tableau de bord

Afficher :

-   nombre de sites actifs ;
-   nombre de passages aujourd'hui ;
-   nombre de passages en cours ;
-   derniers passages ;
-   état du collecteur ;
-   dernière collecte réussie ;
-   alertes techniques.

### 9.3 Gestion des sites

Permettre :

-   la création d'un site ;
-   la saisie d'une adresse ;
-   la validation de la géolocalisation ;
-   l'ajustement éventuel du marqueur ;
-   la modification du rayon ;
-   l'activation/désactivation ;
-   l'archivage.

### 9.4 Carte de surveillance

Afficher :

-   le site sélectionné ;
-   son cercle de surveillance ;
-   les aéronefs détectés ;
-   les caps disponibles ;
-   les trajectoires ;
-   les détails d'un aéronef ou d'un passage.

Un rafraîchissement périodique de 15 à 30 secondes est suffisant pour le
MVP. Les données doivent afficher leur heure d'observation afin que
l'utilisateur distingue une position récente d'une position ancienne.

### 9.5 Journal

Afficher les passages sous forme de tableau triable et filtrable.

Un clic ouvre la fiche détaillée avec la trajectoire.

### 9.6 Design et ergonomie

-   Interface responsive, utilisable sur ordinateur, tablette et mobile.
-   Affichage clair des unités : mètres, kilomètres, mètres par seconde
    ou km/h.
-   Dates affichées dans le fuseau Europe/Paris.
-   Distinction claire entre données mesurées, interpolées et
    indisponibles.
-   Indication de l'état de fraîcheur des données.

------------------------------------------------------------------------

## 10. Géocodage et cartographie

### 10.1 Géocodage

Le MVP doit convertir une adresse en coordonnées.

Le fournisseur de géocodage devra être choisi explicitement et ses
conditions d'utilisation vérifiées. Il faut éviter de dépendre
implicitement d'un service public sans tenir compte de ses quotas et
règles d'utilisation.

L'adresse personnelle doit rester dans la base locale autant que
possible. Le géocodeur reçoit l'adresse uniquement au moment nécessaire
à la conversion.

### 10.2 Cartographie

Technologie : Leaflet.

Fond de carte possible : OpenStreetMap, sous réserve du respect de sa
politique d'utilisation des tuiles.

Ne pas considérer les serveurs publics de tuiles OpenStreetMap comme un
service garanti pour une utilisation intensive. Prévoir la possibilité
de changer de fournisseur de tuiles.

### 10.3 Géométrie

Les coordonnées sont stockées en WGS84 (SRID 4326).

Le rayon est exprimé en mètres.

Les calculs de distance doivent être effectués avec des fonctions
géographiques adaptées, et non avec une simple distance euclidienne sur
latitude/longitude.

------------------------------------------------------------------------

## 11. Rétention et stockage

### 11.1 Principe

Le choix du MVP est de conserver les passages et leurs positions utiles,
pas l'ensemble des positions OpenSky reçues.

### 11.2 Politique initiale

-   Passages : conservation durable, sous réserve de l'espace disque et
    des conditions d'utilisation des données.
-   Positions de passage : rétention initiale configurable, valeur
    proposée de 90 jours.
-   États temporaires des aéronefs : purge régulière.
-   Journaux techniques : rotation et rétention limitée.
-   Collectes : conservation des métadonnées de diagnostic selon une
    durée configurable.

La politique définitive doit être configurable et documentée.

### 11.3 Sauvegarde

Prévoir une sauvegarde régulière de PostgreSQL vers un support distinct
du disque principal.

Documenter :

-   commande de sauvegarde ;
-   emplacement des sauvegardes ;
-   durée de rétention ;
-   procédure de restauration ;
-   test périodique de restauration.

------------------------------------------------------------------------

## 12. Sécurité et confidentialité

-   L'application est accessible uniquement sur le réseau local pour le
    MVP.
-   PostgreSQL et Redis ne doivent pas être exposés directement au
    réseau utilisateur.
-   Les secrets OpenSky sont conservés dans des variables
    d'environnement ou un mécanisme de secrets.
-   Le fichier `.env` ne doit jamais être versionné.
-   Les endpoints d'administration doivent être protégés.
-   Les entrées utilisateur doivent être validées.
-   Les dépendances doivent être maintenues à jour.
-   Les sauvegardes doivent être protégées.
-   L'adresse du site est une donnée personnelle potentiellement
    sensible : elle doit rester locale autant que possible.
-   Seules les coordonnées nécessaires à la recherche aérienne sont
    transmises à OpenSky.
-   Les conditions d'utilisation et de redistribution des données
    OpenSky doivent être respectées.

------------------------------------------------------------------------

## 13. Observabilité et diagnostic

Le système doit permettre de comprendre rapidement pourquoi aucun
passage n'est détecté.

Informations à exposer :

-   date et heure de la dernière collecte ;
-   durée de la dernière collecte ;
-   nombre de zones interrogées ;
-   nombre d'aéronefs reçus ;
-   nombre de positions exploitables ;
-   nombre de passages créés ;
-   nombre de passages clôturés ;
-   état d'authentification ;
-   quota restant lorsque disponible ;
-   erreurs réseau et API ;
-   retard du scheduler ou du worker.

Les logs doivent être structurés et horodatés. Ne jamais y écrire les
secrets d'authentification.

Une absence de résultat ne doit pas être présentée comme une preuve
qu'aucun avion n'est passé : elle peut également provenir d'un manque de
couverture, d'une indisponibilité de l'API ou de données manquantes.

------------------------------------------------------------------------

## 14. Déploiement Raspberry Pi

### 14.1 Matériel recommandé

Configuration indicative :

-   Raspberry Pi 5 ;
-   4 Go de RAM minimum ;
-   SSD USB de 128 Go ou plus ;
-   refroidissement actif recommandé ;
-   connexion Ethernet de préférence.

Un Raspberry Pi 4 avec 4 Go peut convenir pour un nombre modéré de
sites, sous réserve de tests de charge.

### 14.2 Conteneurisation

Le projet doit être déployable avec Docker Compose.

Les services doivent disposer :

-   de volumes persistants pour PostgreSQL ;
-   de healthchecks ;
-   de politiques de redémarrage adaptées ;
-   de réseaux Docker séparant les services internes et le point
    d'entrée ;
-   de limites de ressources raisonnables ;
-   de logs exploitables.

### 14.3 Variables d'environnement

Exemple de configuration :

``` dotenv
# Application
DEBUG=False
TIME_ZONE=Europe/Paris
SECRET_KEY=

# OpenSky
OPENSKY_CLIENT_ID=
OPENSKY_CLIENT_SECRET=

# Collecte
COLLECTION_INTERVAL=60
DEFAULT_RADIUS=1000

# Historisation
POSITION_RETENTION_DAYS=90

# PostgreSQL
POSTGRES_DB=airtracker
POSTGRES_USER=airtracker
POSTGRES_PASSWORD=
POSTGRES_HOST=db
POSTGRES_PORT=5432
```

Les variables réellement nécessaires dépendront de la méthode
d'authentification OpenSky retenue. Les valeurs sensibles doivent être
générées et renseignées par l'administrateur.

### 14.4 Exploitation

Documenter :

-   installation initiale ;
-   configuration ;
-   lancement ;
-   arrêt ;
-   mise à jour ;
-   migrations ;
-   sauvegarde ;
-   restauration ;
-   consultation des logs ;
-   diagnostic du collecteur.

------------------------------------------------------------------------

## 15. Tests et critères d'acceptation

Le MVP est accepté lorsque les scénarios suivants sont validés.

  -------------------------------------------------------------------------
  ID                      Scénario                  Résultat attendu
  ----------------------- ------------------------- -----------------------
  T01                     Créer un site avec une    Le site est géolocalisé
                          adresse                   et enregistré

  T02                     Modifier le rayon         Le cercle
                                                    cartographique est mis
                                                    à jour

  T03                     Désactiver un site        Le site n'est plus pris
                                                    en compte dans la
                                                    détection

  T04                     Deux sites proches        Les zones de collecte
                                                    peuvent être
                                                    mutualisées

  T05                     Deux sites éloignés       Des collectes
                                                    géographiques
                                                    distinctes sont
                                                    utilisées

  T06                     Avion entrant dans une    Un passage est créé
                          zone                      

  T07                     Avion restant dans la     Le même passage est
                          zone                      enrichi, sans doublon

  T08                     Avion sortant de la zone  Le passage est clôturé

  T09                     Avion passant sur deux    Deux événements
                          sites                     indépendants sont créés

  T10                     Avion effectuant          Plusieurs événements
                          plusieurs passages        sont créés

  T11                     Position dupliquée        Aucun doublon métier
                                                    n'est créé

  T12                     Position trop ancienne    Aucune transition non
                                                    justifiée n'est
                                                    produite

  T13                     Indisponibilité OpenSky   Aucun faux passage ou
                                                    fausse sortie n'est
                                                    créé

  T14                     Quota dépassé             Le collecteur applique
                                                    une attente et signale
                                                    l'état

  T15                     Redémarrage des           Les données historiques
                          conteneurs                sont conservées

  T16                     Consultation d'un passage La trajectoire
                                                    enregistrée est
                                                    affichée

  T17                     Purge des positions       Les données respectant
                          anciennes                 la rétention sont
                                                    supprimées

  T18                     Sauvegarde/restauration   La base peut être
                                                    restaurée
  -------------------------------------------------------------------------

### 15.1 Tests unitaires obligatoires

-   calcul Haversine ;
-   conversion des unités ;
-   construction des bounding boxes ;
-   regroupement des zones ;
-   détection d'entrée ;
-   détection de sortie ;
-   hystérésis ;
-   interpolation ;
-   gestion des données manquantes ;
-   transitions `OUTSIDE`, `INSIDE`, `UNKNOWN` ;
-   idempotence ;
-   concurrence entre tâches.

### 15.2 Tests d'intégration

-   client OpenSky avec réponses simulées ;
-   collecteur et moteur de détection ;
-   persistance d'un passage ;
-   API des sites ;
-   API du journal ;
-   affichage des trajectoires ;
-   redémarrage des services ;
-   sauvegarde et restauration.

Les tests automatisés ne doivent pas dépendre de l'API réelle OpenSky.
Prévoir des fixtures représentatives et un mode de simulation.

------------------------------------------------------------------------

## 16. Backlog et ordre de développement

### Phase 1 --- Socle technique

-   créer le dépôt et l'arborescence ;
-   préparer Docker Compose ;
-   configurer Django et React ;
-   intégrer PostgreSQL/PostGIS ;
-   configurer Nginx ;
-   mettre en place les tests et le linting ;
-   documenter le lancement local.

**Livrable :** application vide démarrant correctement avec tous ses
services.

### Phase 2 --- Gestion des sites

-   créer le modèle Site ;
-   créer les migrations ;
-   développer l'API CRUD ;
-   intégrer le géocodage ;
-   développer l'écran de gestion des sites ;
-   afficher les sites et leurs rayons sur la carte.

**Livrable :** plusieurs sites configurables et persistants.

### Phase 3 --- Client OpenSky

-   étudier la méthode d'authentification officielle ;
-   développer le client HTTP ;
-   gérer les quotas et erreurs ;
-   normaliser les états d'aéronefs ;
-   créer les tests avec réponses simulées.

**Livrable :** récupération et normalisation des données aériennes.

### Phase 4 --- Collecteur mutualisé

-   charger les sites actifs ;
-   calculer les bounding boxes ;
-   regrouper les zones ;
-   interroger OpenSky ;
-   dédupliquer les aéronefs ;
-   suivre les exécutions de collecte.

**Livrable :** collecte périodique mutualisée.

### Phase 5 --- Moteur de détection

-   développer le calcul géographique ;
-   implémenter la machine à états ;
-   gérer l'hystérésis ;
-   gérer les positions successives ;
-   détecter les intersections avec le cercle ;
-   créer et clôturer les passages ;
-   enregistrer les positions utiles ;
-   assurer l'idempotence et la gestion de concurrence.

**Livrable :** passages détectés et historisés de façon fiable.

### Phase 6 --- Interface de consultation

-   tableau de bord ;
-   journal des passages ;
-   filtres ;
-   fiche détaillée ;
-   carte de surveillance ;
-   trajectoires historiques.

**Livrable :** interface fonctionnelle de consultation.

### Phase 7 --- Stabilisation et Raspberry Pi

-   tests d'intégration ;
-   tests de charge raisonnables ;
-   optimisation des requêtes ;
-   gestion des erreurs ;
-   sauvegarde/restauration ;
-   déploiement ARM64 ;
-   documentation d'exploitation.

**Livrable :** MVP exploitable en autonomie sur Raspberry Pi.

------------------------------------------------------------------------

## 17. Priorisation

### P0 --- Indispensable

-   gestion multi-sites ;
-   géocodage ;
-   rayon configurable ;
-   client OpenSky ;
-   collecte mutualisée ;
-   moteur de détection ;
-   historisation des passages ;
-   positions associées ;
-   carte ;
-   journal ;
-   Docker Compose ;
-   tests du moteur métier.

### P1 --- Important

-   fiche détaillée aéronef ;
-   statistiques de base ;
-   état du collecteur ;
-   suivi des quotas ;
-   amélioration de l'interpolation ;
-   sauvegarde automatisée ;
-   configuration avancée de la rétention.

### P2 --- Évolutions

-   calendrier historique ;
-   prévisions statistiques ;
-   notifications ;
-   récepteur ADS-B local ;
-   autres sources aéronautiques ;
-   enrichissement des informations avion ;
-   exports et rapports.

------------------------------------------------------------------------

## 18. Risques et points de vigilance

### 18.1 Couverture aérienne

OpenSky ne garantit pas que tous les aéronefs seront visibles. La
couverture dépend des récepteurs et des données reçues.

L'interface doit indiquer la fraîcheur des données et l'état du service.

### 18.2 Fréquence des observations

Une collecte toutes les 60 secondes ne garantit pas une position toutes
les 60 secondes pour chaque avion. Les données peuvent être plus
anciennes ou absentes.

Le moteur doit tenir compte des horodatages de position et ne pas
confondre heure de collecte et heure d'observation.

### 18.3 Traversée rapide de la zone

Un avion peut traverser le rayon entre deux observations.
L'interpolation et la détection d'intersection améliorent le résultat,
mais ne remplacent pas des observations plus fréquentes.

### 18.4 Quotas OpenSky

Le coût dépend notamment de la taille des zones interrogées et du type
de compte. Le nombre de sites ne doit pas conduire à multiplier
aveuglément les requêtes.

### 18.5 Données d'identification

Le callsign, l'immatriculation, le modèle ou la compagnie peuvent être
absents. L'interface doit accepter les informations inconnues.

### 18.6 Prévisions

Les prévisions de passage à une adresse ne sont pas fournies directement
par OpenSky. Une évolution future pourra calculer des tendances
statistiques à partir des historiques AirTracker, sans prétendre prédire
précisément les vols futurs.

### 18.7 Conditions d'utilisation

Vérifier les conditions OpenSky applicables à l'utilisation, au
stockage, à l'affichage et à la redistribution des données. Vérifier
également les conditions du fournisseur de géocodage et des fonds
cartographiques.

------------------------------------------------------------------------

## 19. Évolutions envisagées après le MVP

### 19.1 Calendrier historique

Afficher le nombre de passages par jour et par tranche horaire, avec une
vue calendrier et une carte de chaleur.

### 19.2 Prévisions statistiques

À partir de plusieurs semaines ou mois d'historique, calculer les
périodes de survol les plus fréquentes.

Présenter les résultats comme des tendances statistiques et non comme
des horaires de vols confirmés.

### 19.3 Récepteur ADS-B local

Ajouter éventuellement un récepteur RTL-SDR et une antenne 1090 MHz
connectés au Raspberry Pi.

Logiciels envisageables :

-   readsb ;
-   dump1090.

Cette source pourrait compléter OpenSky. Elle nécessitera une conception
spécifique pour fusionner les observations et éviter les doublons.

### 19.4 Notifications

Notifier l'utilisateur lorsqu'un aéronef entre dans une zone ou
lorsqu'un événement répond à des critères configurés.

### 19.5 Analyses avancées

-   comparaison des périodes ;
-   détection de tendances ;
-   identification des trajectoires récurrentes ;
-   répartition par direction ;
-   analyses statistiques multi-sites.

------------------------------------------------------------------------

## 20. Consignes destinées au moteur IA de développement

Le présent document constitue la référence fonctionnelle et technique du
projet AirTracker.

Le moteur IA chargé de développer le projet doit respecter les consignes
suivantes :

1.  Lire et prendre en compte l'intégralité du cahier des charges avant
    de proposer ou modifier l'architecture.
2.  Ne pas supprimer de fonctionnalité ou de contrainte sans validation
    explicite.
3.  Développer par phases et livrer des fonctionnalités testables.
4.  Privilégier une architecture modulaire, lisible et maintenable.
5.  Séparer strictement le client OpenSky, la collecte, le moteur de
    détection, l'API et le frontend.
6.  Ne pas placer la logique métier de détection dans les vues Django ou
    les composants React.
7.  Écrire des tests unitaires pour les calculs géographiques et la
    machine à états avant de considérer le moteur de détection comme
    terminé.
8.  Utiliser des données simulées pour les tests automatisés ; ne pas
    rendre les tests dépendants de la disponibilité d'OpenSky.
9.  Respecter les unités, les horodatages, les fuseaux horaires et les
    valeurs nulles.
10. Ne jamais inventer des données aéronautiques manquantes.
11. Rendre explicites les données interpolées ou estimées.
12. Ne pas clôturer un passage à cause d'une simple erreur ou
    indisponibilité de collecte.
13. Assurer l'idempotence des traitements et la protection contre les
    doublons.
14. Vérifier les quotas et les conditions d'utilisation OpenSky dans la
    documentation officielle à jour.
15. Vérifier la compatibilité ARM64 de toutes les images Docker.
16. Ne pas exposer PostgreSQL, Redis ou les secrets sur le réseau
    utilisateur.
17. Documenter les variables d'environnement, les migrations, les
    sauvegardes et les procédures d'exploitation.
18. Mettre à jour les tests et la documentation à chaque évolution
    significative.
19. Ne pas implémenter les fonctionnalités hors périmètre du MVP sans
    validation.
20. À chaque phase, fournir un résumé des fichiers créés ou modifiés,
    les choix techniques, les commandes de lancement et les résultats
    des tests.

### Définition de terminé

Une fonctionnalité est considérée comme terminée lorsque :

-   son comportement correspond au cahier des charges ;
-   ses tests automatisés passent ;
-   les erreurs et cas limites sont gérés ;
-   les migrations nécessaires sont présentes ;
-   la documentation est à jour ;
-   elle fonctionne dans l'environnement Docker prévu ;
-   aucun secret ni paramètre sensible n'est codé en dur.

------------------------------------------------------------------------

## 21. Références techniques

-   OpenSky Network : https://opensky-network.org/
-   OpenSky API : https://openskynetwork.github.io/opensky-api/
-   OpenSky REST API :
    https://openskynetwork.github.io/opensky-api/rest.html
-   Django : https://docs.djangoproject.com/
-   Django REST Framework : https://www.django-rest-framework.org/
-   PostgreSQL : https://www.postgresql.org/docs/
-   PostGIS : https://postgis.net/documentation/
-   React : https://react.dev/
-   Leaflet : https://leafletjs.com/
-   Docker Compose : https://docs.docker.com/compose/
-   Celery : https://docs.celeryq.dev/

------------------------------------------------------------------------

**Fin du cahier des charges AirTracker --- MVP**
