# DESIGN.md --- Direction artistique et design system AirTracker

**Version :** 1.0\
**Produit :** AirTracker\
**Intention :** une application de suivi aérien claire, moderne, sobre
et conviviale.

Ce document définit l'expérience visuelle et les règles d'interface
d'AirTracker. Il s'adresse aux développeurs et aux agents IA qui
conçoivent ou modifient le frontend.

------------------------------------------------------------------------

## 1. Intention générale

AirTracker doit donner envie d'explorer les passages d'avions, sans
ressembler à un logiciel de contrôle aérien professionnel, à un outil
militaire ou à un tableau de supervision austère.

L'interface recherchée est :

-   **Sobre :** peu d'effets décoratifs, pas de surcharge visuelle.
-   **Conviviale :** ton accessible, libellés simples et micro-textes
    chaleureux.
-   **Moderne :** mise en page aérée, composants nets, icônes
    cohérentes.
-   **Lisible :** la carte, les passages et les informations utiles
    restent prioritaires.
-   **Rassurante :** les états du système sont compréhensibles, sans
    alertes anxiogènes.
-   **Vivante :** quelques touches de couleur et des détails graphiques
    donnent de la personnalité au produit.

Éviter une esthétique trop rigide, institutionnelle, industrielle ou «
cockpit ». Ne pas utiliser un thème sombre par défaut avec des écrans
noirs, des caractères verts fluorescents et des effets radar
omniprésents.

Le produit doit évoquer un compagnon de découverte et d'observation du
ciel, plutôt qu'un centre de commandement.

## 2. Principes UX

### 2.1 La carte est au cœur de l'expérience

La carte est l'élément principal de la surveillance. Elle doit disposer
d'une place généreuse et rester facile à manipuler.

-   Centrer la carte sur le site sélectionné.
-   Afficher clairement le rayon de surveillance.
-   Utiliser des marqueurs d'avions simples et orientés selon le cap
    lorsqu'il est disponible.
-   Garder les trajectoires lisibles sans couvrir toute la carte.
-   Permettre de sélectionner un avion ou un passage pour afficher ses
    détails.
-   Distinguer visuellement les positions récentes des données
    anciennes.
-   Ne pas surcharger la carte avec toutes les informations textuelles
    en permanence.

Sur desktop, privilégier une carte large avec un panneau latéral de
détails ou une liste de passages. Sur mobile, utiliser une carte pleine
largeur et des panneaux ou fiches repliables.

### 2.2 Réduire la charge cognitive

-   Une action principale clairement identifiable par écran.
-   Des formulaires courts, découpés en sections logiques.
-   Des libellés compréhensibles sans jargon aéronautique.
-   Les unités toujours visibles.
-   Les filtres avancés peuvent être repliés.
-   Les informations secondaires apparaissent dans des détails, tooltips
    ou panneaux.
-   Éviter les tableaux trop denses et les colonnes inutiles.

### 2.3 Ton rédactionnel

Employer un ton direct, humain et positif.

Exemples : - « Vos sites » plutôt que « Gestion des entités de
surveillance ». - « Derniers passages » plutôt que « Journal des
événements détectés ». - « Aucune activité pour le moment » plutôt que «
Aucun résultat ». - « Données mises à jour il y a 2 min » plutôt que «
Last polling timestamp ». - « Le service de collecte rencontre un
problème » plutôt qu'un message technique brut.

Les erreurs doivent expliquer ce qui se passe et, lorsque possible,
comment réagir.

Ne pas infantiliser l'utilisateur et ne pas multiplier les formulations
fantaisistes.

## 3. Direction visuelle

### 3.1 Palette

Utiliser une palette claire, douce et légèrement chaleureuse.

