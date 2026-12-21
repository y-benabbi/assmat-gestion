# Familles employeurs, fiches enfants et avenants

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Documents produits à partir de ces fiches (contrat de
travail, PDF d'avenant, dérogation) : [courriers.md](courriers.md). Usage des horaires pour les impôts :
[revenus-impots.md](revenus-impots.md) ; pour les photos : [photos.md](photos.md).

## Fichiers

| Où | Quoi |
|---|---|
| `app/donnees.py` | `familles`, `enregistrer_famille`, `completer_familles`, `supprimer_famille` (`CHAMPS_FAMILLE`) ; `contrats(jour)`, `en_vigueur`, `enregistrer_contrat`, `supprimer_contrat` (`MODIFIABLES` = conditions qu'un avenant peut changer) ; `brouillons` ; `documents`, `ajouter_document` ; `mois_accueil`, `semaines_periode`, `age_texte` |
| `app/revenus.py` | `lire_employeur`, `lire_bloc_employeur` (parent et adresse lus dans les bulletins), `taux_net` |
| `app/main.py` | `/api/familles` (GET complète d'abord les familles des bulletins), `/api/familles/supprimer`, `/api/contrats`, `/api/contrats/supprimer`, `/api/brouillons`, `/api/brouillons/supprimer`, `/api/suggestions`, `/api/documents` |
| `app/web/index.html` | section `#contrats` : liste « Familles et contrats », `#form-famille`, `#form-contrat` (assistant, étapes `[data-etape]`) |
| `app/web/app.js` | partie « contrats » : horaires (`lirePlages`, `ecrireHoraires`, `lireHoraires`, `resumeSemaine`), calculs (`calcule`, `afficherNetHoraire`, `calculerEntretien`, `entretienParJour`, `calculsVersion`, `mensuel`), durée courte (`moisEntre`, `periodeAccueil`), essai, adaptation ; versions (`enVigueur`, `sauverVersion`, `chargerVersion`, `versionsDe`, `actualiserRetablir`) ; liste (`afficherContrats`, `carteEnfant`, `dossierEnfant`, `editerFamille`, `fermerFamille`) ; assistant (`modeAssistant`, `allerEtape`, `etapeValide`, `demarrerAssistant`, brouillons, `afficherRecapitulatif`) ; suggestions (`chargerSuggestions`, `proposerSelonFamille`) |
| `tests/test_contrats.py` | avenants : conditions en vigueur à une date |

Données : `donnees\familles.json`, `contrats.json` (fiches enfants et leurs avenants), `brouillons.json`,
`documents.json` — données personnelles, jamais dans le dépôt.

## Parcours

1. **Ouverture de la rubrique** (`afficherContrats`) : `GET /api/familles` (qui appelle d'abord
   `donnees.completer_familles(revenus.releve(...))`), `GET /api/contrats` (avec `photo_profil`), `GET /api/brouillons`.
   Chaque famille est un `<details>` ; ses enfants, des cartes (`carteEnfant`) qui se déplient (`dossierEnfant`).
2. **Ajouter un enfant** : `ouvrirAssistant` / `demarrerAssistant` → `#form-contrat` en plein écran, étape par étape
   (`allerEtape`, `etapeValide`) ; à l'enregistrement, la famille (`f_*`) est créée ou mise à jour
   (`POST /api/familles`), puis la fiche enfant (`POST /api/contrats`), et le brouillon supprimé.
3. **Avenant** : même assistant en mode « avenant » ; la version saisie s'ajoute à `avenants` de la fiche.
4. **Lire les conditions à une date** : côté serveur, toujours `donnees.en_vigueur(c, jour)` / `donnees.contrats(jour)` ;
   côté page, `enVigueur`.

## Familles

- Familles employeurs (`familles.json`, `donnees.CHAMPS_FAMILLE`) : créées avant les fiches enfants, qui s'y
  rattachent par le **nom** (`contrat["famille"]`, aussi nom du dossier des bulletins). Renommer une famille
  renomme ses fiches enfants ; une famille avec des enfants ne peut pas être supprimée. `donnees.familles()` ajoute
  (id vide) les familles citées par d'anciennes fiches enfants sans fiche famille.
  `donnees.completer_familles` (appelé par `GET /api/familles`) crée la fiche des familles des bulletins et
  remplit les champs **vides** (parent, adresse, n° employeur) d'après `fiche_employeur` du bulletin le plus récent
  (`revenus.lire_bloc_employeur` : nom, adresse jusqu'à la ligne « CP VILLE », « N°Employeur … »).
- Nom d'une famille : affiché = `parent1_nom` (parent qui gère le contrat) ; `nom` enregistré = clé reliant la
  famille au dossier de ses bulletins et aux fiches enfants (`contrat["famille"]`). Une famille saisie à la main
  reçoit `nom` = `parent1_nom` ; celui d'une famille existante ne change plus (le formulaire n'a pas de champ « nom »).
- Autocomplétion des fiches : `/api/suggestions` (familles des dossiers de bulletins, `employeur` lu sur chaque
  bulletin par `revenus.lire_employeur` — ligne qui suit « Référence employeur », jamais le premier
  « MADAME » qui est l'assistante maternelle —, employeur et prénoms des enfants de l'état Pajemploi, autres fiches),
  via des `<datalist>`.

## Conditions d'accueil (fiche enfant)

- Fiche enfant, avenants : `avenants` = liste datée ({id, date, motif} + toutes les conditions de
  `donnees.MODIFIABLES`, pas seulement celles qui changent). `donnees.en_vigueur(c, jour)` /
  `donnees.contrats(jour)` donnent les conditions applicables à une date : échéances, courriers (date du courrier)
  et impôts (jour par jour) les utilisent ; ne pas lire directement `horaires_*` d'une fiche pour une date donnée.
- Horaires saisis avec des champs `type=time` (arrivée/départ, deuxième plage « coupure »), enregistrés au format
  texte « 8h00-12h00 / 13h30-17h00 » (lu par `impots.duree` et les courriers). Résumé : heures par semaine,
  heures mensualisées (× 52 ÷ 12) en année complète.
- `horaires_vacances` vide signifie « mêmes horaires qu'en période scolaire » (case
  « Horaires différents pendant les vacances » décochée) ; les courriers reprennent alors `horaires_scolaire`.
- Semaines d'accueil par an : nombre exact saisi (1 à 52), heures mensualisées = heures/semaine × semaines ÷ 12 ;
  horaires de vacances différents : semaines comptées d'abord à l'école (`SEMAINES_ECOLE` = 36 dans app.js).
  Accueil prévu sur moins d'un an (`duree_courte` = « oui », case `#duree-courte` de l'étape « Début ») : durée en mois
  (`#duree-mois`, non enregistrée) ⇄ dernier jour (`#fin-prevue`, recopié dans `fin`) ; `donnees.mois_accueil` /
  `moisEntre` (mois arrondis) et `donnees.semaines_periode` / `periodeAccueil` (jours ÷ 7 arrondis) : mensualisation
  ÷ nombre de mois, semaines plafonnées à celles de la période, cas n° 1 du PDF si toutes les semaines sont travaillées
  (la période et le calcul sont écrits dans les conditions particulières), impôts : jours prévus × semaines ÷ semaines
  de la période. `contrat_travail.versions` ajoute début, fin et `duree_courte` à chaque version (avenants).
  Salaire net indicatif = brut × `revenus.taux_net` (6 derniers bulletins lus, 0,78 sinon), fourni par
  `/api/suggestions`.
- Indemnité d'entretien : saisie à l'heure (`entretien_horaire`) ; montant d'une journée = horaire × durée (2,65 € au moins,
  `entretien_par_jour` / `entretienParJour`) ; `entretien_jour` (champ caché, journée moyenne de la période scolaire) sert
  aux estimations par mois et n'est jamais comparé entre versions (`COMPAREES`). Ancienne fiche : horaire = par jour ÷ journée
  la plus longue (`versionsDe`). Résumé et PDF d'un avenant citent aussi les valeurs calculées qui changent (`calculsVersion`,
  `changements`). Plages horaires : outils au-dessus, à droite ; la croix d'une coupure la retire ; toute action d'outil
  émet `input` (`horairesChanges`).

