"""Logique de l'application, indépendante de la bibliothèque graphique (testable sans affichage).

    Document            le questionnaire en cours d'édition (toutes les feuilles, fichier, annuler/rétablir)
    ModeleQuestions     feuille « questions » : lignes, imbrication, ajout, glisser-déposer…
    Modele…             feuilles annexes, toutes avec l'interface TableauEditable
    Rapport, Probleme   résultat d'une vérification, rattaché aux pages et aux lignes
    ProcessusEnvoi      envoi vers le Designer (exécuté dans un fil séparé par l'interface)
    Reglages            réglages mémorisés et fichiers récents
"""

from .document import PAGES_ANNEXES, Document
from .envoi import ProcessusEnvoi, compiler_seul, importer_depuis_designer, tester_connexion
from .questions import ModeleQuestions
from .reglages import Reglages
from .tableaux import (ErreurSaisie, ModeleCategories, ModeleGrille, ModeleImages, ModeleMacros, ModeleRegles,
                       ModeleTables, ModeleTraductions, TableauEditable)
from .verification import Probleme, Rapport
