"""Compilation par le Designer (bouton COMPILE) et rattachement des erreurs aux lignes du classeur."""

import re
import uuid
from dataclasses import dataclass, field

from .commandes import ConstructeurCommandes

# type d'élément du Designer -> feuille du classeur
FEUILLES = {"Macro": "macros", "LookupTable": "tables", "Attachment": "images", "Translation": "traductions",
            "Categories": "categories", "CriticalRule": "regles_critiques"}
PROPRIETES = {"Title": "texte", "ValidationExpression": "validation", "ValidationMessage": "message de validation",
              "EnablingCondition": "condition", "VariableName": "variable", "Option": "modalités",
              "VariableContent": "expression", "FixedRosterItem": "liste fixe", "OptionsFilter": "filtre",
              "AttachmentName": "image", "VariableLabel": "étiquette", "Instructions": "instruction"}


def _guid(texte):
    return re.sub(r"[^0-9a-f]", "", str(texte or "").lower())


@dataclass
class ElementConcerne:
    genre: str            # Question, Roster, Group, StaticText, Variable, Macro…
    titre: str = ""
    variable: str = ""
    propriete: str = ""
    feuille: str = ""     # feuille du classeur
    ligne: int = None     # ligne Excel (feuille questions), si retrouvée
    nom: str = ""         # nom dans une feuille annexe (macro, liste…)

    def libelle(self):
        ou = f"ligne {self.ligne}" if self.ligne else (f"feuille {self.feuille} « {self.nom} »" if self.feuille
                                                       else self.genre)
        quoi = self.variable or self.titre[:60]
        prop = f" ({PROPRIETES.get(self.propriete, self.propriete)})" if self.propriete and \
            self.propriete != "None" else ""
        return f"{ou} : {quoi}{prop}" if quoi else f"{ou}{prop}"


@dataclass
class MessageCompilation:
    code: str
    message: str
    gravite: str                                   # "erreur" ou "avertissement"
    elements: list = field(default_factory=list)   # [ElementConcerne]
    details: list = field(default_factory=list)    # messages du compilateur C#

    def texte(self):
        lignes = [f"[{self.code}] {self.message}"]
        lignes += [f"    • {e.libelle()}" for e in self.elements]
        lignes += [f"      {d}" for d in self.details]
        return "\n".join(lignes)


@dataclass
class ResultatCompilation:
    erreurs: list = field(default_factory=list)
    avertissements: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.erreurs

    def resume(self):
        if self.ok:
            return ("Compilation réussie" + (f" ({len(self.avertissements)} avertissement(s))"
                                             if self.avertissements else "") + ".")
        return f"Compilation : {len(self.erreurs)} erreur(s), {len(self.avertissements)} avertissement(s)."

    def texte(self):
        parties = [self.resume()]
        for titre, liste in (("Erreurs", self.erreurs), ("Avertissements", self.avertissements)):
            if liste:
                parties.append(f"\n{titre} :")
                parties += [m.texte() for m in liste]
        return "\n".join(parties)


class Localisateur:
    """Retrouve la ligne du classeur d'un élément du Designer : par son identifiant (l'outil crée des
    identifiants stables, recalculables) ou, à défaut, par son nom de variable."""

    def __init__(self, projet_valide, qid):
        self.par_id, self.par_variable = {}, {}
        if projet_valide is None:
            return
        c = ConstructeurCommandes(projet_valide, str(uuid.UUID(qid.replace("-", ""))), stables=True)
        c._attribuer_identifiants()
        for rec in projet_valide.items:
            eid = c.ids_lignes.get(id(rec))
            if eid:
                self.par_id[_guid(eid)] = rec["_ligne"]
            if rec.get("variable"):
                self.par_variable[rec["variable"].lower()] = rec["_ligne"]

    def element(self, ref):
        genre = str(ref.get("type", ""))
        e = ElementConcerne(genre=genre, titre=str(ref.get("title") or ""), variable=str(ref.get("variable") or ""),
                            propriete=str(ref.get("property") or ""))
        if genre in FEUILLES:
            e.feuille, e.nom = FEUILLES[genre], e.titre
        else:
            e.feuille = "questions"
            e.ligne = self.par_id.get(_guid(ref.get("itemId"))) or self.par_variable.get(e.variable.lower())
        return e


def lire_resultat(donnees, localisateur):
    """Réponse JSON de api/questionnaire/verify -> ResultatCompilation."""
    def convertir(m, gravite):
        elements, details = [], []
        for groupe in m.get("errors") or []:
            elements += [localisateur.element(r) for r in groupe.get("references") or []]
            details += [d for d in groupe.get("compilationErrorMessages") or [] if d]
        return MessageCompilation(code=m.get("code", ""), message=m.get("message", ""), gravite=gravite,
                                  elements=elements, details=details)
    return ResultatCompilation(erreurs=[convertir(m, "erreur") for m in donnees.get("errors") or []],
                               avertissements=[convertir(m, "avertissement") for m in donnees.get("warnings") or []])


def compiler(client, qid, projet_valide=None):
    """Lance la compilation du Designer et rattache chaque message aux lignes du classeur."""
    return lire_resultat(client.verifier(qid), Localisateur(projet_valide, qid))