Palette indicative :

  Rôle               Couleur     Utilisation
  ------------------ ----------- --------------------------------------------
  Fond principal     `#F7F8FA`   Fond général très légèrement teinté
  Surface            `#FFFFFF`   Cartes, panneaux, formulaires
  Texte principal    `#253247`   Titres et contenus
  Texte secondaire   `#68758A`   Métadonnées, aides
  Bordure            `#E5E9F0`   Séparateurs et contours
  Bleu principal     `#477FCE`   Actions principales, liens, sélection
  Bleu doux          `#EAF2FC`   Fonds de sélection et éléments informatifs
  Turquoise          `#42A99B`   Accent secondaire, données positives
  Ambre              `#E8A64A`   Attention non critique
  Rouge doux         `#D96C6C`   Erreurs et états nécessitant une action
  Gris désactivé     `#AAB3C1`   Contrôles indisponibles

Ces couleurs sont des références de départ. Vérifier les contrastes
réels et adapter les nuances si nécessaire.

Ne pas employer toutes les couleurs simultanément. Le bleu est la
couleur d'action principale ; le turquoise sert d'accent ; l'ambre et le
rouge sont réservés aux états significatifs.

### 3.2 Mode sombre

Le mode sombre n'est pas obligatoire pour le MVP. Si un mode sombre est
ajouté, il doit être conçu comme un véritable thème cohérent, et non
comme une inversion automatique des couleurs.

La version claire reste la référence visuelle initiale.

### 3.3 Typographie

Utiliser une police sans-serif moderne et très lisible.

Choix possibles : - Inter ; - system-ui en solution de repli.

Hiérarchie indicative : - titre de page : 24 à 30 px ; - titre de
section : 17 à 20 px ; - titre de carte : 15 à 17 px ; - texte courant :
14 à 16 px ; - métadonnées : 12 à 13 px.

Éviter les titres en capitales, les polices techniques et les tailles
excessivement petites.

Utiliser des chiffres tabulaires pour les données numériques lorsqu'ils
sont disponibles afin d'améliorer l'alignement des statistiques.

## 4. Mise en page et composants

### 4.1 Structure générale

Prévoir une navigation latérale sur desktop, discrète et facile à
comprendre.

Rubriques principales : - Vue d'ensemble ; - Carte ; - Mes sites ; -
Passages ; - Statistiques ; - Paramètres.

Sur mobile, transformer la navigation en menu compact ou barre de
navigation adaptée.

Le contenu doit utiliser une largeur confortable, avec des marges et
espacements réguliers. Éviter les écrans remplis de cartes sans
hiérarchie.

### 4.2 Cartes et panneaux

-   Fond blanc ou surface légèrement teintée.
-   Bordure fine et discrète.
-   Coins arrondis modérés, environ 10 à 14 px.
-   Ombres très légères, uniquement lorsqu'elles aident à distinguer les
    niveaux.
-   Padding régulier.
-   Pas de grandes bordures colorées décoratives.

Les cartes doivent servir à regrouper une information, pas à encadrer
chaque ligne de texte.

### 4.3 Boutons

Définir clairement les niveaux :

-   **Primaire :** bleu principal, pour l'action principale de la page.
-   **Secondaire :** surface claire avec bordure discrète.
-   **Tertiaire :** bouton texte ou icône pour les actions peu
    fréquentes.
-   **Destructif :** rouge réservé à la suppression ou aux actions
    irréversibles.

Les boutons doivent avoir des libellés explicites : « Ajouter un site »,
« Enregistrer », « Voir le passage ».

Éviter les boutons uniquement composés d'une icône lorsque leur fonction
n'est pas évidente. Ajouter un tooltip et un nom accessible si une icône
seule est nécessaire.

### 4.4 Formulaires

-   Labels visibles au-dessus des champs.
-   Aides courtes lorsque le format ou l'unité peut prêter à confusion.
-   Validation proche du champ concerné.
-   Erreurs formulées simplement.
-   Ne pas effacer les saisies en cas d'erreur.
-   Prévoir un état de chargement pendant le géocodage.
-   Afficher une confirmation de l'adresse et du point sur la carte
    avant validation finale.

Pour le rayon, afficher l'unité « mètres » et éventuellement proposer
quelques valeurs rapides, tout en conservant une saisie libre.

### 4.5 Tableaux

Les tableaux doivent être lisibles et respirer.

