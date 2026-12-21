# app/ — serveur Python

Vue d'ensemble du projet et règles impératives : [../CLAUDE.md](../CLAUDE.md). Page web : [web/CLAUDE.md](web/CLAUDE.md).

## Modules et fiche à lire avant de les modifier

| Module | Rôle | Fiche |
|---|---|---|
| `main.py` | serveur Flask, routes `/api/*`, ouverture du navigateur, `MODULES` installés au démarrage | ce fichier |
| `pajemploi.py` | pilotage de Pajemploi avec Playwright (un seul fil dédié + file de commandes) | [pajemploi.md](../documentation/pajemploi.md) |
| `bibliotheque.py` | analyse du dossier local, détection des bulletins présents, format des noms | [bulletins.md](../documentation/bulletins.md) |
| `impression.py` | impression des bulletins : nombre de pages de chaque PDF, images des pages (pypdfium2), assemblage en un seul PDF (pypdf) | [bulletins.md](../documentation/bulletins.md) |
| `parametres.py` | paramètres JSON (dont rubriques affichées « modules ») + mot de passe via keyring | ce fichier |
| `donnees.py` | profil (champs globaux des courriers), familles employeurs, fiches enfants/contrats et avenants, échéances (JSON dans `donnees\`) | [familles-contrats.md](../documentation/familles-contrats.md), [tableau-de-bord.md](../documentation/tableau-de-bord.md) |
| `revenus.py` | lecture des montants des bulletins PDF (pypdf, cache `donnees\revenus.json`), totaux | [revenus-impots.md](../documentation/revenus-impots.md) |
| `impots.py` | déclaration de revenus : barèmes SMIC / déduction 10 %, jours de garde proposés puis confirmés (`donnees\impots.json`), abattement, comparaison régime spécifique / classique | [revenus-impots.md](../documentation/revenus-impots.md) |
| `courriers.py` | demande de dérogation : texte proposé, page imprimable, PDF via Chromium sans fenêtre | [courriers.md](../documentation/courriers.md) |
| `contrat_travail.py` | contrat de travail : remplit le PDF officiel de l'Urssaf (`app/modeles/`) avec pypdf ; PDF d'avenant | [courriers.md](../documentation/courriers.md) |
| `chemins.py` | tous les emplacements (dépôt GitHub, branche stable, dossiers de données) | ce fichier |
| `principal.py` | dossier principal : passage (déplacement des anciens dossiers, progression), sauvegarde | ce fichier |
| `photos.py` | rubrique Photos : photos/vidéos à trier, enfants présents, rangement, numéros, impression | [photos.md](../documentation/photos.md) |
| `vacances.py` | vacances scolaires : calendrier officiel de l'académie (`donnees\vacances.json`) | [tableau-de-bord.md](../documentation/tableau-de-bord.md) |
| `ateliers.py` | rubrique Activités : modèles d'activités, réalisations datées, documents (`donnees\activites.json`) | [activites.md](../documentation/activites.md) |
| `icones.py` | icônes des sites d'activités (recherche sur le site, cache `donnees\icones\`) | [activites.md](../documentation/activites.md) |

Données personnelles (`donnees\*.json`, diagnostics) : jamais dans le dépôt (liste complète dans [../CLAUDE.md](../CLAUDE.md)).
Lire les fichiers texte en `utf-8-sig` (ceux écrits par PowerShell 5.1 commencent par un BOM).

## Un serveur par session Windows (main.py)

Plusieurs sessions Windows sur le même PC partagent les ports de `127.0.0.1`. Chaque session a donc
son serveur : port dérivé du nom d'utilisateur (repli sur un port libre) et jeton secret, tous deux dans
`%LOCALAPPDATA%\assmat-gestion\serveur.json`. Toute requête doit présenter le jeton (cookie posé à
l'ouverture via `/?jeton=…`, ou en-tête `X-Jeton`). `deja_lance()` vérifie l'identité (`/api/ping` renvoie
`assistante-maternelle:<utilisateur>`). Ne jamais revenir à un port fixe ni à une API sans jeton.
Les scripts (amorce.ps1) ne ferment que l'application de la session courante. Test : `tests/test_serveur.py`.

## Ouverture de la page (main.py)

`main.ouvrir_fenetre` lance Edge en mode application (`msedge --app=…`, profil Edge habituel : les sites d'activités
gardent leurs connexions), trouvé par `chemin_edge` (registre « App Paths », puis Program Files) ; sans Edge, navigateur
par défaut. « Quitter » tente `window.close()`. La fenêtre Edge a son propre bouton dans la barre des tâches, à côté de
l'icône épinglée. Les raccourcis qui lancent `main.py` sont créés par l'installateur (voir
[../scripts/CLAUDE.md](../scripts/CLAUDE.md)).

## Routes qui ouvrent des fichiers

`/api/ouvrir` et `/api/montrer` (`explorer /select,`) n'ouvrent que des fichiers connus (`fichier_connu` : bulletins de
la dernière analyse ou lus pour le tableau de bord, courriers créés pendant la session, `documents.json`), ou un
sous-dossier du dossier principal désigné par sa clé (`bulletins`, `courriers`, `photos`…). Ne jamais ouvrir un chemin
reçu de la page sans cette vérification. Les photos ont leurs propres routes (`/api/photos/ouvrir`).

## Paramètres et dossier principal (parametres.py, principal.py)

Dossier principal (`parametres.dossier_principal`, `parametres.SOUS_DOSSIERS`, `parametres.dossier(nom)`) : tout y
est créé (Bulletins de salaire, Courriers, Photos et vidéos, Activités, À trier, Sauvegarde). `dossier_bulletins` et
`dossier_courriers` en sont **déduits** par `parametres.charger()` ; `parametres.brut()` donne les valeurs
enregistrées (anciennes installations). Choisir ou changer ce dossier passe par `principal.lancer` (fil à part,
`/api/principal` suivi par la page) : fichiers déplacés un par un, original supprimé après vérification de la copie,
chemins de `documents.json` mis à jour (`donnees.renommer_documents`). Jamais par `/api/parametres`, qui ignore ce champ.

Réglages (`parametres.DEFAUTS`, `donnees\parametres.json`) : `identifiant` (Pajemploi ; mot de passe dans keyring),
`dossier_principal`, `dossier_bulletins` / `dossier_courriers` (déduits), `format_fichier`, `organisation`,
`periode_min`, `navigateur_visible`, `correspondances` (« NOM PAJEMPLOI = Dossier »), `modules`, `regime_impots`,
`dossiers_photos`, `marge_photos`, `academie`. Écrits par `POST /api/parametres` (`parametres.enregistrer`, seulement
les clés connues), page `#fonctionnalites` (`chargerParametres` dans app.js).

Rubriques affichées : `parametres.modules[nom]` (faux = rubrique masquée). Clés : `activites` = sites d'activités
(rubrique « Accès rapide »), `ateliers` = Activités, `photos` = Photos.
