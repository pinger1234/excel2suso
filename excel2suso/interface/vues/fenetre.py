"""Fenêtre principale : barre latérale, en-tête, pages, panneau des problèmes, raccourcis, fichiers."""

import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QListWidget, QListWidgetItem,
                               QMainWindow, QMenu, QMessageBox, QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from excel2suso.moteur.classeur import Classeur

from ..modeles import Document, Reglages
from ..modeles.champs import TITRE_APP
from ..modeles.outils import ouvrir_fichier
from . import theme
from .composants import Puce, Toast, bouton, bouton_plat, demander_enregistrement, erreur, etiquette, raccourci
from .import_pdf import (DialogueImportDesigner, DialogueImportHeadquarters, DialogueProgression, DialogueRapportImport, FilImport,
                         import_pdf)
from .kobo import ActionsKobo
from .page_accueil import PageAccueil
from .page_envoi import PageEnvoi
from .page_questions import PageQuestions
from .page_tableau import PAGES_TABLEAU

ROLE_PAGE = Qt.UserRole + 1

# (clé, symbole, libellé) ; None = intertitre
NAVIGATION = [
    ("accueil", "⌂", "Accueil"),
    (None, None, "RÉDACTION"),
    ("questions", "☰", "Questions"),
    ("categories", "≡", "Catégories"),
    ("macros", "$", "Macros"),
    ("tables", "⊞", "Tables"),
    ("images", "🖼\ufe0e", "Images"),
    ("regles", "⛔\ufe0e", "Règles critiques"),
    ("traductions", "🌐\ufe0e", "Traductions"),
    (None, None, "PUBLICATION"),
    ("envoi", "🚀\ufe0e", "Envoyer"),
]
TITRES = {cle: libelle for cle, _, libelle in NAVIGATION if cle}
TITRES["envoi"] = "Envoyer vers le Designer"
PAGES_DOCUMENT = ["questions"] + list(PAGES_TABLEAU)


class PanneauProblemes(QFrame):
    """Liste des problèmes en bas de la fenêtre ; un clic mène à la ligne concernée."""

    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.setObjectName("panneauProblemes")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 10)
        haut = QHBoxLayout()
        self.titre = etiquette("Problèmes", "titreCarte")
        haut.addWidget(self.titre)
        haut.addStretch(1)
        haut.addWidget(etiquette("F8 : problème suivant", "aideChamp"))
        haut.addWidget(bouton_plat("✕", "Masquer", self.hide))
        lay.addLayout(haut)
        self.liste = QListWidget()
        self.liste.setMaximumHeight(170)
        self.liste.itemActivated.connect(self._aller)
        self.liste.itemClicked.connect(self._aller)
        lay.addWidget(self.liste)
        self.hide()

    def remplir(self, rapport, compilation=()):
        self.liste.clear()
        problemes = (rapport.problemes if rapport else []) + list(compilation)
        self.titre.setText(f"Problèmes ({len(problemes)})" + (f" — dont {len(compilation)} de la compilation "
                                                              "du Designer" if compilation else ""))
        for p in problemes:
            item = QListWidgetItem(f"{TITRES.get(p.page, 'Général')}  ·  {p.message}")
            item.setData(ROLE_PAGE, p)
            self.liste.addItem(item)
        if not problemes:
            self.hide()

    def _aller(self, item):
        self.fenetre.aller_au_probleme(item.data(ROLE_PAGE))

    def suivant(self):
        n = self.liste.count()
        if not n:
            return
        self.show()
        i = (self.liste.currentRow() + 1) % n
        self.liste.setCurrentRow(i)
        self._aller(self.liste.item(i))