-   En-têtes courts.
-   Alignement cohérent des nombres.
-   Dates et heures dans le fuseau local.
-   Tri visuellement identifiable.
-   Filtres accessibles sans occuper tout l'écran.
-   Lignes cliquables uniquement si cela est évident.
-   Sur mobile, basculer vers des fiches compactes ou autoriser un
    défilement horizontal maîtrisé.

Ne pas afficher toutes les colonnes techniques dans la liste principale.
Garder les détails dans la fiche du passage.

## 5. Design de la carte

### 5.1 Fond cartographique

Utiliser un fond clair et peu contrasté afin que les avions, les cercles
et les trajectoires ressortent.

Éviter les fonds très saturés ou trop détaillés.

Respecter les conditions du fournisseur de tuiles et permettre de
changer de fournisseur sans réécrire le composant de carte.

### 5.2 Sites et rayons

-   Marqueur de site distinctif, simple et stable.
-   Cercle de surveillance avec contour bleu et remplissage bleu très
    transparent.
-   En cas de chevauchement, conserver une bonne lisibilité des cercles.
-   Afficher le nom du site dans une infobulle ou un panneau, pas en
    permanence si cela encombre la carte.

### 5.3 Aéronefs

-   Utiliser une icône d'avion simple.
-   Orienter l'icône selon le cap lorsque celui-ci est connu.
-   Ne pas faire tourner l'icône si le cap est absent ou invalide.
-   Utiliser une couleur principale cohérente pour les avions suivis.
-   Distinguer les avions sélectionnés par un accent visuel discret.
-   Ne pas utiliser d'effets lumineux ou de clignotements permanents.

### 5.4 Trajectoires

-   Ligne fine, suffisamment contrastée.
-   Marqueurs de début et de fin distincts.
-   Trajectoire sélectionnée plus visible que les autres.
-   Possibilité de masquer ou afficher les trajectoires.
-   Ne pas prolonger artificiellement une trajectoire au-delà des
    positions réellement observées.
-   Signaler les segments interpolés par un style différent, par exemple
    une ligne en tirets.

## 6. Dashboard

Le tableau de bord doit donner une vue rapide de l'activité, sans
devenir un mur de statistiques.

Indicateurs recommandés : - sites actifs ; - passages aujourd'hui ; -
passages en cours ; - dernière collecte réussie.

Présenter les indicateurs dans quelques blocs compacts. Les chiffres
doivent être accompagnés d'un libellé clair et d'une période de
référence.

Ajouter une section « Derniers passages » et un aperçu de la carte.

Éviter les graphiques décoratifs sans utilité. Chaque graphique doit
répondre à une question simple.

## 7. Journal et fiche d'un passage

### 7.1 Journal

Le journal doit être facile à parcourir et à filtrer.

Informations prioritaires : - heure ; - site ; - indicatif de vol ou
identifiant ICAO24 ; - altitude ; - durée ; - statut.

Les informations absentes doivent être affichées avec une formulation
neutre, par exemple « Non renseigné ».

### 7.2 Fiche détaillée

Présenter les informations en groupes :

1.  Identification de l'aéronef.
2.  Résumé du passage.
3.  Altitude et vitesse.
4.  Trajectoire sur carte.
5.  Qualité et fraîcheur des données.

Mettre en évidence les informations importantes sans transformer la
fiche en tableau de télémétrie.

## 8. États de l'interface

Chaque écran doit prévoir les états suivants lorsque pertinents :

-   chargement ;
-   contenu disponible ;
-   aucun résultat ;
-   erreur ;
-   données anciennes ;
-   service indisponible ;
-   action réussie.

Exemples de messages :

-   État vide : « Aucun passage enregistré pour cette période. »
-   Collecte en cours : « Mise à jour des positions... »
-   Données anciennes : « Les dernières positions reçues datent de plus
    de 5 minutes. »
-   OpenSky indisponible : « La source de données ne répond pas
    actuellement. Les passages déjà enregistrés restent consultables. »
-   Site sans activité : « Aucun avion détecté dans ce rayon pour le
    moment. »

Ne jamais assimiler l'absence de données à la certitude qu'aucun avion
n'est passé.

## 9. Icônes et illustrations

-   Utiliser une seule bibliothèque d'icônes cohérente, par exemple
    Lucide.
