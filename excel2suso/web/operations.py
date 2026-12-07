"""Opérations du moteur appelées par l'application web, identiques dans le navigateur (Pyodide, hors ligne)
et sur le serveur excel2suso-web. Les fichiers circulent en base64 ; les images sous la forme
{chemin relatif au classeur: base64}. Aucun accès réseau."""

import base64
import io
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from . import pont


class Espace:
    """Dossier temporaire où l'on dépose les images envoyées par le navigateur ({chemin relatif: base64})."""

    def __init__(self, images=None):
        self.dossier = tempfile.mkdtemp(prefix="excel2suso-web-")
        for rel, b64 in (images or {}).items():
            chemin = self._chemin(rel)
            if chemin:
                os.makedirs(os.path.dirname(chemin), exist_ok=True)
                with open(chemin, "wb") as f:
                    f.write(base64.b64decode(b64))

    def _chemin(self, rel):
        rel = str(rel).replace("\\", "/").lstrip("/")
        chemin = os.path.normpath(os.path.join(self.dossier, rel))
        return chemin if chemin.startswith(self.dossier + os.sep) else None

    def images(self):
        """Fichiers présents dans le dossier (hors classeurs) -> {chemin relatif: base64}."""
        sortie = {}
        for f in Path(self.dossier).rglob("*"):
            if f.is_file() and f.suffix.lower() not in (".xlsx", ".pdf") and f.stat().st_size < 30 * 1024 * 1024:
                sortie[f.relative_to(self.dossier).as_posix()] = base64.b64encode(f.read_bytes()).decode()
        return sortie

    def fermer(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fermer()


def rapport_import_json(rapport):
    if rapport is None:
        return None
    return {"titre": getattr(rapport, "titre", ""), "texte": rapport.texte() if hasattr(rapport, "texte") else "",
            "a_completer": list(getattr(rapport, "a_completer", [])),
            "hypotheses": list(getattr(rapport, "hypotheses", [])), "a_revoir": list(getattr(rapport, "a_revoir", [])),
            "comptes": {k: list(v) for k, v in (getattr(rapport, "comptes", {}) or {}).items()},
            "comptes_ok": bool(getattr(rapport, "comptes_ok", True)), "non_repris": getattr(rapport, "non_repris", ""),
            "titre_questionnaire": getattr(rapport, "titre_questionnaire", ""),
            "variable_questionnaire": getattr(rapport, "variable_questionnaire", "")}


def moteur(nom, d):
    if nom == "session":                       # édition : le Document de l'application de bureau
        from . import session
        return session.executer(d)
    images = d.get("images") or {}
    with Espace(images) as esp:
        if nom == "schema":
            return pont.schema()
        if nom == "vierge":
            return {"etat": pont.vierge(), "images": {}}
        if nom == "exemple":
            etat = pont.exemple(esp.dossier)
            return {"etat": etat, "images": esp.images()}
        if nom == "ouvrir":
            contenu = base64.b64decode(d["fichier"])
            if str(d.get("nom", "")).lower().endswith(".zip"):       # projet complet : classeur + images
                with zipfile.ZipFile(io.BytesIO(contenu)) as z:
                    for n in z.namelist():
                        cible = esp._chemin(n)
                        if cible and not n.endswith("/"):
                            os.makedirs(os.path.dirname(cible), exist_ok=True)
                            Path(cible).write_bytes(z.read(n))
                classeurs = sorted(Path(esp.dossier).rglob("*.xlsx"), key=lambda f: len(f.parts))
                if not classeurs:
                    raise ValueError("Le zip ne contient aucun classeur .xlsx.")
                base = classeurs[0].parent
                etat = pont.ouvrir(str(classeurs[0]))
                images = {f.relative_to(base).as_posix(): base64.b64encode(f.read_bytes()).decode()
                          for f in base.rglob("*") if f.is_file() and f.suffix.lower() not in (".xlsx", ".pdf")}
                return {"etat": etat, "images": images}
            chemin = os.path.join(esp.dossier, "classeur.xlsx")
            Path(chemin).write_bytes(contenu)
            return {"etat": pont.ouvrir(chemin)}
        if nom == "archive":
            nom_classeur = d.get("nom") or "questionnaire.xlsx"
            chemin = os.path.join(esp.dossier, nom_classeur)
            pont.enregistrer(d["etat"], chemin, esp.dossier)
            tampon = io.BytesIO()
            with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
                for f in sorted(Path(esp.dossier).rglob("*")):
                    if f.is_file():
                        z.write(f, f.relative_to(esp.dossier).as_posix())
            return {"fichier": base64.b64encode(tampon.getvalue()).decode()}
        if nom == "enregistrer":
            chemin = os.path.join(esp.dossier, "questionnaire.xlsx")
            pont.enregistrer(d["etat"], chemin, esp.dossier)
            return {"fichier": base64.b64encode(Path(chemin).read_bytes()).decode()}
        if nom == "modele":
            chemin = os.path.join(esp.dossier, "modele.xlsx")
            pont.modele(chemin, bool(d.get("exemple", True)))
            return {"fichier": base64.b64encode(Path(chemin).read_bytes()).decode()}
        if nom == "verifier":
            rapport = pont.verifier(d["etat"], esp.dossier)
            for p in rapport["problemes"]:                    # chemins relatifs au classeur, pas au dossier de travail
                for cle in ("message", "court"):
                    p[cle] = p[cle].replace(esp.dossier + os.sep, "").replace(esp.dossier + "/", "")
            return rapport
        if nom == "preremplir":
            etat, ajoutees, cles = pont.preremplir(d["etat"], esp.dossier)
            return {"etat": etat, "ajoutees": ajoutees, "cles": cles}
        if nom == "commandes":
            return pont.commandes(d["etat"], esp.dossier)
    raise ValueError(f"Opération inconnue : {nom}")


