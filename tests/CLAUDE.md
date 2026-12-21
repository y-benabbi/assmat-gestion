# tests/ — scripts de test autonomes

Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Pas de pytest : chaque fichier se lance seul
(code de sortie non nul en cas d'échec). Tous les tests doivent passer avant de pousser sur `stable` (distribué immédiatement).

## Règles

- **Données fictives uniquement** (Dupont, Martin, Durand, Bernard, Petit…). Un cas réel (diagnostic, bulletin) se
  reproduit ici avec des noms inventés ; jamais de copie de `journaux\diagnostics` ni de `donnees\`.
- Tout test qui lit ou écrit des données de l'application redirige les données vers un dossier temporaire avec `os.environ.setdefault("ASSMAT_BASE",
  tempfile.mkdtemp())` **avant** d'importer les modules de `app/` (`chemins.py` lit `ASSMAT_BASE` à l'import).
  Ne jamais écrire dans les dossiers de l'utilisatrice ; pour un dossier de travail durable, `_test/` (ignoré par git).
- Les pages et API extérieures sont imitées par un serveur local (Pajemploi, sites d'activités, calendrier scolaire) ;
  seul `test_page_connexion.py` ouvre la vraie page de connexion Pajemploi, sans se connecter.
- Pajemploi refuse le mode headless : les tests qui ouvrent Chromium ouvrent une vraie fenêtre (réduite). Sous Linux,
  les lancer avec un écran virtuel (xvfb). `print()` dans Chromium sans fenêtre plante : tester l'impression avec une
  fenêtre.
- Nouvelle fonctionnalité : ajouter ou compléter le test de sa fiche (voir le tableau ci-dessous) et l'ajouter à cette
  liste.

## Liste

```bash
.venv\Scripts\python tests\test_bibliotheque.py      # détection des fichiers, formats de nom
.venv\Scripts\python tests\test_api.py               # API Pajemploi imitée : liste + PDF
.venv\Scripts\python tests\test_extraction.py        # repli : lecture de pages imitant Pajemploi
.venv\Scripts\python tests\test_page_connexion.py    # vraie page de connexion Pajemploi, sans se connecter
.venv\Scripts\python tests\test_serveur.py           # un serveur par session : jeton obligatoire, identité, 2e session
.venv\Scripts\python tests\test_impression.py        # impression : pages des bulletins, assemblage (fictif)
.venv\Scripts\python tests\test_revenus.py           # montants lus dans des bulletins PDF fictifs, totaux
.venv\Scripts\python tests\test_impots.py            # abattement, jours proposés/confirmés, régimes (fictif)
.venv\Scripts\python tests\test_contrats.py          # avenants : conditions en vigueur à une date
.venv\Scripts\python tests\test_courriers.py         # demande de dérogation (profil et contrats fictifs), PDF
.venv\Scripts\python tests\test_contrat_travail.py   # contrat de travail Urssaf rempli (champs du modèle, cas 1 et 2)
.venv\Scripts\python tests\test_icones.py            # icônes des sites d'activités (sites imités en local), cache
.venv\Scripts\python tests\test_vacances.py          # vacances scolaires (calendrier imité), cache, horaires de vacances
.venv\Scripts\python tests\test_photos.py            # dossier principal, tri et rangement des photos, activités (fictif)
```

| Fiche thématique | Tests |
|---|---|
| [pajemploi.md](../documentation/pajemploi.md) | `test_api`, `test_extraction`, `test_page_connexion` |
| [bulletins.md](../documentation/bulletins.md) | `test_bibliotheque`, `test_impression` |
| [familles-contrats.md](../documentation/familles-contrats.md) | `test_contrats` |
| [courriers.md](../documentation/courriers.md) | `test_courriers`, `test_contrat_travail` |
| [revenus-impots.md](../documentation/revenus-impots.md) | `test_revenus`, `test_impots` |
| [tableau-de-bord.md](../documentation/tableau-de-bord.md) | `test_vacances`, `test_contrats` (échéances) |
| [photos.md](../documentation/photos.md) | `test_photos` |
| [activites.md](../documentation/activites.md) | `test_photos`, `test_icones` |
| [app/CLAUDE.md](../app/CLAUDE.md) (serveur) | `test_serveur` |
