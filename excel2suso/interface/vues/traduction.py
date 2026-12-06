"""Traduction automatique hors ligne : choix des langues, packs de langues, traduction en arrière-plan."""

import threading

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QProgressBar, QVBoxLayout)

from excel2suso.moteur import traduction as T

from .composants import bouton, etiquette

# nom de la langue tel que les enquêteurs le verront dans Survey Solutions
NATIFS = {"en": "English", "es": "Español", "pt": "Português", "pb": "Português (Brasil)", "ar": "العربية",
          "sw": "Kiswahili", "fr": "Français", "ru": "Русский", "fa": "فارسی", "ur": "اردو", "hi": "हिन्दी",
          "bn": "বাংলা", "id": "Bahasa Indonesia", "tr": "Türkçe", "uk": "Українська", "vi": "Tiếng Việt",
          "zh": "中文", "de": "Deutsch", "it": "Italiano", "nl": "Nederlands", "th": "ไทย", "ja": "日本語",
          "ko": "한국어", "pl": "Polski"}


def etat_paire(source, cible, modeles):
    """Texte court : prêt, ou packs manquants."""
    if not T.moteur_disponible():
        return False, "moteur absent"
    if T.chemin(source, cible, modeles) is not None:
        return True, "✓ prêt, hors ligne" + (" (par l'anglais)" if "en" not in (source, cible) else "")
    return False, "pack à installer : " + ", ".join(
        f"{T.nom_langue(p.split('_')[0])} → {T.nom_langue(p.split('_')[1])}" for p in T.manquants(source, cible, modeles))


def installer_packs(parent):
    """Choisit un ou plusieurs packs (.argosmodel, .zip) et les installe ; renvoie le message pour l'utilisateur."""
    fichiers, _ = QFileDialog.getOpenFileNames(parent, "Installer des packs de langues", "",
                                               "Packs de langues (*.argosmodel *.zip)")
    if not fichiers:
        return None
    installees, erreurs = [], []
    for f in fichiers:
        try:
            installees += T.installer(f)
        except (OSError, ValueError, KeyError) as e:
            erreurs.append(f"{f} : {e}")
    texte = ""
    if installees:
        texte = "Installé : " + ", ".join(f"{T.nom_langue(p.split('_')[0])} → {T.nom_langue(p.split('_')[1])}"
                                          for p in installees)
    if erreurs:
        texte += ("\n" if texte else "") + "Refusé : " + "; ".join(erreurs)
    return texte


class DialogueLangue(QDialog):
    """Ajouter une langue : langues proposées (avec l'état du modèle hors ligne) ou nom libre."""

    def __init__(self, parent, source, deja):
        super().__init__(parent)
        self.setWindowTitle("Ajouter une langue")
        self.setMinimumSize(520, 520)
        self.source = source
        self.deja = {T.code_langue(n) for n in deja}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(etiquette("Ajouter une langue", "titreCarte"))
        lay.addWidget(etiquette("Langues proposées pour vos enquêtes. Celles marquées ✓ se traduisent "
                                "automatiquement, sans connexion. Le nom choisi est celui que verront les "
                                "enquêteurs : vous pouvez le modifier.", "aide", True))
        self.liste = QListWidget()
        self.liste.itemSelectionChanged.connect(self._choisie)
        self.liste.itemDoubleClicked.connect(lambda *_: self._valider())
        lay.addWidget(self.liste, 1)
        ligne = QHBoxLayout()
        ligne.addWidget(etiquette("Nom de la langue", "aide"))
        self.nom = QLineEdit()
        self.nom.setPlaceholderText("ex. English, Español, Baoulé…")
        ligne.addWidget(self.nom, 1)
        lay.addLayout(ligne)
        self.info = etiquette("", "aide", True)
        lay.addWidget(self.info)
        bas = QHBoxLayout()
        bas.addWidget(bouton("Installer des packs de langues…", rappel=self._installer))
        bas.addStretch(1)
        bas.addWidget(bouton("Annuler", rappel=self.reject))
        bas.addWidget(bouton("Ajouter", principal=True, rappel=self._valider))
        lay.addLayout(bas)
        self._remplir()

    def _remplir(self):
        modeles = T.modeles_installes()
        self.liste.clear()
        for code in T.PROPOSEES:
            if code == self.source or code in self.deja:
                continue
            ok, etat = etat_paire(self.source, code, modeles)
            item = QListWidgetItem(f"{'✓' if ok else '○'}   {NATIFS[code]}   —   {T.nom_langue(code)}      ({etat})")
            item.setData(Qt.UserRole, NATIFS[code])
            self.liste.addItem(item)

    def _choisie(self):
        items = self.liste.selectedItems()
        if items:
            self.nom.setText(items[0].data(Qt.UserRole))

    def _installer(self):
        message = installer_packs(self)
        if message:
            self.info.setText(message)
            self._remplir()

    def _valider(self):
        if self.nom.text().strip():
            self.accept()
        else:
            self.info.setText("Choisissez une langue dans la liste ou tapez son nom.")

    def langue(self):
        return self.nom.text().strip()


