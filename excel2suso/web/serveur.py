"""Serveur de l'application web d'excel2suso (bibliothèque standard seulement).

    excel2suso-web [--port 8765] [--hote 127.0.0.1] [--sans-navigateur]

Sert l'application (dossier static/) et une interface JSON :
  - le moteur (vérifier, ouvrir, enregistrer, préremplir…) — que le navigateur sait aussi faire hors ligne ;
  - ce que le navigateur ne peut pas faire lui-même : parler au Designer et à Headquarters (ces serveurs
    n'acceptent pas les requêtes d'un autre site), importer un PDF, traduire avec les modules installés.

Les mots de passe ne servent qu'à la requête en cours : ils ne sont ni enregistrés ni journalisés.
Par défaut le serveur n'écoute que sur cet ordinateur (127.0.0.1)."""

import argparse
import base64
import io
import json
import mimetypes
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback
import uuid
import webbrowser
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from . import pont
from .empaquetage import zip_moteur
from .operations import Espace, moteur as _moteur, rapport_import_json

STATIQUE = Path(__file__).resolve().parent / "static"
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


# ------------------------------------------------------------------ opérations longues
def _projet_valide(d, esp):
    from excel2suso.moteur.validation import Validateur
    return Validateur(pont.projet_depuis_etat(d["etat"], esp.dossier)).valider()


def tache_envoi(d):
    from excel2suso.interface.modeles.envoi import ProcessusEnvoi

    def travail(t):
        with Espace(d.get("images")) as esp:
            valide = _projet_valide(d, esp)
            infos = {}

            def poster(genre, *v):
                if genre == "log":
                    t.journal(v[0], v[1] if len(v) > 1 else None)
                elif genre == "max":
                    t.max = v[0]
                elif genre == "progress":
                    t.progres = v[0]
                elif genre in ("qid", "link"):
                    infos[genre] = v[0]
                elif genre == "compilation":
                    infos["compilation"] = pont.compilation_json(v[0], d["etat"], esp.dossier)
                elif genre == "done":
                    t.ok = bool(v[0])
            cible = {"mode": d.get("mode", "nouveau"), "title": d.get("titre", ""), "variable": d.get("variable", ""),
                     "public": bool(d.get("public")), "qid": d.get("qid", "")}
            ProcessusEnvoi(d["url"], d["login"], d["mdp"], cible, valide, poster, annule=t.arret.is_set,
                           compiler=d.get("compiler", True)).executer()
            return infos
    return Tache(travail)


def tache_compiler(d):
    from excel2suso.interface.modeles.envoi import compiler_seul

    def travail(t):
        with Espace(d.get("images")) as esp:
            try:
                valide = _projet_valide(d, esp)
            except Exception:  # noqa: BLE001 - sans classeur valide, les erreurs ne sont pas rattachées
                valide = None
            t.journal("Compilation par le Designer…")
            resultat = compiler_seul(d["url"], d["login"], d["mdp"], d["qid"], valide)
            t.journal(resultat.resume(), "ok" if resultat.ok else "err")
            return {"compilation": pont.compilation_json(resultat, d["etat"], esp.dossier)}
    return Tache(travail)


def _progression(t):
    def p(*valeurs):
        if len(valeurs) >= 2 and isinstance(valeurs[0], int):
            t.progres, t.max = valeurs[0], valeurs[1]
            if len(valeurs) > 2:
                t.journal(valeurs[2])
        elif valeurs:
            t.journal(valeurs[-1])
    return p


def tache_import_designer(d):
    from excel2suso.interface.modeles.envoi import importer_depuis_designer
    def travail(t):
        with Espace() as esp:
            m = re.search(r"([0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12})", d["lien"])
            if not m:
                raise ValueError("Lien ou identifiant de questionnaire non reconnu.")
            qid = m.group(1).replace("-", "")
            t.journal("Lecture du questionnaire dans le Designer…")
            projet, rapport = importer_depuis_designer(d["url"], d["login"], d["mdp"], qid, esp.dossier, _progression(t))
            t.journal("Questionnaire lu.", "ok")
            return {"etat": pont.etat_depuis_projet(projet), "images": esp.images(), "qid": qid,
                    "rapport": rapport_import_json(rapport)}
    return Tache(travail)


