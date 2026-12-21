# CLAUDE.md — assmat-gestion

Application Windows locale (serveur Flask local, un par session Windows, + page web) pour centraliser les démarches
d'une assistante maternelle. Première fonctionnalité : récupérer et ranger les bulletins de salaire Pajemploi.
Utilisatrice finale non technicienne, sur une **autre session Windows** que celle du développeur.

## Règles impératives

- **Aucune trace d'une personne réelle** dans le dépôt (code, tests, exemples, placeholders, commits) :
  utiliser des noms génériques (Dupont, Martin, Durand, Bernard, Petit…). Le dépôt est **public**.
- Aucun identifiant, mot de passe ou donnée personnelle dans les fichiers : le mot de passe Pajemploi est dans
  le Gestionnaire d'identifiants Windows (`keyring`, service `AssistanteMaternelle-Pajemploi`).
- Les fichiers de `donnees\` (`profil.json`, `profils\` (photos des enfants), `familles.json`, `contrats.json`,
  `revenus.json`, `impots.json`, `brouillons.json`, `documents.json`, `sites.json`, `activites.json`, `photos.json`,
  `photos-analyse.json`, `vacances.json`, `pajemploi.json`) et les diagnostics (`journaux\diagnostics`) contiennent des
  données personnelles réelles : **jamais dans le dépôt**. Reproduire un cas réel dans `tests/` avec des noms fictifs.
- Interface, messages, commentaires et documentation **en français**, compréhensibles par une non-technicienne.
- Ne jamais écrire dans les dossiers de l'utilisatrice finale pour tester : utiliser un dossier `_test/`
  (ignoré par git) dans ce dépôt.
- Pajemploi refuse les navigateurs headless : ne pas contourner autrement la détection du site
  (voir [documentation/pajemploi.md](documentation/pajemploi.md)).

## Carte de la documentation (du plus général au plus spécifique)

Ce fichier donne la vue d'ensemble. Chaque dossier a son propre `CLAUDE.md`, chargé automatiquement dès qu'on lit un
fichier de ce dossier ; les fiches de `documentation/` décrivent une fonctionnalité de bout en bout (serveur + page) et
sont à **lire avant de modifier** la fonctionnalité concernée.

| Niveau | Fichier | Contenu |
|---|---|---|
| Dossier | [app/CLAUDE.md](app/CLAUDE.md) | serveur Python : rôle des modules, serveur par session (port, jeton), ouverture d'Edge, paramètres et dossier principal, données JSON |
| Dossier | [app/web/CLAUDE.md](app/web/CLAUDE.md) | page web : mise en page, couleurs, pictogrammes, chargements, démarrage, formulaires |
| Dossier | [scripts/CLAUDE.md](scripts/CLAUDE.md) | installation, mise à jour, vérification (PowerShell 5.1, `.bat`, encodages, raccourcis) |
| Dossier | [distribution/CLAUDE.md](distribution/CLAUDE.md) | renvoie à scripts/CLAUDE.md |
| Dossier | [tests/CLAUDE.md](tests/CLAUDE.md) | liste des tests, ce que chacun vérifie, pièges pour les lancer |
| Fiche | [documentation/pajemploi.md](documentation/pajemploi.md) | connexion, API des bulletins, fil Playwright, mémoire des vérifications, diagnostics |
| Fiche | [documentation/bulletins.md](documentation/bulletins.md) | classement et noms des fichiers, classeur, menu d'une case, impression |
| Fiche | [documentation/familles-contrats.md](documentation/familles-contrats.md) | familles employeurs, fiches enfants, avenants, horaires, assistant « Ajouter un enfant » |
| Fiche | [documentation/courriers.md](documentation/courriers.md) | contrat de travail Urssaf, PDF d'avenant, demande de dérogation |
| Fiche | [documentation/revenus-impots.md](documentation/revenus-impots.md) | montants lus dans les bulletins, déclaration de revenus, barèmes |
| Fiche | [documentation/tableau-de-bord.md](documentation/tableau-de-bord.md) | tableau de bord, « À faire », échéances, agenda, vacances scolaires |
| Fiche | [documentation/photos.md](documentation/photos.md) | tri, rangement, numéros, doublons, rubrique Photos (glisser-déposer, suppression) |
| Fiche | [documentation/activites.md](documentation/activites.md) | activités et réalisations, icônes, sites d'activités (« Accès rapide ») |

Chaque fiche suit le même plan : **Fichiers** (modules Python, routes, fonctions de app.js, données, tests), **Parcours**
(ce qui se passe, étape par étape, du clic dans la page jusqu'aux fichiers), puis **Règles et pièges**. Pour comprendre
comment marche une fonctionnalité, commencer par sa fiche plutôt que par une lecture complète du code : elle dit quels
fichiers et quelles fonctions ouvrir.

**Tenir cette documentation à jour** : un changement de comportement se note dans le fichier le plus spécifique qui le
concerne (fiche thématique, sinon `CLAUDE.md` du dossier) ; ce fichier-ci ne reçoit que ce qui vaut pour tout le
projet. Une nouvelle fonctionnalité d'ampleur = une nouvelle fiche, ajoutée au tableau ci-dessus.

## Organisation

```
app/                 code Python (lancé par app/main.py)          → app/CLAUDE.md
  web/               index.html, app.js, style.css                 → app/web/CLAUDE.md
  modeles/           PDF officiel du contrat de travail (Urssaf)
