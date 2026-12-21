# Activités, réalisations et sites d'activités (« Accès rapide »)

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Photos rattachées aux réalisations :
[photos.md](photos.md).

Attention aux noms : la rubrique « Activités » (ateliers) a l'onglet et la clé de module `ateliers` ; les sites
d'activités forment la rubrique « Accès rapide » (onglet `acces-rapide`) mais gardent la clé de module `activites`
(paramètres existants).

## Fichiers

| Où | Quoi |
|---|---|
| `app/ateliers.py` | `activites`, `activite`, `enregistrer` (renomme le dossier si le titre change), `supprimer` ; réalisations : `ajouter_seance`, `modifier_seance`, `supprimer_seance`, `seance` ; documents : `dossier`, `documents`, `ajouter_document` ; `echeances` |
| `app/photos.py` | `rattacher`, `dossier_realisation`, `_seance_infos` (photos d'une réalisation) |
| `app/donnees.py` | `sites`, `enregistrer_sites` (`SITES_DEFAUT`) |
| `app/icones.py` | `icone(url)` (cache `donnees\icones\`), `candidats` |
| `app/main.py` | `/api/ateliers` (GET : activités + documents + photos, `sans_realisation`), `/api/ateliers/supprimer`, `/api/ateliers/seance` (`/modifier`, `/supprimer`), `/api/ateliers/document`, `/api/ateliers/ouvrir` ; `/api/sites` (GET/POST), `/api/icone-site?url=` |
| `app/web/app.js` | « activités et réalisations » : `afficherAteliers`, `choisirVueAteliers`, `afficherFicheActivite`, `envoyerDocuments`, `actionAteliers`, `cochePrepare`, `afficherRealisations`, `carteRealisation`, `afficherJourRealisations` ; icônes : `ICONES_ACTIVITES`, `iconeProposee`, `iconeActivite`, `nomRealisation` ; « sites d'activités » : `afficherSites`, `tuileSite`, `couleurPrincipale`, `editerSite`, `enregistrerSites` |
| `tests/` | `test_photos.py` (activités comprises), `test_icones.py` (sites imités en local, cache) |

Données : `donnees\activites.json`, `sites.json`, `icones\` — documents des activités dans `Activités\<Titre>` du
dossier principal.

## Activités et réalisations (ateliers.py)

- Bien distinguer l'**activité** (modèle : titre, description, `a_preparer`, documents dans `Activités\<Titre>`,
  ajoutables dès la création — gardés dans `documentsEnAttente` puis envoyés après l'enregistrement) et la
  **réalisation** (une activité à une date, plusieurs possibles le même jour, même pour une activité :
  `ajouter_seance(…, nouvelle=True)` depuis le calendrier ; appelée « séance » dans les données et le code : `seances`,
  `S0001`), qui porte `prepare` et apparaît dans les échéances (« Réalisation : … », type `activite`).
- Rubrique en deux onglets (`vueAteliers`) : « Activités » (liste + fiche) et « Réalisations » (grand calendrier du
  mois, un clic sur un jour montre ses réalisations en détail : à préparer, documents, photos rangées avec elles).
- Partout où une réalisation est proposée (filtre « Réalisations » des photos : celles qui ont des photos et toutes les
  passées ; barre de tri), elle s'appelle « [titre] du [date] » (`nomRealisation`).
- Les photos rangées avec une réalisation y sont rattachées (choisie ou créée depuis la barre de tri). Une photo déjà
  rangée se rattache après coup (`photos.rattacher`, enfants inchangés) : en la glissant sur une réalisation du filtre
  (`[data-case-realisation]`, classe `glisse-rangees`), ou depuis le détail d'une réalisation, qui propose les photos du
  même jour sans réalisation (`sans_realisation` de `/api/ateliers`).
- Supprimer une activité la retire de la liste ; son dossier de documents et les photos rangées restent.
- Icônes des activités : `ICONES_ACTIVITES` en tête de app.js ([clé, nom, mots du titre, dessin], ajoutées à `PICTOS` en
  `a-<clé>`), même trait que les autres pictogrammes. Champ `icone` de l'activité ; vide = proposée d'après le titre
  (`iconeProposee`). Affichée dans la liste, le calendrier, les réalisations et le filtre des photos (`iconeActivite`).

## Sites d'activités (« Accès rapide »)

- `donnees.sites()` (`donnees\sites.json`, `SITES_DEFAUT` tant qu'il n'existe pas ; `enregistrer_sites(None)` les
  remet), routes `/api/sites`. Tuiles carrées (`tuileSite`) sur le tableau de bord, dans la rubrique et en miniature
  dans l'en-tête (`#sites-entete`).
- Icône du site servie par `/api/icone-site?url=` (seulement pour une adresse de la liste) : `icones.py` la cherche sur
  le site (plus grande `<link rel=…icon>` de la page, puis `/apple-touch-icon.png`, `/favicon.ico`, SVG en dernier), la
  garde dans `donnees\icones\` (une par nom de domaine ; absence notée, réessayée après 7 jours). ≥ 96 px : remplit la
  tuile ; plus petite : centrée ; dès qu'une icône s'affiche, l'initiale est masquée (`.avec-image`) et le fond
  (transparence comprise) est un blanc teinté de la couleur principale du logo (`couleurPrincipale` sur un canvas,
  `fondTeinte`) ; aucune : initiale sur un pastel.
- Les sites s'ouvrent dans le profil Edge habituel (connexions gardées), voir [app/CLAUDE.md](../app/CLAUDE.md).
