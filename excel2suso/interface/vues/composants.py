"""Petits éléments réutilisables : cartes, puces d'état, notifications, boîtes de dialogue."""

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import (QFrame, QSizePolicy, QGraphicsOpacityEffect, QHBoxLayout, QInputDialog, QLabel, QMessageBox,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)


def bouton(texte, principal=False, nom=None, info=None, rappel=None):
    b = QPushButton(texte)
    b.setCursor(Qt.PointingHandCursor)
    if principal:
        b.setObjectName("principal")
    elif nom:
        b.setObjectName(nom)
    if info:
        b.setToolTip(info)
    if rappel:
        b.clicked.connect(rappel)
    return b


def bouton_plat(texte, info=None, rappel=None):
    b = QToolButton()
    b.setText(texte)
    b.setObjectName("plat")
    b.setCursor(Qt.PointingHandCursor)
    b.setAutoRaise(True)
    if info:
        b.setToolTip(info)
    if rappel:
        b.clicked.connect(rappel)
    return b


def etiquette(texte, nom=None, retour_ligne=False):
    l = QLabel(texte)
    if nom:
        l.setObjectName(nom)
    l.setWordWrap(retour_ligne)
    return l


class Carte(QFrame):
    """Cadre arrondi avec un titre optionnel ; .corps est le QVBoxLayout du contenu."""

    def __init__(self, titre=None, aide=None, parent=None):
        super().__init__(parent)
        self.setObjectName("carte")
        self.corps = QVBoxLayout(self)
        self.corps.setContentsMargins(18, 16, 18, 16)
        self.corps.setSpacing(10)
        if titre:
            self.corps.addWidget(etiquette(titre, "titreCarte"))
        if aide:
            self.corps.addWidget(etiquette(aide, "aide", True))


