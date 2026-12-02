# AGENTS.md --- Instructions pour les agents IA

Ce fichier définit les règles de travail applicables à tout agent IA
intervenant sur **AirTracker**. Il complète le cahier des charges
fonctionnel et technique (`AirTracker_Cahier_des_charges_MVP.md`), qui
reste la référence pour le périmètre produit.

## 1. Objectif et règles générales

AirTracker est une application locale de suivi des aéronefs autour de
plusieurs sites configurés par l'utilisateur.

L'agent doit :

-   Lire le cahier des charges et les fichiers de documentation avant
    toute modification.
-   Respecter l'architecture et le périmètre du MVP.
-   Privilégier du code simple, explicite, modulaire, typé et testable.
-   Appliquer les conventions officielles et les bonnes pratiques des
    technologies utilisées.
-   Ne pas introduire de dépendance ou de service supplémentaire sans
    justification.
-   Ne pas réaliser de refonte générale pour une modification ciblée.
-   Ne jamais inventer de données aéronautiques, d'API, de quotas ou de
    comportements fournisseur.
-   Signaler les ambiguïtés, risques et hypothèses avant de prendre une
    décision structurante.
-   Mettre à jour la documentation et les tests avec chaque évolution
    significative.

Ne pas implémenter une fonctionnalité hors périmètre sans validation
explicite.

## 2. Ordre de priorité des références

En cas de divergence, appliquer cet ordre :

1.  Demande explicite la plus récente de l'utilisateur.
2.  `AirTracker_Cahier_des_charges_MVP.md` pour le périmètre et les
    exigences fonctionnelles.
3.  `DESIGN.md` pour l'expérience utilisateur et les règles visuelles.
4.  Le présent fichier pour les pratiques de développement et de test.
5.  Les conventions déjà établies dans le dépôt, si elles ne
    contredisent pas les éléments précédents.

Si une contradiction importante subsiste, la signaler au lieu de choisir
silencieusement.

## 3. Méthode de travail

Pour chaque tâche :

1.  Examiner les fichiers concernés et leur contexte.
2.  Identifier les composants, contrats API, modèles et tests impactés.
3.  Proposer un plan court pour les changements non triviaux.
4.  Implémenter la solution la plus simple qui respecte les exigences.
5.  Ajouter ou adapter les tests.
6.  Exécuter les contrôles pertinents.
7.  Examiner le diff pour détecter les régressions, secrets, fichiers
    inutiles ou changements hors sujet.
8.  Mettre à jour la documentation si nécessaire.

Ne pas annoncer qu'un test passe s'il n'a pas été exécuté. Distinguer
clairement les tests exécutés, ceux qui échouent et ceux qui n'ont pas
pu être exécutés.

Ne pas écraser les modifications préexistantes de l'utilisateur. Ne pas
effectuer de reset, de nettoyage destructif, de suppression de données
ou de migration destructive sans autorisation explicite.

## 4. Architecture et séparation des responsabilités

Respecter les frontières suivantes :

-   **Frontend React :** présentation, interactions et état d'interface.
-   **API Django REST Framework :** validation des entrées,
    authentification éventuelle, sérialisation et orchestration
    applicative.
-   **Services métier Python :** règles de détection, géométrie, machine
    à états et calculs de trajectoire.
-   **Client OpenSky :** communication HTTP, authentification, gestion
    des erreurs et normalisation des réponses.
-   **Collecteur / worker :** collecte planifiée et exécution
    asynchrone.
-   **PostgreSQL / PostGIS :** persistance et opérations géographiques.
-   **Redis / Celery :** transport et exécution des tâches asynchrones.
-   **Nginx :** point d'entrée HTTP et reverse proxy.

La logique métier de détection ne doit pas être placée dans les vues
Django, serializers, tâches Celery ou composants React. Ces couches
doivent appeler des services dédiés.

Le moteur de détection doit être testable sans réseau, sans OpenSky réel
et sans interface web.

Éviter les dépendances circulaires. Préférer l'injection des dépendances
et des interfaces simples aux accès globaux implicites.

## 5. Python, Django et Django REST Framework

### Qualité du code

-   Suivre les conventions PEP 8.
-   Utiliser des annotations de types pour les fonctions métier et les
    interfaces importantes.