class DialogueTraduction(QDialog):
    """Traduire automatiquement : langue d'origine, colonnes à remplir, remplacement ou non."""

    def __init__(self, parent, langues, source):
        super().__init__(parent)
        self.setWindowTitle("Traduire automatiquement")
        self.setMinimumWidth(640)
        self.langues = langues
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(etiquette("Traduire automatiquement, hors ligne", "titreCarte"))
        lay.addWidget(etiquette("Chaque ligne de la feuille des traductions est remplie par la traduction "
                                "automatique de son texte original. Les %variables%, balises et $macros sont "
                                "conservées. Relisez le résultat : une traduction automatique est un premier jet.",
                                "aide", True))
        haut = QHBoxLayout()
        haut.addWidget(etiquette("Langue du questionnaire", "aide"))
        self.source = QComboBox()
        for code in T.PROPOSEES:
            nom = T.nom_langue(code)
            self.source.addItem(nom if NATIFS[code] == nom else f"{nom} ({NATIFS[code]})", code)
        self.source.setCurrentIndex(max(0, self.source.findData(source or "fr")))
        self.source.currentIndexChanged.connect(lambda *_: self._etats())
        haut.addWidget(self.source, 1)
        lay.addLayout(haut)

        self.grille = QGridLayout()
        self.grille.setHorizontalSpacing(12)
        self.cases, self.codes, self.etats = {}, {}, {}
        for k, nom in enumerate(langues):
            case = QCheckBox(nom)
            case.setChecked(True)
            code = QComboBox()
            code.addItem("(choisir la langue)", None)
            for c in T.PROPOSEES:
                code.addItem(T.nom_langue(c), c)
            code.setCurrentIndex(max(0, code.findData(T.code_langue(nom))))
            code.currentIndexChanged.connect(lambda *_: self._etats())
            etat = etiquette("", "aide")
            self.grille.addWidget(case, k, 0)
            self.grille.addWidget(code, k, 1)
            self.grille.addWidget(etat, k, 2)
            self.cases[nom], self.codes[nom], self.etats[nom] = case, code, etat
        lay.addLayout(self.grille)
        self.ecraser = QCheckBox("Remplacer aussi les traductions déjà saisies")
        lay.addWidget(self.ecraser)
        self.info = etiquette("" if T.moteur_disponible() else T.MESSAGE_MOTEUR, "aide", True)
        lay.addWidget(self.info)
        bas = QHBoxLayout()
        bas.addWidget(bouton("Installer des packs de langues…", rappel=self._installer))
        bas.addStretch(1)
        bas.addWidget(bouton("Annuler", rappel=self.reject))
        self.b_ok = bouton("Traduire", principal=True, rappel=self.accept)
        bas.addWidget(self.b_ok)
        lay.addLayout(bas)
        self._etats()

    def _installer(self):
        message = installer_packs(self)
        if message:
            self.info.setText(message)
            self._etats()

    def _etats(self):
        modeles = T.modeles_installes()
        source = self.source.currentData()
        self.prets = set()
        for nom in self.langues:
            cible = self.codes[nom].currentData()
            if cible is None:
                ok, texte = False, "langue à préciser"
            elif cible == source:
                ok, texte = False, "même langue que le questionnaire"
            else:
                ok, texte = etat_paire(source, cible, modeles)
            self.etats[nom].setText(texte)
            self.cases[nom].setEnabled(ok)
            if ok:
                self.prets.add(nom)
            else:
                self.cases[nom].setChecked(False)
        self.b_ok.setEnabled(bool(self.prets))

    def choix(self):
        """(code source, [(colonne, code cible)], écraser)."""
        cibles = [(nom, self.codes[nom].currentData()) for nom in self.langues
                  if nom in self.prets and self.cases[nom].isChecked()]
        return self.source.currentData(), cibles, self.ecraser.isChecked()


class FilTraduction(QThread):
    """Traduit une copie des lignes, colonne par colonne, sans bloquer la fenêtre."""
    avance = Signal(str, int, int)
    fini = Signal(object, object)          # lignes traduites, {colonne: Bilan}
    echec = Signal(str)

    def __init__(self, lignes, source, cibles, ecraser):
        super().__init__()
        self.lignes = [dict(r) for r in lignes]
        self.source, self.cibles, self.ecraser = source, cibles, ecraser
        self.arret = threading.Event()

    def run(self):
        bilans = {}
        try:
            for colonne, code in self.cibles:
                if self.arret.is_set():
                    break
                self.avance.emit(f"Chargement du modèle {T.nom_langue(self.source)} → {T.nom_langue(code)}…", 0, 0)
                bilans[colonne] = T.remplir(self.lignes, colonne, self.source, code, ecraser=self.ecraser,
                                            progression=lambda f, t, c=colonne: self.avance.emit(c, f, t),
                                            arret=self.arret)
        except Exception as e:  # noqa: BLE001 - message lisible
            self.echec.emit(str(e))
            return
        self.fini.emit(self.lignes, bilans)


class DialogueAvancement(QDialog):
    def __init__(self, parent, fil):
        super().__init__(parent)
        self.fil = fil
        self.setWindowTitle("Traduction automatique")
        self.setModal(True)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(etiquette("Traduction en cours, sans connexion…", "titreCarte"))
        self.etat = etiquette("Préparation…", "aide", True)
        lay.addWidget(self.etat)
        self.barre = QProgressBar()
        self.barre.setTextVisible(False)
        self.barre.setFixedHeight(10)
        self.barre.setRange(0, 0)
        lay.addWidget(self.barre)
        bas = QHBoxLayout()
        bas.addStretch(1)
        self.b_arret = bouton("Arrêter", rappel=self._arreter)
        bas.addWidget(self.b_arret)
        lay.addLayout(bas)
        fil.avance.connect(self.avancer)

    def avancer(self, texte, fait, total):
        if total == 0:
            self.etat.setText(texte)
            self.barre.setRange(0, 0)
            return
        self.barre.setRange(0, total)
        self.barre.setValue(fait)
        self.etat.setText(f"{texte} : {fait}/{total} ligne(s)")

    def _arreter(self):
        self.fil.arret.set()
        self.b_arret.setEnabled(False)
        self.etat.setText("Arrêt demandé : le lot en cours se termine…")

    def closeEvent(self, event):
        self._arreter()
        event.ignore()
