"""Opérations longues partagées par le serveur excel2suso-web et le moteur du navigateur (Pyodide) :
envoi, compilation, imports, traduction. Chaque fonction reçoit les données de la demande et un objet de suivi t
(t.journal(texte, style), t.max, t.progres, t.ok, t.arret.is_set()) et renvoie un résultat JSON."""
import base64
import os
import re
from pathlib import Path

from . import pont
from .operations import Espace, rapport_import_json


def connexion(d):
    from excel2suso.interface.modeles.envoi import tester_connexion
    ok, message = tester_connexion(d["url"], d["login"], d["mdp"])
    return {"ok": ok, "message": message}


def lister_hq(d):
    from excel2suso.interface.modeles.envoi import lister_headquarters
    return {"questionnaires": lister_headquarters(d["url"], d.get("espace") or "primary", d["login"], d["mdp"])}


def lister_designer(d):
    from excel2suso.interface.modeles.envoi import lister_designer as lister
    return {"questionnaires": lister(d["url"], d["login"], d["mdp"], d.get("recherche", ""))}


def _kobo(d):
    return {"url": d.get("url"), "jeton": d.get("jeton"), "login": d.get("login"), "mdp": d.get("mdp")}


def lister_kobo(d):
    from excel2suso.interface.modeles.envoi import lister_kobo as lister
    return {"formulaires": lister(_kobo(d), d.get("recherche", ""))}


# appels courts (réponse immédiate, sans suivi) : serveur excel2suso-web et moteur du navigateur
COURTES = {"connexion": connexion, "hq/lister": lister_hq, "designer/lister": lister_designer,
           "kobo/lister": lister_kobo}


def _projet_valide(d, esp):
    from excel2suso.moteur.validation import Validateur
    return Validateur(pont.projet_depuis_etat(d["etat"], esp.dossier)).valider()


def envoi(d, t):
    from excel2suso.interface.modeles.envoi import ProcessusEnvoi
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
            elif genre in ("qid", "link", "homonymes"):
                infos[genre] = v[0]
            elif genre == "compilation":
                infos["compilation"] = pont.compilation_json(v[0], d["etat"], esp.dossier)
            elif genre == "done":
                t.ok = None if v[0] is None else bool(v[0])     # None : envoi suspendu (homonyme)
        cible = {"mode": d.get("mode", "nouveau"), "title": d.get("titre", ""), "variable": d.get("variable", ""),
                 "public": bool(d.get("public")), "qid": d.get("qid", ""), "forcer": bool(d.get("forcer"))}
        ProcessusEnvoi(d["url"], d["login"], d["mdp"], cible, valide, poster, annule=t.arret.is_set,
                       compiler=d.get("compiler", True)).executer()
        return infos


def compiler(d, t):
    from excel2suso.interface.modeles.envoi import compiler_seul
    with Espace(d.get("images")) as esp:
        try:
            valide = _projet_valide(d, esp)
        except Exception:  # noqa: BLE001 - sans classeur valide, les erreurs ne sont pas rattachées
            valide = None
        t.journal("Compilation par le Designer…")
        resultat = compiler_seul(d["url"], d["login"], d["mdp"], d["qid"], valide)
        t.journal(resultat.resume(), "ok" if resultat.ok else "err")
        return {"compilation": pont.compilation_json(resultat, d["etat"], esp.dossier)}


def _progression(t):
    def p(*valeurs):
        if len(valeurs) >= 2 and isinstance(valeurs[0], int):
            t.progres, t.max = valeurs[0], valeurs[1]
            if len(valeurs) > 2:
                t.journal(valeurs[2])
        elif valeurs:
            t.journal(valeurs[-1])
    return p


def import_designer(d, t):
    from excel2suso.interface.modeles.envoi import importer_depuis_designer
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


def import_hq(d, t):
    from excel2suso.interface.modeles.envoi import importer_depuis_headquarters

    with Espace() as esp:
        designer = (d["designer_url"], d["designer_login"], d["designer_mdp"]) if d.get("designer_mdp") else None
        t.journal("Récupération du questionnaire depuis Headquarters…")
        projet, rapport = importer_depuis_headquarters(d["url"], d.get("espace") or "primary", d["login"], d["mdp"],
                                                       d["qid"], d.get("version"), esp.dossier, _progression(t),
                                                       designer=designer)
        t.journal("Questionnaire récupéré.", "ok")
        return {"etat": pont.etat_depuis_projet(projet), "images": esp.images(),
                "rapport": rapport_import_json(rapport)}


def import_pdf(d, t):
    from excel2suso.moteur.pdf import importer_pdf
    with Espace() as esp:
        chemin = os.path.join(esp.dossier, "export.pdf")
        Path(chemin).write_bytes(base64.b64decode(d["fichier"]))
        t.journal("Lecture du PDF…")
        projet, rapport = importer_pdf(chemin, _progression(t))
        t.journal("PDF converti.", "ok")
        return {"etat": pont.etat_depuis_projet(projet), "images": {}, "rapport": rapport_import_json(rapport)}


def kobo_envoi(d, t):
    from excel2suso.interface.modeles.envoi import envoyer_vers_kobo
    with Espace(d.get("images")) as esp:
        valide = _projet_valide(d, esp)
        r = envoyer_vers_kobo(_kobo(d), valide, d.get("uid") or None, d.get("titre") or None,
                              d.get("variable") or None, deployer=d.get("deployer", True),
                              journal=t.journal, forcer=bool(d.get("forcer")))
        if r.get("homonymes"):
            t.ok = None
        else:
            t.journal("Formulaire envoyé à KoboToolbox" + (" et déployé." if d.get("deployer", True) else "."), "ok")
        return r


def kobo_import(d, t):
    from excel2suso.interface.modeles.envoi import importer_depuis_kobo
    with Espace() as esp:
        t.journal("Téléchargement du formulaire KoboToolbox…")
        projet, rapport = importer_depuis_kobo(_kobo(d), d["uid"], esp.dossier)
        t.journal("Formulaire converti.", "ok")
        images = {k: v for k, v in esp.images().items() if not k.lower().endswith(".csv")}
        return {"etat": pont.etat_depuis_projet(projet), "images": images, "rapport": rapport_import_json(rapport)}


def traduire(d, t):
    from excel2suso.moteur import traduction as T

    lignes = [dict(r) for r in d["etat"]["traductions"]["lignes"]]
    bilans = {}
    for colonne, code in d["cibles"]:
        t.journal(f"{colonne} : chargement du modèle…")
        b = T.remplir(lignes, colonne, d["source"], code, ecraser=bool(d.get("ecraser")),
                      progression=lambda f, n: (setattr(t, "progres", f), setattr(t, "max", n)), arret=t.arret)
        bilans[colonne] = {"traduites": b.traduites, "a_verifier": [i for i, _ in b.a_verifier]}
        t.journal(f"{colonne} : {b.traduites} ligne(s) traduite(s).", "ok")
    return {"lignes": lignes, "bilans": bilans}


TACHES = {"envoi": envoi, "compiler": compiler, "import/designer": import_designer, "import/hq": import_hq,
          "import/pdf": import_pdf, "traduire": traduire, "kobo/envoi": kobo_envoi, "kobo/import": kobo_import}
