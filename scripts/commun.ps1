# Fonctions partagées par l'installateur et le vérificateur.
#
# Les programmes externes (py, pip, winget...) écrivent des messages ordinaires sur la
# sortie d'erreur : on ne s'arrête donc pas sur ces messages, chaque étape vérifie
# elle-même son code de retour ($LASTEXITCODE) et les cmdlets importantes utilisent
# -ErrorAction Stop.

$ErrorActionPreference = "Continue"
$Base = Join-Path $env:LOCALAPPDATA "assmat-gestion"
$Racine = Split-Path -Parent $PSScriptRoot          # dossier « application » (le code)
$Venv = Join-Path $Base "python"
$PythonVenv = Join-Path $Venv "Scripts\python.exe"
$Lanceur = Join-Path $Racine "Lancer.bat"
# Le raccourci vise directement pythonw.exe (un programme, pas un .bat) : Windows propose alors « Épingler à la
# barre des tâches », et aucune fenêtre noire ne s'ouvre.
$PythonwVenv = Join-Path $Venv "Scripts\pythonw.exe"
$ScriptPrincipal = Join-Path $Racine "app\main.py"
$FichierProgramme = Join-Path $Base "dossier-programme.txt"
$NomRaccourci = "Assistante Maternelle.lnk"
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $Base "navigateurs"
$VersionsAcceptees = @("3.13", "3.12", "3.11", "3.14", "3.15", "3.10")
# Modules dont l'application a besoin (noms d'import, à tenir à jour avec requirements.txt et main.MODULES).
$ModulesImport = "flask, playwright, keyring, pypdf, PIL, pillow_heif, imageio_ffmpeg, pypdfium2"
# Bilan de la dernière installation réussie : version, empreinte de requirements.txt, version de Playwright.
# Lors d'une mise à jour, on le compare à la nouvelle version pour ne refaire que ce qui a changé.
$FichierInstallation = Join-Path $Base "installation.json"

function Ecrire-Titre($texte) { Write-Host ""; Write-Host "=== $texte ===" -ForegroundColor Cyan }
function Ecrire-Ok($texte) { Write-Host "  [OK]        $texte" -ForegroundColor Green }
function Ecrire-Attention($texte) { Write-Host "  [ATTENTION] $texte" -ForegroundColor Yellow }
function Ecrire-Erreur($texte) { Write-Host "  [ERREUR]    $texte" -ForegroundColor Red }
function Ecrire-Info($texte) { Write-Host "              $texte" }

# Dossier où se trouvent le raccourci et les exécutables (ex. « Programme » dans OneDrive).
function Dossier-Programme {
    if (Test-Path $FichierProgramme) { return (Get-Content $FichierProgramme -Raw -Encoding UTF8).Trim() }
    return $null
}

# Renvoie le chemin d'un python.exe compatible (version préférée en premier), ou $null.
function Trouver-Python {
    $candidats = @()
    # « py -0p » liste les Python installés sans rien installer ni poser de question
    # (on n'appelle jamais « py -3.12 » : le gestionnaire Python récent proposerait de l'installer).
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $liste = & py.exe -0p 2>$null
        foreach ($ligne in $liste) {
            if ("$ligne" -match '([A-Za-z]:\\.*?\\python\.exe)') { $candidats += $Matches[1] }
        }
    }
    foreach ($nom in @("python.exe", "python3.exe")) {
        $c = Get-Command $nom -ErrorAction SilentlyContinue -All
        if ($c) { $candidats += $c | ForEach-Object { $_.Source } }
    }
    # Emplacements d'installation habituels (python.org, winget) : <parent>\Python3xx\python.exe
    foreach ($parent in @("$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles, "C:\")) {
        Get-ChildItem -Path $parent -Directory -Filter "Python*" -ErrorAction SilentlyContinue | ForEach-Object {
            $exe = Join-Path $_.FullName "python.exe"
            if (Test-Path $exe) { $candidats += $exe }
        }
    }
    $trouves = @{}
    foreach ($exe in $candidats | Select-Object -Unique) {
        if ($exe -like "*WindowsApps*" -or -not (Test-Path $exe)) { continue }   # alias du Microsoft Store
        $v = & $exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $v -and $VersionsAcceptees -contains "$v".Trim() -and -not $trouves["$v".Trim()]) {
            $trouves["$v".Trim()] = $exe
        }
    }
    foreach ($v in $VersionsAcceptees) { if ($trouves[$v]) { return $trouves[$v] } }
    return $null
}

function Venv-Fonctionne {
    if (-not (Test-Path $PythonVenv)) { return $false }
    & $PythonVenv -c "import sys" 2>$null
    return ($LASTEXITCODE -eq 0)
}

# Vrai si tous les modules de l'application s'importent dans l'environnement Python.
function Modules-Presents {
    $test = & $PythonVenv -c "import $ModulesImport; print('ok')" 2>&1
    return ("$test" -match "ok$")
}

# Version de Playwright installée (elle fixe la version de Chromium à télécharger), ou $null.
function Version-Playwright {
    $v = & $PythonVenv -c "from importlib.metadata import version; print(version('playwright'))" 2>$null
    if ($LASTEXITCODE -eq 0 -and $v) { return "$v".Trim() }
    return $null
}

# Vrai si un Chromium de Playwright est présent dans le dossier des navigateurs.
function Chromium-Present {
    return [bool](Get-ChildItem $env:PLAYWRIGHT_BROWSERS_PATH -Directory -Filter "chromium-*" -ErrorAction SilentlyContinue)
}

# Empreinte de la liste des modules (fins de ligne ignorées : le fichier peut venir d'un zip ou d'un dossier local).
function Empreinte-Modules {
    $fichier = Join-Path $Racine "requirements.txt"
    if (-not (Test-Path $fichier)) { return $null }
    $lignes = Get-Content $fichier -Encoding UTF8 | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith("#") }
    $octets = [Text.Encoding]::UTF8.GetBytes(($lignes -join "`n"))
    $sha = [Security.Cryptography.SHA256]::Create()
    return ([BitConverter]::ToString($sha.ComputeHash($octets)) -replace "-", "")
}

# Bilan de la dernière installation réussie (objet), ou $null.
function Lire-Installation {
    if (-not (Test-Path $FichierInstallation)) { return $null }
    try { return (Get-Content $FichierInstallation -Raw -Encoding UTF8 | ConvertFrom-Json) } catch { return $null }
}

function Ecrire-Installation($version, $empreinte, $playwright) {
    $bilan = [ordered]@{ version = $version; modules = $empreinte; playwright = $playwright
                         date = (Get-Date -Format "yyyy-MM-dd HH:mm:ss") }
    [IO.File]::WriteAllText($FichierInstallation, ($bilan | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))   # sans BOM
}
