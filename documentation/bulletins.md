# Bulletins de salaire : rangement, classeur, impression

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Récupération sur Pajemploi : [pajemploi.md](pajemploi.md).
Montants lus dans les bulletins : [revenus-impots.md](revenus-impots.md).

## Fichiers

| Où | Quoi |
|---|---|
| `app/bibliotheque.py` | lecture du dossier (`inventaire`, `fichiers_dossier`, `resume_dossier`), nom et chemin d'un bulletin (`nom_client`, `appliquer_format`, `chemin_cible`), `comparer` |
| `app/impression.py` | `bulletins` (liste avec nombre de pages), `image_page` (pypdfium2), `assembler` (pypdf), `dans_dossier` |
| `app/parametres.py` | `dossier_bulletins` (déduit du dossier principal), `format_fichier`, `organisation`, `periode_min`, `correspondances` |
| `app/main.py` | `/api/dossier`, `/api/apercu-nom`, `/api/impression/bulletins` (GET liste, POST PDF assemblé), `/api/impression/page`, `/api/ouvrir`, `/api/montrer` |
| `app/web/app.js` | rubrique `bulletins` : `afficherListe` (classeur), `intercalaire`, `choixCase`, `menuContextuel` ; impression : `ouvrirImpression`, `rendreImpression`, `lancerImpression`, état `imp` ; tableau de bord : `tuileBulletins`, `badgeBulletins` |
| `tests/` | `test_bibliotheque.py` (détection, formats de nom), `test_impression.py` (pages, assemblage) |

## Parcours

1. **Au lancement** (état Pajemploi vide) : `GET /api/dossier` → `bibliotheque.fichiers_dossier` : pour chaque famille
   (dossier), les bulletins trouvés par mois avec leur chemin. Le classeur (`afficherListe`) et la carte du tableau de
   bord (`tuileBulletins`) s'affichent ainsi sans connexion, menu compris.
2. **Après une vérification** : `etat.bulletins` (voir [pajemploi.md](pajemploi.md)) porte pour chaque bulletin
   `client`, `cible`, `present` ; le classeur montre les mois rangés (lavande `--menthe`) et ceux à récupérer
   (abricot), la pastille `#badge-bulletins` leur nombre.
3. **Nom d'un nouveau fichier** : `comparer` → `nom_client` (1. ligne de `correspondances` « NOM PAJEMPLOI = Dossier » ;
   2. sous-dossier existant qui partage le plus de mots avec le nom Pajemploi ; 3. nom Pajemploi sans civilité) → `chemin_cible` (classement + `appliquer_format`). Paramètres :
   aperçu du nom par `POST /api/apercu-nom`.
4. **Impression** : `GET /api/impression/bulletins` (fichiers du dossier) → aperçu page par page
   (`GET /api/impression/page`) → `POST /api/impression/bulletins` rend le PDF assemblé.

## Règles et pièges

- Classement (paramètre `organisation`) : `client`, `client_annee`, `annee`, `annee_client`
  (`bibliotheque.ORGANISATIONS`). La détection des fichiers existants est récursive et traverse les
  dossiers d'année (`RE_ANNEE`) : elle doit marcher quel que soit le classement, même mélangé.
- Formats de nom : mots-clés `NOM CLIENT`, `ENFANT`, `YYYY`, `YY`, `MM`, `MOIS`
  (`bibliotheque.appliquer_format`). Plusieurs bulletins d'un même client le même mois : suffixe
  ` - Prénom` de l'enfant ; les fichiers existants qui citent le prénom sont attribués en priorité.
- Les fichiers nommés à la main (par exemple `paje_bulletinsalaire Dupont 08 2025.pdf`) doivent être reconnus
  (`periode_depuis_texte`, `mots`).
- Classeur des bulletins : un clic sur une case ouvre `menuContextuel(source, {titre, items})` (Échap, clic ailleurs ou
  défilement le ferment) : case rangée = « Ouvrir » (`/api/ouvrir`) et « Afficher dans le dossier » (`/api/montrer`,
  `explorer /select,`) ; case à récupérer = ce bulletin (`/api/action` avec `cibles` = emplacements prévus, filtre de
  `_cmd_telecharger_manquants`) ou tous. Les deux routes n'ouvrent que des fichiers connus (`fichier_connu`).
  Avant toute vérification sur Pajemploi (état vide à chaque lancement), le classeur vient de `/api/dossier` : son
  champ `fichiers` (`bibliotheque.fichiers_dossier`) donne le chemin de chaque bulletin, pour que le menu marche aussi.
  Même menu sur la carte du tableau de bord (`tuileBulletins` : cases `button.case-mini`). Curseur main sur toute case
  qui ouvre le menu (`[aria-haspopup]`), jamais sur une case vide.
- Imprimer des bulletins (bouton « Imprimer » de la rubrique, `#fenetre-imprimer`, état `imp` dans app.js) : fenêtre
  par-dessus la page (`.voile-fenetre` > `.fenetre`, déplacée dans `body` ; `.cadre` passe en `inert` ; Échap ou clic à
  côté la ferment). À gauche : période « Derniers mois » (X mois jusqu'au plus récent bulletin rangé, pas jusqu'au mois
  en cours), « Entre deux mois » (deux `<select>` aux mois écrits en français, jamais `type=month` qui suit la langue du
  navigateur) ou « Tout » ; familles (pastilles `data-imp-famille`, par défaut celles des 6 derniers mois) ; ordre par
  famille ou par mois. À droite : aperçu = une miniature par page, dans l'ordre d'impression (`/api/impression/page`,
  image dessinée par `impression.image_page` avec pypdfium2, gardée en mémoire) ; un clic sur une page retire ou remet
  son bulletin (`imp.exclus`), la loupe l'agrandit (`#grande-page`). Nombre de pages en tête et sur le bouton. Choix
  retenus dans `localStorage` (`impression-bulletins`). Source : fichiers du dossier (`GET /api/impression/bulletins`),
  jamais l'état Pajemploi. Impression : `POST /api/impression/bulletins` rend le PDF assemblé (pypdf, seulement des
  fichiers du dossier, rien d'enregistré), chargé dans `#cadre-impression` (invisible mais pas `display:none`) puis
  `print()` ; lien de secours « Ouvrir le document à imprimer ». Chromium sans fenêtre plante sur ce `print()` : le
  tester avec une fenêtre (xvfb).
