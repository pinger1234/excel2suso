#!/usr/bin/env python3
"""Garde requirements.txt à jour avec pyproject.toml, et vérifie que chaque module importé est déclaré.

    python tests/verifier_dependances.py           vérifie (code de sortie 1 en cas d'écart)
    python tests/verifier_dependances.py --ecrire  réécrit requirements.txt depuis pyproject.toml

pyproject.toml est la seule source : requirements.txt = dépendances obligatoires + groupe « tout ».
Lancé par GitHub à chaque envoi (workflow « Paquet Python ») : un oubli fait échouer la vérification."""

import ast
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
# module importé -> paquet pip qui le fournit (quand les noms diffèrent)
PAQUETS = {"PIL": "Pillow", "PySide6": "PySide6", "shiboken6": "PySide6", "yaml": "PyYAML"}   # shiboken6 : installé avec PySide6
# modules de la bibliothèque standard propres à un système, ou dépendances fournies par un autre paquet
IGNORES = {"winreg", "ctypes", "tomllib", "pdfminer"}          # pdfminer : installé par pdfplumber
EN_TETE = """# Dépendances d'excel2suso, toutes options comprises : pip install -r requirements.txt
# Fichier GÉNÉRÉ depuis pyproject.toml (seule source) : ne pas modifier à la main.
#     python tests/verifier_dependances.py --ecrire
# Obligatoires : openpyxl, requests. Les autres servent à l'application de bureau (PySide6), à l'import PDF
# (pdfplumber, Pillow), au trousseau (keyring) et à la traduction hors ligne (ctranslate2, sentencepiece).
"""


def lire_pyproject():
    texte = (RACINE / "pyproject.toml").read_text(encoding="utf-8")
    try:
        import tomllib
        donnees = tomllib.loads(texte)
        projet = donnees["project"]
        return projet["dependencies"], projet["optional-dependencies"]
    except ModuleNotFoundError:                     # Python 3.10 : lecture simple des deux listes
        def liste(nom):
            m = re.search(rf"^{nom}\s*=\s*\[(.*?)\]", texte, re.M | re.S)
            return re.findall(r'"([^"]+)"', m.group(1)) if m else []
        groupes = {g: liste(g) for g in re.findall(r"^(\w+)\s*=\s*\[", texte.split("[project.optional-dependencies]")[1]
                                                   .split("\n[")[0], re.M)}
        return liste("dependencies"), groupes


def nom(exigence):
    return re.split(r"[<>=!~ \[;]", exigence, maxsplit=1)[0].strip()


def attendu():
    obligatoires, groupes = lire_pyproject()
    lignes = list(obligatoires)
    for e in groupes.get("tout", []):
        if nom(e).lower() not in {nom(x).lower() for x in lignes}:
            lignes.append(e)
    return EN_TETE + "\n".join(lignes) + "\n", obligatoires, groupes


def modules_importes():
    """Modules tiers importés par le paquet (hors bibliothèque standard et hors excel2suso)."""
    standard = set(sys.stdlib_module_names)
    trouves = {}
    for f in (RACINE / "excel2suso").rglob("*.py"):
        for noeud in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(noeud, ast.Import):
                noms = [a.name for a in noeud.names]
            elif isinstance(noeud, ast.ImportFrom) and noeud.level == 0 and noeud.module:
                noms = [noeud.module]
            else:
                continue
            for n in noms:
                haut = n.split(".")[0]
                if haut not in standard and haut != "excel2suso" and haut not in IGNORES:
                    trouves.setdefault(haut, f.relative_to(RACINE))
    return trouves


def main():
    texte, obligatoires, groupes = attendu()
    chemin = RACINE / "requirements.txt"
    if "--ecrire" in sys.argv:
        chemin.write_text(texte, encoding="utf-8")
        print(f"requirements.txt réécrit ({texte.count(chr(10)) - EN_TETE.count(chr(10))} paquets).")
        return 0
    erreurs = []
    if not chemin.exists() or chemin.read_text(encoding="utf-8") != texte:
        erreurs.append("requirements.txt n'est pas à jour avec pyproject.toml : "
                       "lancez python tests/verifier_dependances.py --ecrire")
    declares = {nom(e).lower() for e in obligatoires + [x for g in groupes.values() for x in g]}
    tout = {nom(e).lower() for e in obligatoires + groupes.get("tout", [])}
    for module, fichier in sorted(modules_importes().items()):
        paquet = PAQUETS.get(module, module).lower()
        if paquet not in declares:
            erreurs.append(f"le module « {module} » ({fichier}) n'est déclaré dans aucune dépendance de pyproject.toml")
        elif paquet not in tout:
            erreurs.append(f"le paquet « {paquet} » manque dans le groupe « tout » de pyproject.toml")
    for e in erreurs:
        print("✗", e)
    if not erreurs:
        print("✓ requirements.txt et pyproject.toml sont à jour ; tous les modules importés sont déclarés.")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
