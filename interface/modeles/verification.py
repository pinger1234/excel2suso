"""Résultat d'une vérification, prêt à afficher : problèmes rattachés à leur page et à leur ligne."""

import re
from dataclasses import dataclass, field

FEUILLE_VERS_PAGE = {"categories": "categories", "macros": "macros", "traductions": "traductions",
                     "images": "images", "regles_critiques": "regles"}
RE_LIGNE = re.compile(r"ligne (\d+)")
RE_FEUILLE = re.compile(r"feuille (categories|macros|traductions|images|regles_critiques|table_(\w+))"
                        r"(?:, ligne (\d+))?")


@dataclass
class Probleme:
    """Une erreur, avec l'endroit où la corriger (page, index de ligne dans la page, table)."""
    message: str
    page: str = None
    index: int = None
    table: str = None

    @property
    def message_court(self):
        """Le message sans le préfixe « ligne 12 : » ou « feuille …, ligne 3 : »."""
        return re.sub(r"^(feuille [^:]+|ligne \d+)\s*:\s*", "", self.message)


@dataclass
class Rapport:
    problemes: list = field(default_factory=list)
    projet_valide: object = None     # ProjetValide si aucune erreur
    vide: bool = False

    @property
    def ok(self):
        return self.projet_valide is not None

    def par_page(self, page):
        """{index de ligne: [Probleme]} pour une page."""
        sortie = {}
        for p in self.problemes:
            if p.page == page and p.index is not None:
                sortie.setdefault(p.index, []).append(p)
        return sortie

    def nombre_par_page(self):
        sortie = {}
        for p in self.problemes:
            cle = p.page or "general"
            sortie[cle] = sortie.get(cle, 0) + 1
        return sortie

    def resume(self):
        if self.vide:
            return "Le questionnaire est vide : ajoutez une section, puis des questions."
        if not self.ok:
            return f"{len(self.problemes)} problème(s) à corriger"
        n = self.projet_valide.compter()
        annexes = self.projet_valide.resume_annexes()
        return (f"Prêt à envoyer : {n['sections']} section(s), {n['questions']} question(s), "
                f"{n['variables']} variable(s) calculée(s)" + (", " + annexes if annexes else ""))

    @classmethod
    def depuis_messages(cls, messages):
        problemes = []
        for message in messages:
            m = RE_LIGNE.match(message)
            if m:
                problemes.append(Probleme(message, "questions", int(m.group(1)) - 2))
                continue
            m = RE_FEUILLE.match(message)
            if m:
                page = "tables" if m.group(2) else FEUILLE_VERS_PAGE[m.group(1)]
                index = int(m.group(3)) - 2 if m.group(3) and page != "tables" else None
                problemes.append(Probleme(message, page, index, m.group(2)))
                continue
            problemes.append(Probleme(message))
        return cls(problemes=problemes)


FEUILLE_COMPILATION = {"macros": "macros", "categories": "categories", "tables": "tables", "images": "images",
                       "regles_critiques": "regles", "traductions": "traductions"}


def problemes_compilation(resultat, document):
    """Messages de la compilation du Designer -> [Probleme] rattachés aux pages et lignes du document."""
    sortie = []
    for m in resultat.erreurs + resultat.avertissements:
        prefixe = f"{'⚠ ' if m.gravite == 'avertissement' else ''}[{m.code}] {m.message}"
        details = (" — " + " ; ".join(m.details[:2])) if m.details else ""
        if not m.elements:
            sortie.append(Probleme(prefixe + details, None, None))
        for e in m.elements:
            texte = f"{prefixe} — {e.libelle()}{details}"
            if e.ligne:
                sortie.append(Probleme(texte, "questions", e.ligne - 2))
            elif e.feuille in FEUILLE_COMPILATION:
                page = FEUILLE_COMPILATION[e.feuille]
                sortie.append(Probleme(texte, page, _index_annexe(document, page, e.nom)))
            else:
                sortie.append(Probleme(texte, None, None))
    return sortie


def _index_annexe(document, page, nom):
    nom = (nom or "").lower()
    if page == "categories":
        lignes = [r.get("categorie", "") for r in document.categories.lignes]
    elif page in ("macros", "images"):
        lignes = [r.get("nom", "") for r in document.modele(page).lignes]
    else:
        return None
    return next((i for i, n in enumerate(lignes) if n.lower() == nom), None)
