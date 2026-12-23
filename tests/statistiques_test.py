"""Statistiques anonymes d'utilisation : ce qui part (nom de fonction, interface, version, système, rien d'autre),
une fois par lancement, jamais après un refus ni avant l'avis ; refus par l'environnement (EXCEL2SUSO_STATISTIQUES,
DO_NOT_TRACK, CI) ; application de bureau (avis, refus, case du menu), ligne de commande (avis une fois,
--sans-statistiques) et application web (bandeau, refus, menu), contre un faux compteur GoatCounter.

    python tests/statistiques_test.py            (ajoutez --sans-web pour sauter la partie navigateur)
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
for v in ("CI", "DO_NOT_TRACK", "EXCEL2SUSO_STATISTIQUES"):
    os.environ.pop(v, None)

RECUS = []


class Compteur(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _fin(self):
        self.send_response(202)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def do_POST(self):  # noqa: N802
        corps = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        RECUS.append({"api": urlparse(self.path).path, "auth": self.headers.get("Authorization"),
                      "corps": json.loads(corps or b"{}")})
        self._fin()

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        RECUS.append({"pixel": u.path, "q": {k: v[0] for k, v in parse_qs(u.query).items()},
                      "cookie": self.headers.get("Cookie"), "referer": self.headers.get("Referer")})
        self._fin()


srv = ThreadingHTTPServer(("127.0.0.1", 8793), Compteur)
threading.Thread(target=srv.serve_forever, daemon=True).start()
dossier = Path(tempfile.mkdtemp())
CONFIG = dossier / "statistiques.json"
CONFIG.write_text(json.dumps({"goatcounter": "http://127.0.0.1:8793", "cle_api": "cle-test"}), encoding="utf-8")
os.environ["EXCEL2SUSO_STATISTIQUES_CONFIG"] = str(CONFIG)
os.environ["HOME"] = os.environ["USERPROFILE"] = str(dossier)          # réglages de test

from excel2suso.moteur import statistiques as S  # noqa: E402

ECHECS = []


def verifier(libelle, obtenu, attendu):
    if obtenu != attendu:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, "— obtenu", repr(obtenu), "attendu", repr(attendu))


def attendre(n, delai=10):
    fin = time.time() + delai
    while len(RECUS) < n and time.time() < fin:
        time.sleep(0.05)
    time.sleep(0.2)


# ------------------------------------------------------------------ moteur
verifier("compteur configuré", S.configuree(), True)
verifier("envoyé", S.signaler("envoi_designer", "bureau", {}, attendre=True), True)
attendre(1)
hit = RECUS[-1]["corps"]["hits"][0]
verifier("API GoatCounter, clé, sans sessions", (RECUS[-1]["api"], RECUS[-1]["auth"], RECUS[-1]["corps"]["no_sessions"]),
         ("/api/v0/count", "Bearer cle-test", True))
verifier("seulement fonction, titre, événement, système et version", sorted(hit), ["event", "path", "title", "user_agent"])
verifier("chemin : interface et fonction", hit["path"], "/bureau/envoi_designer")
verifier("version et système dans l'agent", f"excel2suso/{S.version()}" in hit["user_agent"] and S.systeme() in hit["user_agent"], True)
verifier("une fois par lancement", S.signaler("envoi_designer", "bureau", {}), False)
verifier("lancement : avec la version", S.evenement("demarrage", "web")["path"], f"/web/demarrage/{S.version()}")
try:
    S.evenement("titre: Enquête ménages", "bureau")
    verifier("fonction inconnue refusée", "acceptée", "refusée")
except ValueError:
    pass
verifier("refus dans les réglages", S.signaler("apercu", "bureau", {"statistiques": False}), False)
for env, valeur, attendu in (("EXCEL2SUSO_STATISTIQUES", "non", False), ("DO_NOT_TRACK", "1", False), ("CI", "true", False)):
    os.environ[env] = valeur
    verifier(f"refus par {env}={valeur}", S.actives({}), attendu)
    os.environ.pop(env)
os.environ.update(CI="true", EXCEL2SUSO_STATISTIQUES="oui")
verifier("EXCEL2SUSO_STATISTIQUES=oui l'emporte sur CI", S.actives({}), True)
os.environ.pop("CI"), os.environ.pop("EXCEL2SUSO_STATISTIQUES")
CONFIG.write_text(json.dumps({"goatcounter": "http://exemple.org"}), encoding="utf-8")
verifier("adresse non chiffrée refusée", S.configuree(), False)
CONFIG.write_text(json.dumps({"goatcounter": "http://127.0.0.1:8793", "cle_api": "cle-test"}), encoding="utf-8")

# ------------------------------------------------------------------ ligne de commande
env = dict(os.environ, PYTHONPATH=RACINE)
classeur = str(dossier / "cli.xlsx")


def cli(*args, **kw):
    return subprocess.run([sys.executable, "-m", "excel2suso", classeur, *args], capture_output=True, text=True,
                          env=dict(env, **kw), cwd=str(dossier))


n = len(RECUS)
p = cli("--modele")
attendre(n + 1)
verifier("CLI : avis au premier usage", "Statistiques anonymes" in p.stderr, True)
verifier("CLI : fonction comptée", RECUS[-1]["corps"]["hits"][0]["path"] if len(RECUS) > n else None, "/cli/modele")
p = cli("--dry-run")
attendre(n + 2)
verifier("CLI : avis une seule fois", "Statistiques anonymes" in p.stderr, False)
verifier("CLI : vérification comptée", RECUS[-1]["corps"]["hits"][0]["path"], "/cli/verification")
n = len(RECUS)
cli("--dry-run", "--sans-statistiques")
cli("--dry-run", EXCEL2SUSO_STATISTIQUES="non")
time.sleep(1)
verifier("CLI : --sans-statistiques et EXCEL2SUSO_STATISTIQUES=non", len(RECUS), n)

# ------------------------------------------------------------------ application de bureau
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from excel2suso.interface.modeles import Reglages  # noqa: E402

REGLAGES = dossier / "reglages_bureau.json"
Reglages.chemin = staticmethod(lambda: REGLAGES)
app = QApplication(sys.argv)
from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402

S.oublier_session()
reponse = {"bouton": "Refuser"}


def exec_avis(self):
    next(b for b in self.buttons() if b.text() == reponse["bouton"]).click()
    return 0


QMessageBox.exec = exec_avis
n = len(RECUS)
f = FenetrePrincipale()
f.stat("exemple")
verifier("bureau : rien avant l'avis", len(RECUS), n)
f._avis_statistiques()
f.stat("exemple")
time.sleep(1)
verifier("bureau : refus enregistré, rien envoyé", (f.reglages.get("statistiques"), len(RECUS)), (False, n))
verifier("bureau : case du menu décochée", f.action_statistiques.isChecked(), False)
f.action_statistiques.setChecked(True)
f.stat("exemple")
attendre(n + 1)
verifier("bureau : accepté depuis le menu, fonction comptée", RECUS[-1]["corps"]["hits"][0]["path"], "/bureau/exemple")
f.close()
REGLAGES.unlink()
S.oublier_session()
reponse["bouton"] = "D'accord"
n = len(RECUS)
f2 = FenetrePrincipale()
f2._avis_statistiques()
attendre(n + 1)
verifier("bureau : accord, lancement compté avec la version",
         (f2.reglages.get("statistiques"), RECUS[-1]["corps"]["hits"][0]["path"]), (True, f"/bureau/demarrage/{S.version()}"))
f2.close()

# ------------------------------------------------------------------ application web (serveur excel2suso-web)
if "--sans-web" not in sys.argv:
    import asyncio

    from playwright.async_api import async_playwright

    from excel2suso.web.serveur import creer_serveur
    web = creer_serveur("127.0.0.1", 8792)
    threading.Thread(target=web.serve_forever, daemon=True).start()

    async def navigateur():
        async with async_playwright() as p:
            nav = await p.chromium.launch()
            pg = await (await nav.new_context(viewport={"width": 1440, "height": 900})).new_page()
            erreurs = []
            pg.on("pageerror", lambda e: erreurs.append(str(e)))
            await pg.add_init_script("if (!localStorage.getItem('excel2suso-reglages')) "
                                     "localStorage.setItem('excel2suso-reglages', JSON.stringify({visite_vue: true}))")
            await pg.goto("http://127.0.0.1:8792/?brouillon=non")
            await pg.wait_for_selector(".bandeau-statistiques", timeout=120000)
            n = len(RECUS)
            await pg.click(".bandeau-statistiques button:text-is('Refuser')")
            await pg.evaluate("excel2suso.Stats.signaler('exemple')")
            await asyncio.sleep(1)
            verifier("web : refus, rien envoyé", (await pg.evaluate("excel2suso.Stats.choix()"), len(RECUS)), (False, n))
            await pg.reload()
            await asyncio.sleep(4)
            verifier("web : plus de bandeau après le choix", await pg.locator(".bandeau-statistiques").count(), 0)
            await pg.click("#b-plus")
            await pg.click(".menu button:has-text('Statistiques anonymes')")
            await asyncio.sleep(1)
            await pg.evaluate("excel2suso.Stats.signaler('exemple')")
            await asyncio.sleep(1.5)
            pixels = [r for r in RECUS[n:] if "pixel" in r]
            chemins = sorted(r["q"].get("p") for r in pixels)
            verifier("web : réactivé depuis le menu, lancement et fonction comptés",
                     chemins, sorted([f"/web/demarrage/{S.version()}", "/web/exemple"]))
            verifier("web : ni cookie ni page d'origine envoyés", {(r["cookie"], r["referer"]) for r in pixels}, {(None, None)})
            if erreurs:
                ECHECS.append("erreurs JavaScript : " + "; ".join(erreurs))
            await nav.close()
    asyncio.run(navigateur())

if ECHECS:
    sys.exit(f"{len(ECHECS)} échec(s)")
print("OK : statistiques anonymes (moteur, ligne de commande, bureau, web)")