-   Écrire des fonctions courtes avec une responsabilité claire.
-   Préférer les noms explicites aux abréviations.
-   Documenter les comportements non évidents et les décisions métier.
-   Éviter les abstractions prématurées et les classes inutiles.
-   Utiliser les exceptions adaptées ; ne pas masquer les erreurs avec
    des `except` trop larges.
-   Ne pas placer de secrets ou de configuration d'environnement dans le
    code.

### Django

-   Respecter le découpage par applications métier.
-   Utiliser les modèles pour représenter les entités persistantes, sans
    y concentrer toute la logique métier.
-   Utiliser des migrations versionnées pour toute modification de
    schéma.
-   Ajouter les contraintes d'intégrité en base lorsque cela est
    pertinent.
-   Éviter les requêtes N+1 avec `select_related` et `prefetch_related`.
-   Utiliser `transaction.atomic()` pour les opérations métier devant
    être atomiques.
-   Paginer les endpoints de listes.
-   Valider les entrées côté serveur, même si le frontend les valide
    également.
-   Garder les vues et ViewSets minces.
-   Ne pas exposer les modèles internes directement si un serializer
    dédié est nécessaire.

### API REST

-   Utiliser des méthodes HTTP et codes de statut cohérents.
-   Conserver une convention de nommage homogène des endpoints.
-   Retourner des erreurs structurées et compréhensibles.
-   Valider les filtres, tris, dates, unités et paramètres numériques.
-   Documenter les contrats d'API et les changements incompatibles.
-   Ne pas renvoyer de secrets, traces internes ou informations
    techniques sensibles.

### Tests backend

Utiliser `pytest` et `pytest-django` si le projet les adopte ; conserver
une configuration cohérente dans tout le dépôt.

Prévoir : - tests unitaires des services métier ; - tests des modèles et
contraintes ; - tests des serializers et validations ; - tests des
endpoints API ; - tests d'intégration du flux collecte → détection →
persistance ; - tests de permissions et de sécurité si une
authentification est introduite.

Les tests doivent être déterministes. Utiliser des fixtures et des
réponses OpenSky simulées. Ne pas dépendre d'une connexion Internet ni
d'un compte OpenSky réel.

## 6. Géolocalisation et PostGIS

-   Stocker les coordonnées en WGS84, SRID 4326.
-   Stocker explicitement le rayon en mètres.
-   Distinguer distance horizontale et altitude.
-   Utiliser les fonctions géographiques PostGIS adaptées aux distances
    métriques.
-   Créer les index spatiaux GiST nécessaires.
-   Ne pas calculer une distance métrique par une simple soustraction de
    latitudes et longitudes.
-   Vérifier l'ordre longitude/latitude aux frontières des
    bibliothèques.
-   Tester les cas proches de la limite du rayon, les coordonnées nulles
    et les valeurs invalides.
-   Documenter les unités de chaque champ et fonction.

Les calculs de géométrie doivent être isolés et couverts par des tests
unitaires. Prévoir des tests aux limites : exactement sur le rayon,
juste à l'intérieur, juste à l'extérieur et autour de l'hystérésis.

## 7. OpenSky et collecte des données

-   Consulter la documentation officielle OpenSky à jour avant toute
    évolution du client.
-   Ne jamais coder en dur des quotas, délais ou modalités
    d'authentification supposés.
-   Respecter les quotas et conditions d'utilisation applicables au
    compte.
-   Centraliser les appels HTTP dans le client OpenSky.
-   Définir des timeouts explicites.
-   Gérer les erreurs réseau, réponses invalides, HTTP 429 et
    indisponibilités.
-   Prévoir des tentatives limitées avec backoff et jitter lorsque cela
    est pertinent.
-   Ne pas relancer indéfiniment une tâche en échec.
-   Ne jamais confondre heure de collecte et heure d'observation.
-   Gérer explicitement les champs absents ou nuls.
-   Dédupliquer les états par ICAO24 et horodatage pertinent.
-   Ne pas considérer une réponse vide ou une erreur comme la preuve
    qu'aucun avion n'est passé.
-   Ne pas clôturer artificiellement un passage en cas de perte de
    données.

Les réponses OpenSky doivent être converties en objets internes validés
avant d'atteindre le moteur métier.

Les tests doivent utiliser des fixtures représentatives : position
valide, coordonnées absentes, callsign absent, avion au sol, données
anciennes, réponse vide, erreur HTTP, quota dépassé.

## 8. Moteur de détection

Le moteur de détection est un composant métier critique.

