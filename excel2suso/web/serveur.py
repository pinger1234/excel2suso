"""Serveur de l'application web d'excel2suso (bibliothèque standard seulement).

    excel2suso-web [--port 8765] [--hote 127.0.0.1] [--sans-navigateur]

Sert l'application (dossier static/) et une interface JSON :
  - le moteur (vérifier, ouvrir, enregistrer, préremplir…) — que le navigateur sait aussi faire hors ligne ;
  - ce que le navigateur ne peut pas faire lui-même : parler au Designer et à Headquarters (ces serveurs
    n'acceptent pas les requêtes d'un autre site), importer un PDF, traduire avec les modules installés.

Les mots de passe ne servent qu'à la requête en cours : ils ne sont ni enregistrés ni journalisés.
Par défaut le serveur n'écoute que sur cet ordinateur (127.0.0.1)."""

import argparse
import json
import mimetypes
import sys
import threading
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from . import pont
from . import taches
from .empaquetage import zip_moteur
from .operations import moteur as _moteur

STATIQUE = Path(__file__).resolve().parent / "static"
POLICES = Path(__file__).resolve().parents[1] / "interface" / "ressources" / "polices"   # partagées avec le bureau
TAILLE_MAX = 200 * 1024 * 1024


# ------------------------------------------------------------------ fichiers du moteur pour le navigateur
# ------------------------------------------------------------------ tâches longues (envoi, import, traduction)
class Tache:
    taches = {}
    verrou = threading.Lock()

    def __init__(self, fonction):
        self.id = uuid.uuid4().hex
        self.messages, self.max, self.progres = [], 0, 0
        self.fini, self.ok, self.resultat, self.erreur = False, None, None, None
        self.arret = threading.Event()
        with Tache.verrou:
            Tache.taches[self.id] = self
            for vieux in list(Tache.taches)[:-50]:          # on garde les 50 dernières
                Tache.taches.pop(vieux, None)
        threading.Thread(target=self._executer, args=(fonction,), daemon=True).start()

    def journal(self, texte, style=None):
        self.messages.append({"texte": str(texte), "style": style})

    def _executer(self, fonction):
        try:
            self.resultat = fonction(self)
            if self.ok is None:
                self.ok = True
        except Exception as e:  # noqa: BLE001 - message lisible pour l'utilisateur
            self.ok, self.erreur = False, str(e) or e.__class__.__name__
            self.journal(f"Erreur : {self.erreur}", "err")
            traceback.print_exc()
        finally:
            self.fini = True

    def etat(self, depuis=0):
        return {"id": self.id, "messages": self.messages[depuis:], "total": len(self.messages), "max": self.max,
                "progres": self.progres, "fini": self.fini, "ok": self.ok, "erreur": self.erreur,
                "resultat": self.resultat if self.fini else None}


def etat_serveur():
    infos = {"serveur": True, "version": pont.version(), "traduction": {"moteur": False, "modeles": []}}
    try:
        from excel2suso.moteur import traduction as T
        infos["traduction"] = {"moteur": T.moteur_disponible(),
                               "modeles": sorted(f"{s}_{c}" for s, c in T.modeles_installes())}
    except Exception:  # noqa: BLE001
        pass
    try:
        import pdfplumber  # noqa: F401
        infos["pdf"] = True
    except ImportError:
        infos["pdf"] = False
    return infos


