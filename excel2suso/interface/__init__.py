"""Application de bureau : éditeur de questionnaire et envoi vers le Designer.

    interface.modeles   logique sans affichage (document, annuler/rétablir, tableaux, vérification, envoi)
    interface.vues      fenêtres PySide6 (Qt)
"""

import sys
from pathlib import Path

MESSAGE_PYSIDE = """L'interface graphique a besoin de PySide6 (Qt pour Python).

Installez-le une fois avec :
    pip install PySide6

(ou : python -m pip install PySide6)

La ligne de commande excel2suso.py fonctionne sans PySide6."""


def main():
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFont, QIcon
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(MESSAGE_PYSIDE, file=sys.stderr)
        try:  # message visible même lancé par double-clic
            import tkinter
            import tkinter.messagebox
            racine = tkinter.Tk()
            racine.withdraw()
            tkinter.messagebox.showerror("PySide6 manquant", MESSAGE_PYSIDE)
        except Exception:  # noqa: BLE001
            pass
        return 1

    from .modeles.champs import TITRE_APP
    from .vues.fenetre import FenetrePrincipale

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(TITRE_APP)
    app.setStyle("Fusion")
    icone = Path(__file__).resolve().parent / "ressources" / "icone.png"
    if icone.exists():
        app.setWindowIcon(QIcon(str(icone)))
    police = QFont("Segoe UI" if sys.platform.startswith("win") else "Inter")
    police.setStyleHint(QFont.SansSerif)
    police.setPointSize(10)
    app.setFont(police)
    fenetre = FenetrePrincipale()
    fichier = next((a for a in sys.argv[1:] if a.lower().endswith(".xlsx")), None)
    if fichier:
        fenetre.ouvrir(fichier)
    fenetre.show()
    return app.exec()
