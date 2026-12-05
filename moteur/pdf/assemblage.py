"""Import d'un export PDF du Designer : reconstruit un Projet (feuilles du classeur) et un rapport."""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

from ..constantes import TYPES_QUESTION
from ..projet import Projet
from .annexes import lire_annexes
from .blocs import AnalyseurBlocs
from .lecture import LecturePdf, comptes_page_garde
from .recollage import Recolleur

NON_REPRIS = ("étiquettes de variables, masques de saisie, nombre de décimales, titre des lignes et affichage des "
              "rosters, mise en forme (couleurs, gras) des textes statiques, images, traductions, règles critiques "
              "et tables de correspondance : l'export PDF ne les contient pas")


@dataclass
class RapportImport:
    """Ce que l'utilisateur doit savoir après l'import."""
    a_completer: list = field(default_factory=list)   # bloque l'envoi tant que ce n'est pas fait
    hypotheses: list = field(default_factory=list)    # choix faits faute d'information : à vérifier
    a_revoir: list = field(default_factory=list)      # lectures douteuses
    comptes: dict = field(default_factory=dict)       # {élément: (lu, annoncé par la page de garde)}
    titre: str = ""
    non_repris: str = NON_REPRIS

    def completer(self, m):
        self.a_completer.append(m)

    def hypothese(self, m):
        self.hypotheses.append(m)

    def revoir(self, m):
        self.a_revoir.append(m)

    @property
    def comptes_ok(self):
        return all(a is None or lu == a for lu, a in self.comptes.values())

    def texte(self):
        controle = any(a is not None for _, a in self.comptes.values())
        lignes = [f"Questionnaire : {self.titre}" if self.titre else "",
                  "Comptes (lus / annoncés par le PDF) :" if controle else "Éléments importés :"]
        for cle, (lu, annonce) in self.comptes.items():
            etat = "" if annonce is None else (" ✓" if lu == annonce else " ✗ ÉCART")
            lignes.append(f"  {cle.replace('_', ' ')} : {lu}" + (f" / {annonce}" if annonce is not None else "") + etat)
        for titre, liste in (("À compléter avant l'envoi", self.a_completer), ("Hypothèses à vérifier", self.hypotheses),
                             ("À revoir", self.a_revoir)):
            if liste:
                lignes.append(f"\n{titre} :")
                lignes += [f"  • {m}" for m in liste]
        lignes.append(f"\nNon repris : {self.non_repris}.")
        return "\n".join(l for l in lignes if l is not None)


