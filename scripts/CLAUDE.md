# scripts/ (et distribution/) — installation, mise à jour, vérification

Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Ces scripts tournent sur le poste de l'utilisatrice (Windows,
PowerShell 5.1), depuis `%LOCALAPPDATA%\assmat-gestion\application\scripts\`.

## Fichiers et enchaînement

| Fichier | Rôle |
|---|---|
| `distribution/Executables/Installer.bat` | `amorce.ps1 -Complet` (installation ou réparation : tout revérifié) |
| `distribution/Executables/Mettre a jour.bat` | `amorce.ps1` (mise à jour simplifiée) |
| `distribution/Executables/Verifier.bat` | lance `scripts\verifier.ps1` de l'application installée |
| `distribution/Executables/amorce.ps1` | télécharge `stable.zip` depuis GitHub (ou `-Source` local pour les tests), remplace `application\` (robocopy /MIR), lance `installer.ps1` ; `-Relancer` rouvre l'application (mise à jour depuis la page : `POST /api/mettre-a-jour` dans main.py) ; ne ferme que l'application de la session courante |
| `scripts/installer.ps1` | Python (venv `python\`), modules (`requirements.txt`), Chromium Playwright (`navigateurs\`), raccourcis, `installation.json`, puis `verifier.ps1` |
| `scripts/verifier.ps1` | contrôle de l'installation (`-Rapide` à la fin d'une mise à jour sans changement de Chromium) |
| `scripts/commun.ps1` | fonctions partagées (`Ecrire-*`, `Dossier-Programme`, `Trouver-Python`) et `$ModulesImport` |
| `Lancer.bat` (racine) | lance `pythonw.exe app\main.py` ; utilisé par amorce.ps1 pour la relance après mise à jour |

Le dossier « Programme » choisi par l'utilisatrice est retenu dans `dossier-programme.txt` (lu par main.py,
`FICHIER_PROGRAMME`).

## Mise à jour simplifiée

`installer.ps1` compare la version installée à la nouvelle grâce à `%LOCALAPPDATA%\assmat-gestion\installation.json`
(version, empreinte de `requirements.txt` sans fins de ligne ni commentaires, version de Playwright), écrit seulement
après la réussite des modules et de Chromium. Même empreinte et modules importables : pas de pip ; même Playwright et
dossier `chromium-*` présent : pas de `playwright install`, et `verifier.ps1 -Rapide` (ni lancement de Chromium, ni
recherche de version sur GitHub). Toute dépendance nouvelle passe donc par `requirements.txt` (sinon elle ne serait pas
installée à la mise à jour). `Installer.bat` passe `-Complet` (amorce → installer) : tout est revérifié, pip mis à jour,
Chromium réinstallé si besoin (réparation). Sans bilan (première installation, ou mise à jour depuis une version
antérieure à 1.11.21) : vérification complète.

Nouveau module Python : `requirements.txt` + `main.MODULES` + `$ModulesImport` (`commun.ps1`).

## Raccourcis

`Creer-Raccourci` (installer.ps1) : dossier Programme + menu Démarrer, cible **`pythonw.exe` + `app\main.py`**
(`$PythonwVenv`, `$ScriptPrincipal`) et non `Lancer.bat` : Windows ne propose pas d'épingler un raccourci vers un .bat.
Icône : `app\web\icone.ico` (`IconLocation`), recréée par `outils/creer_icone.py` si le logo change.

## Pièges PowerShell 5.1 et .bat

- Les `.ps1` doivent être en **UTF-8 avec BOM** (accents), les `.bat`/`.ps1` en CRLF (`.gitattributes`). Dans les
  scripts, `$ErrorActionPreference = "Continue"` (py/pip écrivent sur stderr) : vérifier `$LASTEXITCODE` et mettre
  `-ErrorAction Stop` sur les cmdlets critiques.
- Détection de Python : utiliser `py -0p` (liste sans installer) ; ne jamais appeler `py -3.x` (le gestionnaire Python
  récent peut proposer une installation et bloquer). Ne pas utiliser de joker + `-Recurse` sur `C:\` (parcours du disque
  entier).
- Fichiers texte écrits par PowerShell 5.1 (`Set-Content -Encoding UTF8`) : BOM en tête. Côté Python, lire en
  `utf-8-sig` ; côté PowerShell, écrire avec `[IO.File]::WriteAllText(..., UTF8Encoding $false)`. Un BOM dans
  `dossier-programme.txt` cassait la mise à jour (« lecteur nommé C » introuvable, installer.ps1 jamais lancé).
- `.bat` : texte ASCII uniquement ; une mise à jour peut réécrire le `.bat` en cours d'exécution, d'où `& exit /b` sur
  la même ligne que l'appel PowerShell.
- Ne pas installer dans OneDrive : l'installation de Chromium y échoue.

## Tester sans toucher au vrai poste

Dans PowerShell, définir `$env:LOCALAPPDATA` vers `_test\...\localappdata`, puis lancer
`distribution\Executables\amorce.ps1 -Source <racine du dépôt> -DossierProgramme <_test\...\Programme>`.
