# app/web/ — la page

Vue d'ensemble : [../../CLAUDE.md](../../CLAUDE.md). Serveur : [../CLAUDE.md](../CLAUDE.md). Chaque rubrique a sa fiche
dans [documentation/](../../documentation/) (bulletins, familles et contrats, courriers, revenus et impôts, tableau de
bord, photos, activités) : la lire avant de modifier la rubrique.

`index.html`, `app.js`, `style.css` : JS sans framework, sondage de `/api/etat` toutes les 1,5 s.
`notes-versions.json` : notes de version (voir « Branches et publication » dans le CLAUDE.md racine).

## Mise en page

`.cadre` = menu latéral blanc à gauche (`#menu`, titres de catégorie `.categorie` précédés d'un point
de couleur, pied : À propos, quitter, puis tout en bas le bouton `#btn-verifier-maj` « Vérifier les mises à jour » avec
la version installée `#version`, classe `disponible` (abricot) quand une version existe — demande de Yannis ; sur grand
écran le menu est collant, pleine hauteur, et son pied reste collé en bas) + `.zone` (en-tête blanc puis `main`). Boutons du menu
`data-onglet` ; chaque rubrique optionnelle porte `data-module` (masquée si `parametres.modules[nom]` est faux).
Pastille abricot `#badge-bulletins` = nombre de bulletins à récupérer (`badgeBulletins()`). Sur téléphone (≤ 820 px)
le menu glisse par-dessus la page (bouton « Menu », clic à côté ou Échap le referment).

En-tête : à gauche, miniatures des sites d'activités (`#sites-entete`, icônes seules cliquables, rempli par
`afficherSites` ; celles qui ne tiennent pas sont masquées ; juste avant, `.dossier-entete` ouvre le dossier principal,
bulle « Ouvrir le dossier » au survol ; bulles d'aide immédiates : attribut `data-bulle`, un seul `#bulle` placé par
`montrerBulle`, jamais `title` dans l'en-tête), mise à jour disponible (pastille abricot), puis « Paramètres » (onglet
`fonctionnalites`) et « Mon profil » (initiale du prénom) en haut à droite : choix de Yannis, ne pas les déplacer dans
le menu.

Onglets et clés de module : sites d'activités = onglet `acces-rapide` (« Accès rapide ») mais clé de module `activites`
(paramètres existants) ; Activités (ateliers) = onglet et clé `ateliers` ; Photos = `photos`.

## Couleurs

Douces, « enfance » ; rose poudré et lavande pour l'ensemble, abricot / jaune doux (`--tournesol`)
réservé à ce qui doit attirer l'œil (à récupérer, mise à jour, pastilles, alertes) et orange `--urgent` pour une date
proche. Pas de vert ni de couleurs vives. Les noms des variables CSS d'origine sont gardés (`--eucalyptus` = lavande
soutenue des boutons, `--menthe` = lavande douce des mois rangés).

## Pictogrammes et icône

- `PICTOS` / `picto(nom)` en tête de app.js (trait arrondi, `stroke`, jamais de bibliothèque externe) ;
  dans le HTML, `data-picto="nom"` ajoute le pictogramme au début de l'élément. Pictogrammes par catégorie
  du menu (`pastille(nom, categorie)`, classes `.pic argent|familles|demarches|moi`) : **sans fond coloré** (demande de
  Yannis : un fond seulement s'il porte une information), trait de la couleur de la catégorie : rose framboise = Mon
  argent, lavande = Mes familles, mauve = Mes démarches, prune grisée = Mon profil / Paramètres. Garder ces couleurs
  partout où la rubrique apparaît (tableau de bord, échéances, courriers).
- Icônes des activités : voir [activites.md](../../documentation/activites.md).
- Icône de l'application : le logo du menu (maison au cœur, `svg.logo` d'index.html) est aussi l'icône du raccourci
  (`app\web\icone.ico`, `IconLocation` dans installer.ps1) et de l'onglet (`app\web\icone.svg`). Si le logo change,
  modifier `icone.svg` puis recréer l'.ico avec `outils/creer_icone.py`.

