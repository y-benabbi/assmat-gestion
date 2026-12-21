"""Teste la lecture des bulletins et le téléchargement par l'API de Pajemploi,
avec un faux serveur local qui imite ses réponses (noms fictifs)."""
import base64
import json
import os
import sys
import tempfile
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ICI = Path(__file__).resolve().parent
os.environ.setdefault("ASSMAT_BASE", tempfile.mkdtemp())
sys.path.insert(0, str(ICI.parent / "app"))

from playwright.sync_api import sync_playwright  # noqa: E402

import pajemploi  # noqa: E402


def declaration(ident, periode, nom, prenom, enfant):
    return {"cdType": "BS", "libType": "Bulletin de salaire", "idDeclaration": ident, "periode": periode + "-01",
            "employeur": {"nom": nom, "prenoms": prenom}, "mntSalaireNetPaye": 400.0,
            "enfants": [{"nom": nom, "prenoms": enfant, "isGarde": True}]}


DONNEES = {
    2026: [declaration("D1", "2026-03", "DUPONT", "JEAN", "LEA"),
           declaration("D2", "2026-03", "MARTIN", "SOPHIE", "LUCAS"),
           declaration("D3", "2026-03", "MARTIN", "SOPHIE", "EMMA")],
    2025: [declaration("D4", "2025-12", "DUPONT", "JEAN", "LEA")],
}
appels = []


class Serveur(BaseHTTPRequestHandler):
    lenteur = 0.0

    def log_message(self, *a):
        pass

    def _repondre(self, statut, corps, type_="application/json"):
        self.send_response(statut)
        self.send_header("Content-Type", type_)
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        if self.path.startswith("/salarie/documents/bulletins"):
            # Comme la vraie page : elle appelle l'API avec son autorisation dès son chargement.
            page = b"""<html><body><a href="/logout">Se d\xc3\xa9connecter</a><script>
              setTimeout(() => fetch('/paje/apaj/v1/documents/voletsSociaux/rechercher', {method: 'POST',
                headers: {'Authorization': 'Bearer jeton-test', 'Content-Type': 'application/json'},
                body: JSON.stringify({typeDocuments: ['BS'], periodeDeclarationDebut: '2026-01',
                                      periodeDeclarationFin: '2026-12'})}), 300);
              </script><img src="/lent.png"></body></html>"""
            return self._repondre(200, page, "text/html; charset=utf-8")
        if self.path == "/lent.png":
            time.sleep(6)       # trafic qui traîne (statistiques…) : ne doit pas être attendu
        self._repondre(200, b"<html><body>Bulletins</body></html>", "text/html")

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        appels.append((self.path, self.headers.get("Authorization"), corps))
        if self.headers.get("Authorization") != "Bearer jeton-test":
            return self._repondre(401, b"{}")
        if self.path.endswith("documents/voletsSociaux/rechercher"):
            assert corps["typeDocuments"] == ["BS"]
            debut, fin = corps["periodeDeclarationDebut"], corps["periodeDeclarationFin"]
            trouves = [d for liste in DONNEES.values() for d in liste if debut <= d["periode"][:7] <= fin]
            return self._repondre(200, json.dumps(trouves).encode())
        if self.path.endswith("documents/generer"):
            assert corps["codeParamDoc"] == "PAJE_BULLETIN_SALAIRE"
            time.sleep(Serveur.lenteur)
            ref = corps["criteresAggregation"][0]["value"]
            pdf = b"%PDF-1.4 bulletin " + ref.encode()
            return self._repondre(200, json.dumps({"documentData": base64.b64encode(pdf).decode()}).encode())
        self._repondre(404, b"{}")


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Serveur)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{serveur.server_port}/"
pajemploi.URL_API = url + "paje/apaj/v1/"

