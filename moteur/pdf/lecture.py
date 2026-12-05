"""Lecture du PDF : mots avec leur position et leur police, découpés en blocs entre les traits horizontaux."""

import re
from dataclasses import dataclass, field

from . import libelles as L

COLONNE = 290.0     # séparation colonne gauche (texte, conditions) / colonne droite (type, variable, réponses)
MARGE = 24.0        # les marqueurs C, I, E, V1… sont à gauche de cette abscisse
LARGEUR_REGLE = 400  # un trait de séparation fait toute la largeur


class ErreurImport(Exception):
    """Le fichier ne ressemble pas à un export PDF du Designer."""


@dataclass
class DocumentPdf:
    blocs: list                 # [{"mots": [...]}] ou {"double": True}
    texte_annexes: str
    texte_garde: str
    nb_pages: int
    pages_corps: tuple = field(default=(0, 0))
    titre: str = ""


def lignes_de(mots, tolerance=2.6):
    """Regroupe des mots en lignes (même ordonnée, à la tolérance près), triées de gauche à droite."""
    lignes = []
    for w in sorted(mots, key=lambda w: (w["y"], w["x"])):
        if lignes and abs(lignes[-1][0]["y"] - w["y"]) < tolerance:
            lignes[-1].append(w)
        else:
            lignes.append([w])
    return [sorted(l, key=lambda w: w["x"]) for l in lignes]


def texte(mots):
    return " ".join(w["t"] for w in mots)


class LecturePdf:
    def __init__(self, chemin, progression=None):
        self.chemin = chemin
        self.progression = progression or (lambda k, n: None)

    def lire(self):
        try:
            import pdfplumber
        except ImportError as e:
            raise ErreurImport("l'import PDF a besoin du module pdfplumber : pip install pdfplumber") from e
        try:
            pdf = pdfplumber.open(self.chemin)
        except Exception as e:  # noqa: BLE001
            raise ErreurImport(f"PDF illisible : {e}") from e
        with pdf:
            n = len(pdf.pages)
            textes = []
            for i, page in enumerate(pdf.pages):
                textes.append(page.extract_text() or "")
                self.progression(i + 1, 2 * n)
            debut = self._debut_corps(pdf, textes)
            fin = next((i for i in range(debut, n) if L.ANNEXE.search(textes[i][:300])), n)
            if debut >= fin:
                raise ErreurImport("ce PDF ne ressemble pas à un export du Designer de Survey Solutions "
                                   "(aucune question trouvée)")
            flux = []
            for ip in range(debut, fin):
                flux += self._page(pdf.pages[ip], ip)
                self.progression(n + ip + 1, 2 * n)
            titre = self._titre(pdf.pages[0]) if n else ""
        self.progression(2 * n, 2 * n)
        return DocumentPdf(titre=titre, blocs=self._blocs(flux), texte_annexes="\n".join(textes[fin:]),
                           texte_garde=textes[0] if textes else "", nb_pages=n, pages_corps=(debut + 1, fin))

    @staticmethod
    def _titre(page):
        """Titre du questionnaire : le texte en plus grande police de la page de garde."""
        mots = page.extract_words(extra_attrs=["size"])
        if not mots:
            return ""
        grand = max(w["size"] for w in mots)
        titre = ""
        for w in sorted((w for w in mots if w["size"] >= grand - 0.5), key=lambda w: (round(w["top"]), w["x0"])):
            titre += ("" if not titre or (titre.endswith("-") and not titre.endswith(" -")) else " ") + w["text"]
        return titre

    @staticmethod
    def _debut_corps(pdf, textes):
        """Première page qui contient des étiquettes de type (petite police) : début du questionnaire."""
        for i in range(1, len(pdf.pages)):
            if L.ANNEXE.search(textes[i][:300]):
                break
            tailles = {round(c["size"], 1) for c in pdf.pages[i].chars[:4000]}
            if 7.5 in tailles:
                return i
        raise ErreurImport("ce PDF ne ressemble pas à un export du Designer de Survey Solutions")

    @staticmethod
    def _page(page, ip):
        base = ip * 10000
        bas = page.height - 40           # numéro de page
        flux = [{"k": "r", "y": base + y}
                for y in sorted({round(r["top"], 1) for r in page.rects
                                 if r["width"] > LARGEUR_REGLE and r["height"] < 2})]
        for w in page.extract_words(extra_attrs=["size", "fontname"], x_tolerance=1.5):
            if w["top"] > bas:
                continue
            flux.append({"k": "w", "y": base + w["top"], "x": w["x0"], "x1": w["x1"], "t": w["text"],
                         "s": round(w["size"], 1), "mono": "Lucida" in w["fontname"] or "Mono" in w["fontname"],
                         "p": ip + 1})
        return flux

    @staticmethod
    def _blocs(flux):
        """Coupe le flux aux traits horizontaux. Deux traits rapprochés sans rien entre eux = double trait
        (sous un en-tête de groupe, ou fin de groupe)."""
        flux.sort(key=lambda o: (o["y"], o.get("x", 0)))
        blocs, courant, derniere = [], [], None
        for o in flux:
            if o["k"] == "r":
                if courant:
                    blocs.append({"mots": courant})
                    courant = []
                elif derniere is not None and o["y"] - derniere < 3:
                    blocs.append({"double": True})
                derniere = o["y"]
            else:
                courant.append(o)
        if courant:
            blocs.append({"mots": courant})
        return blocs


def comptes_page_garde(texte_garde):
    sortie = {}
    for cle, motif in L.STATS.items():
        m = re.search(motif, texte_garde)
        if m:
            sortie[cle] = int(m.group(1))
    return sortie