# ------------------------------------------------------------------ HTTP
class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "excel2suso-web"
    hotes_autorises = {"127.0.0.1", "localhost", "[::1]"}

    def log_message(self, fmt, *args):            # pas de journal des requêtes (elles contiennent des identifiants)
        pass

    def _hote_ok(self):
        hote = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower()
        return "*" in self.hotes_autorises or hote in self.hotes_autorises

    def _json(self, donnees, statut=200):
        corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        self.send_response(statut)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def _erreur(self, message, statut=400):
        self._json({"erreur": message}, statut)

    def _pyodide(self, nom):
        """Fichier de Pyodide ou roue, vérifié par son empreinte (téléchargé une fois, puis en cache)."""
        from . import pyodide_local
        try:
            corps = pyodide_local.fichier(nom)
        except pyodide_local.ErreurIntegrite as e:
            return self._erreur(str(e), 404 if "inconnu" in str(e) else 502)
        self.send_response(200)
        types = {".js": "text/javascript", ".json": "application/json", ".wasm": "application/wasm"}
        self.send_header("Content-Type", types.get(Path(nom).suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):  # noqa: N802
        if not self._hote_ok():
            return self._erreur("Hôte non autorisé.", 403)
        url = urlparse(self.path)
        if url.path == "/api/etat":
            return self._json(etat_serveur())
        if url.path.startswith("/api/taches/"):
            t = Tache.taches.get(url.path.rsplit("/", 1)[-1])
            if not t:
                return self._erreur("Tâche inconnue.", 404)
            depuis = int((parse_qs(url.query).get("depuis") or ["0"])[0])
            return self._json(t.etat(depuis))
        if url.path in ("/moteur.zip", "/app/moteur.zip"):
            corps = zip_moteur()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            return self.wfile.write(corps)
        chemin = url.path.lstrip("/") or "index.html"
        if chemin.startswith("app/"):
            chemin = chemin[4:] or "index.html"
        if chemin.startswith("pyodide/"):
            return self._pyodide(chemin[len("pyodide/"):])
        base = STATIQUE
        if chemin.startswith("polices/"):
            base, chemin = POLICES, chemin[len("polices/"):]
        if chemin == "en.json":                              # catalogue anglais, partagé avec l'application de bureau
            base = Path(__file__).resolve().parents[1] / "moteur" / "ressources"
        fichier = (base / chemin).resolve()
        if not str(fichier).startswith(str(base.resolve())) or not fichier.is_file():
            fichier = STATIQUE / "index.html"
        corps = fichier.read_bytes()
        if fichier.name == "sw.js":
            corps = corps.replace(b"__VERSION__", pont.version().encode())
        if fichier.name == "index.html":
            from excel2suso.moteur.apercu import Apercu
            from excel2suso.moteur import statistiques
            corps = corps.replace(b"'__APERCU__'", Apercu.empreintes_csp().encode())
            corps = corps.replace(b"__STATS__", statistiques.configuration().get("goatcounter", "").encode())
        self.send_response(200)
        type_mime = mimetypes.guess_type(fichier.name)[0] or "application/octet-stream"
        if fichier.suffix == ".webmanifest":
            type_mime = "application/manifest+json"
        if fichier.suffix == ".json":
            type_mime = "application/json"
        self.send_header("Content-Type", type_mime + ("; charset=utf-8" if type_mime.startswith(("text/", "application/javascript")) else ""))
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(corps)

    def do_POST(self):  # noqa: N802
        if not self._hote_ok():
            return self._erreur("Hôte non autorisé.", 403)
        # JSON obligatoire : un autre site ne peut pas envoyer ce type de requête sans autorisation (CORS)
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._erreur("Requête JSON attendue.", 415)
        taille = int(self.headers.get("Content-Length") or 0)
        if taille > TAILLE_MAX:
            return self._erreur("Requête trop volumineuse.", 413)
        try:
            d = json.loads(self.rfile.read(taille) or b"{}")
        except ValueError:
            return self._erreur("JSON invalide.")
        chemin = urlparse(self.path).path
        try:
            if chemin.startswith("/api/moteur/"):
                return self._json(_moteur(chemin.rsplit("/", 1)[-1], d))
            if chemin[len("/api/"):] in taches.COURTES:
                return self._json(taches.COURTES[chemin[len("/api/"):]](d))
            nom = chemin[len("/api/"):]
            if nom in taches.TACHES:
                fonction = taches.TACHES[nom]
                return self._json({"tache": Tache(lambda t: fonction(d, t)).id})
            if chemin.startswith("/api/taches/") and chemin.endswith("/arreter"):
                t = Tache.taches.get(chemin.split("/")[3])
                if t:
                    t.arret.set()
                return self._json({"ok": bool(t)})
        except KeyError as e:
            return self._erreur(f"Champ manquant : {e}")
        except Exception as e:  # noqa: BLE001
            from excel2suso.moteur.validation import ErreursValidation
            if isinstance(e, ErreursValidation):
                return self._json({"erreur": "Le classeur contient des erreurs.", "messages": e.messages}, 422)
            traceback.print_exc()
            return self._erreur(str(e) or e.__class__.__name__, 500)
        return self._erreur("Adresse inconnue.", 404)


def creer_serveur(hote="127.0.0.1", port=8765, autorises=()):
    Gestionnaire.hotes_autorises = {"127.0.0.1", "localhost", "[::1]", *(h.lower() for h in autorises)}
    if hote not in ("127.0.0.1", "localhost", "::1"):
        Gestionnaire.hotes_autorises.add(hote.lower())
    return ThreadingHTTPServer((hote, port), Gestionnaire)


def main(argv=None):
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="excel2suso-web", description="Application web d'excel2suso.")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--hote", default="127.0.0.1",
                    help="adresse d'écoute ; 0.0.0.0 pour un serveur partagé (à placer derrière HTTPS)")
    ap.add_argument("--nom", action="append", default=[], metavar="NOM_DE_DOMAINE",
                    help="nom sous lequel le serveur est joint (ex. excel2suso.mon-institut.org) ; « * » pour tous")
    ap.add_argument("--sans-navigateur", action="store_true", help="ne pas ouvrir le navigateur")
    a = ap.parse_args(argv)
    serveur = creer_serveur(a.hote, a.port, a.nom)
    adresse = f"http://{'localhost' if a.hote in ('127.0.0.1', '0.0.0.0') else a.hote}:{a.port}/"
    print(f"excel2suso {pont.version()} — application web : {adresse}")
    if a.hote not in ("127.0.0.1", "localhost"):
        print("Serveur partagé : placez-le derrière HTTPS (les mots de passe du Designer transitent par lui).")
    print("Ctrl+C pour arrêter.")
    if not a.sans_navigateur:
        threading.Timer(0.8, lambda: webbrowser.open(adresse)).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")


if __name__ == "__main__":
    main()
