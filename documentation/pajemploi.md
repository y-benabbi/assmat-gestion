# Pajemploi : connexion, liste et téléchargement des bulletins

Fiche thématique. Vue d'ensemble : [../CLAUDE.md](../CLAUDE.md). Suite (rangement, classeur, impression) :
[bulletins.md](bulletins.md).

## Fichiers

| Où | Quoi |
|---|---|
| `app/pajemploi.py` | classe `Pajemploi` : fil Playwright, connexion, API, téléchargement, mémoire, diagnostics |
| `app/bibliotheque.py` | `comparer` : à chaque bulletin de Pajemploi, son client, son chemin cible et s'il est déjà rangé |
| `app/parametres.py` | `identifiant`, `mot_de_passe()` (keyring), `navigateur_visible`, `periode_min`, `correspondances` |
| `app/main.py` | routes `/api/etat`, `/api/action`, `/api/interrompre`, `/api/code` |
| `app/web/app.js` | `rafraichir` / `afficherEtat` (sondage), `action(nom)`, `afficherListe` (classeur) |
| `tests/` | `test_api.py` (API imitée), `test_extraction.py` (repli sur la page), `test_page_connexion.py` (vraie page, sans se connecter) |

## Parcours

1. **La page demande une action** : `action(nom)` (app.js) → `POST /api/action {action, cibles?, complet?}`. Actions
   permises (`actions` dans `main.creer_app`) : `connecter_et_analyser`, `telecharger_manquants`, `ouvrir_visible`,
   `analyser_page_affichee`, `diagnostic`, `fermer`. Refus 409 si une opération est en cours (`paje.occupe()`).
2. **File de commandes** : `paje.demander(nom, **args)` dépose la commande ; le fil `Pajemploi._boucle` appelle
   `_cmd_<nom>`. Une exception y est journalisée (`journaux\erreurs.log`), passe l'état en `erreur` et enregistre un
   diagnostic.
3. **État partagé** : `self.etat` (`phase` ∈ deconnecte, connexion, code_requis, verification_manuelle, connecte,
   analyse, telechargement, erreur ; `message`, `bulletins`, `progression`, `journal`, `memoire`), modifié par `_maj`,
   lu par `GET /api/etat` que la page sonde toutes les 1,5 s (`rafraichir` → `afficherEtat`).
4. **Vérifier** (`_cmd_connecter_et_analyser(complet)`) : navigateur déjà ouvert avec une autorisation
   (`_session_utilisable`) → API directement ; sinon `_connecter()` puis `_analyser()` → `_aller_aux_bulletins` (`URL_BULLETINS`, si la page n'y est pas déjà) →
   `_lire_liste` → `_lister_via_api` (repli `_lister_via_page`) → `_finaliser_liste` : filtre `periode_min`, tri,
   `bibliotheque.comparer` (champs `client`, `cible`, `present`, `rang`), état `connecte`.
5. **Connexion** (`_connecter`) : ouvre le navigateur (`_ouvrir_navigateur`), entre par `URL_ACCUEIL`, attend
   l'autorisation (`_attendre_jeton`), sinon clique « Se connecter », refuse les cookies, remplit les champs, puis
   `_suivre_verifications` : message d'erreur, **code** (phase `code_requis`, la page envoie le code par
   `POST /api/code` → `fournir_code`) ou **étape manuelle** (`_montrer_fenetre`, phase `verification_manuelle`).
