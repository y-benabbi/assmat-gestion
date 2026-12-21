# Revenus et impôts

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Les bulletins lus sont ceux du dossier
([bulletins.md](bulletins.md)) ; les jours de garde viennent des fiches enfants ([familles-contrats.md](familles-contrats.md)).

## Fichiers

| Où | Quoi |
|---|---|
| `app/revenus.py` | `lire_texte_pdf`, `analyser_texte` (`RUBRIQUES`, `PREMIER_NOMBRE`), `lire_bulletin` (cache `donnees\revenus.json`, `VERSION_LECTURE`), `releve` (un élément par bulletin du dossier : famille, période, montants, `fichier`), `totaux`, `encaisse`, `taux_net`, `lire_employeur`, `lire_bloc_employeur` |
| `app/impots.py` | `SMIC_HORAIRE`, `DEDUCTION_10`, `smic`, `duree`, `proposition_mois`, `confirmer` (`donnees\impots.json`), `calculer` (année complète, comparaison des régimes), `bareme` |
| `app/main.py` | `/api/revenus?annee=`, `/api/impots?annee=` (par défaut l'année dernière), `/api/impots/jours`, `/api/bareme` |
| `app/web/app.js` | « tableau de bord et revenus » : `chargerRevenus`, `chiffresHtml`, `graphiqueHtml`, `afficherRevenus` ; « impôts » : `chargerImpots`, `afficherImpots`, `blocEnfant`, `ligneJours`, `enregistrerJours`, `conseilImpots`, `afficherBaremes` (À propos) |
| `tests/` | `test_revenus.py` (montants lus dans des bulletins fictifs, totaux), `test_impots.py` (abattement, jours, régimes) |

## Parcours

1. `revenus.releve(dossier_bulletins)` parcourt le dossier, lit chaque PDF une fois (`lire_bulletin`, cache par fichier)
   et rend les montants ; c'est la source unique des revenus, des impôts, de `taux_net` et des familles complétées.
2. Revenus : `GET /api/revenus` → `totaux(lignes, annee)` (général, par mois, par famille, années disponibles).
3. Impôts : `GET /api/impots` → `impots.calculer(annee, lignes)` : par famille, enfant et mois, jours proposés
   (`proposition_mois`) ou confirmés (`POST /api/impots/jours` → `confirmer`), abattement, revenu à déclarer, régimes.

## Règles et pièges

- Revenus : le « Total encaissé » est le « Net payé en euros » de chaque bulletin (acompte compris, impôt déduit),
  reconstitué (net + indemnités + rupture + exonération heures complémentaires - impôt) s'il manque.
  Les heures affichées = heures normales + heures complémentaires.
- Les libellés lus dans les bulletins (vérifiés sur de vrais bulletins Pajemploi 2015-2026 ; plusieurs rubriques sur une
  même ligne, d'où `PREMIER_NOMBRE`) sont dans `revenus.RUBRIQUES` (augmenter `VERSION_LECTURE` quand ils changent,
  pour relire les bulletins).
- Une `ImportError` à la lecture d'un bulletin n'est jamais mise en cache (`revenus.MODULE_ABSENT`).
- Impôts (`impots.py`) : `SMIC_HORAIRE` (daté, SMIC du mois de garde) et `DEDUCTION_10` (minimum/maximum par
  année de revenus, repli sur la dernière connue) sont à **compléter chaque année** ; ils s'affichent dans
  « À propos > Barèmes utilisés » (`/api/bareme`). Abattement par enfant : 3 SMIC par jour ≥ 8 h (4 si
  `abattement_majore` = « oui » dans la fiche), 3 SMIC ÷ 8 × heures pour un jour plus court, + 1 SMIC par garde
  de 24 h ; revenu à déclarer par famille = net imposable + entretien + repas − abattement, jamais négatif.
  Jours proposés : jours d'activité du bulletin si la famille n'a qu'un enfant (plafonnés par l'emploi du
  temps : ils incluent les congés payés en année complète), sinon emploi du temps × semaines ÷ 52.
- Les conditions d'un jour donné passent par `donnees.en_vigueur` (avenants). Accueil de moins d'un an : jours prévus
  × semaines ÷ semaines de la période (voir [familles-contrats.md](familles-contrats.md)).
- Tout changement de calcul ou de source : mettre à jour « À propos > Comment fonctionne l'application ».
- Couleur de la catégorie « Mon argent » : rose framboise.