class CarteCliquable(QFrame):
    """Carte entière cliquable (page d'accueil, choix du mode d'envoi)."""
    clique = Signal()

    def __init__(self, symbole, titre, description, nom="carte", parent=None):
        super().__init__(parent)
        self.setObjectName(nom)
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)
        ic = QLabel(symbole)
        ic.setFixedWidth(34)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("font-size: 20pt;")
        lay.addWidget(ic)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        textes.addWidget(etiquette(titre, "titreCarte"))
        self.description = etiquette(description, "aide", True)
        textes.addWidget(self.description)
        lay.addLayout(textes, 1)

    def definir_actif(self, actif):
        self.setProperty("actif", "true" if actif else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clique.emit()
        super().mouseReleaseEvent(event)


class Puce(QLabel):
    """Pastille d'état : "ok", "err" ou "neutre" ; émet clique quand on clique dessus."""
    clique = Signal()

    def __init__(self, *args):
        super().__init__(*args)
        # Taille ajustée au texte : sans cela, la pastille s'étire sur toute la hauteur de la ligne
        # (rectangle au lieu d'une pilule) et le texte en gras déborde à droite.
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAlignment(Qt.AlignCenter)
        self.setObjectName("puceNeutre")

    def _ajuster(self):
        police = QFont(self.font())
        police.setBold(True)
        mesure = QFontMetrics(police)
        largeur = mesure.horizontalAdvance(self.text()) + 2 * 12 + 4
        hauteur = mesure.height() + 2 * 4
        self.setFixedSize(largeur, hauteur)
        self.setStyleSheet(f"border-radius: {hauteur // 2}px;")

    def mousePressEvent(self, event):
        self.clique.emit()
        super().mousePressEvent(event)

    def definir(self, texte, etat="neutre"):
        self.setText(texte)
        self.setObjectName({"ok": "puceOk", "err": "puceErr"}.get(etat, "puceNeutre"))
        self.style().unpolish(self)
        self.style().polish(self)
        self._ajuster()


class Toast(QLabel):
    """Notification brève en bas de la fenêtre, qui disparaît d'elle-même."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setWordWrap(True)
        self.setMaximumWidth(460)
        self.hide()
        self._effet = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effet)
        self._animation = QPropertyAnimation(self._effet, b"opacity", self)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)
        self._animation.finished.connect(self._fin_animation)
        self._sortie = False
        self._minuterie = QTimer(self)
        self._minuterie.setSingleShot(True)
        self._minuterie.timeout.connect(self._disparaitre)

    def montrer(self, texte, erreur=False, duree=3200):
        self.setObjectName("toastErr" if erreur else "toast")
        self.style().unpolish(self)
        self.style().polish(self)
        self.setText(texte)
        self.adjustSize()
        self._placer()
        self.raise_()
        self.show()
        self._animation.stop()
        self._sortie = False
        self._animation.setDuration(180)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.start()
        self._minuterie.start(duree)

    def _placer(self):
        p = self.parentWidget()
        if p:
            self.move((p.width() - self.width()) // 2, p.height() - self.height() - 28)

    def _disparaitre(self):
        self._animation.stop()
        self._animation.setDuration(400)
        self._animation.setStartValue(1.0)
        self._animation.setEndValue(0.0)
        self._sortie = True
        self._animation.start()

    def _fin_animation(self):
        if self._sortie:
            self.hide()


class EtatVide(QWidget):
    """Message centré quand une page n'a pas encore de contenu."""

    def __init__(self, symbole, titre, texte, bouton_texte=None, rappel=None, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.addStretch(1)
        from .demarrage import image_logo
        marque = image_logo(64)
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        attenue = QGraphicsOpacityEffect(marque)
        attenue.setOpacity(0.22)                  # logo grisé : la page attend son contenu
        marque.setGraphicsEffect(attenue)
        ligne_logo = QHBoxLayout()
        ligne_logo.addStretch(1)
        ligne_logo.addWidget(marque)
        ligne_logo.addStretch(1)
        lay.addLayout(ligne_logo)
        lay.addSpacing(6)
        for w in (etiquette(f"{symbole}   {titre}", "titreCarte"), etiquette(texte, "aide", True)):
            w.setAlignment(Qt.AlignCenter)
            lay.addWidget(w)
        if bouton_texte:
            ligne = QHBoxLayout()
            ligne.addStretch(1)
            ligne.addWidget(bouton(bouton_texte, principal=True, rappel=rappel))
            ligne.addStretch(1)
            lay.addSpacing(8)
            lay.addLayout(ligne)
        lay.addStretch(2)


# --------------------------------------------------------------- dialogues
def demander_texte(parent, titre, question, valeur=""):
    texte, ok = QInputDialog.getText(parent, titre, question, text=valeur)
    return texte.strip() if ok else None


def confirmer(parent, titre, question, oui="Continuer", danger=False):
    boite = QMessageBox(parent)
    boite.setWindowTitle(titre)
    boite.setText(question)
    boite.setIcon(QMessageBox.Warning if danger else QMessageBox.Question)
    b_oui = boite.addButton(oui, QMessageBox.AcceptRole)
    boite.addButton("Annuler", QMessageBox.RejectRole)
    boite.exec()
    return boite.clickedButton() is b_oui


def demander_enregistrement(parent, nom):
    """-> "enregistrer", "abandonner" ou None (annuler)."""
    boite = QMessageBox(parent)
    boite.setWindowTitle("Modifications non enregistrées")
    boite.setText(f"Enregistrer les modifications de « {nom} » ?")
    boite.setInformativeText("Sinon, elles seront perdues.")
    boite.setIcon(QMessageBox.Question)
    b_enr = boite.addButton("Enregistrer", QMessageBox.AcceptRole)
    b_aban = boite.addButton("Ne pas enregistrer", QMessageBox.DestructiveRole)
    boite.addButton("Annuler", QMessageBox.RejectRole)
    boite.setDefaultButton(b_enr)
    boite.exec()
    return {b_enr: "enregistrer", b_aban: "abandonner"}.get(boite.clickedButton())


def erreur(parent, titre, texte):
    QMessageBox.critical(parent, titre, texte)


def raccourci(parent, touches, action, contexte=Qt.WindowShortcut):
    """Raccourci clavier (touches : texte « Ctrl+S » ou QKeySequence.StandardKey)."""
    from PySide6.QtGui import QKeySequence, QShortcut
    r = QShortcut(QKeySequence(touches), parent)
    r.setContext(contexte)
    r.activated.connect(action)
    return r