6. **Récupérer** (`_cmd_telecharger_manquants(cibles)`) : bulletins `present` faux (seulement ceux dont `cible` est
   dans `cibles` si la page en donne : menu d'une case) ; reconnexion si besoin ; pour chacun `_telecharger_via_api`
   (ou `_telecharger` sur la page en repli) puis `_marquer_present`. `POST /api/interrompre` → `interrompre()` : le
   bulletin en cours se termine, jamais de fichier incomplet.
7. **Mode assisté** : `ouvrir_visible` ouvre une fenêtre connectée ; l'utilisatrice va elle-même sur la page des
   bulletins puis `analyser_page_affichee` lit ce qui est affiché.

## Règles et pièges

- **Pajemploi refuse les navigateurs headless** (`ERR_CONNECTION_RESET`) : toujours `headless=False`,
  fenêtre réduite (`--start-minimized`) et affichée via CDP (`_montrer_fenetre`) quand une action manuelle
  est nécessaire. Ne pas contourner autrement la détection du site.
- Playwright exige que toutes ses actions se fassent dans le fil `Pajemploi._boucle` : passer par
  `demander()` / `_cmd_*`, jamais depuis les routes Flask.
- Connexion : toujours entrer par l'accueil (`URL_ACCUEIL`) : ouverte en premier, l'adresse des bulletins renvoie vers
  la page générique de urssaf.fr (« Sélectionner un compte »), même avec une session ouverte (corrigé en 1.11.21).
  L'accueil redirige vers `login.urssaf.fr` (champs `#mail`/`username`, `#password`, bouton « Se connecter »,
  bannière cookies `#footer_tc_privacy_button_2` = « Tout refuser »). Le profil du navigateur
  (`profil-navigateur\`) est gardé : Pajemploi reconnaît l'appareil et limite les vérifications.
- Page des bulletins : `https://pajemploi.urssaf.fr/salarie/documents/bulletins` (tableau paginé par 5,
  filtré sur l'année en cours, téléchargement caché derrière un menu « ⋮ »). On ne lit donc **pas** le tableau :
  on utilise l'API que la page appelle elle-même (relevée dans le code JS public du site, modules
  `bulletins-salaire` / `generateAndDownloadBulletinSalaireDoc`) :
  - `POST https://api.urssaf.fr/paje/apaj/v1/documents/voletsSociaux/rechercher`
    `{"typeDocuments":["BS"],"periodeDeclarationDebut":"AAAA-MM","periodeDeclarationFin":"AAAA-MM"}` →
    liste de déclarations (`idDeclaration`, `periode`, `employeur{nom,prenoms}`, `enfants[{prenoms,isGarde}]`).
    Une déclaration = un enfant : une famille peut avoir plusieurs bulletins le même mois.
  - `POST .../documents/generer` `{"codeParamDoc":"PAJE_BULLETIN_SALAIRE","criteresAggregation":
    [{"key":"refDoc","value":idDeclaration},{"key":"rangVSO","value":"0"}]}` → `{"documentData": base64 PDF}`.
  - Les appels sont faits par `fetch` dans la page connectée, avec les en-têtes (dont `authorization`)
    capturés sur les requêtes de la page (`_noter_requete`). Ces en-têtes restent en mémoire : ne jamais les
    écrire dans un fichier ni dans les diagnostics (les réponses `/token`, `jwks`, `generer` en sont exclues).
  - Repli si l'API échoue : lecture du tableau affiché (`_lister_via_page`, `_extraire_lignes`, heuristiques).
- Rapidité : on attend l'autorisation captée (`_attendre_jeton`, compteur `_jetons_vus`) et non `networkidle` (le
  trafic de statistiques peut durer 15 s). Navigateur encore ouvert avec une autorisation :
  `_cmd_connecter_et_analyser` interroge l'API sans charger de page (`_session_utilisable`). `_appel_api` accepte une
  liste de corps (requêtes simultanées, `Promise.all`) : recherche complète par lots de `ANNEES_PAR_LOT` années.
- Mémoire des vérifications (`donnees\pajemploi.json`, `FICHIER_MEMOIRE`) : mois antérieurs à `MOIS_A_REVOIR` (3) mois
  avant la vérification = acquis, leurs bulletins (champs de l'API seulement, `CHAMPS_MEMOIRE`) gardés et jamais
  redemandés ; seuls les mois suivants le sont. Ignorée si `periode_min` a reculé depuis ; « Tout revérifier »
  (`complet`, `oublier()`) l'efface.
- En cas d'échec, un diagnostic (capture, HTML, réponses JSON, requêtes sans en-têtes) est enregistré dans
  `journaux\diagnostics` (`_sauver_diagnostic`) ; ces fichiers contiennent des données personnelles réelles : ne jamais
  les copier dans le dépôt. Reproduire le cas dans `tests/` avec des noms fictifs.