-   Modéliser explicitement les états `OUTSIDE`, `INSIDE` et `UNKNOWN`.
-   Garantir un comportement idempotent.
-   Garantir au plus un passage ouvert par couple site/aéronef.
-   Utiliser des transactions et contraintes adaptées pour prévenir les
    doublons en cas de concurrence.
-   Appliquer l'hystérésis de façon cohérente.
-   Définir une durée maximale entre observations permettant une
    interpolation raisonnable.
-   Marquer explicitement les heures et positions interpolées.
-   Ne jamais présenter une estimation comme une mesure exacte.
-   Traiter indépendamment chaque couple site/aéronef.
-   Gérer les redémarrages et reprises de tâches sans créer de doublons.

Les tests doivent couvrir au minimum : - entrée dans le rayon ; -
maintien dans le rayon ; - sortie du rayon ; - franchissement complet
entre deux observations ; - données trop anciennes ; - perte de collecte
; - retour après une interruption ; - oscillation à la limite du rayon
; - même avion sur plusieurs sites ; - positions dupliquées ; - deux
workers traitant simultanément le même aéronef/site.

## 9. Celery, Redis et tâches asynchrones

-   Les tâches doivent être idempotentes autant que possible.
-   Définir des timeouts et limites de retry.
-   Éviter les tâches longues qui bloquent inutilement les workers.
-   Ne pas faire dépendre la collecte d'une requête HTTP utilisateur.
-   Utiliser des files distinctes uniquement si cela apporte une vraie
    valeur opérationnelle.
-   Prévoir des logs et métriques pour les tâches échouées.
-   Ne pas supposer qu'une tâche est exécutée une seule fois.
-   Prévoir la concurrence entre workers et les protections nécessaires
    en base.
-   Garder le scheduler unique ou mettre en place un mécanisme empêchant
    les déclenchements concurrents non souhaités.

## 10. Frontend React et TypeScript

### Qualité et structure

-   Utiliser TypeScript en mode strict autant que possible.
-   Éviter `any` ; définir des types explicites pour les données API et
    les états d'interface.
-   Séparer composants, pages, hooks, services API et types.
-   Garder les composants réutilisables petits et focalisés.
-   Extraire la logique métier non visuelle dans des fonctions ou hooks
    dédiés.
-   Éviter les effets React qui peuvent être remplacés par des calculs
    dérivés ou des événements explicites.
-   Gérer les états de chargement, erreur, vide et succès.
-   Annuler ou ignorer les requêtes obsolètes lorsque nécessaire.
-   Ne pas dupliquer inutilement l'état serveur dans plusieurs endroits.
-   Ne pas faire confiance aux données affichées : la validation métier
    reste côté backend.

### API et données

-   Centraliser la configuration du client HTTP.
-   Définir les types des réponses et erreurs API.
-   Gérer les timeouts et les erreurs réseau.
-   Éviter les appels répétés inutiles.
-   Afficher la date d'observation des positions et non uniquement
    l'heure de réception.
-   Afficher les données manquantes comme indisponibles, sans fabriquer
    de valeurs.

### Accessibilité et responsive

-   Utiliser des éléments HTML sémantiques.
-   Associer les libellés aux champs.
-   Assurer une navigation clavier correcte.
-   Maintenir un contraste lisible.
-   Ne pas communiquer une information uniquement par la couleur.
-   Tester les vues principales sur mobile, tablette et desktop.

### Tests frontend

Utiliser les outils adaptés à la stack retenue, par exemple Vitest et
React Testing Library.

Prévoir : - tests des composants interactifs ; - tests des formulaires
et validations ; - tests des états chargement/erreur/vide ; - tests des
filtres et conversions d'unités ; - tests des interactions carte lorsque
raisonnablement testables ; - tests de parcours principaux avec un outil
end-to-end si le projet le justifie.

Tester le comportement visible par l'utilisateur plutôt que les détails
internes d'implémentation.

## 11. Cartographie et données aéronautiques

-   Utiliser Leaflet avec des composants React adaptés.
-   Garder la logique de conversion des coordonnées et des unités dans
    des utilitaires testés.
-   Nettoyer correctement les abonnements et ressources cartographiques
    lors du démontage des composants.
-   Ne pas recréer la carte à chaque rafraîchissement des données.
-   Distinguer les positions courantes des trajectoires historiques.
-   Afficher les heures et la fraîcheur des observations.
-   Prévoir des états visuels distincts pour les passages ouverts,
    clôturés et interrompus.
