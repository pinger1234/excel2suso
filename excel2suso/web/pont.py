"""Pont entre l'application web et le moteur d'excel2suso.

Les mêmes fonctions servent dans le navigateur (moteur Python exécuté hors ligne par Pyodide) et sur le
serveur excel2suso-web. Elles échangent un « état » JSON :

    {"questions": [ligne de l'éditeur], "categories": [...], "macros": [...], "images": [...],
     "regles": [...], "tables": {nom: {"colonnes", "lignes"}}, "traductions": {"langues", "lignes"},
     "parametres": {clé: valeur}}

Les lignes de questions ont toutes les colonnes de la feuille ; les listes (modalités…) s'y écrivent
une par ligne, comme dans l'éditeur de bureau. Aucune fonction ne fait d'accès réseau."""

import os
import tempfile

from excel2suso.interface.modeles.champs import (AIDES_TYPES, CASES, CHAMPS, CHAMPS_VISIBLES, DESCRIPTIONS_COURTES,
                                                  FAMILLES_TYPES, LIBELLES_TYPES, SECTIONS_FORMULAIRE, SYMBOLES_TYPES,
                                                  VALEURS_FIXES, ConversionLigne)
from excel2suso.interface.modeles.document import Document
from excel2suso.interface.modeles.verification import Rapport, problemes_compilation
from excel2suso.moteur.classeur import Classeur
from excel2suso.moteur.constantes import (COL_CATEGORIES, COL_IMAGES, COL_MACROS, COL_REGLES, COLONNES, PARAMETRES,
                                          TYPES_CANONIQUES)
from excel2suso.moteur.projet import Projet
from excel2suso.moteur.traductions import Traductions


def version():
    from excel2suso import __version__
    return __version__


def schema():
    """Tout ce que l'interface web doit savoir pour afficher les formulaires et les tableaux."""
    return {
        "version": version(),
        "types": [{"cle": t, "libelle": LIBELLES_TYPES.get(t, t), "aide": AIDES_TYPES.get(t, ""),
                   "symbole": SYMBOLES_TYPES.get(t, "•"), "description": DESCRIPTIONS_COURTES.get(t, "")}
                  for t in TYPES_CANONIQUES],
        "familles": [{"nom": n, "couleur": c, "types": ts} for n, c, ts in FAMILLES_TYPES],
        "colonnes": COLONNES,
        "champs": [{"cle": c, "libelle": l.split("\n")[0], "aide": " ".join(l.split("\n")[1:]), "genre": g,
                    "case": CASES.get(g)} for c, l, g in CHAMPS],
        "visibles": {t: sorted(v) for t, v in CHAMPS_VISIBLES.items()},
        "sections": [{"titre": t, "champs": cs} for t, cs in SECTIONS_FORMULAIRE],
        "valeurs_fixes": VALEURS_FIXES,
        "feuilles": {"categories": COL_CATEGORIES, "macros": COL_MACROS, "images": COL_IMAGES, "regles": COL_REGLES},
        "parametres": [{"cle": k, "aide": v} for k, v in PARAMETRES.items()],
        "langues": _langues(),
    }


def _langues():
    """Langues proposées (mêmes listes que l'application de bureau) : code, nom natif, nom en français."""
    from excel2suso.interface.vues_communes import NATIFS
    from excel2suso.moteur import traduction as T
    return [{"code": c, "natif": NATIFS[c], "nom": T.nom_langue(c)} for c in T.PROPOSEES]


def code_langue(nom):
    from excel2suso.moteur import traduction as T
    return T.code_langue(nom)


# ------------------------------------------------------------------ état <-> projet
def etat_depuis_projet(projet):
    return {
        "questions": [ConversionLigne.depuis_classeur(r) for r in projet.questions],
        "categories": [_texte(r, COL_CATEGORIES) for r in projet.categories],
        "macros": [_texte(r, COL_MACROS) for r in projet.macros],
        "images": [_texte(r, COL_IMAGES) for r in projet.images],
        "regles": [_texte(r, COL_REGLES) for r in projet.regles],
        "tables": {n: {"colonnes": [str(c) for c in t["colonnes"]],
                       "lignes": [["" if v is None else str(v) for v in l] for l in t["lignes"]]}
                   for n, t in (projet.tables or {}).items()},
        "traductions": {"langues": list((projet.traductions or {}).get("langues", [])),
                        "lignes": [{k: ("" if v is None else str(v)) for k, v in r.items() if not k.startswith("_")}
                                   for r in (projet.traductions or {}).get("lignes", [])]},
        "parametres": {k: str(v) for k, v in (projet.parametres or {}).items()},
    }


