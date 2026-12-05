"""Import d'un export PDF du Designer de Survey Solutions (français ou anglais) vers le format du classeur.

    importer_pdf(chemin, progression=None) -> (Projet, RapportImport)

    lecture.py     mots, polices et positions ; découpage en blocs entre les traits horizontaux
    recollage.py   lignes coupées au milieu des mots : où remettre les espaces
    blocs.py       en-têtes de groupes, questions, textes statiques, variables
    annexes.py     listes de catégories complètes et expressions longues
    assemblage.py  imbrication des groupes, cascades, catégories, macros, rapport
    libelles.py    libellés imprimés par le Designer (fr / en)
"""

from .assemblage import ImportPdf, RapportImport, importer_pdf
from .lecture import ErreurImport

__all__ = ["ImportPdf", "RapportImport", "importer_pdf", "ErreurImport"]
