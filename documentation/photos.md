# Photos et vidéos des enfants

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Les enfants présents viennent des fiches et de leurs
horaires ([familles-contrats.md](familles-contrats.md)) ; les réalisations, de la rubrique Activités
([activites.md](activites.md)).

## Fichiers

| Où | Quoi |
|---|---|
| `app/photos.py` | lecture : `dossiers_sources`, `lister` (tout ce qu'affiche la rubrique), `rangees`, `numeroter`, `_analyser` (date + empreinte, cache), `date_image`, `date_video`, `date_fichier` ; enfants : `enfants`, `presents`, `derniere_garde` ; actions : `ranger`, `modifier`, `rattacher`, `remettre_a_trier`, `ignorer`, `deposer`, `supprimer` (`corbeille`) ; images : `miniature`, `_image_video`, `chemin_a_trier`, `chemin_range` ; XMP : `ecrire_xmp`, `lire_xmp` ; profil : `definir_profil`, `retirer_profil`, `profils` ; `page_impression` |
| `app/parametres.py` | `dossiers_photos` (iCloud…), `marge_photos` (minutes), dossier principal (`parametres.dossier("photos")`, `"a_trier"`) |
| `app/main.py` | `/api/photos` (GET = `lister`), `/api/photos/ranger`, `/rattacher`, `/modifier`, `/remettre`, `/ignorer`, `/deposer` (fichiers de l'Explorateur), `/supprimer`, `/ouvrir`, `/miniature`, `/image`, `/imprimer` ; `/api/enfants/photo` (GET/POST : photo de profil) |
| `app/web/index.html` | section `#photos` : `.filtres-photos`, `#contenu-photos`, `#bouton-a-trier`, `#tri-photos` (panneau), `#barre-photos`, `#fenetre-supprimer` |
| `app/web/app.js` | partie « photos » : `lirePhotos`, `compterPhotos`, `afficherPhotos`, `remplirPhotos`, `rendreParTranches`, `afficherATrier`, `ouvrirATrier`, `choisirVueTri`, `afficherMisDeCote`, `afficherRangees`, `afficherCasesEnfants` ; déplacements : `enFile`, `finirVignette`, `rangerSelection`, `mettreDeCote`, `remettreRangees`, `rattacherPhotos`, `modifierEnPlace`, `depotOnglet`, `filtresDepot`, `deposerFichiers` ; sélection : `basculer`, `demarrerSelectionGlissee`, `majBarrePhotos` ; `menuPhoto`, `voirPhoto`, `confirmerSuppression`, `definirProfil`, `avatarEnfant` |
| `tests/test_photos.py` | dossier principal, tri et rangement, activités (fictif) |

Données : `donnees\photos.json` (compteur, index des numéros), `photos-analyse.json` (cache des dates), `profils\` —
données personnelles. Miniatures : `%LOCALAPPDATA%\assmat-gestion\miniatures`.

## Parcours

1. **Lecture** : `GET /api/photos` → `photos.lister()` : fichiers « à trier » des dossiers sources (date, enfants
   proposés par `presents`, `telephone`), mis de côté (hors horaires, ignorées), photos rangées par numéro, enfants
   (`enfants()`), réalisations. Côté page, une seule lecture partagée (`lirePhotos`).
2. **Ranger** : sélection + enfants (et/ou réalisation) → la page déplace d'abord la vignette (`donneesPhotos`), puis
   `enFile` → `POST /api/photos/ranger` par paquets de 4 → `photos.ranger` : copie par enfant (`_cibles`, `_creer`,
   HEIC → JPEG, XMP), numéro, puis suppression de l'original → `finirVignette` (numéro via `par_cle`).
3. **Après coup** : `modifier` (enfants ou réalisation d'une photo rangée), `rattacher` (réalisation seule),
   `remettre_a_trier`, `supprimer` (Corbeille).
4. **Images** : `/api/photos/miniature` (cache 400 px, image tirée d'une vidéo par ffmpeg) et `/api/photos/image`.

## Rangement (photos.py)

Dossiers sources = `dossiers_photos` (iCloud…) + « À trier » du dossier principal (dépôts depuis l'Explorateur,
copiés). Ranger **déplace** depuis la source (voulu : la photo quitte aussi iCloud et le téléphone). Rangement
`Photos et vidéos\Famille\Enfant\AAAA\PRÉNOM - Activité - Photo 0012.jpg`, une copie par enfant ; sans enfant mais avec
une réalisation : `Photos et vidéos\Réalisations\S0012 - Titre du 14 octobre 2026\Titre - Photo 0012.jpg`
(`photos.REALISATIONS`, `dossier_realisation` ; le dossier commence par l'identifiant, relu par `numeroter` pour un dépôt
à la main), quittée dès qu'un enfant est associé ; le numéro (`photos.json`, `compteur`) identifie la photo et figure
dans le nom (un fichier rangé sans numéro en reçoit un). HEIC → JPEG (pillow-heif), original dans
`Photos et vidéos\Format source\` (même arborescence, même nom). Numéro et activité aussi écrits en XMP dans le JPEG
(sans réencodage).

- Date : EXIF, sinon XMP, sinon date du fichier (`date_fichier` : plus ancienne entre création et modification ; seule
  lue pour un fichier iCloud non téléchargé), `date_du_fichier` le signale ; augmenter `VERSION_ANALYSE` quand la
  lecture change (cache relu).
- Enfants proposés = présents à l'heure de la photo (`donnees.en_vigueur`, horaires scolaires ou de vacances) ±
  `marge_photos` minutes ; aucun = « hors horaires », mis de côté.
- Doublons par empreinte SHA-1. Fichiers iCloud non téléchargés (attributs Windows « cloud ») jamais ouverts.
- Miniatures dans `%LOCALAPPDATA%\assmat-gestion\miniatures` ; vidéo : image tirée de la vidéo par ffmpeg (module
  `imageio-ffmpeg`, `_image_video`, vers 1 s, redressée), échec noté par un fichier `.aucune` ; une vidéo iCloud non
  téléchargée n'est jamais ouverte.
- Impression : page HTML (1, 4 ou 16 par page A4), aucun PDF enregistré.
- Reconnaissance des visages : reportée, et jamais par une application ou un service extérieur.
- Photo de profil d'un enfant (`photos.definir_profil`, carré de 256 px pris au centre, un peu vers le haut) :
  `donnees\profils\<id>.jpg`, version (date du fichier) dans `photos.enfants()["photo"]` et `photo_profil` de
  `/api/contrats` (jamais enregistrée dans la fiche) ; proposée (barre de sélection `#profil-rangees`, menu de la photo)
  seulement pour une photo rangée d'un seul enfant (`enfantSeul`). Partout, le rond d'un enfant passe par
  `avatarEnfant(prénom, id, version)` (photo, sinon initiale). Pas de lien « Désélectionner » : clic dans le vide.

## Rubrique Photos (interface)

Demande de Yannis : **peu de texte**, aides en `title` ou repliées.

- Barre de filtres compacte à gauche (`.filtres-photos` : recherche, enfants en groupes dépliables `photos.enfants()` —
  « derniers » gardés le dernier jour de garde, « mois » ces 31 jours, « autres » —, activités), photos rangées à
  droite. Pendant le tri (classes `tri-ouvert` / `glisse` sur `#tri-photos`), les lignes des enfants gardent leur taille
  (demande de Yannis : on dépose surtout dans la zone des photos ; un enfant survolé reste une cible).
- « À trier » = bouton fixe en bas à droite (`#bouton-a-trier`, pastille) qui ouvre un grand panneau (`ouvrirATrier`,
  Échap) à trois onglets (`vueTri`, `choisirVueTri`) : « À ranger », « Hors horaires », « Ignorées » (aperçus des
  deux derniers chargés seulement quand leur onglet est ouvert) ; on glisse des photos sur un onglet (`depotOnglet` :
  « Ignorées » ← à ranger ou hors horaires, « À ranger » ← hors horaires, ignorées ou rangées ; `mettreDeCote`) ; seuls la
  zone des photos à ranger (`#vue-tri-ranger`) et le bouton « À trier » reçoivent des photos rangées ou des fichiers de
  l'Explorateur, jamais tout le panneau ; une image glissée depuis la page transporte un « fichier » : ignoré
  (`glisseDepuisPage`), sinon la photo était dupliquée.
- Sélection (à trier OU rangées, jamais les deux) affichée dans `#barre-photos`, fixée en bas, pour ne jamais décaler
  les photos. Bouton maintenu sur le rond `.coche-vignette` puis glissé = sélection de la photo de départ à la dernière
  survolée (`demarrerSelectionGlissee`, retire si la photo de départ était choisie) ; ce geste ne lance jamais le
  glisser-déposer. Clic sur le fond (rien de cliquable dessous, `CLIC_UTILE`) = sélection annulée, sauf si ce clic
  ferme un menu.
- Clic bref sur la photo (hors du rond, sans Maj/Ctrl) : menu `menuPhoto` (Voir = visionneuse `voirPhoto`, ←/→/Échap ;
  Afficher dans le dossier ; Sélectionner ; Supprimer = `photos.supprimer`, Corbeille de Windows via `SHFileOperationW`,
  toutes les copies d'une photo rangée ; aussi bouton « Supprimer » des barres de sélection) ; clic maintenu =
  glisser-déposer.
- Toute suppression passe par `confirmerSuppression` (`#fenetre-supprimer`, jamais `confirm()`) : photos concernées
  en grand, avertissement « irréversible », téléphone cité si un fichier à trier vient d'un dossier source (`telephone`
  de `photos.lister`, faux pour « À trier »), focus sur Annuler ; la Corbeille reste en secours (choix de Yannis).
- Cibles du glisser : `[data-case-enfant]` (cases et pastilles de la barre) ; une photo rangée glissée sur le bouton ou
  le panneau « À trier » y retourne (`remettreRangees`). Des photos à trier glissées sur la zone des photos rangées
  (`#contenu-photos`) sont rangées avec les filtres choisis (enfant, réalisation : `filtresDepot`, bandeau
  `#depot-filtres`) ; sans filtre, la zone n'accepte rien. Glisser une photo rangée sur une réalisation du filtre
  (`[data-case-realisation]`, classe `glisse-rangees`) l'y rattache (voir [activites.md](activites.md)).
- Déplacements instantanés : ranger, remettre à trier, rattacher, modifier et supprimer changent d'abord `donneesPhotos`
  et la page (photo `enCours` : blanchie, roue `.roue`), puis les fichiers suivent dans une file (`enFile`) ;
  `finirVignette` colore la vignette (numéro via `par_cle` de `/api/photos/ranger`, clé via `/api/photos/remettre`) ;
  `afficherPhotos` attend la fin de la file puis relit tout ; une relecture partie avant un nouveau changement
  (`changementsPhotos`) ou doublée par une plus récente (`lecturePhotos`) est ignorée.
- Listes de vignettes (à trier, rangées, mises de côté) affichées par tranches (`rendreParTranches`, `TRANCHE_PHOTOS`,
  repère `.suite-photos` suivi par un IntersectionObserver ; pas de tranche tant que la barre de défilement est tenue,
  `barreTenue` : sous Windows, tirer au-delà du bout de la barre ramène la liste en haut) ; les listes de données
  (`donneesPhotos`) restent complètes : « Tout sélectionner », Maj + clic et les actions ne dépendent pas de ce qui est
  affiché.
- Une seule lecture partagée avec le tableau de bord (`lirePhotos`, `photosRendues`) : voir « Démarrage » dans
  [app/web/CLAUDE.md](../app/web/CLAUDE.md).
