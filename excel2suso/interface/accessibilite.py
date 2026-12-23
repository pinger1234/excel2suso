"""Accessibilité de l'application de bureau : chaque champ et chaque bouton a un nom lisible par les lecteurs d'écran.

À l'affichage de chaque widget :
- un champ d'un formulaire (QFormLayout) reçoit le texte de son étiquette, qui devient aussi son « compagnon » (Alt+lettre) ;
- un bouton sans texte, ou réduit à un symbole, reçoit son info-bulle ;
- un champ sans étiquette reçoit son texte indicatif (placeholder).
Les noms déjà donnés dans le code ne sont pas remplacés."""
import re


def _nettoyer(texte):
    t = re.sub(r"<[^>]+>", " ", texte or "").replace("&", "")
    return " ".join(t.split()).rstrip(" :")


def _etiquette_du_champ(lay, w, QFormLayout):
    """Étiquette du champ dans un formulaire (QFormLayout), même imbriqué, même si le champ est dans une ligne
    composée (champ + bouton)."""
    pile = [lay] if lay is not None else []
    while pile:
        l = pile.pop()
        if isinstance(l, QFormLayout):
            e = l.labelForField(w)
            if e is not None:
                return e
            for r in range(l.rowCount()):                       # champ dans une ligne composée
                item = l.itemAt(r, QFormLayout.FieldRole)
                if item is not None and item.layout() is not None and item.layout().indexOf(w) >= 0:
                    libelle = l.itemAt(r, QFormLayout.LabelRole)
                    return libelle.widget() if libelle is not None else None
        for i in range(l.count()):
            sous = l.itemAt(i).layout()
            if sous is not None:
                pile.append(sous)
    return None


def nommer(w):
    from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QFormLayout, QLabel, QLineEdit,
                                   QPlainTextEdit, QTextEdit)
    if w.accessibleName():
        return
    champ = isinstance(w, (QLineEdit, QComboBox, QPlainTextEdit, QTextEdit, QAbstractSpinBox))
    parent = w.parentWidget()
    if champ and parent is not None:
        etiquette = _etiquette_du_champ(parent.layout(), w, QFormLayout)
        if isinstance(etiquette, QLabel) and _nettoyer(etiquette.text()):
            w.setAccessibleName(_nettoyer(etiquette.text()))
            etiquette.setBuddy(w)
            return
    if isinstance(w, QAbstractButton):
        texte = _nettoyer(w.text())
        if (not texte or not re.search(r"\w{2}", texte)) and w.toolTip():
            w.setAccessibleName(_nettoyer(w.toolTip()))
        return
    if isinstance(w, (QLineEdit, QPlainTextEdit, QTextEdit)) and w.placeholderText():
        w.setAccessibleName(_nettoyer(w.placeholderText()))
    elif champ and w.toolTip():
        w.setAccessibleName(_nettoyer(w.toolTip()))


def installer():
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QApplication, QWidget

    class Filtre(QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Polish and isinstance(obj, QWidget):
                try:
                    nommer(obj)
                except RuntimeError:
                    pass
            return False

    app = QApplication.instance()
    app._filtre_accessibilite = Filtre(app)
    app.installEventFilter(app._filtre_accessibilite)
