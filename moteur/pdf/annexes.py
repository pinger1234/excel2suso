"""Annexes du PDF : listes de catégories complètes (annexe A) et expressions longues des variables (annexe B)."""

import re

from . import libelles as L


def _sans_pieds_de_page(texte):
    """Retire les numéros de page (« 120 É É / 133 », « / 133 »…) qui coupent les listes."""
    garde = []
    for l in texte.split("\n"):
        if re.fullmatch(r"\s*\S?\s*\d+\s*(É\s*)*(/\s*\d+)?\s*", l) or re.fullmatch(r"\s*/\s*\d+\s*", l):
            continue
        garde.append(l)
    return "\n".join(garde)


def lire_annexes(texte):
    """-> ({n° d'annexe: (nom de liste, [(valeur, libellé)])}, {variable: expression complète})"""
    texte = _sans_pieds_de_page(texte)
    texte = re.split(r"\n\s*(?:LÉGENDE|LEGEND)\s*\n", texte)[0]
    # les titres d'annexes séparent aussi les entrées (sinon le titre suivant colle à la dernière entrée)
    texte = re.sub(r"(?m)^\s*(?:ANNEXE|APPENDIX)\s+[A-Z]\b.*$", "\n[0] _", texte)
    categories, variables = {}, {}
    for m in L.ENTREE_CATEGORIES.finditer(texte):
        k, nom, corps = int(m.group(1)), m.group(2), m.group(3)
        joint = ""
        for ligne in (l.strip() for l in corps.splitlines()):
            if ligne:
                joint += ("" if joint.endswith("-") or not joint else " ") + ligne
        items = []
        for morceau in re.split(r",\s*(?=-?\d+:)", joint):
            mm = re.match(r"\s*(-?\d+):(.*)$", morceau, re.S)
            if mm:
                items.append((int(mm.group(1)), mm.group(2).strip()))
        categories[k] = (nom, items)
    for m in L.ENTREE_VARIABLE.finditer(texte):
        if L.ENTREE_CATEGORIES.match(m.group(0)):
            continue
        lignes = [l.strip() for l in m.group(3).splitlines() if l.strip()]
        if lignes and not re.match(r"[СC]at[ée]gor", lignes[0]):
            variables[m.group(2)] = " ".join(lignes)
    return categories, variables