p = pajemploi.Pajemploi()
with sync_playwright() as pw:
    contexte = pw.chromium.launch_persistent_context(tempfile.mkdtemp(), headless=True)
    p._contexte = contexte
    contexte.on("request", p._noter_requete)
    p._page = contexte.pages[0]
    p._page.goto(url)
    p._entetes_api = {"authorization": "Bearer jeton-test", "content-type": "application/json"}

    bulletins = p._lister_via_api()
    bulletins.sort(key=lambda x: x["idDeclaration"])
    for x in bulletins:
        print(x["idDeclaration"], x["employeur"], x["enfant"], x["periode"])
    assert [(x["employeur"], x["enfant"], x["periode"]) for x in bulletins] == [
        ("DUPONT JEAN", "Lea", "2026-03"), ("MARTIN SOPHIE", "Lucas", "2026-03"),
        ("MARTIN SOPHIE", "Emma", "2026-03"), ("DUPONT JEAN", "Lea", "2025-12")]
    # Années demandées par lots de 4 en même temps ; arrêt après trois années vides (2024, 2023, 2022).
    annees = sorted({c[2]["periodeDeclarationDebut"][:4] for c in appels if "rechercher" in c[0]}, reverse=True)
    assert annees == [str(a) for a in range(2026, 2018, -1)], annees

    # Mémoire : les mois anciens ne sont plus redemandés, seuls les mois récents le sont.
    maintenant = f"{datetime.now():%Y-%m}"
    acquis = pajemploi.decaler_mois(maintenant, -pajemploi.MOIS_A_REVOIR)
    memoire = pajemploi.lire_memoire()
    assert memoire["acquis_jusqua"] == acquis, memoire
    assert sorted(b["idDeclaration"] for b in memoire["bulletins"]) == sorted(
        x["idDeclaration"] for x in bulletins if x["periode"] <= acquis)
    assert p.etat["memoire"]["acquis_jusqua"] == acquis
    DONNEES[2026].append(declaration("D5", maintenant, "PETIT", "ANNE", "NOE"))
    appels.clear()
    seconde = p._lister_via_api()
    demandes = [(c[2]["periodeDeclarationDebut"], c[2]["periodeDeclarationFin"]) for c in appels if "rechercher" in c[0]]
    print("seconde vérification :", demandes)
    debut = pajemploi.decaler_mois(acquis, 1)
    assert demandes and all(d >= debut for d, _ in demandes) and len(demandes) <= 2, demandes
    assert sorted(x["idDeclaration"] for x in seconde) == ["D1", "D2", "D3", "D4", "D5"], seconde
    DONNEES[2026].pop()

    # « Tout revérifier » : tout l'historique est redemandé.
    appels.clear()
    assert len(p._lister_via_api(complet=True)) == 4
    assert len([c for c in appels if "rechercher" in c[0]]) == 8
    # Oublier la mémoire (bouton « Tout revérifier »).
    p.oublier()
    assert pajemploi.lire_memoire() is None and p.etat["memoire"] is None

    # Page des bulletins : on attend l'autorisation, pas la fin de tout le trafic réseau.
    p._entetes_api = None
    debut_page = time.time()
    p._page.goto(url + "salarie/documents/bulletins", wait_until="domcontentloaded")
    assert p._attendre_jeton(p._page), "autorisation non captée"
    duree = time.time() - debut_page
    print(f"autorisation captée en {duree:.1f} s")
    assert duree < 4 and p._entetes_api["authorization"] == "Bearer jeton-test", duree
    assert p._session_utilisable()

    sortie = Path(tempfile.mkdtemp()) / "b.pdf"
    p._telecharger_via_api(bulletins[1], sortie)
    assert sortie.read_bytes() == b"%PDF-1.4 bulletin D2"

    # Interruption : le bulletin en cours se termine, les suivants ne sont pas téléchargés.
    dossier = Path(tempfile.mkdtemp())
    p.etat["bulletins"] = [dict(x, client="Famille", present=False, cible=str(dossier / f"{x['idDeclaration']}.pdf"))
                           for x in bulletins]
    p._semble_connecte = lambda page: True
    p._verifier_dossier = lambda: None
    Serveur.lenteur = 1.0
    threading.Timer(0.5, p.interrompre).start()
    p._cmd_telecharger_manquants()
    enregistres = sorted(f.name for f in dossier.iterdir())
    print("après interruption :", enregistres, "|", p.etat["message"])
    assert enregistres == ["D1.pdf"], enregistres
    assert p.etat["phase"] == "connecte" and "interrompu" in p.etat["message"]
    assert not p.interrompre(), "aucun téléchargement en cours : rien à interrompre"
    contexte.close()
serveur.shutdown()
print("API OK")
