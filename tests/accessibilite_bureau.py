"""Accessibilité de l'application de bureau : sur chaque page et dans les dialogues principaux, chaque champ et
chaque bouton visibles ont un nom pour les lecteurs d'écran, et peuvent recevoir le focus au clavier.

    QT_QPA_PLATFORM=offscreen python tests/accessibilite_bureau.py
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QComboBox, QDialog, QLineEdit,  # noqa: E402
                               QPlainTextEdit, QTextEdit)

from excel2suso.interface import accessibilite  # noqa: E402
from excel2suso.interface.modeles import Reglages  # noqa: E402

REG = Path(tempfile.mkdtemp()) / "reglages.json"
Reglages.chemin = staticmethod(lambda: REG)
app = QApplication(sys.argv)
accessibilite.installer()
from excel2suso.interface.vues import import_pdf, kobo  # noqa: E402
from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402

ECARTS = []


def nom_visible(w):
    if w.accessibleName():
        return True
    if isinstance(w, QAbstractButton):
        return any(c.isalnum() for c in w.text())
    return False


def examiner(racine, ou):
    app.processEvents()
    from PySide6.QtWidgets import QWidget
    types = (QLineEdit, QComboBox, QPlainTextEdit, QTextEdit, QAbstractSpinBox, QAbstractButton)
    for w in [x for x in racine.findChildren(QWidget) if isinstance(x, types)]:
        if not w.isVisibleTo(racine) or (isinstance(w, QLineEdit) and isinstance(w.parentWidget(), (QComboBox, QAbstractSpinBox))):
            continue
        if w.objectName().startswith("qt_") or type(w).__name__ in ("QScrollBar",):
            continue
        quoi = f"{ou} : {type(w).__name__} « {getattr(w, 'text', lambda: '')() if isinstance(w, QAbstractButton) else w.placeholderText() if hasattr(w, 'placeholderText') else ''} »"
        if not nom_visible(w):
            ECARTS.append(quoi + " sans nom accessible")
        if w.focusPolicy() == Qt.NoFocus and not isinstance(w, QAbstractButton) and w.isEnabled():
            ECARTS.append(quoi + " inatteignable au clavier")


f = FenetrePrincipale()
f.resize(1440, 900)
f.show()
f.exemple()
for page in ("accueil", "questions", "categories", "macros", "tables", "images", "regles", "traductions", "envoi"):
    f.afficher(page)
    if page == "questions":
        q = f.pages["questions"]
        for i in (1, 6, 14):                                  # formulaires de types différents
            q.liste.setCurrentRow(i)
            examiner(f, f"page {page} (ligne {i})")
    else:
        examiner(f, f"page {page}")
for nom, d in (("import Designer", import_pdf.DialogueImportDesigner(f, f.reglages)),
               ("Headquarters", import_pdf.DialogueImportHeadquarters(f, f.reglages)),
               ("KoboToolbox (envoi)", kobo.DialogueKobo(f, f.reglages, "envoi", "Titre")),
               ("KoboToolbox (récupération)", kobo.DialogueKobo(f, f.reglages, "import"))):
    d.show()
    examiner(d, f"dialogue {nom}")
    d.close()

for e in sorted(set(ECARTS)):
    print("ÉCART", e)
if ECARTS:
    sys.exit(f"{len(set(ECARTS))} écart(s) d'accessibilité")
print("OK : accessibilité de l'application de bureau (noms accessibles, focus clavier)")
