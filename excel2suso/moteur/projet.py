"""Le contenu d'un classeur : brut (Projet) ou vérifié et prêt à envoyer (ProjetValide)."""

import copy
from dataclasses import dataclass, field

from .constantes import TYPES_QUESTION


def _traductions_vides():
    return {"langues": [], "lignes": []}


@dataclass
class Projet:
    """Contenu brut du classeur, tel qu'on le lit ou qu'on l'édite.

    Chaque feuille est une liste de dicts (clé = nom de colonne). Les tables sont un dict
    {nom: {"colonnes": [...], "lignes": [[...]]}} et les traductions {"langues": [...], "lignes": [...]}.
    `dossier` est le dossier du classeur (pour les chemins d'images relatifs)."""

    questions: list = field(default_factory=list)
    categories: list = field(default_factory=list)
    macros: list = field(default_factory=list)
    images: list = field(default_factory=list)
    regles: list = field(default_factory=list)
    traductions: dict = field(default_factory=_traductions_vides)
    tables: dict = field(default_factory=dict)
    parametres: dict = field(default_factory=dict)      # réglages du questionnaire (feuille « parametres »)
    dossier: str = ""

    FEUILLES_LISTES = ("questions", "categories", "macros", "images", "regles")

    @classmethod
    def vide(cls):
        return cls()

    @classmethod
    def exemple(cls):
        from .exemple import projet_exemple
        return projet_exemple()

    def copie(self):
        return copy.deepcopy(self)

    def numeroter(self):
        """Donne à chaque ligne son numéro de ligne Excel (« _ligne ») s'il manque."""
        for nom in self.FEUILLES_LISTES:
            for i, ligne in enumerate(getattr(self, nom)):
                ligne.setdefault("_ligne", i + 2)
        for i, ligne in enumerate(self.traductions.get("lignes", [])):
            ligne.setdefault("_ligne", i + 2)
        return self


@dataclass
class ProjetValide:
    """Projet vérifié, prêt à être transformé en commandes.

    items      : lignes de la feuille questions, normalisées (clés « _… » ajoutées)
    categories : {liste: [(valeur, libellé, parent)]}
    cat_images : {liste: {(valeur, parent): image}}
    macros     : [{nom, contenu, description}]
    regles     : [{nom, message, expression, description}]
    images     : {nom: chemin du fichier}
    tables     : {nom: {"colonnes": [...], "lignes": [[...]]}}
    traductions: {langue: [((variable, élément), texte)]}"""

    items: list
    categories: dict = field(default_factory=dict)
    cat_images: dict = field(default_factory=dict)
    macros: list = field(default_factory=list)
    regles: list = field(default_factory=list)
    images: dict = field(default_factory=dict)
    tables: dict = field(default_factory=dict)
    traductions: dict = field(default_factory=dict)
    parametres: dict = field(default_factory=dict)

    def compter(self):
        it = self.items
        return {
            "sections": sum(1 for r in it if r["type"] == "section"),
            "rosters": sum(1 for r in it if r["type"] == "roster"),
            "questions": sum(1 for r in it if r["type"] in TYPES_QUESTION),
            "variables": sum(1 for r in it if r["type"] == "variable"),
            "categories": len(self.categories),
            "macros": len(self.macros),
            "tables": len(self.tables),
            "images": len(self.images),
            "regles": len(self.regles),
            "traductions": sum(1 for v in self.traductions.values() if v),
        }

    def resume_annexes(self):
        """« 2 liste(s) de catégories, 1 macro(s)… » (seulement ce qui existe)."""
        n = self.compter()
        libelles = [("categories", "liste(s) de catégories"), ("macros", "macro(s)"), ("tables", "table(s)"),
                    ("images", "image(s)"), ("regles", "règle(s) critique(s)"), ("traductions", "traduction(s)")]
        return ", ".join(f"{n[k]} {lib}" for k, lib in libelles if n[k])