scripts/             installer.ps1, verifier.ps1, commun.ps1       → scripts/CLAUDE.md
distribution/        ce que l'on copie dans le dossier « Programme » de l'utilisatrice
  Executables/       amorce.ps1 (télécharge stable.zip puis lance installer.ps1), Installer.bat,
                     Mettre a jour.bat, Verifier.bat
documentation/       fiches thématiques (voir la carte ci-dessus)
Lancer.bat           lance l'application (utilisé par amorce.ps1 après une mise à jour)
VERSION              numéro de version comparé à celui de la branche stable (bandeau de mise à jour)
tests/               scripts de test autonomes (pas de pytest)  → tests/CLAUDE.md
outils/              creer_icone.py (icône du raccourci tirée du logo)
```

Sur le poste de l'utilisatrice, tout est dans `%LOCALAPPDATA%\assmat-gestion\` : `application\` (code,
remplacé à chaque mise à jour par robocopy /MIR), `python\` (venv), `navigateurs\` (Chromium Playwright),
`profil-navigateur\` (cookies : appareil reconnu par Pajemploi), `donnees\parametres.json`, `journaux\`
(dont `diagnostics\`). `ASSMAT_BASE` permet de rediriger ce dossier (tests). Ne pas mettre ces éléments
dans OneDrive : l'installation de Chromium y échoue.

## Branches et publication

- `main` : développement. `stable` : version téléchargée par l'installateur et la mise à jour.
- Publier : augmenter `VERSION`, ajouter en tête de `app/web/notes-versions.json` une entrée (version, date,
  titre, nouveautés rédigées pour l'utilisatrice, sans jargon) — elle s'affiche dans « À propos » et dans
  l'annonce de mise à jour —, committer sur `main`, puis
  `git checkout stable && git merge --ff-only main && git push && git checkout main`.
- Ne pousser sur `stable` que si les tests passent : c'est immédiatement distribué.
- Version publiée lue par `lire_stable` (main.py) : API GitHub d'abord, car raw.githubusercontent.com garde ses fichiers
  5 minutes en cache (une version tout juste publiée n'était pas vue) ; repli sur raw avec un paramètre `?t=`.

## Tests et lancement

```bash
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
.venv\Scripts\python app\main.py                     # lancer l'application
```

La liste des tests et ce que chacun vérifie sont dans [tests/CLAUDE.md](tests/CLAUDE.md).

## Règles qui touchent plusieurs dossiers

- **Nouveau module Python** : l'ajouter à `requirements.txt` ET à `main.MODULES` (installé au démarrage s'il
  manque, car une mise à jour peut ne pas avoir relancé pip : cas réel de pypdf en 1.4.0) et à `$ModulesImport`
  (`commun.ps1`, utilisé par l'installateur et `verifier.ps1`). Une `ImportError` à la lecture d'un bulletin n'est jamais
  mise en cache (`revenus.MODULE_ABSENT`). Toute dépendance nouvelle passe par `requirements.txt` : sinon elle ne serait
  pas installée à la mise à jour (voir [scripts/CLAUDE.md](scripts/CLAUDE.md)).
- **Plusieurs sessions Windows sur le même PC** : un serveur par session, port dérivé du nom d'utilisateur et jeton
  secret. Ne jamais revenir à un port fixe ni à une API sans jeton (détails dans [app/CLAUDE.md](app/CLAUDE.md)).
- Fichiers texte écrits par PowerShell 5.1 : BOM en tête ; côté Python, lire en `utf-8-sig`
  (voir [scripts/CLAUDE.md](scripts/CLAUDE.md)).
- « À propos > Comment fonctionne l'application » explique d'où viennent les chiffres, la connexion à Pajemploi
  et chaque calcul : le tenir à jour quand un calcul ou une source change.
- Choix de Yannis (développeur) signalés dans les fiches : ne pas les défaire sans qu'il le demande.