-   Respecter les conditions d'utilisation du fournisseur de tuiles.
-   Ne pas considérer les serveurs publics de tuiles comme une
    infrastructure garantie.

## 12. PostgreSQL, migrations et intégrité

-   Utiliser des migrations versionnées et relues.
-   Ajouter des contraintes d'unicité et d'intégrité pour les invariants
    métier.
-   Indexer les champs de recherche et de jointure réellement utilisés.
-   Utiliser des index GiST pour les colonnes géographiques.
-   Éviter les migrations destructives sans autorisation.
-   Pour les changements importants, prévoir une stratégie de migration
    et de retour arrière.
-   Ne pas stocker des données dérivées redondantes sans justification.
-   Documenter les stratégies de rétention et de purge.
-   Tester les opérations de sauvegarde et de restauration.

## 13. Docker, Nginx et déploiement

-   Construire des images reproductibles et compatibles ARM64.
-   Épingler les versions de base et dépendances lorsque c'est
    raisonnable.
-   Utiliser des utilisateurs non privilégiés dans les conteneurs
    lorsque possible.
-   Ajouter des healthchecks pertinents.
-   Utiliser des volumes persistants pour les données PostgreSQL.
-   Ne pas exposer Redis ou PostgreSQL sur le réseau utilisateur.
-   Ne pas intégrer de secrets dans les images.
-   Configurer correctement les en-têtes proxy et les paramètres Django
    associés.
-   Prévoir des politiques de redémarrage adaptées.
-   Documenter les commandes de build, démarrage, arrêt, migration et
    diagnostic.

Le déploiement doit être testé sur une architecture ARM64 réelle ou dans
un environnement équivalent avant d'être déclaré compatible Raspberry
Pi.

## 14. Sécurité et confidentialité

-   Ne jamais committer `.env`, secrets, tokens ou mots de passe.
-   Fournir un `.env.example` sans valeur sensible.
-   Valider toutes les entrées côté backend.
-   Protéger les opérations d'administration.
-   Limiter l'exposition réseau des services internes.
-   Maintenir les dépendances à jour.
-   Éviter les logs contenant des adresses personnelles ou secrets sans
    nécessité.
-   Conserver les données de localisation localement autant que
    possible.
-   Documenter les flux de données transmis à des services tiers.

## 15. Qualité, formatage et intégration continue

Mettre en place des contrôles automatiques adaptés à chaque langage.

Exemples d'outils recommandés : - Python : Ruff pour lint et formatage ;
mypy ou Pyright si une vérification statique complémentaire est
retenue. - Backend : pytest, pytest-django et coverage. - Frontend :
ESLint, Prettier, TypeScript, Vitest et React Testing Library. -
Conteneurs : validation de `docker compose config` et build des
images. - Sécurité : audit périodique des dépendances et analyse des
secrets.

Les commandes exactes doivent être documentées dans le dépôt et
exécutables localement comme dans la CI.

Avant de terminer une tâche, exécuter au minimum : 1. formatage ou
vérification de formatage ; 2. lint ; 3. vérification de types si
configurée ; 4. tests ciblés ; 5. tests complets lorsque le changement
le justifie ; 6. validation Docker si l'infrastructure est touchée.

Ne pas désactiver ou assouplir une règle de lint ou un test uniquement
pour faire passer la CI sans expliquer et justifier le changement.

## 16. Documentation obligatoire

Maintenir à jour, selon les besoins :

-   README : installation et démarrage rapide ;
-   cahier des charges : exigences fonctionnelles ;
-   documentation d'architecture ;
-   documentation des modèles et relations ;
-   documentation API ;
-   guide de configuration OpenSky ;
-   guide de déploiement Raspberry Pi ;
-   guide de sauvegarde/restauration ;
-   guide de diagnostic.

Les exemples de commandes doivent être cohérents avec les fichiers
réellement présents dans le dépôt.

## 17. Compte rendu de fin de tâche

À la fin de chaque tâche, fournir un compte rendu concis :

-   objectif réalisé ;
-   principaux fichiers créés ou modifiés ;
-   décisions techniques importantes ;
-   tests et contrôles exécutés avec leur résultat ;
-   tests non exécutés et raison ;
-   points restant à traiter ;
-   éventuelles migrations ou commandes à lancer.

Ne jamais déclarer une fonctionnalité terminée si les critères de
validation correspondants ne sont pas satisfaits.