def tache_import_hq(d):
    from excel2suso.interface.modeles.envoi import importer_depuis_headquarters

    def travail(t):
        with Espace() as esp:
            designer = (d["designer_url"], d["designer_login"], d["designer_mdp"]) if d.get("designer_mdp") else None
            t.journal("Récupération du questionnaire depuis Headquarters…")
            projet, rapport = importer_depuis_headquarters(d["url"], d.get("espace") or "primary", d["login"], d["mdp"],
                                                           d["qid"], d.get("version"), esp.dossier, _progression(t),
                                                           designer=designer)
            t.journal("Questionnaire récupéré.", "ok")
            return {"etat": pont.etat_depuis_projet(projet), "images": esp.images(),
                    "rapport": rapport_import_json(rapport)}
    return Tache(travail)


def tache_import_pdf(d):
    def travail(t):
        from excel2suso.moteur.pdf import importer_pdf
        with Espace() as esp:
            chemin = os.path.join(esp.dossier, "export.pdf")
            Path(chemin).write_bytes(base64.b64decode(d["fichier"]))
            t.journal("Lecture du PDF…")
            projet, rapport = importer_pdf(chemin, _progression(t))
            t.journal("PDF converti.", "ok")
            return {"etat": pont.etat_depuis_projet(projet), "images": {}, "rapport": rapport_import_json(rapport)}
    return Tache(travail)


def tache_traduire(d):
    from excel2suso.moteur import traduction as T

    def travail(t):
        lignes = [dict(r) for r in d["etat"]["traductions"]["lignes"]]
        bilans = {}
        for colonne, code in d["cibles"]:
            t.journal(f"{colonne} : chargement du modèle…")
            b = T.remplir(lignes, colonne, d["source"], code, ecraser=bool(d.get("ecraser")),
                          progression=lambda f, n: (setattr(t, "progres", f), setattr(t, "max", n)), arret=t.arret)
            bilans[colonne] = {"traduites": b.traduites, "a_verifier": [i for i, _ in b.a_verifier]}
            t.journal(f"{colonne} : {b.traduites} ligne(s) traduite(s).", "ok")
        return {"lignes": lignes, "bilans": bilans}
    return Tache(travail)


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
        fichier = (STATIQUE / chemin).resolve()
        if not str(fichier).startswith(str(STATIQUE)) or not fichier.is_file():
            fichier = STATIQUE / "index.html"
        corps = fichier.read_bytes()
        if fichier.name == "sw.js":
            corps = corps.replace(b"__VERSION__", pont.version().encode())
        self.send_response(200)
        type_mime = mimetypes.guess_type(fichier.name)[0] or "application/octet-stream"
        if fichier.suffix == ".webmanifest":
            type_mime = "application/manifest+json"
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
            if chemin == "/api/connexion":
                from excel2suso.interface.modeles.envoi import tester_connexion
                ok, message = tester_connexion(d["url"], d["login"], d["mdp"])
                return self._json({"ok": ok, "message": message})
            if chemin == "/api/hq/lister":
                from excel2suso.interface.modeles.envoi import lister_headquarters
                return self._json({"questionnaires": lister_headquarters(d["url"], d.get("espace") or "primary",
                                                                         d["login"], d["mdp"])})
            taches = {"/api/envoi": tache_envoi, "/api/compiler": tache_compiler,
                      "/api/import/designer": tache_import_designer, "/api/import/hq": tache_import_hq,
                      "/api/import/pdf": tache_import_pdf, "/api/traduire": tache_traduire}
            if chemin in taches:
                return self._json({"tache": taches[chemin](d).id})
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
