# Courriers : contrat de travail, avenants, demande de dérogation

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Données utilisées (profil, familles, fiches enfants,
avenants) : [familles-contrats.md](familles-contrats.md).

## Fichiers

| Où | Quoi |
|---|---|
| `app/contrat_travail.py` | contrat Urssaf : `valeurs_assmat`, `valeurs_contrat`, `manquants`, `remplir` (dictionnaires des cases en tête) ; `versions`, `changements`, `numero_avenant`, `html_avenant` ; calculs `semaine_type`, `mensualisation`, `semaines_ecole`, `entretien_par_jour` |
| `app/courriers.py` | dérogation : `proposer_derogation`, `emplois_du_temps`, `html_derogation`, `vacances_academie` ; `generer_pdf` (Chromium sans fenêtre), `nom_fichier` |
| `app/modeles/Contrat-CDI-Pajemploi-Ama.pdf` | modèle officiel remplissable de l'Urssaf (« Sept. 2026 ») |
| `app/donnees.py` | `profil` (champs globaux des courriers), `ajouter_document` (chaque PDF créé est rattaché à la fiche enfant) |
| `app/main.py` | `/api/profil`, `/api/courriers/derogation` (texte proposé), `/api/courriers/apercu` (HTML), `/api/courriers/pdf`, `/api/contrat-travail`, `/api/avenant-pdf` |
| `app/web/app.js` | « courriers » : `preparerCourriers`, `choisirModele`, `texteCourrier`, `rafraichirApercu`, `expliquerContratTravail` ; `creerContratTravail` (depuis la fiche enfant) ; « mon profil » : `chargerProfil` |
| `tests/` | `test_courriers.py` (dérogation, PDF), `test_contrat_travail.py` (champs du modèle, cas 1 et 2) |

Les PDF sont enregistrés dans le dossier « Courriers » du dossier principal (`dossier_courriers()` de main.py) et notés
dans `courriers_generes` pendant la session, et dans `documents.json` quand ils concernent un enfant : c'est ce qui les
rend ouvrables par `/api/ouvrir` (`fichier_connu`).

## Parcours

- **Contrat de travail** : `POST /api/contrat-travail {contrat_id?}` → avec une fiche :
  `valeurs_contrat(profil, famille, fiche, taux_net)` (conditions en vigueur au début du contrat) ; sans fiche : version
  à remplir `valeurs_assmat(profil)` → `remplir(valeurs, cible)` → document ajouté à la fiche. La réponse liste les
  rubriques `manquants` à compléter. Fichier ouvert ailleurs : 409 avec un message clair.
- **Avenant** : `POST /api/avenant-pdf {contrat_id, avenant_id}` → `html_avenant` (ne cite que `changements()`) →
  `courriers.generer_pdf` → « Avenant n° N - Prénom Nom.pdf ».
- **Dérogation** : la page envoie une saisie minimale → `POST /api/courriers/derogation` propose le texte ;
  l'utilisatrice le retouche ; aperçu `POST /api/courriers/apercu` ; PDF `POST /api/courriers/pdf`.

## Règles et pièges

- Contrat de travail : on **remplit les champs** du PDF remplissable de l'Urssaf (`app/modeles/Contrat-CDI-Pajemploi-Ama.pdf`,
  modèle « Sept. 2026 »), sans le réécrire ; les champs restent modifiables (`NeedAppearances`). Cases à cocher / boutons
  radio : valeur = nom de l'apparence (`/Choix1`, `/2`, `/Oui`…), voir les dictionnaires en tête du module. Quand l'Urssaf
  change le modèle : remplacer le PDF, vérifier les noms de champs (`test_contrat_travail.py` échoue si un nom n'existe
  plus). Version à remplir = `valeurs_assmat` (profil seul) ; version complète = `valeurs_contrat` (conditions en vigueur
  au début du contrat). PDF dans le dossier des courriers.
- `contrat_travail.versions` ajoute début, fin et `duree_courte` à chaque version (avenants). PDF de l'avenant :
  `contrat_travail.html_avenant` (HTML imprimé par Chromium), ne cite que `changements()`, plus les valeurs calculées qui
  changent (salaire mensuel…).
- Courriers datés : conditions lues par `donnees.en_vigueur` à la date du courrier, jamais `horaires_*` directement.
  `horaires_vacances` vide = mêmes horaires qu'en période scolaire.
- Vacances citées dans la dérogation : `courriers.vacances_academie` (académie des Paramètres, dates de
  [vacances.py](tableau-de-bord.md)), avant l'ancien repli sur `zone_vacances` du profil.
- Pictogrammes et couleur des courriers : catégorie « Mes démarches » (mauve), voir [app/web/CLAUDE.md](../app/web/CLAUDE.md).