-   Préférer les icônes simples et immédiatement compréhensibles.
-   Conserver une taille et une épaisseur cohérentes.
-   Ne pas mélanger plusieurs styles d'icônes.
-   Les illustrations sont facultatives et doivent rester discrètes.

Éviter les illustrations génériques omniprésentes, les emojis dans les
éléments de navigation et les décorations sans fonction.

## 10. Micro-interactions et animation

Les animations doivent être légères et utiles :

-   transition douce lors de l'ouverture d'un panneau ;
-   retour visuel après une action ;
-   mise à jour discrète d'un indicateur ;
-   animation courte lors du chargement.

Éviter : - les animations permanentes ; - les clignotements ; - les
effets radar décoratifs ; - les transitions longues ; - les déplacements
automatiques de carte non sollicités.

Respecter `prefers-reduced-motion`.

## 11. Accessibilité et responsive design

-   Viser les bonnes pratiques WCAG 2.2 niveau AA pour les éléments
    principaux.
-   Contraste suffisant entre texte et fond.
-   Navigation clavier.
-   Focus visible.
-   Labels explicites.
-   Textes alternatifs ou noms accessibles pour les icônes utiles.
-   Ne jamais utiliser uniquement la couleur pour distinguer un état.
-   Zones interactives suffisamment grandes sur mobile.
-   Interface utilisable à partir de petites largeurs d'écran.

La carte doit rester utilisable au clavier autant que le permet la
bibliothèque choisie ; les informations importantes doivent également
être accessibles dans une liste ou un panneau textuel.

## 12. Cohérence technique du design

-   Centraliser couleurs, espacements, rayons et typographies dans des
    tokens ou variables CSS.
-   Construire des composants réutilisables pour boutons, champs, badges
    d'état, cartes et panneaux.
-   Éviter les styles ponctuels contradictoires.
-   Ne pas dupliquer les règles CSS entre pages.
-   Garder les composants de présentation distincts de la logique
    métier.
-   Utiliser des états explicites plutôt que des styles conditionnels
    dispersés.
-   Tester les composants importants dans les états normal, survol,
    focus, désactivé, chargement et erreur.

Le design system doit rester proportionné au MVP : quelques tokens et
composants bien construits suffisent. Ne pas créer une bibliothèque de
composants complexe avant d'en avoir le besoin.

## 13. Exemples de direction à suivre et à éviter

### À rechercher

-   Une application web claire et accueillante.
-   Des fonds clairs, des surfaces blanches et des accents bleu doux.
-   Une carte lisible et centrale.
-   Des informations aéronautiques présentées progressivement.
-   Des statistiques simples et utiles.
-   Des messages humains et compréhensibles.
-   Des détails visuels qui donnent une identité sans distraire.

### À éviter

-   Esthétique militaire ou centre de contrôle aérien.
-   Interface entièrement noire ou gris anthracite.
-   Vert fluorescent, rouge omniprésent et effets néon.
-   Grilles de données extrêmement denses.
-   Trop de bordures, séparateurs et encadrés.
-   Multiplication des badges colorés.
-   Graphiques décoratifs sans valeur fonctionnelle.
-   Animations et effets radar permanents.
-   Jargon technique visible par défaut.

## 14. Consignes aux agents IA chargés du frontend

Avant de créer ou modifier un écran :

1.  Lire ce document et respecter son intention générale.
2.  Réutiliser les tokens et composants existants.
3.  Vérifier si un composant similaire existe déjà.
4.  Préserver la cohérence entre les pages.
5.  Prévoir les états chargement, vide, erreur et données anciennes.
6.  Vérifier le rendu desktop et mobile.
7.  Vérifier clavier, focus et contraste.
8.  Ne pas ajouter de décoration qui nuit à la lisibilité.
9.  Ne pas transformer une demande fonctionnelle simple en refonte
    graphique globale.
10. Présenter les informations de façon conviviale et accessible.

Toute nouvelle proposition visuelle doit rester dans la direction :
**sobre, moderne, chaleureuse et facile à utiliser**.

------------------------------------------------------------------------

**Fin du guide de design AirTracker**
