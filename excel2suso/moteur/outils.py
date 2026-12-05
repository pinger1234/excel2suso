"""Petites fonctions de conversion partagées par tout le moteur."""

import re
import unicodedata

from .constantes import OUI


def norm(texte):
    """Minuscules, sans accents, espaces et tirets remplacés par « _ »."""
    texte = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    return re.sub(r"[\s\-]+", "_", texte.strip().lower())


def cellule(valeur):
    """Valeur d'une cellule Excel -> texte (12.0 devient « 12 »)."""
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return str(valeur).strip()


def est_oui(valeur):
    return norm(valeur or "") in OUI


def lignes_de(texte):
    """Lignes non vides d'une cellule (une condition de validation par ligne…)."""
    return [l.strip() for l in str(texte or "").splitlines() if l.strip()]


def lire_modalites(texte, ou, avec_parent=False):
    """'1=Oui; 2=Non' ou une par ligne (alors « ; » peut figurer dans un libellé) -> [(valeur, libellé, parent)].
    Avec avec_parent : '11=Paris|1' indique la valeur parente (questions en cascade)."""
    if not texte:
        return []
    sortie, vus = [], set()
    # une par ligne : seul le retour à la ligne sépare (un libellé peut alors contenir « ; »)
    for morceau in (texte.split("\n") if "\n" in texte.strip() else texte.split(";")):
        morceau = morceau.strip()
        if not morceau:
            continue
        m = re.match(r"^(-?\d+)\s*[=:]\s*(.+?)(?:\s*\|\s*(-?\d+))?$", morceau)
        if not m:
            raise ValueError(f"{ou} : modalité illisible « {morceau} » (format attendu : 1=Oui; 2=Non"
                             + (" ; en cascade : 11=Paris|1" if avec_parent else "") + ")")
        valeur, libelle, parent = int(m.group(1)), m.group(2).strip(), m.group(3)
        if parent is not None and not avec_parent:
            raise ValueError(f"{ou} : « {morceau} » : la valeur parente (|…) n'est permise "
                             "que pour une question en cascade")
        parent = int(parent) if parent is not None else None
        if (valeur, parent) in vus:
            raise ValueError(f"{ou} : la valeur {valeur} est utilisée deux fois")
        vus.add((valeur, parent))
        sortie.append((valeur, libelle, parent))
    return sortie


def tsv(lignes):
    """Lignes de valeurs -> texte séparé par des tabulations (fichiers envoyés au Designer)."""
    return "\n".join("\t".join(str(x) for x in r) for r in lignes) + "\n"


def nombre_ou_texte(valeur):
    """Pour écrire une table de correspondance : nombres en nombres, le reste tel quel."""
    if valeur in ("", None):
        return None
    try:
        f = float(str(valeur).replace(",", "."))
        return int(f) if f.is_integer() and re.fullmatch(r"-?\d+", str(valeur).strip()) else f
    except ValueError:
        return valeur


def lire_cle(dico, *noms, defaut=None):
    """Lecture d'une clé JSON du Designer sans tenir compte de la casse."""
    if not isinstance(dico, dict):
        return defaut
    bas = {k.lower(): v for k, v in dico.items()}
    for n in noms:
        if n.lower() in bas:
            return bas[n.lower()]
    return defaut
