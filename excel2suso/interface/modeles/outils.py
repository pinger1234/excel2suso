"""Petites fonctions de l'interface (texte copié, identifiants, ouverture de fichiers)."""

import os
import re
import sys

from excel2suso.moteur.outils import norm


def suggerer_variable(titre):
    """« Enquête ménages 2027 » -> « enquete_menages_2027 »."""
    v = re.sub(r"[^a-z0-9_]", "", norm(titre)).strip("_")
    if not v or not v[0].isalpha():
        v = "q_" + v
    return v[:32]


def extraire_id_questionnaire(texte):
    """Accepte un identifiant ou un lien du Designer (…/q/details/<id>)."""
    m = re.search(r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})", texte or "")
    return m.group(1).replace("-", "") if m else None


def lire_presse_papiers(texte):
    """Texte copié depuis un tableur -> liste de lignes (listes de cellules)."""
    lignes = []
    for ligne in (texte or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if ligne.strip():
            lignes.append([c.strip() for c in ligne.split("\t")])
    return lignes


def ouvrir_fichier(chemin):
    """Ouvre un fichier avec l'application par défaut du système."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(chemin)  # noqa: S606
        elif sys.platform == "darwin":
            os.system(f'open "{chemin}"')
        else:
            os.system(f'xdg-open "{chemin}" >/dev/null 2>&1 &')
    except OSError:
        pass