## Assistant « Ajouter un enfant »

- `#form-contrat` en classe `assistant` (plein écran) ; chaque `[data-etape]` (avec `data-titre`) est une étape, dans
  l'ordre du DOM. Les champs `data-requis` ne sont obligatoires que dans l'assistant (les anciennes fiches restent
  enregistrables). Les champs `f_*` (parent employeur) vont dans la fiche famille, créée ou mise à jour avant la fiche
  enfant. Modifier une fiche existante reste un formulaire en ligne.
- Brouillons dans `donnees\brouillons.json` (`donnees.brouillons()`, routes `/api/brouillons`), jamais
  comptés comme fiches ; supprimés à l'enregistrement de la fiche.
- Champs calculés : `<div class="champ-calcule">` avec `<output>` (fonction JS `calcule(id, valeur, aide)`). Dans
  `.grille-champs`, chaque enfant occupe 3 lignes en `subgrid` (intitulé / champ / aide) pour que les champs d'une ligne
  s'alignent : `marquerChamps` regroupe le texte du libellé dans `.intitule`.
- `essai` = « 2 mois », « 6 semaines »… ou « aucune ». Heures complémentaires : % (`#taux-complementaire`, non
  enregistré) ⇄ `tarif_complementaire` ; heures majorées : `taux_majoration` ⇄ `#tarif-majore` (non enregistré) ;
  `afficherNetHoraire(source)` recalcule l'autre champ.
- Trois modes (`modeSaisie`) : « nouveau », « modification », « avenant » (étapes `ETAPES_AVENANT`, seule la date
  d'effet est obligatoire). En mode « modification » : `#assistant-enregistrer` dès qu'un champ change. En mode avenant,
  `actualiserRetablir()` affiche ↺ (`data-retablir`) à côté de chaque condition différente de la version précédente.

## Liste « Familles et contrats »

Chaque famille en `<details>`, repliée par défaut (`famillesOuvertes` : ouvertes pendant la session ; la recherche
ouvre les familles trouvées) ; « Modifier la famille » place `#form-famille` (classe `dans-famille`) dans l'encadré, à
la place de `.infos-famille` (`fermerFamille()` les rétablit) ; un clic sur un enfant déplie sa carte (`enfantOuvert`,
`dossierEnfant`) : contrat en vigueur aujourd'hui, historique (contrat puis avenants), documents
(`donnees\documents.json`, `/api/documents`, ajoutés à chaque PDF créé) et actions. Rond de l'enfant :
`avatarEnfant(prénom, id, version)` (photo de profil, voir [photos.md](photos.md)).
