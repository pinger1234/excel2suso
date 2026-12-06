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


# ------------------------------------------------------------------ gestionnaire de langues
def _taille(octets):
    return f"{octets / 1e6:.0f} Mo" if octets >= 1e6 else f"{octets / 1e3:.0f} ko"


class GestionnaireLangues(QDialog):
    """Tout ce qui touche aux langues : celles du questionnaire (ajouter, renommer, retirer, langue d'origine,
    avancement) et les modules de traduction hors ligne (installer, supprimer, liens de téléchargement)."""

    def __init__(self, page):
        from PySide6.QtWidgets import QTabWidget, QTreeWidget, QWidget
        super().__init__(page)
        self.page = page
        self.setWindowTitle("Gestionnaire de langues")
        self.resize(820, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(etiquette("Gestionnaire de langues", "titreCarte"))
        onglets = QTabWidget()
        lay.addWidget(onglets, 1)

        # --- onglet 1 : langues du questionnaire
        q = QWidget()
        ql = QVBoxLayout(q)
        ql.setSpacing(10)
        ligne = QHBoxLayout()
        ligne.addWidget(etiquette("Langue d'origine du questionnaire", "aide"))
        self.origine = QComboBox()
        for code in T.PROPOSEES:
            nom = T.nom_langue(code)
            self.origine.addItem(nom if NATIFS[code] == nom else f"{NATIFS[code]}  —  {nom}", code)
        self.origine.setCurrentIndex(max(0, self.origine.findData(page._langue_source())))
        self.origine.currentIndexChanged.connect(self._changer_origine)
        ligne.addWidget(self.origine, 1)
        ql.addLayout(ligne)
        self.arbre_langues = QTreeWidget()
        self.arbre_langues.setHeaderLabels(["Langue (nom vu par les enquêteurs)", "Code", "Lignes traduites",
                                            "Traduction automatique"])
        self.arbre_langues.setRootIsDecorated(False)
        for k, largeur in enumerate((280, 60, 120)):
            self.arbre_langues.setColumnWidth(k, largeur)
        ql.addWidget(self.arbre_langues, 1)
        boutons = QHBoxLayout()
        for texte, action in (("🌐  Ajouter…", self._ajouter), ("Renommer…", self._renommer),
                              ("Retirer…", self._retirer)):
            boutons.addWidget(bouton(texte, rappel=action))
        boutons.addStretch(1)
        boutons.addWidget(bouton("🌍  Traduire…", principal=True, rappel=self._traduire))
        ql.addLayout(boutons)
        onglets.addTab(q, "Langues du questionnaire")

        # --- onglet 2 : modules de traduction
        m = QWidget()
        ml = QVBoxLayout(m)
        ml.setSpacing(10)
        self.etat_moteur = etiquette("", "aide", True)
        ml.addWidget(self.etat_moteur)
        self.arbre_modules = QTreeWidget()
        self.arbre_modules.setHeaderLabels(["Module", "Version", "Taille", "Origine"])
        self.arbre_modules.setRootIsDecorated(False)
        for k, largeur in enumerate((380, 80, 90)):
            self.arbre_modules.setColumnWidth(k, largeur)
        ml.addWidget(self.arbre_modules, 1)
        boutons = QHBoxLayout()
        boutons.addWidget(bouton("Installer des modules…", principal=True, rappel=self._installer))
        boutons.addWidget(bouton("Supprimer", rappel=self._supprimer))
        boutons.addWidget(bouton("Ouvrir le dossier", rappel=self._ouvrir_dossier))
        boutons.addStretch(1)
        boutons.addWidget(bouton("Copier les liens manquants", rappel=self._copier_liens,
                                 info="Liens de téléchargement des modules qui manquent pour vos langues"))
        ml.addLayout(boutons)
        onglets.addTab(m, "Modules de traduction (hors ligne)")
        self.onglets = onglets

        self.info = etiquette("", "aide", True)
        lay.addWidget(self.info)
        bas = QHBoxLayout()
        bas.addStretch(1)
        bas.addWidget(bouton("Fermer", rappel=self.accept))
        lay.addLayout(bas)
        self.rafraichir()

    # --- affichage
    def rafraichir(self):
        from PySide6.QtWidgets import QTreeWidgetItem
        modeles = T.modeles_installes()
        source = self.origine.currentData()
        tableau = self.page.tableau
        self.arbre_langues.clear()
        self._langues = list(tableau.langues)
        etats = T.couverture(self._langues, source, modeles)
        for nom in self._langues:
            code, pret, detail = etats[nom]
            faites, total = tableau.remplies(nom)
            item = QTreeWidgetItem([nom, code or "?", f"{faites} / {total}", ("✓ " if pret else "") + detail])
            self.arbre_langues.addTopLevelItem(item)
        if not self._langues:
            self.arbre_langues.addTopLevelItem(QTreeWidgetItem(["(aucune langue : cliquez sur « Ajouter… »)", "", "", ""]))
        self.arbre_modules.clear()
        self._modeles = sorted(modeles.values(), key=lambda x: (x.source != "fr", x.source, x.cible))
        for mo in self._modeles:
            self.arbre_modules.addTopLevelItem(QTreeWidgetItem([
                f"{T.nom_langue(mo.source)} → {T.nom_langue(mo.cible)}   ({mo.paire})", mo.version or "",
                _taille(mo.taille()), mo.origine]))
        if not self._modeles:
            self.arbre_modules.addTopLevelItem(QTreeWidgetItem(["(aucun module installé)", "", "", ""]))
        moteur = "prêt" if T.moteur_disponible() else "absent — " + T.MESSAGE_MOTEUR.replace("\n", " ")
        self.etat_moteur.setText(f"Moteur de traduction : {moteur}\nModules installés dans : "
                                 f"{T.dossier_installation()}  ·  {len(self._modeles)} module(s). Le français et les "
                                 "autres langues passent par l'anglais : français → anglais est toujours nécessaire.")

    def _langue_choisie(self):
        k = self.arbre_langues.indexOfTopLevelItem(self.arbre_langues.currentItem())
        if 0 <= k < len(self._langues):
            return self._langues[k]
        self.info.setText("Sélectionnez une langue dans la liste.")
        return None

    def _module_choisi(self):
        k = self.arbre_modules.indexOfTopLevelItem(self.arbre_modules.currentItem())
        if 0 <= k < len(self._modeles):
            return self._modeles[k]
        self.info.setText("Sélectionnez un module dans la liste.")
        return None

    # --- langues du questionnaire
    def _changer_origine(self, *_):
        code = self.origine.currentData()
        doc = self.page.document
        def fixer():
            if doc.parametres is None:
                doc.parametres = {}
            doc.parametres["langue_par_defaut"] = NATIFS.get(code, code)
        doc.appliquer(fixer)
        self.page.modifie.emit()
        self.info.setText(f"Langue d'origine : {NATIFS.get(code, code)} (paramètre langue_par_defaut).")
        self.rafraichir()

    def _ajouter(self):
        self.page.ajouter_langue()
        self.rafraichir()

    def _renommer(self):
        from .composants import demander_texte
        nom = self._langue_choisie()
        if not nom:
            return
        nouveau = demander_texte(self, "Renommer la langue", "Nouveau nom (vu par les enquêteurs) :", nom)
        if nouveau and nouveau != nom:
            self.page._appliquer(lambda: self.page.tableau.renommer_langue(nom, nouveau),
                                 message=f"« {nom} » renommée « {nouveau} ».")
            self.rafraichir()

    def _retirer(self):
        from .composants import confirmer
        nom = self._langue_choisie()
        if nom and confirmer(self, "Retirer une langue", f"Retirer la langue « {nom} » et ses traductions ?",
                             "Retirer", danger=True):
            self.page._appliquer(lambda: self.page.tableau.supprimer_langue(nom), message=f"« {nom} » retirée.")
            self.rafraichir()

    def _traduire(self):
        self.accept()
        self.page.traduire()

    # --- modules
    def _installer(self):
        message = installer_packs(self)
        if message:
            self.info.setText(message)
            self.rafraichir()

    def _supprimer(self):
        from .composants import confirmer
        mo = self._module_choisi()
        if not mo:
            return
        if not mo.amovible:
            self.info.setText("Ce module est fourni avec excel2suso (dossier « langues ») : supprimez-le depuis ce dossier.")
            return
        if confirmer(self, "Supprimer un module", f"Supprimer le module {T.nom_langue(mo.source)} → "
                     f"{T.nom_langue(mo.cible)} ({_taille(mo.taille())}) ?", "Supprimer", danger=True):
            T.desinstaller(mo.paire)
            self.info.setText(f"Module {mo.paire} supprimé.")
            self.rafraichir()

    def _ouvrir_dossier(self):
        from ..modeles.outils import ouvrir_fichier
        dossier = T.dossier_installation()
        dossier.mkdir(parents=True, exist_ok=True)
        ouvrir_fichier(str(dossier))

    def _copier_liens(self):
        from PySide6.QtGui import QGuiApplication
        source = self.origine.currentData()
        modeles = T.modeles_installes()
        paires = []
        for nom in self._langues:
            code = T.code_langue(nom)
            if code and code != source:
                paires += [p for p in T.manquants(source, code, modeles) if p not in paires]
        liens = [T.lien_telechargement(p) for p in paires if T.lien_telechargement(p)]
        if not liens:
            self.info.setText("Aucun module ne manque pour les langues du questionnaire.")
            return
        QGuiApplication.clipboard().setText("\n".join(liens))
        self.info.setText(f"{len(liens)} lien(s) copié(s) : téléchargez-les sur un ordinateur connecté, puis "
                          "« Installer des modules… » ici, sans connexion.")
