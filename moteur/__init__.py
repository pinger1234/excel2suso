"""Moteur d'excel2suso : du classeur Excel aux commandes du Designer de Survey Solutions.

Parcours d'un envoi :

    Classeur.lire(chemin)            -> Projet         (contenu brut des feuilles)
    Validateur(projet).valider()     -> ProjetValide   (ou ErreursValidation)
    ConstructeurCommandes(...)       -> [Etape]        (commandes du Designer)
    Envoi(client, projet, qid, mode) -> envoi via ClientDesigner
"""

from .classeur import Classeur
from .commandes import ConstructeurCommandes, ErreurStructure, Etape, Identifiants
from .designer import ClientDesigner, ErreurDesigner
from .envoi import Envoi
from .projet import Projet, ProjetValide
from .traductions import RemplissageTraduction, Traductions
from .validation import ErreursValidation, Validateur

__all__ = ["Classeur", "ConstructeurCommandes", "ErreurStructure", "Etape", "Identifiants", "ClientDesigner",
           "ErreurDesigner", "Envoi", "Projet", "ProjetValide", "RemplissageTraduction", "Traductions",
           "ErreursValidation", "Validateur", "lire_et_valider"]


def lire_et_valider(chemin):
    """Raccourci : lit un classeur et renvoie le ProjetValide (ou lève ErreursValidation)."""
    return Validateur(Classeur.lire(chemin)).valider()
