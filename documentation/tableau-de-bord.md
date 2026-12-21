# Tableau de bord, « À faire », échéances, agenda et vacances scolaires

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Démarrage de la page et chargements :
[app/web/CLAUDE.md](../app/web/CLAUDE.md).

## Fichiers

| Où | Quoi |
|---|---|
| `app/donnees.py` | `echeances(jour)` : prochaines échéances `{date, titre, detail, urgent, type, aller}` : bulletins du mois, agrément (6 et 3 mois avant, fin), assurances, déclaration de revenus, congés payés de juin,
fin de contrat, entrée à l'école, réalisations d'activités (`ateliers.echeances`) |
| `app/vacances.py` | `etat(forcer)`, `en_vacances(jour)`, `periodes_depuis`, `ACADEMIES` ; cache `donnees\vacances.json` |
| `app/main.py` | `/api/echeances`, `/api/vacances` (`?actualiser=1`), `/api/academies` ; le tableau de bord lit aussi `/api/revenus`, `/api/contrats`, `/api/profil`, `/api/impots`, `/api/sites` |
| `app/web/index.html` | section `#accueil` (tableau de bord), `#echeances` |
| `app/web/app.js` | « tableau de bord et revenus » : `afficherTableauDeBord`, `afficherAFaire`, `salutation`, `statsAccueil`, `tuileBulletins` ; « vacances scolaires » : `enVacances`, `chargerVacances` ; « agenda » : `afficherAgenda` ; « horaires du jour » : `periodeChoisie`, `plagesDuJour`, `afficherJour` ; « échéances » : `ligneEcheance`, `afficherEcheances`, `PICTO_ECHEANCE` |
| `tests/test_vacances.py` | calendrier imité, cache, horaires de vacances |

## Parcours (`afficherTableauDeBord`)

1. Lignes « À faire » connues tout de suite (bulletins à récupérer d'après `etat.bulletins`).
2. En parallèle : revenus (`chargerRevenus`), `/api/echeances`, `/api/contrats`, `/api/profil` ; puis lignes « À faire »
   selon les résultats (bulletins illisibles, aucune fiche, saison des impôts de janvier à juin, dossier principal non
   choisi, profil incomplet). La ligne « photos à trier » s'ajoute après coup (`compterPhotos`, sans attendre).
3. `salutation`, `statsAccueil` (3 chiffres), `tuileBulletins`, `afficherAgenda`, `afficherJour` ; vacances chargées sans
   attendre (`chargerVacances`) ; chiffres et graphique des revenus.
4. L'écran de démarrage se retire quand ce tableau de bord est rempli (`finDemarrage`).

## Règles et pièges

- Tableau de bord : « Bonjour Prénom ! » + 3 chiffres (`statsAccueil`), « À faire » sur toute la largeur (seulement des
  actions possibles tout de suite), puis deux colonnes indépendantes (`.colonnes-accueil` > `.colonne`, chaque carte
  garde sa hauteur) : à gauche Agenda (calendrier du mois, point sous les jours à échéance, `afficherAgenda`) et Mes
  revenus (graphique compact), à droite la journée (`afficherJour` : aujourd'hui, ou le prochain jour d'accueil quand
  toutes les plages sont finies ; une ligne par plage, l'enfant revient s'il y a une coupure), la carte
  « Bulletins de salaire » (mini-classeur des 6 derniers mois, `tuileBulletins`, bouton Récupérer) et les sites
  d'activités. Sur téléphone, la journée passe en premier. Si un enfant a des horaires de vacances, une bascule
  « Période scolaire / Vacances » apparaît, réglée d'après le calendrier scolaire (`enVacances`) ; un choix à la main
  est gardé pour la journée dans `localStorage`.
- « À faire » : bloc le plus visible (fond dégradé rose-lavande, lignes en cartes blanches, nombre en pastille
  abricot `#nb-a-faire` ; classe `calme` = fond blanc quand tout est à jour). Chaque ligne = pastille + texte + détail +
  bouton qui dit l'action ; `data-lancer` lance en plus une action Pajemploi (vérifier, récupérer).
- Ne pas remettre d'`await` sur une lecture de photos dans `afficherTableauDeBord` (voir « Démarrage » dans
  [app/web/CLAUDE.md](../app/web/CLAUDE.md)).
- Échéances (`donnees.echeances`) : chaque entrée a un `type` (pictogramme, `PICTO_ECHEANCE`) et `aller` (rubrique où
  agir, lien affiché ; vide = aucun lien). Tableau de bord : version compacte (`ligneEcheance(e, true)`). `urgent` =
  dans 30 jours ou moins (orange `--urgent`). Conditions des contrats lues avec `donnees.en_vigueur`. Les réalisations
  d'activités y figurent (« Réalisation : … », type `activite`, voir [activites.md](activites.md)).
- Vacances scolaires (`vacances.py`) : jeu « fr-en-calendrier-scolaire » de data.education.gouv.fr, filtré sur
  l'académie (`parametres.academie`, `vacances.ACADEMIES` → zone), gardé 7 jours dans `donnees\vacances.json` (gardé
  aussi si Internet manque). Période = {nom, debut, fin} avec fin = jour de la reprise (`debut <= jour < fin`) ;
  `en_vacances` renvoie None hors du calendrier connu. Routes `/api/vacances` (`?actualiser=1`), `/api/academies`.
  Utilisé par l'agenda (jours en bande colorée, légende), la journée, `photos.presents` et les courriers
  (`courriers.vacances_academie`, avant l'ancien repli sur `zone_vacances` du profil).