def _norm(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", t)


class ImportPdf:
    """ImportPdf(chemin).executer() -> (Projet, RapportImport)."""

    def __init__(self, chemin, progression=None):
        self.chemin = chemin
        self.progression = progression

    def executer(self):
        doc = LecturePdf(self.chemin, self.progression).lire()
        rapport = RapportImport()
        rapport.titre = doc.titre
        categories_annexe, variables_annexe = lire_annexes(doc.texte_annexes)
        recolleur = Recolleur(doc.blocs)
        analyseur = AnalyseurBlocs(recolleur, rapport)
        questions, utilisees = self._structure(doc.blocs, analyseur, categories_annexe, variables_annexe, rapport)
        self._casse_substitutions(questions, rapport)
        listes = {nom: items for nom, items in categories_annexe.values()}
        listes.update(utilisees)
        cascades = self._cascades(questions, listes, rapport)
        categories = self._categories(questions, listes, cascades, rapport)
        macros = self._macros(questions, rapport)
        self._comptes(questions, comptes_page_garde(doc.texte_garde), rapport)
        if len(recolleur.incertains) > 0:
            rapport.revoir(f"{len(recolleur.incertains)} coupure(s) de ligne recollée(s) sans certitude "
                           "(espace entre deux mots) : relisez les longs libellés")
        projet = Projet(questions=[dict(q, _ligne=i + 2) for i, q in enumerate(questions)],
                        categories=[dict(c, _ligne=i + 2) for i, c in enumerate(categories)],
                        macros=[dict(mm, _ligne=i + 2) for i, mm in enumerate(macros)])
        return projet, rapport

    # ------------------------------------------------------------ structure
    def _structure(self, blocs, analyseur, categories_annexe, variables_annexe, rapport):
        questions, pile, utilisees = [], [], {}
        attente_soulignement = False

        def fermer():
            g = pile.pop()
            if g["genre"] != "section":
                questions.append({"type": "fin"})

        for bloc in blocs:
            if bloc.get("double"):
                if attente_soulignement:          # double trait sous un en-tête
                    attente_soulignement = False
                elif len(pile) > 1:               # fin de groupe
                    fermer()
                continue
            attente_soulignement = False
            nature = analyseur.nature(bloc)
            if nature == "entete":
                e = analyseur.entete(bloc)
                if e["genre"] == "section":
                    while pile:
                        fermer()
                    if _norm(e["titre"]) in ("COUVERTURE", "COVER") or (e["variable"] or "").startswith("cover"):
                        questions.append({"type": "couverture"})
                    else:
                        questions.append({k: v for k, v in {"type": "section", "texte": e["titre"],
                                                            "variable": e["variable"],
                                                            "condition": e["condition"]}.items() if v})
                    pile.append({"genre": "section", "titre": e["titre"]})
                else:
                    profondeur = len(e["fil"]) or len(pile)
                    while len(pile) > profondeur:
                        fermer()
                    ouverts = [_norm(g["titre"]) for g in pile]
                    attendus = [_norm(p) for p in e["fil"]]
                    if attendus and ouverts != attendus[:len(ouverts)]:
                        rapport.revoir(f"« {e['titre']} » : imbrication incertaine (attendu dans "
                                       f"{' / '.join(e['fil'])})")
                    ligne = {"type": e["genre"], "texte": e["titre"], "variable": e["variable"],
                             "condition": e["condition"]}
                    if e["genre"] == "roster":
                        if e["fixes"]:
                            ligne["liste_fixe"] = "\n".join(f"{v}={t}" for v, t in e["fixes"])
                        elif e["taille"]:
                            ligne["taille_roster"] = e["taille"]
                        else:
                            rapport.revoir(f"roster {e['variable']} : source des lignes introuvable "
                                           f"({e['genere'] or 'non imprimée'})")
                    questions.append({k: v for k, v in ligne.items() if v})
                    pile.append({"genre": e["genre"], "titre": e["titre"]})
                attente_soulignement = True
            elif nature == "statique":
                questions.append(analyseur.statique(bloc))
            elif nature == "variable":
                questions.append(analyseur.variable(bloc, variables_annexe))
            else:
                q = analyseur.question(bloc)
                if not q["variable"]:
                    debut = " ".join(w["t"] for w in bloc["mots"][:12])
                    rapport.revoir(f"page {bloc['mots'][0]['p']} : bloc non reconnu « {debut[:80]} »")
                    continue
                ligne, listes = analyseur.ligne_question(q, categories_annexe)
                utilisees.update(listes)
                questions.append(ligne)
        while pile:
            fermer()
        return questions, utilisees

    # ------------------------------------------------------------ casse
    @staticmethod
    def _casse_substitutions(questions, rapport):
        """Le PDF imprime les titres de sections, sous-sections et rosters en majuscules : « %ROSTERTITLE% »,
        « %NOM_MEMBRE% »… Or le Designer respecte la casse. On rétablit le nom exact des substitutions."""
        noms = {q["variable"].lower(): q["variable"] for q in questions
                if q.get("variable") and q["type"] not in ("section", "sous_section", "roster")}
        noms["rostertitle"] = "rostertitle"
        corriges = 0
        for q in questions:
            for champ in ("texte", "instruction", "message_validation"):
                if "%" not in q.get(champ, ""):
                    continue
                avant = q[champ]
                q[champ] = re.sub(r"%(\w+)%", lambda m: "%" + noms.get(m.group(1).lower(), m.group(1)) + "%", avant)
                corriges += avant != q[champ]
        if any(q["type"] in ("section", "sous_section", "roster") for q in questions):
            rapport.hypothese("titres des sections, sous-sections et rosters : le PDF les imprime en majuscules, "
                              "la casse d'origine est perdue" + (f" ({corriges} substitution(s) %…% remise(s) en "
                                                                  "bonne casse)" if corriges else ""))

    # ------------------------------------------------------------ cascades
    @staticmethod
    def _cascades(questions, listes, rapport):
        """Le PDF dit qu'une question est en cascade, mais pas de quelle question ni avec quels parents.
        Si sa liste a exactement les mêmes valeurs que la liste d'une question à choix unique placée plus haut
        (listes « alignées », un élément par élément parent), on la rattache à cette question avec, pour
        parent de chaque élément, l'élément de même valeur. Sinon : simple liste déroulante."""
        cascades = set()
        for i, q in enumerate(questions):
            if not q.pop("_cascade", None):
                continue
            nom = q.get("categories")
            valeurs = {v for v, _ in listes.get(nom, [])}
            parent = None
            for p in questions[:i]:
                if p.get("type") == "choix_unique" and not p.get("_cascade_de") and p.get("categories") \
                        and p.get("variable") != q.get("variable") and p["categories"] not in cascades:
                    if {v for v, _ in listes.get(p["categories"], [])} == valeurs and valeurs:
                        parent = p
                        break
            if parent:
                q["cascade_de"] = parent["variable"]
                cascades.add(nom)
                rapport.hypothese(f"{q['variable']} : en cascade de {parent['variable']} (listes alignées : chaque "
                                  f"élément a pour parent l'élément de même code) — à confirmer")
            else:
                q["combobox"] = "oui"
                rapport.hypothese(f"{q['variable']} : en cascade dans le Designer, mais le parent n'est pas "
                                  "imprimé dans le PDF ; importée comme simple liste déroulante")
        return cascades

    # ------------------------------------------------------------ catégories
    @staticmethod
    def _categories(questions, listes, cascades, rapport):
        utilisees = []
        for q in questions:
            if q.get("categories") and q["categories"] not in utilisees:
                utilisees.append(q["categories"])
        lignes = []
        for nom in utilisees:
            items = listes.get(nom, [])
            if nom not in cascades:
                compte = Counter(l for _, l in items)
                doublons = sum(n for n in compte.values() if n > 1)
                if doublons:
                    items = [(v, f"{l} ({v})" if compte[l] > 1 else l) for v, l in items]
                    rapport.hypothese(f"liste {nom} : {doublons} libellés répétés (refusés par le Designer sans "
                                      "parent) numérotés avec leur code")
            for v, libelle in items:
                ligne = {"categorie": nom, "valeur": str(v), "libelle": libelle}
                if nom in cascades:
                    ligne["parent"] = str(v)
                lignes.append(ligne)
        return lignes

    # ------------------------------------------------------------ macros
    @staticmethod
    def _macros(questions, rapport):
        noms = []
        for q in questions:
            for champ in ("condition", "validation", "expression", "filtre"):
                for m in re.findall(r"\$(\w+)", q.get(champ, "")):
                    if m not in noms:
                        noms.append(m)
        if noms:
            rapport.completer(f"{len(noms)} macro(s) utilisée(s) mais non imprimée(s) dans le PDF : "
                              f"{', '.join('$' + n for n in noms)} — page Macros")
        return [{"nom": n, "contenu": "", "description": "À COMPLÉTER : contenu absent de l'export PDF"}
                for n in noms]

    # ------------------------------------------------------------ contrôle
    @staticmethod
    def _comptes(questions, annonces, rapport):
        lu = Counter()
        for q in questions:
            t = q["type"]
            lu["sections"] += t in ("section", "couverture")
            lu["sous_sections"] += t == "sous_section"
            lu["rosters"] += t == "roster"
            lu["questions"] += t in TYPES_QUESTION
            lu["variables"] += t == "variable"
        rapport.comptes = {k: (lu[k], annonces.get(k)) for k in ("sections", "sous_sections", "rosters",
                                                                   "questions", "variables")}
        if not rapport.comptes_ok:
            rapport.revoir("les comptes diffèrent de ceux annoncés par le PDF : comparez les sections concernées")


def importer_pdf(chemin, progression=None):
    """-> (Projet, RapportImport)"""
    return ImportPdf(chemin, progression).executer()
