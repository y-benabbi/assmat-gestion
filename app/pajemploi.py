"""Pilotage du site Pajemploi avec un navigateur automatisé (Playwright).

Toutes les actions sur le navigateur se font dans UN seul fil d'exécution
(Playwright l'exige) ; l'interface web dépose des commandes dans une file et
lit l'état partagé.

Connexion : page login.urssaf.fr (champs « Identifiant » et « Mot de passe »).
Vérifications supplémentaires gérées :
  * code reçu par courriel / SMS : l'application le demande dans sa page web,
    puis le saisit sur Pajemploi ;
  * toute autre étape (question, captcha, choix d'appareil…) : une fenêtre de
    navigateur visible s'ouvre et l'utilisatrice termine elle-même l'étape ;
    l'application reprend la main dès que la connexion est établie.
Le profil du navigateur est conservé, ce qui permet à Pajemploi de reconnaître
l'appareil et limite les vérifications aux connexions suivantes.
"""
import base64
import json
import queue
import re
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import bibliotheque
import parametres
from chemins import DIAGNOSTICS, DOSSIER_DONNEES, PROFIL_NAVIGATEUR, JOURNAUX

URL_ACCUEIL = "https://www.pajemploi.urssaf.fr/"
URL_BULLETINS = "https://pajemploi.urssaf.fr/salarie/documents/bulletins"
HOTE_CONNEXION = "login.urssaf.fr"

# API utilisée par la page « Bulletins de salaire » de Pajemploi (relevée dans son code) :
#  - recherche : POST documents/voletsSociaux/rechercher
#      {"typeDocuments": ["BS"], "periodeDeclarationDebut": "AAAA-MM", "periodeDeclarationFin": "AAAA-MM"}
#  - PDF       : POST documents/generer
#      {"codeParamDoc": "PAJE_BULLETIN_SALAIRE",
#       "criteresAggregation": [{"key": "refDoc", "value": idDeclaration}, {"key": "rangVSO", "value": "0"}]}
#      -> {"documentData": "<PDF en base64>"}
URL_API = "https://api.urssaf.fr/paje/apaj/v1/"
ENTETES_INTERDITS = {"content-length", "host", "connection", "accept-encoding", "cookie", "origin",
                     "referer", "user-agent"}
ANNEE_MINI = 2005
# Années demandées en même temps à l'API lors d'une recherche complète.
ANNEES_PAR_LOT = 4

# Mémoire des vérifications (donnees\pajemploi.json, données personnelles : jamais dans le dépôt).
# Un mois plus ancien que MOIS_A_REVOIR mois avant la vérification est « acquis » : sa liste de bulletins
# est gardée et n'est plus redemandée à Pajemploi (un bulletin peut encore arriver ou être corrigé
# quelques semaines après le mois travaillé, d'où la marge).
FICHIER_MEMOIRE = DOSSIER_DONNEES / "pajemploi.json"
MOIS_A_REVOIR = 3
CHAMPS_MEMOIRE = ("idDeclaration", "employeur", "employeur_nom", "employeur_prenom", "enfant", "periode",
                  "montant", "libelle")

RE_CODE = re.compile(r"code|otp|verif|securit|totp|pin", re.I)
RE_BULLETIN = re.compile(r"bulletin", re.I)
RE_TELECHARGER = re.compile(r"bulletin|t[ée]l[ée]charg|pdf|visualiser|consulter|voir", re.I)
RE_MONTANT = re.compile(r"\d+[,.]\d{2}\s*€|€\s*\d")
RE_BRUIT = re.compile(
    r"bulletin|t[ée]l[ée]charg|pdf|salaire|net|brut|montant|p[ée]riode|d[ée]claration|"
    r"statut|valid|pay[ée]|heures?|visualiser|consulter|voir|cotisations|€|^\W*$",
    re.I,
)


def decaler_mois(mois, n):
    """« AAAA-MM » décalé de n mois (n négatif : en arrière)."""
    total = int(mois[:4]) * 12 + int(mois[5:7]) - 1 + n
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def lire_memoire():
    try:
        memoire = json.loads(FICHIER_MEMOIRE.read_text(encoding="utf-8-sig"))
        if re.match(r"\d{4}-\d{2}$", memoire.get("acquis_jusqua") or "") and isinstance(memoire.get("bulletins"), list):
            return memoire
    except (OSError, ValueError, AttributeError):
        pass
    return None


def oublier_memoire():
    """La prochaine vérification reprendra tout l'historique."""
    try:
        FICHIER_MEMOIRE.unlink()
    except OSError:
        pass


def resume_memoire():
    """Pour l'interface : jusqu'à quel mois l'historique est déjà vérifié."""
    memoire = lire_memoire()
    if not memoire:
        return None
    return {"acquis_jusqua": memoire["acquis_jusqua"], "verifie_le": memoire.get("verifie_le"),
            "bulletins": len(memoire["bulletins"])}