## Chargements

`api()` passe par `suivreChargement(promesse, message)` : au-delà de 0,4 s, barre `#barre-chargement` tout en
haut (défile sans fin, ou se remplit si l'avancement est connu) et pastille `#chargement`, texte selon la route
(`MESSAGES_CHARGEMENT`) ; les appels réguliers ou qui ouvrent une fenêtre de Windows sont dans `SANS_INDICATEUR`.
Avancement connu : `debutChargement(message)` → `{avancer(fraction), fin()}` ; envoi de fichiers par
`envoyerFichiers(chemin, FormData, message)` (progression de l'envoi) ; boucle de requêtes par `unParUn(liste, message, f)`
(le rangement des photos part par paquets de 4 pour que la barre avance). Zone qui se remplit :
`attenteHtml(texte)` ; bouton qui travaille : `boutonOccupe(bouton, texte)` (rend la fonction qui le rétablit). Miniatures :
`onload` ajoute `chargee`, sinon reflet animé.

## Démarrage

Écran de démarrage `#demarrage` (logo, jauge, étape en cours) présent dès le HTML (`body.demarrage-en-cours`) :
avancement = requêtes finies ÷ max(lancées, `REQUETES_DEMARRAGE`), retiré par `finDemarrage()` quand le tableau de bord
est rempli (carte des bulletins comprise), ou au bout de 20 s quoi qu'il arrive.

Demande de Yannis : l'écran de démarrage n'attend que ce qu'affiche le tableau de bord. Tout le reste part
ensuite en arrière-plan, **sans indicateur** (`api(chemin, données, { discret: true })`, `prechargerRubriques()` : dossier
principal, À propos, activités, photos). Photos : une seule lecture partagée (`lirePhotos(discret)`, périmée dès qu'un
changement est fait dans la page) sert au nombre « à trier » du tableau de bord (`compterPhotos`, ligne ajoutée après coup
par `afficherAFaire`) et à la rubrique, qui affiche d'abord la liste en mémoire (`remplirPhotos`) puis relit discrètement ;
rien n'est redessiné si la relecture est identique (`photosRendues`). Ne pas remettre d'`await` sur une lecture de photos
dans `afficherTableauDeBord`.

## Formulaires

- Étiquettes des champs : `marquerChamps` ajoute « obligatoire » (attribut `required` ou `data-obligatoire`, rose, avec un
  point) ou « facultatif » (lavande) à chaque libellé ; deux couleurs bien distinctes, les deux restent affichées (choix
  de Yannis).
- Longs formulaires (`form.suivi-modifs` : Mon profil, Paramètres) : dès qu'un champ change, la classe `modifie`
  rend la `.barre-enregistrer` collante en bas de l'écran (Annuler / Enregistrer) ; quitter la rubrique demande
  confirmation. Retirer `modifie` (`sansModifs`) après chargement ou enregistrement.
- Recherche instantanée : un `<input data-filtre="sélecteur">` masque les éléments qui ne contiennent pas le texte
  (`appliquerFiltres()` à rappeler après chaque rendu de liste).
- Mois proposés à choisir : deux `<select>` aux mois écrits en français, jamais `type=month` (qui suit la langue du
  navigateur).

## Fenêtres et menus

- Fenêtre par-dessus la page : `.voile-fenetre` > `.fenetre`, déplacée dans `body` ; `.cadre` passe en `inert` ; Échap ou
  clic à côté la ferment (exemple : `#fenetre-imprimer`).
- Menu d'une case ou d'une photo : `menuContextuel(source, {titre, items})` (Échap, clic ailleurs ou défilement le
  ferment). Curseur main sur toute case qui ouvre le menu (`[aria-haspopup]`), jamais sur une case vide.
- Jamais `confirm()` pour une suppression : fenêtre dédiée (voir `confirmerSuppression` dans
  [photos.md](../../documentation/photos.md)).
