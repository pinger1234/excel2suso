"""Le questionnaire en cours d'édition : toutes les feuilles, le fichier, l'historique (annuler/rétablir)."""

import copy
import os
import time
from pathlib import Path

from excel2suso.moteur.classeur import Classeur
from excel2suso.moteur.exemple import ecrire_images_exemple
from excel2suso.moteur.projet import Projet
from excel2suso.moteur.validation import ErreursValidation, Validateur

from .questions import ModeleQuestions
from .tableaux import ModeleCategories, ModeleImages, ModeleMacros, ModeleRegles, ModeleTables, ModeleTraductions
from .verification import Rapport

PAGES_ANNEXES = ("categories", "macros", "tables", "images", "regles", "traductions")


class Document:
    """Rassemble les modèles de chaque feuille.

    Toute modification passe par appliquer(fonction, regroupement) : l'état précédent est mémorisé
    pour « Annuler ». Les modifications successives d'un même champ (même regroupement, à moins de
    1,5 s d'intervalle) ne forment qu'une étape d'annulation."""

    LIMITE_HISTORIQUE = 100
    DELAI_REGROUPEMENT = 1.5

    def __init__(self):
        self.parametres = {}                 # réglages du questionnaire (feuille « parametres »)
        self.questions = ModeleQuestions()
        self.categories = ModeleCategories()
        self.macros = ModeleMacros()
        self.images = ModeleImages()
        self.regles = ModeleRegles()
        self.tables = ModeleTables()
        self.traductions = ModeleTraductions()
        self.chemin = None
        self.chemin_suggere = None       # nom proposé pour « Enregistrer sous » (import d'un PDF)
        self.rapport_import = None
        self.modifie = False
        self._annuler, self._retablir = [], []
        self._dernier_regroupement, self._dernier_instant = None, 0.0

    def modele(self, page):
        return getattr(self, page)

    @property
    def dossier(self):
        return os.path.dirname(os.path.abspath(self.chemin)) if self.chemin else ""

    @property
    def nom(self):
        if self.chemin:
            return Path(self.chemin).name
        return Path(self.chemin_suggere).name if self.chemin_suggere else "Nouveau questionnaire"

    def noms_annexes(self):
        return {"categories": self.categories.noms(), "images": self.images.noms()}

    def elements_completion(self):
        """Noms proposés pendant la saisie : questions, rosters, variables calculées, macros, tables."""
        from .champs import LIBELLES_TYPES
        from .completion import elements
        q = self.questions
        return elements([{"type": r.get("type", ""), "variable": r.get("variable", ""), "texte": q.texte_affiche(i)}
                         for i, r in enumerate(q.lignes)], self.macros.lignes, self.tables.noms(), LIBELLES_TYPES)

    # ----------------------------------------------------------- projet
    def projet(self):
        """Assemble le Projet (format du moteur) à partir de toutes les feuilles."""
        p = Projet(questions=self.questions.lignes_classeur(), categories=self.categories.donnees(),
                   macros=self.macros.donnees(), images=self.images.donnees(), regles=self.regles.donnees(),
                   tables=self.tables.donnees(), traductions=self.traductions.donnees(),
                   parametres=dict(getattr(self, "parametres", {}) or {}), dossier=self.dossier)
        return p.numeroter()

    def charger_projet(self, projet, chemin=None):
        self.questions.charger(projet.questions)
        self.categories.charger(projet.categories)
        self.macros.charger(projet.macros)
        self.images.charger(projet.images)
        self.regles.charger(projet.regles)
        self.tables.charger(projet.tables)
        self.traductions.charger(projet.traductions)
        self.parametres = dict(getattr(projet, "parametres", {}) or {})   # feuille « parametres », conservée
        self.chemin = chemin
        self.modifie = False
        self._annuler.clear()
        self._retablir.clear()
        self._dernier_regroupement = None

    def verifier(self):
        """-> Rapport (problèmes rattachés à leur page, ou projet prêt à envoyer)."""
        if not len(self.questions):
            return Rapport(vide=True)
        try:
            valide = Validateur(self.projet()).valider()
        except ErreursValidation as e:
            return Rapport.depuis_messages(e.messages)
        return Rapport(projet_valide=valide)

    # ------------------------------------------------------- historique
    def _etat(self):
        return {"questions": copy.deepcopy(self.questions.lignes),
                "categories": copy.deepcopy(self.categories.lignes), "macros": copy.deepcopy(self.macros.lignes),
                "images": copy.deepcopy(self.images.lignes), "regles": copy.deepcopy(self.regles.lignes),
                "tables": copy.deepcopy(self.tables.tables), "table_courante": self.tables.courante,
                "langues": list(self.traductions.langues), "traductions": copy.deepcopy(self.traductions.lignes)}

    def _restaurer(self, etat):
        self.questions.lignes = etat["questions"]
        for page in ("categories", "macros", "images", "regles"):
            self.modele(page).lignes = etat[page]
        self.tables.tables = etat["tables"]
        self.tables.courante = etat["table_courante"] if etat["table_courante"] in etat["tables"] else \
            next(iter(etat["tables"]), None)
        self.traductions.langues = etat["langues"]
        self.traductions.lignes = etat["traductions"]

    def appliquer(self, fonction, regroupement=None):
        """Exécute une modification en mémorisant l'état précédent ; renvoie le résultat de la fonction."""
        maintenant = time.monotonic()
        regrouper = (regroupement is not None and regroupement == self._dernier_regroupement
                     and maintenant - self._dernier_instant < self.DELAI_REGROUPEMENT)
        etat = None if regrouper else self._etat()
        resultat = fonction()
        if etat is not None:
            self._annuler.append(etat)
            del self._annuler[:-self.LIMITE_HISTORIQUE]
        self._retablir.clear()
        self._dernier_regroupement, self._dernier_instant = regroupement, maintenant
        self.modifie = True
        return resultat

    def peut_annuler(self):
        return bool(self._annuler)

    def peut_retablir(self):
        return bool(self._retablir)

    def annuler(self):
        if not self._annuler:
            return False
        self._retablir.append(self._etat())
        self._restaurer(self._annuler.pop())
        self._dernier_regroupement = None
        self.modifie = True
        return True

    def retablir(self):
        if not self._retablir:
            return False
        self._annuler.append(self._etat())
        self._restaurer(self._retablir.pop())
        self._dernier_regroupement = None
        self.modifie = True
        return True

    # --------------------------------------------------------- fichiers
    def nouveau(self):
        self.charger_projet(Projet(questions=[{"type": "section", "texte": "Section 1"}]))
        self.chemin_suggere = self.rapport_import = None

    def exemple(self, dossier_images):
        """Charge l'exemple ; ses images sont créées dans dossier_images (chemins absolus)."""
        projet = Projet.exemple()
        ecrire_images_exemple(str(dossier_images))
        for image in projet.images:
            image["fichier"] = str(Path(dossier_images) / image["fichier"])
        self.charger_projet(projet)

    def ouvrir(self, chemin):
        self.charger_projet(Classeur.lire(chemin), chemin)
        self.chemin_suggere = self.rapport_import = None

    def importer_pdf(self, chemin_pdf, progression=None):
        """Convertit l'export PDF d'un questionnaire du Designer ; renvoie le rapport d'import.
        Le document n'est pas encore enregistré : un nom de classeur est proposé à côté du PDF."""
        from excel2suso.moteur.pdf import importer_pdf
        projet, rapport = importer_pdf(chemin_pdf, progression)
        self.charger_projet(projet)
        self.modifie = True
        self.chemin_suggere = str(Path(chemin_pdf).with_suffix(".xlsx"))
        self.rapport_import = rapport
        return rapport

    def importer_xlsform(self, chemin):
        """Convertit un formulaire ODK / KoboToolbox (XLSForm) ; renvoie le rapport d'import. Le classeur converti
        n'est pas encore enregistré : un nom est proposé à côté du formulaire (…_suso.xlsx)."""
        from excel2suso.moteur.xlsform import importer_xlsform
        projet, rapport = importer_xlsform(chemin)
        self.charger_projet(projet)
        self.modifie = True
        self.chemin_suggere = str(Path(chemin).with_name(Path(chemin).stem + "_suso.xlsx"))
        self.rapport_import = rapport
        return rapport

    def enregistrer(self, chemin=None):
        chemin = chemin or self.chemin
        if not chemin:
            raise ValueError("aucun fichier choisi")
        for image in self.images.lignes:   # chemins relatifs au nouveau dossier si possible
            if image.get("fichier") and os.path.isabs(image["fichier"]):
                image["fichier"] = self.images._relatif(image["fichier"], chemin)
        Classeur.ecrire(chemin, self.projet_pour(chemin))
        self.chemin = chemin
        self.modifie = False

    def projet_pour(self, chemin):
        """Projet à écrire dans chemin (le dossier du classeur peut changer avec « Enregistrer sous »)."""
        ancien, self.chemin = self.chemin, chemin
        try:
            return self.projet()
        finally:
            self.chemin = ancien