class Pajemploi:
    def __init__(self):
        self.etat = {
            "phase": "deconnecte",   # deconnecte, connexion, code_requis, verification_manuelle,
                                      # connecte, analyse, telechargement, erreur
            "message": "Non connecté.",
            "detail_code": "",
            "bulletins": [],
            "derniere_analyse": None,
            "progression": None,
            "journal": [],
            "memoire": resume_memoire(),     # mois déjà vérifiés (voir FICHIER_MEMOIRE)
        }
        self._verrou = threading.Lock()
        self._commandes = queue.Queue()
        self._codes = queue.Queue()
        self._pw = None
        self._contexte = None
        self._page = None
        self._visible = False
        self._url_liste = None
        self._reponses_json = []
        self._requetes = []
        # En-têtes (dont l'autorisation) utilisés par la page Pajemploi pour appeler son API.
        # Gardés uniquement en mémoire, jamais écrits sur le disque.
        self._entetes_api = None
        self._jetons_vus = 0        # nombre d'appels de la page à l'API avec autorisation (voir _attendre_jeton)
        self._arret = threading.Event()
        threading.Thread(target=self._boucle, daemon=True, name="pajemploi").start()

    # ------------------------------------------------------------------ état
    def _maj(self, **kw):
        with self._verrou:
            self.etat.update(kw)

    def log(self, texte):
        ligne = f"{datetime.now():%H:%M:%S}  {texte}"
        with self._verrou:
            self.etat["journal"] = (self.etat["journal"] + [ligne])[-200:]
        with open(JOURNAUX / f"{datetime.now():%Y-%m}.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d} {ligne}\n")

    def lire_etat(self):
        with self._verrou:
            return json.loads(json.dumps(self.etat))

    # ----------------------------------------------------- commandes (API)
    def occupe(self):
        return self.etat["phase"] in ("connexion", "analyse", "telechargement", "code_requis",
                                       "verification_manuelle")

    def demander(self, commande, **args):
        self._commandes.put((commande, args))

    def fournir_code(self, code):
        self._codes.put(code.strip())

    def interrompre(self):
        """Demande l'arrêt du téléchargement en cours (appelé depuis l'interface).
        Le bulletin en cours se termine, pour ne jamais laisser de fichier incomplet."""
        if self.etat["phase"] == "telechargement" and not self._arret.is_set():
            self._arret.set()
            self.log("Interruption demandée")
            self._maj(message="Interruption demandée : fin du bulletin en cours…")
            return True
        return False

    # ------------------------------------------------------- fil Playwright
    def _boucle(self):
        while True:
            commande, args = self._commandes.get()
            self._arret.clear()
            try:
                getattr(self, "_cmd_" + commande)(**args)
            except Exception as e:  # noqa: BLE001
                self.log("ERREUR : " + str(e).splitlines()[0])
                with open(JOURNAUX / "erreurs.log", "a", encoding="utf-8") as f:
                    f.write(f"--- {datetime.now()}\n{traceback.format_exc()}\n")
                self._maj(phase="erreur", message=f"Erreur : {str(e).splitlines()[0]}",
                          progression=None)
                self._sauver_diagnostic("erreur")

    def _ouvrir_navigateur(self, visible):
        """Ouvre le navigateur (ou réutilise celui déjà ouvert).

        Pajemploi refuse les navigateurs sans fenêtre (« headless ») : on ouvre donc
        toujours une vraie fenêtre, simplement réduite dans la barre des tâches quand
        l'utilisatrice n'a pas besoin de la voir.
        """
        if self._contexte and (not self._page or self._page.is_closed()):
            self._fermer_navigateur()   # fenêtre fermée à la main : on repart de zéro
        if self._contexte:
            if visible:
                self._montrer_fenetre()
            return
        from playwright.sync_api import sync_playwright

        if not self._pw:
            self._pw = sync_playwright().start()
        PROFIL_NAVIGATEUR.mkdir(parents=True, exist_ok=True)
        self._contexte = self._pw.chromium.launch_persistent_context(
            str(PROFIL_NAVIGATEUR),
            headless=False,
            args=[] if visible else ["--start-minimized"],
            accept_downloads=True,
            locale="fr-FR",
            no_viewport=True,
        )
        self._contexte.on("response", self._noter_reponse)
        self._contexte.on("request", self._noter_requete)
        self._page = self._contexte.pages[0] if self._contexte.pages else self._contexte.new_page()
        self._visible = visible

    def _montrer_fenetre(self):
        """Affiche au premier plan la fenêtre du navigateur (étape à faire à la main)."""
        if not self._page:
            return
        try:
            cdp = self._contexte.new_cdp_session(self._page)
            fenetre = cdp.send("Browser.getWindowForTarget")["windowId"]
            cdp.send("Browser.setWindowBounds", {"windowId": fenetre, "bounds": {"windowState": "normal"}})
            cdp.detach()
        except Exception:
            pass
        self._page.bring_to_front()
        self._visible = True

    def _fermer_navigateur(self):
        if self._contexte:
            try:
                self._contexte.close()
            except Exception:
                pass
        self._contexte = None
        self._page = None

    def _noter_requete(self, requete):
        """Repère les appels de la page à l'API Pajemploi pour pouvoir faire les mêmes."""
        try:
            if URL_API not in requete.url:
                return
            entetes = requete.headers
            if "authorization" in entetes:
                self._entetes_api = {k: v for k, v in entetes.items()
                                     if not k.startswith(":") and k not in ENTETES_INTERDITS}
                self._jetons_vus += 1
            # Pour le diagnostic : adresse et contenu envoyé, sans aucun en-tête.
            self._requetes.append({"methode": requete.method, "url": requete.url,
                                   "contenu": (requete.post_data or "")[:2000]})
            self._requetes = self._requetes[-60:]
        except Exception:
            pass

    def _noter_reponse(self, reponse):
        """Garde les réponses JSON de Pajemploi pour le mode diagnostic."""
        try:
            # Jamais de jeton d'authentification ni de document dans les diagnostics.
            if re.search(r"/token|jwks|documents/generer|habilitation", reponse.url):
                return
            if "json" in (reponse.headers.get("content-type") or "") and "urssaf" in reponse.url:
                self._reponses_json.append({"url": reponse.url, "statut": reponse.status,
                                            "contenu": reponse.text()[:20000]})
                self._reponses_json = self._reponses_json[-60:]
        except Exception:
            pass

    # ------------------------------------------------------------ connexion
    def oublier(self):
        """« Tout revérifier » : la prochaine vérification reprend tout l'historique."""
        oublier_memoire()
        self._maj(memoire=None)

    def _cmd_fermer(self):
        self._fermer_navigateur()
        self._maj(phase="deconnecte", message="Navigateur fermé.")

    def _verifier_dossier(self):
        dossier = parametres.charger().get("dossier_bulletins", "").strip()
        if not dossier or not Path(dossier).is_dir():
            raise RuntimeError("Choisissez d'abord le dossier principal (Paramètres, « Dossier principal »).")

    def _cmd_connecter_et_analyser(self, complet=False):
        """Vérifie sur Pajemploi. `complet` : redemander tout l'historique, mémoire ignorée."""
        self._verifier_dossier()
        if self._session_utilisable():
            # Navigateur encore ouvert et autorisation connue : on interroge directement l'API,
            # sans recharger aucune page (une autorisation expirée est renouvelée par _appel_api).
            self._maj(phase="analyse", message="Recherche des bulletins sur Pajemploi…")
            try:
                self._finaliser_liste(self._exiger(self._lister_via_api(complet)))
                return
            except Exception as e:  # noqa: BLE001
                self.log(f"Session précédente inutilisable ({str(e).splitlines()[0]}), nouvelle connexion")
                self._entetes_api = None
        self._connecter()
        self._analyser(complet)

    def _session_utilisable(self):
        return bool(self._entetes_api and self._contexte and self._page and not self._page.is_closed())

    def _cmd_analyser_page_affichee(self):
        """Mode assisté : l'utilisatrice a ouvert elle-même la page des bulletins."""
        if not self._page:
            raise RuntimeError("Aucun navigateur ouvert. Cliquez d'abord sur « Ouvrir Pajemploi ».")
        self._verifier_dossier()
        self._maj(phase="analyse", message="Lecture de la page affichée…")
        self._lire_liste(self._page)

    def _cmd_ouvrir_visible(self):
        """Ouvre une fenêtre visible, connectée si possible, pour naviguer à la main."""
        self._ouvrir_navigateur(True)
        self._connecter(forcer_visible=True)
        self._maj(phase="connecte",
                  message="Fenêtre Pajemploi ouverte. Allez sur la page des bulletins de salaire, "
                          "puis cliquez sur « Analyser la page affichée ».")

    def _connecter(self, forcer_visible=False):
        params = parametres.charger()
        identifiant = params.get("identifiant", "").strip()
        mdp = parametres.mot_de_passe()
        if not identifiant or not mdp:
            raise RuntimeError("Identifiant ou mot de passe Pajemploi manquant (onglet Paramètres).")

        visible = forcer_visible or bool(params.get("navigateur_visible"))
        self._ouvrir_navigateur(visible)
        self._maj(phase="connexion", message="Connexion à Pajemploi…")
        self.log("Ouverture de Pajemploi")
        page = self._page
        # On vise directement la page des bulletins : déjà connectée, elle s'affiche et appelle l'API
        # (autorisation captée, rien d'autre à charger) ; sinon Pajemploi renvoie vers la connexion.
        page.goto(URL_BULLETINS, wait_until="domcontentloaded", timeout=60000)
        if not self._attendre_jeton(page):
            self._attendre_stable(page)

        if not self._sur_page_connexion(page):
            if self._semble_connecte(page):
                self.log("Session déjà ouverte")
                self._maj(phase="connecte", message="Connecté à Pajemploi.")
                return
            # Page d'accueil publique : chercher le bouton de connexion.
            self._cliquer_texte(page, r"se connecter|connexion|espace salari|mon espace")
            self._attendre_stable(page)

        self._refuser_cookies(page)
        if self._sur_page_connexion(page):
            self.log("Saisie des identifiants")
            champ_id = page.locator("#mail, input[name=username], input[autocomplete=username]").first
            champ_id.wait_for(timeout=30000)
            champ_id.fill(identifiant)
            page.locator("#password, input[type=password]").first.fill(mdp)
            page.locator("button[type=submit]", has_text=re.compile("connecter", re.I)).first.click()
            self._attendre_stable(page)

        self._suivre_verifications(page)

    def _suivre_verifications(self, page, delai_manuel=600):
        """Après l'envoi des identifiants : erreurs, code de vérification, étape manuelle."""
        debut = time.time()
        etape_manuelle = False
        while True:
            if self._semble_connecte(page):
                self.log("Connexion réussie")
                self._maj(phase="connecte", message="Connecté à Pajemploi.", detail_code="")
                return

            erreur = self._message_erreur(page)
            if erreur and not etape_manuelle:
                raise RuntimeError(f"Pajemploi refuse la connexion : {erreur}")

            champs_code = self._champs_code(page)
            if champs_code and not etape_manuelle:
                self._demander_et_saisir_code(page, champs_code)
                debut = time.time()
                continue

            # Ni connecté, ni erreur, ni code reconnu : étape inconnue.
            if time.time() - debut > 20 and not etape_manuelle:
                self.log("Étape de vérification non reconnue : affichage de la fenêtre du navigateur")
                self._sauver_diagnostic("verification-inconnue")
                self._montrer_fenetre()
                etape_manuelle = True
                debut = time.time()
                self._maj(phase="verification_manuelle",
                          message="Pajemploi demande une vérification supplémentaire. "
                                  "Terminez-la dans la fenêtre du navigateur qui vient de s'afficher ; "
                                  "l'application continuera automatiquement.")
            if etape_manuelle and time.time() - debut > delai_manuel:
                raise RuntimeError("Délai dépassé pour la vérification manuelle.")
            time.sleep(1.5)

    def _demander_et_saisir_code(self, page, champs):
        consigne = self._texte_consigne(page)
        self.log("Code de vérification demandé par Pajemploi")
        while not self._codes.empty():
            self._codes.get_nowait()
        self._maj(phase="code_requis", detail_code=consigne,
                  message="Pajemploi a envoyé un code de vérification. Saisissez-le ci-dessous.")
        try:
            code = self._codes.get(timeout=900)
        except queue.Empty:
            raise RuntimeError("Aucun code saisi dans les 15 minutes.")
        self._maj(phase="connexion", message="Envoi du code…", detail_code="")
        if len(champs) > 1 and len(code) == len(champs):
            for champ, chiffre in zip(champs, code):
                champ.fill(chiffre)
        else:
            champs[0].fill(code)
        # « Faire confiance à cet appareil » : coché pour éviter les codes la prochaine fois.
        for case in page.locator("input[type=checkbox]").all():
            try:
                libelle = (case.evaluate("e => (e.labels && e.labels[0] ? e.labels[0].innerText : '')")
                           or "")
                if re.search(r"confiance|souvenir|m[ée]moriser|appareil|reconna", libelle, re.I):
                    case.check()
            except Exception:
                pass
        bouton = page.locator("button[type=submit], input[type=submit]").filter(
            has_text=re.compile(r"valider|confirmer|continuer|v[ée]rifier|envoyer|suivant", re.I))
        if bouton.count():
            bouton.first.click()
        else:
            champs[-1].press("Enter")
        self._attendre_stable(page)
        erreur = self._message_erreur(page)
        if erreur:
            self.log(f"Code refusé : {erreur}")

    # ------------------------------------------------- détection de l'état
    def _sur_page_connexion(self, page):
        return HOTE_CONNEXION in urlparse(page.url).netloc

    def _semble_connecte(self, page):
        hote = urlparse(page.url).netloc
        if "pajemploi.urssaf.fr" not in hote:
            return False
        try:
            return page.get_by_text(re.compile(r"d[ée]connexion|me d[ée]connecter|se d[ée]connecter",
                                               re.I)).count() > 0 \
                or page.locator("a[href*=logout], button[aria-label*=connexion i]").count() > 0
        except Exception:
            return False

    def _champs_code(self, page):
        """Champs qui ressemblent à une saisie de code (OTP), visibles."""
        candidats = []
        for champ in page.locator("input:visible").all():
            try:
                info = champ.evaluate(
                    "e => [e.type, e.name, e.id, e.autocomplete, e.inputMode, e.maxLength,"
                    " (e.labels && e.labels[0] ? e.labels[0].innerText : ''), e.placeholder || '']")
            except Exception:
                continue
            type_, nom, ident, auto, mode, maxl, libelle, ph = info
            if type_ in ("password", "hidden", "checkbox", "radio", "submit", "button", "email"):
                continue
            if nom == "username" or ident == "mail":
                continue
            texte = " ".join(str(x) for x in (nom, ident, auto, libelle, ph))
            if auto == "one-time-code" or RE_CODE.search(texte) or mode == "numeric" or maxl == 1:
                candidats.append(champ)
        return candidats

    def _message_erreur(self, page):
        for sel in ("[role=alert]:visible", ".error:visible", ".alert-danger:visible",
                    ".fr-error-text:visible", ".fr-alert--error:visible"):
            try:
                el = page.locator(sel).first
                if el.count():
                    texte = el.inner_text().strip()
                    if texte and len(texte) < 400 and not re.search(r"cookie", texte, re.I):
                        return texte
            except Exception:
                pass
        return ""

    def _texte_consigne(self, page):
        try:
            texte = page.locator("main, form, body").first.inner_text()
        except Exception:
            return ""
        lignes = [l.strip() for l in texte.splitlines() if re.search(r"code|envoy|courriel|mail|sms|t[ée]l[ée]phone", l, re.I)]
        return " ".join(lignes)[:400]

    def _refuser_cookies(self, page):
        try:
            bouton = page.locator("#footer_tc_privacy_button_2")
            if bouton.count() and bouton.is_visible():
                bouton.click()
                return
            bouton = page.get_by_role("button", name=re.compile("tout refuser|continuer sans accepter", re.I))
            if bouton.count() and bouton.first.is_visible():
                bouton.first.click()
        except Exception:
            pass

    def _attendre_stable(self, page, delai=15000):
        try:
            page.wait_for_load_state("networkidle", timeout=delai)
        except Exception:
            pass
        time.sleep(0.8)

    def _cliquer_texte(self, page, motif):
        el = page.locator("a:visible, button:visible").filter(has_text=re.compile(motif, re.I))
        if el.count():
            el.first.click()
            return True
        return False

    # -------------------------------------------- liste des bulletins
    def _attendre_jeton(self, page, delai=15):
        """Attend que la page appelle l'API Pajemploi avec son autorisation (signe qu'elle est chargée
        et connectée) au lieu d'attendre la fin de tout le trafic réseau (statistiques, etc.).
        Rend False sans tarder si la page part vers la connexion."""
        vus = self._jetons_vus
        fin = time.time() + delai
        while time.time() < fin:
            if self._jetons_vus > vus:
                page.wait_for_timeout(300)      # le temps d'afficher l'en-tête (lien « Déconnexion »)
                return True
            if self._sur_page_connexion(page):
                return False
            page.wait_for_timeout(150)
        return False

    def _sur_bulletins(self, page):
        return "bulletins" in page.url and self._semble_connecte(page)

    def _aller_aux_bulletins(self, page):
        for url in dict.fromkeys(u for u in (self._url_liste, URL_BULLETINS) if u):
            page.goto(url, wait_until="domcontentloaded")
            if not (self._attendre_jeton(page) and self._sur_bulletins(page)):
                self._attendre_stable(page)
            if self._sur_bulletins(page):
                return
        self._refuser_cookies(page)
        # Plusieurs chemins possibles selon la présentation du site.
        for motif in (r"bulletins? de salaire", r"mes bulletins", r"bulletin"):
            if self._cliquer_texte(page, motif):
                self._attendre_stable(page)
                return
        for menu in (r"mes salaires|mes documents|historique|mes d[ée]clarations|mes employeurs",):
            if self._cliquer_texte(page, menu):
                self._attendre_stable(page)
                if self._cliquer_texte(page, r"bulletin"):
                    self._attendre_stable(page)
                    return
        self._sauver_diagnostic("page-bulletins-introuvable")
        raise RuntimeError("Page des bulletins introuvable automatiquement. Utilisez « Ouvrir Pajemploi "
                           "dans une fenêtre », allez sur la page des bulletins, puis « Analyser la page "
                           "affichée ».")

    def _analyser(self, complet=False):
        self._maj(phase="analyse", message="Recherche des bulletins sur Pajemploi…")
        page = self._page
        if not (self._entetes_api and self._sur_bulletins(page)):     # déjà dessus juste après la connexion
            self._aller_aux_bulletins(page)
        self._lire_liste(page, complet)

    @staticmethod
    def _exiger(bulletins):
        if not bulletins:
            raise RuntimeError("aucun bulletin")
        return bulletins

    def _lire_liste(self, page, complet=False):
        """Liste les bulletins : par l'API de Pajemploi si possible (historique complet),
        sinon en lisant la page affichée."""
        bulletins = None
        if self._entetes_api:
            try:
                bulletins = self._lister_via_api(complet)
            except Exception as e:  # noqa: BLE001
                self.log(f"Lecture par l'API impossible ({str(e).splitlines()[0]}), lecture de la page")
                self._sauver_diagnostic("api-recherche")
        if bulletins is None:
            bulletins = self._lister_via_page(page)
        self._url_liste = page.url
        if not bulletins:
            self._sauver_diagnostic("aucun-bulletin-detecte")
            raise RuntimeError("Aucun bulletin reconnu sur Pajemploi. Un diagnostic a été enregistré : "
                               "cliquez sur « Ouvrir le dossier des diagnostics ».")
        self._finaliser_liste(bulletins)

    # ----------------------------------------------------- API Pajemploi
    def _appel_api(self, chemin, corps, essai=0):
        """Appelle l'API depuis la page connectée, comme le fait le site lui-même.
        `corps` peut être une liste : les requêtes partent alors en même temps, et la liste des
        réponses est rendue dans le même ordre."""
        plusieurs = isinstance(corps, list)
        reponses = self._page.evaluate(
            """async ({url, entetes, corps}) => Promise.all(corps.map(async (c) => {
                const r = await fetch(url, {method: 'POST', headers: entetes, body: JSON.stringify(c),
                                            credentials: 'include'});
                return {statut: r.status, texte: await r.text()};
            }))""",
            {"url": URL_API + chemin, "entetes": self._entetes_api, "corps": corps if plusieurs else [corps]},
        )
        statuts = [r["statut"] for r in reponses]
        if any(st in (401, 403) for st in statuts) and essai == 0:
            # Autorisation expirée : recharger la page des bulletins la renouvelle.
            self.log("Autorisation Pajemploi expirée, renouvellement")
            self._entetes_api = None
            self._aller_aux_bulletins(self._page)
            if not self._entetes_api:
                raise RuntimeError("autorisation Pajemploi introuvable")
            return self._appel_api(chemin, corps, essai=1)
        for st in statuts:
            if st >= 400:
                raise RuntimeError(f"Pajemploi a répondu {st} à {chemin}")
        resultats = [json.loads(r["texte"]) if r["texte"].strip() else None for r in reponses]
        return resultats if plusieurs else resultats[0]

    def _rechercher(self, debuts_fins):
        """Recherche les bulletins de plusieurs périodes [(début, fin)] en un seul aller-retour."""
        corps = [{"typeDocuments": ["BS"], "periodeDeclarationDebut": d, "periodeDeclarationFin": f}
                 for d, f in debuts_fins]
        return [r or [] for r in self._appel_api("documents/voletsSociaux/rechercher", corps)]

    def _lister_via_api(self, complet=False):
        """Liste les bulletins par l'API.

        Les mois déjà vérifiés (mémoire) ne sont pas redemandés : seuls les mois récents le sont, une
        requête par année concernée (en pratique une ou deux). Sans mémoire (première fois, ou
        « Tout revérifier »), on remonte les années par lots de ANNEES_PAR_LOT requêtes simultanées,
        jusqu'à trois années vides de suite ou la période minimale choisie."""
        mini = parametres.charger().get("periode_min") or ""
        annee_mini = max(ANNEE_MINI, int(mini[:4])) if mini[:4].isdigit() else ANNEE_MINI
        maintenant = f"{datetime.now():%Y-%m}"
        annee = datetime.now().year
        memoire = None if complet else lire_memoire()
        if memoire and (memoire.get("periode_min") or "") > mini:
            memoire = None      # période minimale reculée depuis : mois plus anciens jamais demandés
        bulletins = []
        if memoire:
            debut = decaler_mois(memoire["acquis_jusqua"], 1)
            bulletins = [dict(b) for b in memoire["bulletins"]]
            self.log(f"Mois jusqu'à {memoire['acquis_jusqua']} déjà vérifiés : recherche à partir de {debut}")
            self._maj(message="Recherche des nouveaux bulletins sur Pajemploi…")
            periodes = [(max(f"{a}-01", debut), f"{a}-12") for a in range(annee, int(debut[:4]) - 1, -1)]
            for resultat in self._rechercher(periodes):
                bulletins += [b for b in map(self._bulletin_depuis_api, resultat) if b]
        else:
            vides = 0
            while annee >= annee_mini and vides < 3:
                lot = list(range(annee, max(annee_mini, annee - ANNEES_PAR_LOT + 1) - 1, -1))
                self._maj(message=f"Recherche des bulletins de {lot[-1]} à {lot[0]} sur Pajemploi…")
                for resultat in self._rechercher([(f"{a}-01", f"{a}-12") for a in lot]):
                    if vides >= 3:
                        break       # années plus anciennes du lot ignorées, comme si elles n'avaient pas été demandées
                    vides = vides + 1 if not resultat else 0
                    bulletins += [b for b in map(self._bulletin_depuis_api, resultat) if b]
                annee = lot[-1] - 1
        # Une même déclaration peut apparaître deux fois (années qui se chevauchent, mémoire).
        uniques = list({b["idDeclaration"]: b for b in bulletins}.values())
        acquis = decaler_mois(maintenant, -MOIS_A_REVOIR)
        self._memoriser(acquis, mini, [b for b in uniques if b["periode"] <= acquis])
        self.log(f"API Pajemploi : {len(uniques)} bulletins trouvés")
        return uniques

    def _memoriser(self, acquis, mini, bulletins):
        memoire = {"acquis_jusqua": acquis, "periode_min": mini, "verifie_le": datetime.now().isoformat(timespec="seconds"),
                   "bulletins": [{k: b.get(k) for k in CHAMPS_MEMOIRE} for b in bulletins]}
        try:
            temporaire = FICHIER_MEMOIRE.with_suffix(".tmp")
            temporaire.write_text(json.dumps(memoire, ensure_ascii=False, indent=1), encoding="utf-8")
            temporaire.replace(FICHIER_MEMOIRE)
            self._maj(memoire=resume_memoire())
        except OSError as e:
            self.log(f"Mémoire des vérifications non enregistrée : {e}")

    @staticmethod
    def _bulletin_depuis_api(d):
        employeur = d.get("employeur") or {}
        periode = (d.get("periode") or "")[:7]
        if not d.get("idDeclaration") or not re.match(r"\d{4}-\d{2}$", periode):
            return None
        enfants = [e for e in (d.get("enfants") or []) if e.get("isGarde", True)]
        return {
            "idDeclaration": d["idDeclaration"],
            "employeur": " ".join(x for x in (employeur.get("nom"), employeur.get("prenoms")) if x).strip(),
            "employeur_nom": (employeur.get("nom") or "").strip(),
            "employeur_prenom": (employeur.get("prenoms") or "").strip(),
            "enfant": ", ".join((e.get("prenoms") or "").title() for e in enfants if e.get("prenoms")),
            "periode": periode,
            "montant": d.get("mntSalaireNetPaye"),
            "libelle": d.get("libType") or "Bulletin de salaire",
        }

    def _telecharger_via_api(self, b, cible):
        resultat = self._appel_api("documents/generer", {
            "codeParamDoc": "PAJE_BULLETIN_SALAIRE",
            "criteresAggregation": [{"key": "refDoc", "value": str(b["idDeclaration"])},
                                    {"key": "rangVSO", "value": "0"}],
        })
        donnees = (resultat or {}).get("documentData")
        if not donnees:
            raise RuntimeError("Pajemploi n'a pas renvoyé de document")
        pdf = base64.b64decode(donnees)
        if not pdf.startswith(b"%PDF"):
            raise RuntimeError("le document reçu n'est pas un PDF")
        cible.write_bytes(pdf)

    # ------------------------------------------------- lecture de la page
    def _lister_via_page(self, page):
        # Afficher toute la liste si elle est paginée / repliée.
        for _ in range(30):
            if not self._cliquer_texte(page, r"^\s*(afficher|voir|charger) plus|tout afficher"):
                break
            self._attendre_stable(page, 5000)

        bulletins, vus = [], set()
        numero_page = 0
        while True:
            for b in self._extraire_lignes(page):
                cle = (b["employeur"], b["periode"], b["libelle"])
                if cle not in vus:
                    vus.add(cle)
                    b["page"] = numero_page
                    bulletins.append(b)
            suivant = page.locator("a:visible, button:visible").filter(
                has_text=re.compile(r"^\s*(suivant|page suivante|›|»|>)\s*$", re.I))
            if numero_page >= 50 or not suivant.count() or not suivant.first.is_enabled():
                break
            suivant.first.click()
            numero_page += 1
            self._attendre_stable(page, 8000)
        return bulletins

    def _finaliser_liste(self, bulletins):
        params = parametres.charger()
        mini = params.get("periode_min") or ""
        bulletins = [b for b in bulletins if b["periode"] >= mini]
        bulletins.sort(key=lambda b: (b["periode"], b["employeur"]))
        bibliotheque.comparer(bulletins, params, parametres.correspondances(params))
        manquants = sum(1 for b in bulletins if not b["present"])
        self.log(f"{len(bulletins)} bulletins trouvés sur Pajemploi, {manquants} manquants")
        self._maj(phase="connecte", bulletins=bulletins, derniere_analyse=datetime.now().isoformat(),
                  message=f"{len(bulletins)} bulletins sur Pajemploi — {manquants} à récupérer.")

    def _extraire_lignes(self, page):
        """Repère chaque lien/bouton de bulletin et lit la ligne (ou carte) qui l'entoure."""
        script = r"""
        () => {
          const cliquables = [...document.querySelectorAll('a, button, [role=button], [role=link]')];
          const motif = /bulletin|t[ée]l[ée]charg|pdf|visualiser|consulter/i;
          const res = [];
          cliquables.forEach((el, index) => {
            const desc = [el.innerText, el.title, el.getAttribute('aria-label'), el.getAttribute('href'),
                          el.getAttribute('download')].join(' ');
            if (!motif.test(desc)) return;
            if (el.offsetParent === null) return;
            // Remonter jusqu'au conteneur qui donne le contexte de la ligne.
            let c = el, texte = '';
            for (let i = 0; i < 8 && c.parentElement; i++) {
              c = c.parentElement;
              texte = c.innerText || '';
              if (/(janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\s+20\d\d|\b(0?[1-9]|1[0-2])\/20\d\d|20\d\d-(0[1-9]|1[0-2])/i.test(texte)) break;
            }
            // Contexte de section (titre au-dessus, ex. nom de l'employeur)
            let titre = '';
            let s = c;
            for (let i = 0; i < 6 && s && !titre; i++) {
              let p = s.previousElementSibling;
              while (p && !titre) {
                if (/^H[1-6]$/.test(p.tagName) || p.querySelector && p.querySelector('h1,h2,h3,h4,h5,h6')) {
                  titre = p.innerText.trim().split('\n')[0];
                }
                p = p.previousElementSibling;
              }
              s = s.parentElement;
            }
            // En-têtes de tableau pour repérer la colonne « employeur ».
            let entetes = [], cellules = [];
            const tr = el.closest('tr');
            if (tr) {
              const table = tr.closest('table');
              entetes = table ? [...table.querySelectorAll('thead th')].map(t => t.innerText.trim()) : [];
              cellules = [...tr.children].map(td => td.innerText.trim());
            }
            res.push({index, texte: texte.trim().slice(0, 1500), titre,
                      lien: (el.innerText || el.title || el.getAttribute('aria-label') || '').trim().slice(0, 80),
                      href: el.getAttribute('href') || '', entetes, cellules});
          });
          return res;
        }
        """
        lignes = page.evaluate(script)
        resultat = []
        for l in lignes:
            periode = bibliotheque.periode_depuis_texte(l["texte"])
            if not periode:
                continue
            employeur = self._deviner_employeur(l)
            if not employeur:
                continue
            resultat.append({
                "employeur": employeur,
                "periode": periode,
                "libelle": l["lien"] or "bulletin",
                "index": l["index"],
                "href": l["href"],
                "texte": l["texte"][:300],
            })
        # Une même ligne peut contenir plusieurs boutons (voir / télécharger) :
        # on garde de préférence celui qui parle de bulletin ou de téléchargement.
        par_ligne = {}
        for b in resultat:
            cle = (b["employeur"], b["periode"], b["texte"])
            score = 2 if RE_BULLETIN.search(b["libelle"] + b["href"]) else (
                1 if re.search(r"t[ée]l[ée]charg|pdf", b["libelle"] + b["href"], re.I) else 0)
            if cle not in par_ligne or score > par_ligne[cle][0]:
                par_ligne[cle] = (score, b)
        return [v[1] for v in par_ligne.values()]

    def _deviner_employeur(self, ligne):
        # 1) Tableau avec une colonne « Employeur ».
        for i, entete in enumerate(ligne.get("entetes") or []):
            if re.search(r"employeur|parent|nom", entete, re.I) and i < len(ligne["cellules"]):
                return ligne["cellules"][i].split("\n")[0].strip()
        # 2) Ligne / carte : première ligne de texte qui ressemble à un nom.
        for morceau in ligne["texte"].split("\n"):
            morceau = morceau.strip()
            if not morceau or len(morceau) > 60:
                continue
            if bibliotheque.periode_depuis_texte(morceau) or RE_MONTANT.search(morceau):
                continue
            if RE_BRUIT.search(morceau) or re.search(r"\d{3,}", morceau):
                continue
            if re.search(r"[A-Za-zÀ-ÿ]{2,}", morceau):
                return re.sub(r"^(employeur|parent)\s*:\s*", "", morceau, flags=re.I)
        # 3) Titre de section au-dessus de la liste.
        titre = (ligne.get("titre") or "").strip()
        if titre and not RE_BRUIT.search(titre):
            return titre
        return ""

    # -------------------------------------------------- téléchargements
    def _cmd_telecharger_manquants(self, cibles=None):
        """Tous les bulletins manquants, ou seulement ceux dont l'emplacement prévu est dans `cibles`."""
        etat = self.lire_etat()
        a_faire = [b for b in etat["bulletins"] if not b["present"] and (cibles is None or b["cible"] in cibles)]
        if not a_faire:
            self._maj(message="Aucun bulletin manquant.")
            return
        self._verifier_dossier()
        if not self._page or self._page.is_closed() or not self._semble_connecte(self._page):
            self._entetes_api = None
            self._connecter()
        page = self._page
        par_api = any(b.get("idDeclaration") for b in a_faire)
        if par_api and not self._entetes_api:
            self._aller_aux_bulletins(page)
        self._maj(phase="telechargement", progression={"fait": 0, "total": len(a_faire)})
        reussis = 0
        page_courante = None
        for n, b in enumerate(a_faire, 1):
            if self._arret.is_set():
                restants = len(a_faire) - n + 1
                self.log(f"Téléchargement interrompu ({reussis} récupéré(s), {restants} restant(s))")
                self._maj(phase="connecte", progression=None,
                          message=f"Téléchargement interrompu : {reussis} bulletin(s) récupéré(s), "
                                  f"{restants} restant(s) à récupérer.")
                return
            self._maj(message=f"Téléchargement {n}/{len(a_faire)} : {b['client']} — {b['periode']}")
            try:
                cible = Path(b["cible"])
                cible.parent.mkdir(parents=True, exist_ok=True)
                if b.get("idDeclaration"):
                    self._telecharger_via_api(b, cible)
                else:
                    if page_courante != b.get("page", 0) or not self._url_liste or page.url != self._url_liste:
                        self._revenir_a_la_page(page, b.get("page", 0))
                        page_courante = b.get("page", 0)
                    self._telecharger(page, b, cible)
                reussis += 1
                self.log(f"Enregistré : {cible}")
                self._marquer_present(b, str(cible))
            except Exception as e:  # noqa: BLE001
                self.log(f"Échec pour {b['client']} {b['periode']} : {str(e).splitlines()[0]}")
                page_courante = None
            self._maj(progression={"fait": n, "total": len(a_faire)})
        self._maj(phase="connecte", progression=None,
                  message=f"{reussis} bulletin(s) récupéré(s) sur {len(a_faire)}.")

    def _revenir_a_la_page(self, page, numero):
        self._aller_aux_bulletins(page)
        for _ in range(30):
            if not self._cliquer_texte(page, r"^\s*(afficher|voir|charger) plus|tout afficher"):
                break
            self._attendre_stable(page, 5000)
        for _ in range(numero):
            page.locator("a:visible, button:visible").filter(
                has_text=re.compile(r"^\s*(suivant|page suivante|›|»|>)\s*$", re.I)).first.click()
            self._attendre_stable(page, 8000)

    def _retrouver_element(self, page, b):
        """Retrouve le lien du bulletin après rechargement (même ligne : employeur + période)."""
        for l in self._extraire_lignes(page):
            if l["employeur"] == b["employeur"] and l["periode"] == b["periode"] and l["texte"] == b["texte"]:
                return page.locator("a, button, [role=button], [role=link]").nth(l["index"])
        return page.locator("a, button, [role=button], [role=link]").nth(b["index"])

    def _telecharger(self, page, b, cible):
        el = self._retrouver_element(page, b)
        el.scroll_into_view_if_needed()
        pages_avant = set(self._contexte.pages)
        try:
            with page.expect_download(timeout=30000) as info:
                el.click()
            info.value.save_as(str(cible))
            return
        except Exception:
            pass
        # Le PDF s'est peut-être ouvert dans un nouvel onglet.
        for p in self._contexte.pages:
            if p not in pages_avant:
                try:
                    p.wait_for_load_state(timeout=15000)
                    if self._enregistrer_url(p.url, cible):
                        return
                finally:
                    p.close()
        href = b.get("href") or ""
        if href and not href.startswith(("javascript", "#")):
            if self._enregistrer_url(urljoin(page.url, href), cible):
                return
        raise RuntimeError("le fichier PDF n'a pas pu être récupéré")

    def _enregistrer_url(self, url, cible):
        reponse = self._contexte.request.get(url)
        corps = reponse.body()
        if reponse.ok and corps[:4] == b"%PDF":
            cible.write_bytes(corps)
            return True
        return False

    def _marquer_present(self, bulletin, chemin):
        with self._verrou:
            for b in self.etat["bulletins"]:
                if b["cible"] == bulletin["cible"]:
                    b["present"] = True
                    b["fichier_existant"] = chemin

    # ------------------------------------------------------ diagnostic
    def _cmd_diagnostic(self):
        if not self._page:
            raise RuntimeError("Aucun navigateur ouvert.")
        dossier = self._sauver_diagnostic("manuel")
        self._maj(message=f"Diagnostic enregistré dans {dossier}")

    def _sauver_diagnostic(self, raison):
        """Enregistre capture, HTML et réponses JSON : utile pour adapter le programme
        si Pajemploi change la présentation de son site. Aucun mot de passe n'y figure."""
        if not self._page:
            return None
        dossier = DIAGNOSTICS / f"{datetime.now():%Y-%m-%d_%H-%M-%S}_{raison}"
        try:
            dossier.mkdir(parents=True, exist_ok=True)
            self._page.screenshot(path=str(dossier / "capture.png"), full_page=True)
            html = self._page.content()
            html = re.sub(r'(type="password"[^>]*value=")[^"]*', r"\1***", html)
            (dossier / "page.html").write_text(html, encoding="utf-8")
            (dossier / "adresse.txt").write_text(self._page.url, encoding="utf-8")
            (dossier / "reponses.json").write_text(
                json.dumps(self._reponses_json, ensure_ascii=False, indent=1), encoding="utf-8")
            (dossier / "requetes.json").write_text(
                json.dumps(self._requetes, ensure_ascii=False, indent=1), encoding="utf-8")
            self.log(f"Diagnostic enregistré : {dossier.name}")
        except Exception:
            pass
        return dossier
