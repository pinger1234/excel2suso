"""Règles sur les modalités des questions à choix (où elles sont stockées, comment les désigner)."""

import re

from .constantes import TYPES_CHOIX


class Modalites:
    """Méthodes utilitaires sur une ligne de question déjà validée (un dict)."""

    @staticmethod
    def sur_la_question(ligne):
        """Vrai si les modalités sont stockées sur la question elle-même (sinon : liste de catégories)."""
        return not ligne.get("_categorie") and not ligne.get("_cascade") and not (
            ligne.get("_combobox") and ligne["type"] != "choix_unique")

    @classmethod
    def liste_de_categories(cls, ligne):
        """Nom de la liste de catégories qui porte les modalités (déclarée, ou créée automatiquement)."""
        if ligne.get("_categorie"):
            return ligne["_categorie"]
        if ligne["type"] in TYPES_CHOIX and not ligne.get("_liee") and not cls.sur_la_question(ligne):
            return ("cat_" + ligne["variable"])[:25]
        return None

    @staticmethod
    def index(options, spec):
        """'11' ou '11$1' / '11|1' -> index de traduction ('11' ou '11$1'), ou None si inconnu ou ambigu."""
        m = re.fullmatch(r"\s*(-?\d+)\s*(?:[$|]\s*(-?\d+))?\s*", spec)
        if not m:
            return None
        valeur = int(m.group(1))
        parent = int(m.group(2)) if m.group(2) is not None else None
        candidats = [(v, p) for v, _, p in options if v == valeur and (parent is None or p == parent)]
        if len(candidats) != 1:
            return None
        v, p = candidats[0]
        return f"{v}${p}" if p is not None else str(v)

    @staticmethod
    def element(options, valeur, parent):
        """Élément de traduction d'une modalité : « modalite:11 », ou « modalite:11$1 » si la valeur est ambiguë."""
        unique = sum(1 for v, _, _ in options if v == valeur) == 1
        return f"modalite:{valeur}" if unique or parent is None else f"modalite:{valeur}${parent}"