def _texte(r, colonnes):
    return {c: ("" if r.get(c) is None else str(r.get(c))) for c in colonnes}


def document_depuis_etat(etat, dossier=""):
    projet = Projet(questions=[ConversionLigne.vers_classeur(r) for r in etat.get("questions", [])],
                    categories=[dict(r) for r in etat.get("categories", [])],
                    macros=[dict(r) for r in etat.get("macros", [])],
                    images=[dict(r) for r in etat.get("images", [])],
                    regles=[dict(r) for r in etat.get("regles", [])],
                    tables={n: {"colonnes": list(t["colonnes"]), "lignes": [list(l) for l in t["lignes"]]}
                            for n, t in (etat.get("tables") or {}).items()},
                    traductions={"langues": list((etat.get("traductions") or {}).get("langues", [])),
                                 "lignes": [dict(r) for r in (etat.get("traductions") or {}).get("lignes", [])]},
                    parametres=dict(etat.get("parametres") or {}), dossier=dossier)
    document = Document()
    document.charger_projet(projet)
    document.chemin = os.path.join(dossier, "questionnaire.xlsx") if dossier else None
    return document


def projet_depuis_etat(etat, dossier=""):
    return document_depuis_etat(etat, dossier).projet()


# ------------------------------------------------------------------ opérations
def vierge():
    return etat_depuis_projet(Projet.vide())


def exemple(dossier):
    """L'exemple complet ; ses images sont écrites dans le dossier indiqué."""
    from excel2suso.moteur.exemple import ecrire_images_exemple
    os.makedirs(dossier, exist_ok=True)
    ecrire_images_exemple(dossier)
    return etat_depuis_projet(Projet.exemple())


def ouvrir(chemin):
    return etat_depuis_projet(Classeur.lire(chemin))


def enregistrer(etat, chemin, dossier=""):
    Classeur.ecrire(chemin, projet_depuis_etat(etat, dossier))
    return chemin


def modele(chemin, avec_exemple=True):
    Classeur.ecrire_modele(chemin, exemple=avec_exemple)
    return chemin


def verifier(etat, dossier=""):
    """-> {"ok", "vide", "problemes": [{message, page, index, table}], "comptes"}"""
    document = document_depuis_etat(etat, dossier)
    rapport = document.verifier()
    return rapport_json(rapport)


def rapport_json(rapport):
    comptes = rapport.projet_valide.compter() if rapport.projet_valide is not None else {}
    return {"ok": rapport.ok, "vide": rapport.vide, "comptes": comptes,
            "problemes": [{"message": p.message, "court": p.message_court, "page": p.page, "index": p.index,
                           "table": p.table} for p in rapport.problemes]}


def preremplir(etat, dossier=""):
    """Sections sans variable nommées, puis une ligne par texte traduisible. -> (état, ajoutées, clés)"""
    document = document_depuis_etat(etat, dossier)
    cles = Traductions.nommer_pour_traduction(document.questions.lignes)
    ajoutees = document.traductions.preremplir(document.projet())
    return etat_depuis_document(document), ajoutees, cles


def etat_depuis_document(document):
    return etat_depuis_projet(document.projet())


def commandes(etat, dossier=""):
    """Simulation d'envoi : nombre de commandes produites (vérification complète)."""
    from excel2suso.moteur.commandes import ConstructeurCommandes
    from excel2suso.moteur.validation import Validateur
    valide = Validateur(projet_depuis_etat(etat, dossier)).valider()
    etapes = ConstructeurCommandes(valide, "0" * 32, couverture="COUVERTURE", stables=True).construire()
    return {"commandes": len(etapes), "comptes": valide.compter()}


def compilation_json(resultat, etat, dossier=""):
    """Résultat de compilation du Designer -> problèmes rattachés aux lignes."""
    document = document_depuis_etat(etat, dossier)
    return {"ok": resultat.ok, "resume": resultat.resume(), "nb_erreurs": len(resultat.erreurs),
            "nb_avertissements": len(resultat.avertissements),
            "problemes": [{"message": p.message, "court": p.message_court, "page": p.page, "index": p.index,
                           "table": p.table} for p in problemes_compilation(resultat, document)]}


# ------------------------------------------------------------------ utilitaires pour le navigateur
def dossier_travail():
    d = os.path.join(tempfile.gettempdir(), "excel2suso")
    os.makedirs(d, exist_ok=True)
    return d
