"""Passage complet de l'application de bureau : chaque entrée de menu et chaque bouton de chaque page est actionné,
chaque fenêtre qui s'ouvre est annulée, et aucune erreur Python ne doit apparaître. Classeur d'exemple chargé,
interface en français puis en anglais. Aucun réseau (champs de connexion vides), trousseau et réglages isolés.

    python tests/bureau_tout_test.py [--langue en]
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["EXCEL2SUSO_STATISTIQUES"] = "non"
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import keyring  # noqa: E402
from keyring.backend import KeyringBackend  # noqa: E402


class TrousseauMemoire(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.d = {}

    def get_password(self, service, nom):
        return self.d.get((service, nom))

    def set_password(self, service, nom, mdp):
        self.d[(service, nom)] = mdp

    def delete_password(self, service, nom):
        self.d.pop((service, nom), None)


keyring.set_keyring(TrousseauMemoire())

from PySide6.QtCore import QThread, QTimer  # noqa: E402
from PySide6.QtGui import QAction, QDesktopServices  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QFileDialog, QInputDialog, QMenu,  # noqa: E402
                               QMessageBox)

from excel2suso.interface.modeles import Reglages  # noqa: E402

LANGUE = sys.argv[sys.argv.index("--langue") + 1] if "--langue" in sys.argv else "fr"
ERREURS = []
_crochet = sys.excepthook


def crochet(type_, valeur, trace):
    ERREURS.append((CONTEXTE[0], f"{type_.__name__}: {valeur}"))
    _crochet(type_, valeur, trace)


sys.excepthook = crochet
CONTEXTE = ["démarrage"]

# --- toute fenêtre est annulée, aucun fichier choisi, aucun lien ouvert
OUVERTES = []


def annuler(self, *a, **k):
    OUVERTES.append(type(self).__name__)
    return 0


QDialog.exec = annuler
QMessageBox.exec = lambda self, *a, **k: QMessageBox.Cancel
for nom in ("question", "warning", "information", "critical"):
    setattr(QMessageBox, nom, staticmethod(lambda *a, **k: QMessageBox.Cancel))
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
QMenu.exec = lambda self, *a, **k: None
QDesktopServices.openUrl = staticmethod(lambda *a, **k: True)

# --- aucun réseau : champs de connexion vides, rien ne doit partir
import requests  # noqa: E402


def sans_reseau(self, methode, url, *a, **k):
    ERREURS.append((CONTEXTE[0], f"requête réseau inattendue : {methode} {url}"))
    raise requests.ConnectionError("réseau coupé pour le test")


requests.Session.request = sans_reseau

REGLAGES = Path(tempfile.mkdtemp()) / "reglages.json"
Reglages.chemin = staticmethod(lambda: REGLAGES)
REGLAGES.write_text('{"statistiques": false, "visite_vue": true, "langue_interface": "%s"}' % LANGUE, encoding="utf-8")
app = QApplication(sys.argv)
from excel2suso.interface import i18n  # noqa: E402
i18n.installer(LANGUE)
from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402


def attendre(ms=150):
    fin = QTimer()
    fin.setSingleShot(True)
    fin.start(ms)
    while fin.isActive():
        app.processEvents()
    # tâches de fond lancées par l'action : attendues (60 s au plus)
    for _ in range(600):
        if not [t for t in f.findChildren(QThread) if t.isRunning()]:
            break
        app.processEvents()
        QThread.msleep(100)


f = FenetrePrincipale()
f.show()
dossier = Path(tempfile.mkdtemp())


def recharger():
    f._peut_abandonner = lambda: True
    f.exemple()
    f.document.chemin = str(dossier / "enquete.xlsx")
    f._ecrire(f.document.chemin)
    f.verifier()


recharger()
attendre()
NE_PAS = ("quitter", "quit", "fermer la fenêtre", "close window")
actions = vues = boutons = 0
for action in [a for a in f.findChildren(QAction) if a.text().strip() and not a.menu()]:
    texte = action.text().replace("&", "").strip()
    if any(m in texte.lower() for m in NE_PAS):
        continue
    CONTEXTE[0] = f"menu « {texte} »"
    action.trigger()
    attendre()
    actions += 1
    if not f.isVisible():
        f.show()
    recharger()

for nom_page in list(f.pages):
    CONTEXTE[0] = f"page {nom_page}"
    f.afficher(nom_page)
    attendre()
    vues += 1
    page = f.pages[nom_page]
    for b in [b for b in page.findChildren(QAbstractButton) if b.isVisible() and b.isEnabled()]:
        try:
            libelle = (b.text() or b.toolTip() or b.accessibleName() or type(b).__name__).replace("&", "").strip()
        except RuntimeError:            # bouton détruit par une action précédente (liste reconstruite)
            continue
        if any(m in libelle.lower() for m in NE_PAS):
            continue
        CONTEXTE[0] = f"page {nom_page}, bouton « {libelle} »"
        b.click()
        attendre()
        boutons += 1
    recharger()

if ERREURS:
    for ou, e in ERREURS:
        print("ERREUR", ou, "—", e)
    sys.exit(f"{len(ERREURS)} erreur(s)")
print(f"OK : application de bureau ({LANGUE}) — {actions} entrées de menu, {vues} pages, {boutons} boutons, "
      f"{len(OUVERTES)} fenêtres annulées, aucune erreur")