class FenetrePrincipale(ActionsKobo, QMainWindow):
    def __init__(self):
        super().__init__()
        self.reglages = Reglages.charger()
        self.document = Document()
        self.rapport = None
        self.compilation = []            # problèmes de la dernière compilation du Designer
        self._mtime = None
        self.setAcceptDrops(True)
        self.resize(1280, 820)
        self.setMinimumSize(980, 640)

        centre = QWidget()
        centre.setObjectName("fond")
        self.setCentralWidget(centre)
        racine = QHBoxLayout(centre)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(0)
        racine.addWidget(self._barre_laterale())

        droite = QVBoxLayout()
        droite.setContentsMargins(0, 0, 0, 0)
        droite.setSpacing(0)
        droite.addWidget(self._entete())
        self.pile = QStackedWidget()
        droite.addWidget(self.pile, 1)
        self.problemes = PanneauProblemes(self)
        droite.addWidget(self.problemes)
        racine.addLayout(droite, 1)

        self.pages = {"accueil": PageAccueil(self), "questions": PageQuestions(self)}
        for cle, classe in PAGES_TABLEAU.items():
            self.pages[cle] = classe(self, cle)
        self.pages["envoi"] = PageEnvoi(self)
        for cle, page in self.pages.items():
            self.pile.addWidget(page)
            if hasattr(page, "modifie"):
                page.modifie.connect(self._document_modifie)

        self.toast = Toast(centre)
        self.minuterie = QTimer(self)
        self.minuterie.setSingleShot(True)
        self.minuterie.setInterval(350)
        self.minuterie.timeout.connect(self.verifier)
        self._raccourcis()
        self.appliquer_theme(self.reglages.get("theme", "clair"))

        dernier = self.reglages.get("last_file")
        if dernier and Path(dernier).exists() and self._charger(lambda: self.document.ouvrir(dernier), dernier,
                                                                  silencieux=True):
            self.afficher("questions")
        else:
            self.document.nouveau()
            self._apres_chargement()
            self.afficher("accueil")
        QTimer.singleShot(1200, self._avis_statistiques)

    # ================================================================= statistiques anonymes
    def stat(self, fonction):
        """Utilisation d'une fonction, comptée de façon anonyme (sauf refus) : voir moteur/statistiques.py."""
        from excel2suso.moteur import statistiques
        if self.reglages.get("statistiques") is not None:      # rien avant l'avis du premier lancement
            statistiques.signaler(fonction, "bureau", self.reglages)

    def _avis_statistiques(self):
        from excel2suso.moteur import statistiques
        if not statistiques.configuree() or statistiques.refus_environnement():
            return
        if self.reglages.get("statistiques") is None:
            boite = QMessageBox(self)
            boite.setWindowTitle("Statistiques anonymes d'utilisation")
            boite.setText("Aidez à améliorer excel2suso")
            boite.setInformativeText(statistiques.AVIS)
            ok = boite.addButton("D'accord", QMessageBox.AcceptRole)
            boite.addButton("Refuser", QMessageBox.RejectRole)
            boite.setDefaultButton(ok)
            boite.exec()
            self.reglages["statistiques"] = boite.clickedButton() is ok
            self.reglages.enregistrer()
            if hasattr(self, "action_statistiques"):
                self.action_statistiques.setChecked(self.reglages["statistiques"])
        self.stat("demarrage")

    def changer_langue(self, code):
        """Langue de l'interface : appliquée au prochain lancement (proposé tout de suite)."""
        from .. import i18n
        if code == i18n.LANGUE:
            return
        self.reglages["langue_interface"] = code
        self.reglages.enregistrer()
        boite = QMessageBox(self)
        boite.setWindowTitle("Interface language" if code == "en" else "Langue de l'interface")
        boite.setText("Restart excel2suso to switch to English." if code == "en"
                      else "Relancez excel2suso pour passer en français.")
        relancer = boite.addButton("Restart now" if code == "en" else "Relancer maintenant", QMessageBox.AcceptRole)
        boite.addButton("Later" if code == "en" else "Plus tard", QMessageBox.RejectRole)
        boite.exec()
        if boite.clickedButton() is relancer and self._peut_abandonner():
            import subprocess
            import sys
            if getattr(sys, "frozen", False):                      # exécutable Windows
                argv = [sys.executable]
            elif sys.argv[0].endswith(".py"):
                argv = [sys.executable, sys.argv[0]]
            else:                                                  # commande excel2suso-gui
                argv = [sys.executable, "-c", "from excel2suso.interface import main; main()"]
            subprocess.Popen(argv + ([self.document.chemin] if self.document.chemin else []))
            QApplication.instance().quit()

    def basculer_statistiques(self, actif):
        self.reglages["statistiques"] = bool(actif)
        self.reglages.enregistrer()
        self.notifier("Statistiques anonymes : " + ("envoyées. Merci !" if actif else "plus rien n'est envoyé."))

    # ================================================================= construction
    def _barre_laterale(self):
        barre = QFrame()
        barre.setObjectName("barreLaterale")
        barre.setFixedWidth(220)
        lay = QVBoxLayout(barre)
        lay.setContentsMargins(0, 0, 0, 12)
        lay.setSpacing(0)
        marque = QHBoxLayout()
        marque.setContentsMargins(18, 18, 18, 4)
        marque.setSpacing(10)
        from .demarrage import image_logo
        marque.addWidget(image_logo(30, bordure=True))
        nom = etiquette("excel2suso", "logo")
        marque.addWidget(nom, 1)
        lay.addLayout(marque)
        lay.addWidget(etiquette("Questionnaires Survey Solutions", "sousLogo"))
        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setCursor(Qt.PointingHandCursor)
        self.items_nav = {}
        for cle, symbole, libelle in NAVIGATION:
            item = QListWidgetItem(libelle if cle is None else f"{symbole}    {libelle}")
            if cle is None:
                item.setFlags(Qt.NoItemFlags)
                f = item.font()
                f.setPointSizeF(7.5)
                f.setBold(True)
                item.setFont(f)
            else:
                item.setData(ROLE_PAGE, cle)
                self.items_nav[cle] = item
            self.navigation.addItem(item)
        self.navigation.currentItemChanged.connect(
            lambda item, _: item and item.data(ROLE_PAGE) and self.afficher(item.data(ROLE_PAGE)))
        lay.addWidget(self.navigation, 1)
        self.b_theme = bouton("", nom="plat", rappel=self.basculer_theme)
        self.b_theme.setStyleSheet("QPushButton { color: #c7c9f5; text-align: left; padding: 8px 22px; }"
                                   "QPushButton:hover { background: rgba(255,255,255,0.06); color: white; }")
        lay.addWidget(self.b_theme)
        return barre

    def _entete(self):
        entete = QFrame()
        entete.setObjectName("entete")
        lay = QHBoxLayout(entete)
        lay.setContentsMargins(22, 12, 16, 12)
        lay.setSpacing(8)
        textes = QVBoxLayout()
        textes.setSpacing(0)
        self.titre_page = etiquette("", "titrePage")
        self.nom_fichier = etiquette("", "nomFichier")
        textes.addWidget(self.titre_page)
        textes.addWidget(self.nom_fichier)
        lay.addLayout(textes)
        lay.addSpacing(12)
        self.puce = Puce()
        self.puce.setCursor(Qt.PointingHandCursor)
        self.puce.clique.connect(self.montrer_problemes)
        lay.addWidget(self.puce)
        from .demarrage import ActiviteLogo, Notifications
        self.activite = ActiviteLogo()
        self.activite.setCursor(Qt.PointingHandCursor)
        self.activite.mousePressEvent = lambda _e: self.afficher("envoi")
        lay.addWidget(self.activite)
        self.notifications = Notifications(self)
        lay.addStretch(1)
        self.b_annuler = bouton_plat("↶", "Annuler (Ctrl+Z)", self.annuler)
        self.b_retablir = bouton_plat("↷", "Rétablir (Ctrl+Y)", self.retablir)
        for b in (self.b_annuler, self.b_retablir):
            b.setStyleSheet("font-size: 14pt;")
            lay.addWidget(b)
        self.b_apercu = bouton("▶\ufe0e  Aperçu", rappel=self.apercu,
                               info="Tester le questionnaire comme sur la tablette, dans le navigateur (F5)")
        lay.addWidget(self.b_apercu)
        self.b_enregistrer = bouton("💾\ufe0e  Enregistrer", rappel=self.enregistrer, info="Ctrl+S")
        lay.addWidget(self.b_enregistrer)
        plus = QToolButton()
        plus.setText("⋯")
        plus.setAccessibleName("Menu")
        plus.setToolTip("Menu")
        plus.setPopupMode(QToolButton.InstantPopup)
        plus.setCursor(Qt.PointingHandCursor)
        plus.setMenu(self._menu_fichier())
        lay.addWidget(plus)
        self.b_envoyer = bouton("Envoyer  →", principal=True, rappel=lambda: self.afficher("envoi"),
                                info="Envoyer vers le Designer (Ctrl+E)")
        lay.addWidget(self.b_envoyer)
        return entete

    def _menu_fichier(self):
        menu = QMenu(self)
        menu.addAction("Nouveau questionnaire\tCtrl+Shift+N", self.nouveau)
        menu.addAction("Ouvrir…\tCtrl+O", self.ouvrir)
        self.menu_recents = menu.addMenu("Fichiers récents")
        self.menu_recents.aboutToShow.connect(self._remplir_recents)
        menu.addSeparator()
        menu.addAction("Enregistrer\tCtrl+S", self.enregistrer)
        menu.addAction("Enregistrer sous…\tCtrl+Shift+S", self.enregistrer_sous)
        menu.addAction("Ouvrir dans Excel", self.ouvrir_dans_excel)
        menu.addSeparator()
        menu.addAction("Importer depuis le Designer…", self.importer_designer)
        menu.addAction("Récupérer depuis Headquarters…", self.importer_headquarters)
        menu.addAction("Importer un PDF du Designer…", self.importer_pdf)
        menu.addAction("Convertir un formulaire ODK / KoboToolbox…", self.convertir_odk)
        menu.addAction("Récupérer depuis KoboToolbox…", self.importer_kobo)
        menu.addAction("Exporter en XLSForm (KoboToolbox, ODK)…", self.exporter_xlsform)
        menu.addAction("Envoyer vers KoboToolbox…", self.envoyer_kobo)
        menu.addAction("Partir de l'exemple", self.exemple)
        menu.addAction("Télécharger le modèle Excel…", self.telecharger_modele)
        menu.addSeparator()
        menu.addAction("Thème clair / sombre", self.basculer_theme)
        menu.addAction("Raccourcis clavier", self.aide_raccourcis)
        menu.addAction("Gestionnaire de langues…", self.gestionnaire_langues)
        menu.addAction("Visite guidée", self.visite)
        from .. import i18n
        langues = menu.addMenu("Langue de l'interface / Interface language")
        for code, nom in i18n.LANGUES.items():
            a = langues.addAction(nom, lambda c=code: self.changer_langue(c))
            a.setCheckable(True)
            a.setChecked(code == i18n.LANGUE)
        from excel2suso.moteur import statistiques
        if statistiques.configuree():
            self.action_statistiques = menu.addAction("Statistiques anonymes d'utilisation")
            self.action_statistiques.setCheckable(True)
            self.action_statistiques.setChecked(self.reglages.get("statistiques") is not False
                                                and not statistiques.refus_environnement())
            self.action_statistiques.setEnabled(not statistiques.refus_environnement())
            self.action_statistiques.setToolTip(statistiques.AVIS)
            self.action_statistiques.toggled.connect(self.basculer_statistiques)
        from ..modeles import association
        if association.disponible():
            self.action_association = menu.addAction("« Ouvrir avec excel2suso » sur les fichiers Excel",
                                                     self.basculer_association)
            self.action_association.setCheckable(True)
            self.action_association.setChecked(association.est_active())
        menu.addAction("À propos d'excel2suso", self.a_propos)
        menu.addSeparator()
        menu.addAction("Quitter\tCtrl+Q", self.close)
        return menu

    def _remplir_recents(self):
        self.menu_recents.clear()
        fichiers = self.reglages.fichiers_recents()
        if not fichiers:
            self.menu_recents.addAction("(aucun)").setEnabled(False)
        for chemin in fichiers:
            self.menu_recents.addAction(Path(chemin).name, lambda c=chemin: self.ouvrir(c)).setToolTip(chemin)

    def _raccourcis(self):
        for touches, action in (
                ("Ctrl+S", self.enregistrer), ("Ctrl+Shift+S", self.enregistrer_sous), ("Ctrl+O", self.ouvrir),
                ("Ctrl+Shift+N", self.nouveau), ("Ctrl+Z", self.annuler), ("Ctrl+Y", self.retablir),
                ("Ctrl+Shift+Z", self.retablir), ("Ctrl+E", lambda: self.afficher("envoi")),
                ("F8", self.problemes.suivant), ("F5", self.apercu), ("Ctrl+Q", self.close),
                ("F1", self.aide_raccourcis)):
            raccourci(self, touches, action)
        pages = [cle for cle, _, _ in NAVIGATION if cle]
        for k, cle in enumerate(pages[:9], start=1):
            raccourci(self, f"Ctrl+{k}", lambda cle=cle: self.afficher(cle))

    # ================================================================= thème et notifications
    @property
    def couleurs(self):
        return theme.palette(self.reglages.get("theme", "clair"))

    def appliquer_theme(self, nom):
        self.reglages["theme"] = nom
        theme.appliquer(QApplication.instance(), nom)
        self.b_theme.setText("☀   Thème clair" if nom == "sombre" else "☾   Thème sombre")
        for cle in PAGES_DOCUMENT:
            self.pages[cle].update()
        self.pages["questions"].liste.viewport().update()

    def basculer_theme(self):
        self.appliquer_theme("clair" if self.reglages.get("theme") == "sombre" else "sombre")
        self.reglages.enregistrer()

    def notifier(self, texte, erreur=False, duree=3200):
        self.toast.montrer(texte, erreur, duree)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.toast.isVisible():
            self.toast._placer()

    # ================================================================= navigation
    def afficher(self, cle):
        page = self.pages[cle]
        self.pile.setCurrentWidget(page)
        self.titre_page.setText(TITRES.get(cle, ""))
        self.navigation.blockSignals(True)
        self.navigation.setCurrentItem(self.items_nav[cle])
        self.navigation.blockSignals(False)
        self.b_envoyer.setVisible(cle != "envoi")
        if cle == "accueil":
            page.rafraichir()
        if cle == "envoi" and self.rapport is not None:
            page.actualiser(self.rapport)

    def page_courante(self):
        w = self.pile.currentWidget()
        return next((cle for cle, p in self.pages.items() if p is w), None)

    def montrer_problemes(self):
        if self.rapport and self.rapport.problemes:
            self.problemes.show()
            if self.problemes.liste.currentRow() < 0:
                self.problemes.suivant()
        elif self.rapport and self.rapport.ok:
            self.notifier("Aucun problème : le questionnaire est prêt à être envoyé.")

    def aller_au_probleme(self, probleme):
        if probleme is None or probleme.page is None:
            return
        if probleme.page == "tables" and probleme.table:
            page = self.pages["tables"]
            page.tableau.courante = probleme.table
            page.rafraichir(0, 0)
            page.marquer_erreurs(self.rapport)
        self.afficher(probleme.page)
        self.pages[probleme.page].aller_a(probleme.index)

    # ================================================================= document
    def _document_modifie(self):
        self._maj_titre()
        self.minuterie.start()

    def verifier(self):
        self.rapport = self.document.verifier()
        r = self.rapport
        if r.vide:
            self.puce.definir("Vide", "neutre")
        elif r.ok:
            self.puce.definir("✓ Prêt à envoyer", "ok")
        else:
            self.puce.definir(f"⚠ {len(r.problemes)} problème(s)", "err")
        self.puce.setToolTip(r.resume())
        for cle in PAGES_DOCUMENT:
            self.pages[cle].marquer_erreurs(r)
        self.problemes.remplir(r, self.compilation)
        nombres = r.nombre_par_page()
        for cle, symbole, libelle in NAVIGATION:
            if cle in PAGES_DOCUMENT:
                n = nombres.get(cle, 0)
                self.items_nav[cle].setText(f"{symbole}    {libelle}" + (f"   ⚠ {n}" if n else ""))
        if self.page_courante() == "envoi":
            self.pages["envoi"].actualiser(r)
        self._maj_titre()

    def afficher_compilation(self, resultat):
        """Résultat de la compilation du Designer : dans le panneau des problèmes, rattaché aux lignes."""
        from ..modeles.verification import problemes_compilation
        self.compilation = problemes_compilation(resultat, self.document)
        self.problemes.remplir(self.rapport, self.compilation)
        if self.compilation and not resultat.ok:
            self.problemes.show()
            self.notifier(resultat.resume() + " Cliquez sur une erreur pour aller à la ligne.", erreur=True, duree=6000)
        elif resultat.ok:
            self.notifier(resultat.resume() + " Le questionnaire est prêt à être testé.", duree=5000)

    def _maj_titre(self):
        d = self.document
        marque = " •" if d.modifie else ""
        self.nom_fichier.setText(f"{d.nom}{marque}" + ("" if d.chemin else "   (non enregistré)"))
        self.nom_fichier.setToolTip(d.chemin or "")
        self.setWindowTitle(f"{d.nom}{marque} — {TITRE_APP}")
        self.b_annuler.setEnabled(d.peut_annuler())
        self.b_retablir.setEnabled(d.peut_retablir())

    def _apres_chargement(self):
        """Toutes les pages relisent le document."""
        self.compilation = []
        for cle in PAGES_DOCUMENT:
            self.pages[cle].rafraichir(0 if cle == "questions" else None)
        self.verifier()
        self._mtime = self._date_fichier()

    def annuler(self):
        if self.document.annuler():
            self._apres_annulation("Modification annulée.")

    def retablir(self):
        if self.document.retablir():
            self._apres_annulation("Modification rétablie.")

    def _apres_annulation(self, message):
        for cle in PAGES_DOCUMENT:
            self.pages[cle].rafraichir()
        self.verifier()
        self.notifier(message, duree=1500)

    # ================================================================= fichiers
    def _peut_abandonner(self):
        if not self.document.modifie:
            return True
        choix = demander_enregistrement(self, self.document.nom)
        if choix == "enregistrer":
            return self.enregistrer()
        return choix == "abandonner"

    def _charger(self, fonction, chemin=None, silencieux=False):
        try:
            fonction()
        except Exception as e:  # noqa: BLE001 - fichier illisible, feuille manquante…
            if not silencieux:
                erreur(self, "Ouverture impossible", f"Impossible de lire ce fichier :\n{e}")
            return False
        if chemin:
            self.reglages.ajouter_recent(chemin)
        self._apres_chargement()
        return True

    def nouveau(self):
        if self._peut_abandonner():
            self._charger(self.document.nouveau)
            self.stat("nouveau")
            self.afficher("questions")
            self.notifier("Nouveau questionnaire : ajoutez des questions avec « ＋ Ajouter ».")

    def exemple(self):
        if self._peut_abandonner():
            dossier = Path(tempfile.gettempdir()) / "excel2suso_exemple"
            dossier.mkdir(exist_ok=True)
            if self._charger(lambda: self.document.exemple(dossier)):
                self.stat("exemple")
                self.afficher("questions")
                self.notifier("Exemple chargé : parcourez les lignes pour voir chaque possibilité.")

    def ouvrir(self, chemin=None):
        if not self._peut_abandonner():
            return
        if not chemin:
            dossier = self.document.dossier or str(Path(self.reglages.get("last_file", str(Path.home()))).parent)
            chemin = QFileDialog.getOpenFileName(self, "Ouvrir un classeur", dossier, "Classeurs Excel (*.xlsx)")[0]
        if chemin and self._est_xlsform(chemin):
            return self.convertir_odk(chemin, verifie=True)
        if chemin and self._charger(lambda: self.document.ouvrir(chemin), chemin):
            self.stat("ouvrir")
            self.afficher("questions")
            self.notifier(f"« {Path(chemin).name} » ouvert.")

    @staticmethod
    def _est_xlsform(chemin):
        from excel2suso.moteur.xlsform import est_xlsform
        return est_xlsform(chemin)

    # --- conversion d'un formulaire ODK / KoboToolbox (XLSForm) ---
    def convertir_odk(self, chemin=None, verifie=False):
        if not verifie and not self._peut_abandonner():
            return
        if not chemin:
            dossier = self.document.dossier or str(Path.home())
            chemin = QFileDialog.getOpenFileName(self, "Convertir un formulaire ODK / KoboToolbox", dossier,
                                                 "Formulaires XLSForm (*.xlsx *.xls)")[0]
        if not chemin:
            return
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        from excel2suso.moteur.xlsform import ErreurXlsform
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            rapport = self.document.importer_xlsform(chemin)
        except ErreurXlsform as e:
            QApplication.restoreOverrideCursor()
            return erreur(self, "Conversion impossible", str(e))
        except Exception as e:  # noqa: BLE001 - classeur illisible
            QApplication.restoreOverrideCursor()
            return erreur(self, "Conversion impossible", f"Impossible de lire ce formulaire :\n{e}")
        QApplication.restoreOverrideCursor()
        self._apres_chargement()
        self.stat("conversion_xlsform")
        self.afficher("questions")
        self.notifier("Formulaire ODK / KoboToolbox converti : enregistrez le classeur (Ctrl+S), puis vérifiez les "
                      "points signalés.", duree=5000)
        dialogue = DialogueRapportImport(self, rapport)
        dialogue.aller_macros.connect(lambda: self.afficher("macros"))
        dialogue.exec()

    def enregistrer(self):
        if not self.document.chemin:
            return self.enregistrer_sous()
        return self._ecrire(self.document.chemin)

    def enregistrer_sous(self):
        proposition = (self.document.chemin or self.document.chemin_suggere
                       or str(Path.home() / "questionnaire.xlsx"))
        chemin = QFileDialog.getSaveFileName(self, "Enregistrer le classeur", proposition,
                                             "Classeurs Excel (*.xlsx)")[0]
        if not chemin:
            return False
        if not chemin.lower().endswith(".xlsx"):
            chemin += ".xlsx"
        return self._ecrire(chemin)

    def _ecrire(self, chemin):
        try:
            self.document.enregistrer(chemin)
        except PermissionError:
            erreur(self, "Enregistrement impossible",
                   f"« {Path(chemin).name} » est peut-être ouvert dans Excel : fermez-le puis réessayez.")
            return False
        except Exception as e:  # noqa: BLE001
            erreur(self, "Enregistrement impossible", str(e))
            return False
        self.reglages.ajouter_recent(chemin)
        self._mtime = self._date_fichier()
        self._maj_titre()
        self.notifier(f"Enregistré dans « {Path(chemin).name} ».", duree=1800)
        return True

    # --- import d'un export PDF du Designer ---
    def importer_pdf(self, chemin=None):
        if not self._peut_abandonner():
            return
        if not chemin:
            dossier = self.document.dossier or str(Path.home())
            chemin = QFileDialog.getOpenFileName(self, "Importer l'export PDF d'un questionnaire", dossier,
                                                 "PDF du Designer (*.pdf)")[0]
        if not chemin:
            return
        self._progression = DialogueProgression(self, Path(chemin).name)
        self._fil_import = FilImport(import_pdf(chemin))
        self._fil_import.avancement.connect(self._progression.avancer)
        self._fil_import.termine.connect(lambda projet, rapport: self._import_termine(chemin, projet, rapport))
        self._fil_import.echec.connect(self._import_echoue)
        self._fil_import.start()
        self._progression.show()

    def _fin_fil_import(self):
        self._fil_import.wait()
        self._progression.hide()
        self._progression.deleteLater()

    def _import_echoue(self, message):
        self._fin_fil_import()
        erreur(self, "Import impossible", message)

    def _import_termine(self, chemin, projet, rapport):
        self._fin_fil_import()
        self.stat("import_pdf")
        self.document.charger_projet(projet)
        self.document.modifie = True
        self.document.chemin_suggere = str(Path(chemin).with_suffix(".xlsx"))
        self.document.rapport_import = rapport
        self._apres_chargement()
        self.afficher("questions")
        self.notifier("PDF importé : enregistrez le classeur (Ctrl+S) puis complétez les points signalés.", duree=5000)
        dialogue = DialogueRapportImport(self, rapport)
        dialogue.aller_macros.connect(lambda: self.afficher("macros"))
        dialogue.exec()

    # --- import direct depuis le Designer ---
    def importer_designer(self):
        if not self._peut_abandonner():
            return
        dialogue = DialogueImportDesigner(self, self.reglages)
        if not dialogue.exec():
            return
        url, login, mdp, qid = (dialogue.url.text().strip(), dialogue.login.text().strip(), dialogue.mdp.text(),
                                dialogue.qid())
        memoire = dialogue.memoire.figer()      # la fenêtre peut être détruite avant la fin de l'import
        self.reglages.update(designer=url, login=login)
        self.reglages.enregistrer()
        chemin = QFileDialog.getSaveFileName(self, "Enregistrer le classeur importé",
                                             str(Path(self.document.dossier or Path.home()) / "questionnaire.xlsx"),
                                             "Classeurs Excel (*.xlsx)")[0]
        if not chemin:
            return
        if not chemin.lower().endswith(".xlsx"):
            chemin += ".xlsx"
        from ..modeles.envoi import importer_depuis_designer
        dossier = str(Path(chemin).parent)
        self._progression = DialogueProgression(self, "questionnaire du Designer", ("Lecture des éléments…", None))
        self._fil_import = FilImport(lambda progression: importer_depuis_designer(url, login, mdp, qid, dossier,
                                                                                  progression))
        self._fil_import.avancement.connect(self._progression.avancer)
        self._fil_import.termine.connect(lambda projet, rapport: (memoire.apres_connexion(),
                                                                  self._import_designer_termine(chemin, qid, projet,
                                                                                                rapport)))
        self._fil_import.echec.connect(self._import_echoue)
        self._fil_import.start()
        self._progression.show()

    def _import_designer_termine(self, chemin, qid, projet, rapport):
        self._fin_fil_import()
        self.stat("import_designer")
        self.document.charger_projet(projet)
        self.document.chemin = chemin
        self.document.rapport_import = rapport
        self._ecrire(chemin)
        self._apres_chargement()
        self.pages["envoi"]._lier(qid)          # ce classeur met désormais à jour ce questionnaire
        self.pages["envoi"].qid.setText(qid)
        self.pages["envoi"].choisir_mode("remplacer")
        self.afficher("questions")
        dialogue = DialogueRapportImport(self, rapport)
        dialogue.exec()

    # --- récupération depuis Headquarters ---
    def importer_headquarters(self):
        if not self._peut_abandonner():
            return
        dialogue = DialogueImportHeadquarters(self, self.reglages)
        if not dialogue.exec():
            return
        url, espace, login, mdp = dialogue._identifiants()
        choix = dialogue.selection()
        self.reglages.update(hq_url=url, hq_espace=espace, hq_login=login)
        self.reglages.enregistrer()
        nom = (choix["variable"] or "questionnaire") + f"_v{choix['version']}.xlsx"
        chemin = QFileDialog.getSaveFileName(self, "Enregistrer le classeur récupéré",
                                             str(Path(self.document.dossier or Path.home()) / nom),
                                             "Classeurs Excel (*.xlsx)")[0]
        if not chemin:
            return
        if not chemin.lower().endswith(".xlsx"):
            chemin += ".xlsx"
        from ..modeles.envoi import identifiants_designer, importer_depuis_headquarters
        dossier = str(Path(chemin).parent)
        designer = identifiants_designer(self.reglages)
        envoi = self.pages["envoi"]          # sinon, ceux saisis sur la page Envoyer pendant cette session
        if not designer and envoi.url.text().strip() and envoi.login.text().strip() and envoi.mdp.text():
            designer = (envoi.url.text().strip(), envoi.login.text().strip(), envoi.mdp.text())
        self._progression = DialogueProgression(self, "questionnaire de Headquarters", ("Lecture des éléments…", None))
        self._fil_import = FilImport(lambda progression: importer_depuis_headquarters(
            url, espace, login, mdp, choix["id"], choix["version"], dossier, progression, designer))
        self._fil_import.avancement.connect(self._progression.avancer)
        self._fil_import.termine.connect(lambda projet, rapport: self._import_hq_termine(chemin, projet, rapport))
        self._fil_import.echec.connect(self._import_echoue)
        self._fil_import.start()
        self._progression.show()

    def _import_hq_termine(self, chemin, projet, rapport):
        self._fin_fil_import()
        self.stat("import_headquarters")
        self.document.charger_projet(projet)
        self.document.chemin = chemin
        self.document.rapport_import = rapport
        self._ecrire(chemin)
        self._apres_chargement()
        envoi = self.pages["envoi"]                 # questionnaire à recréer dans le Designer
        envoi.choisir_mode("nouveau")
        envoi.titre_q.setText(getattr(rapport, "titre_questionnaire", ""))
        if hasattr(envoi, "variable_q"):
            envoi.variable_q.setText(getattr(rapport, "variable_questionnaire", ""))
        self.afficher("questions")
        DialogueRapportImport(self, rapport).exec()

    def apercu(self):
        """Aperçu interactif (comme le Testeur du Designer) : page HTML autonome ouverte dans le navigateur."""
        import webbrowser
        from excel2suso.moteur.apercu import Apercu
        self.verifier()
        r = self.rapport
        if r.vide:
            self.notifier("Le questionnaire est vide : rien à prévisualiser.", erreur=True)
            return
        if not r.ok:
            self.montrer_problemes()
            self.notifier(f"Corrigez d'abord les {len(r.problemes)} problème(s) : l'aperçu part d'un questionnaire "
                          "valide.", erreur=True, duree=5000)
            return
        dossier = Path(tempfile.gettempdir()) / "excel2suso-apercu"
        try:
            dossier.mkdir(exist_ok=True)
            nom = "".join(c if c.isalnum() or c in " ._-" else "_" for c in Path(self.document.nom).stem) or "questionnaire"
            chemin = dossier / f"{nom}.html"
            from .. import i18n
            Apercu(r.projet_valide, titre=Path(self.document.nom).stem, langue=i18n.LANGUE).ecrire(chemin)
        except OSError as e:
            erreur(self, "Aperçu", f"Impossible d'écrire l'aperçu : {e}")
            return
        webbrowser.open(chemin.as_uri())
        self.stat("apercu")
        self.notifier("Aperçu ouvert dans le navigateur. Après une modification, cliquez de nouveau sur Aperçu (F5).",
                      duree=5000)

    def ouvrir_dans_excel(self):
        if (self.document.modifie or not self.document.chemin) and not self.enregistrer():
            return
        ouvrir_fichier(self.document.chemin)
        self.notifier("Modifiez le fichier dans Excel et enregistrez : il sera rechargé ici automatiquement.",
                      duree=5000)

    def telecharger_modele(self):
        boite = QMessageBox(self)
        boite.setWindowTitle("Modèle Excel")
        boite.setText("Quel modèle voulez-vous ?")
        boite.setInformativeText("Le modèle contient toutes les feuilles, les listes déroulantes et une notice.")
        b_exemple = boite.addButton("Avec un exemple rempli", QMessageBox.AcceptRole)
        b_vierge = boite.addButton("Vierge", QMessageBox.AcceptRole)
        boite.addButton("Annuler", QMessageBox.RejectRole)
        boite.exec()
        if boite.clickedButton() not in (b_exemple, b_vierge):
            return
        avec_exemple = boite.clickedButton() is b_exemple
        nom = "modele_questionnaire_exemple.xlsx" if avec_exemple else "modele_questionnaire.xlsx"
        chemin = QFileDialog.getSaveFileName(self, "Enregistrer le modèle", str(Path.home() / nom),
                                             "Classeurs Excel (*.xlsx)")[0]
        if not chemin:
            return
        try:
            Classeur.ecrire_modele(chemin, exemple=avec_exemple)
        except Exception as e:  # noqa: BLE001
            erreur(self, "Modèle", str(e))
            return
        self.stat("modele")
        suite = QMessageBox(self)
        suite.setWindowTitle("Modèle enregistré")
        suite.setText(f"Le modèle a été enregistré :\n{chemin}")
        b_excel = suite.addButton("Ouvrir dans Excel", QMessageBox.AcceptRole)
        b_ici = suite.addButton("Ouvrir ici", QMessageBox.AcceptRole)
        suite.addButton("Fermer", QMessageBox.RejectRole)
        suite.exec()
        if suite.clickedButton() is b_excel:
            ouvrir_fichier(chemin)
        elif suite.clickedButton() is b_ici:
            self.ouvrir(chemin)

    # --- fichier modifié dans Excel : rechargement au retour dans la fenêtre ---
    def _date_fichier(self):
        try:
            return os.path.getmtime(self.document.chemin) if self.document.chemin else None
        except OSError:
            return None

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            QTimer.singleShot(0, self._verifier_fichier_externe)

    def _verifier_fichier_externe(self):
        date = self._date_fichier()
        if not date or self._mtime is None or date <= self._mtime:
            return
        self._mtime = date
        nom = self.document.nom
        if self.document.modifie:
            boite = QMessageBox(self)
            boite.setWindowTitle("Fichier modifié")
            boite.setText(f"« {nom} » a été modifié en dehors d'excel2suso.")
            boite.setInformativeText("Recharger le fichier ? Vos modifications non enregistrées seront perdues.")
            b_oui = boite.addButton("Recharger", QMessageBox.AcceptRole)
            boite.addButton("Garder ma version", QMessageBox.RejectRole)
            boite.exec()
            if boite.clickedButton() is not b_oui:
                return
        chemin = self.document.chemin
        page = self.page_courante()
        if self._charger(lambda: self.document.ouvrir(chemin), chemin):
            self.afficher(page)
            self.notifier(f"« {nom} » rechargé (modifié dans Excel).")

    # --- glisser un fichier sur la fenêtre ---
    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if urls and urls[0].toLocalFile().lower().endswith((".xlsx", ".pdf")):
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            chemin = urls[0].toLocalFile()
            (self.importer_pdf if chemin.lower().endswith(".pdf") else self.ouvrir)(chemin)

    # ================================================================= divers
    # --- activité longue (envoi, compilation) : logo animé, puis notification si la fenêtre est en arrière-plan
    def activite_debut(self, texte):
        self.activite.definir("actif", texte)

    def activite_fin(self, ok, titre, message):
        self.activite.definir("ok" if ok else "err", message)
        self.notifications.envoyer(titre, message, erreur=not ok)

    def gestionnaire_langues(self):
        self.afficher("traductions")
        self.pages["traductions"].gestionnaire()

    def visite(self):
        from .demarrage import VisiteGuidee
        dialogue = VisiteGuidee(self)
        dialogue.exec()
        self.reglages["visite_vue"] = True
        self.reglages.enregistrer()
        if dialogue.exemple_demande:
            self.exemple()

    def proposer_visite(self):
        """Au tout premier lancement seulement."""
        if not self.reglages.get("visite_vue") and not self.reglages.get("last_file"):
            QTimer.singleShot(1400, self.visite)   # après l'écran de démarrage

    def basculer_association(self):
        from ..modeles import association
        try:
            if association.est_active():
                association.desactiver()
                self.notifier("« Ouvrir avec excel2suso » retiré du menu des fichiers Excel.")
            else:
                association.activer()
                self.notifier("Clic droit sur un fichier .xlsx → « Ouvrir avec excel2suso ».", duree=5000)
        except OSError as e:
            erreur(self, "Menu des fichiers Excel", f"Modification impossible : {e}")
        self.action_association.setChecked(association.est_active())

    def a_propos(self):
        from .demarrage import DialogueAPropos
        DialogueAPropos(self).exec()

    def aide_raccourcis(self):
        QMessageBox.information(self, "Raccourcis clavier", (
            "Ctrl+O  ouvrir    ·    Ctrl+S  enregistrer    ·    Ctrl+Shift+S  enregistrer sous\n"
            "Ctrl+Z / Ctrl+Y  annuler / rétablir\n"
            "Ctrl+1 … Ctrl+9  changer de page    ·    Ctrl+E  envoyer\n"
            "F5  aperçu interactif    ·    F8  problème suivant\n\n"
            "Page Questions :\n"
            "Ctrl+N  ajouter    ·    Ctrl+D  dupliquer    ·    Suppr  supprimer\n"
            "Alt+↑ / Alt+↓  déplacer    ·    Ctrl+F  rechercher    ·    glisser-déposer pour réordonner\n\n"
            "Saisie des expressions et des textes :\n"
            "Ctrl+Espace  noms existants    ·    ↑ / ↓  choisir    ·    Entrée ou Tab  insérer    ·    Échap  fermer\n\n"
            "Tableaux :\n"
            "Ctrl+V  coller depuis Excel    ·    Ctrl+C  copier    ·    Suppr  effacer    ·    Ctrl+Entrée  nouvelle ligne"))

    def closeEvent(self, event):
        if self.pages["envoi"].en_cours():
            boite = QMessageBox.question(self, "Envoi en cours", "Un envoi est en cours. Quitter quand même ?")
            if boite != QMessageBox.Yes:
                event.ignore()
                return
            self.pages["envoi"].annuler()
            self.pages["envoi"].fil.wait(5000)
        if not self._peut_abandonner():
            event.ignore()
            return
        self.reglages.enregistrer()
        event.accept()
