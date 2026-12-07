"""Application de bureau : éditeur de questionnaire et envoi vers le Designer.

    interface.modeles   logique sans affichage (document, annuler/rétablir, tableaux, vérification, envoi)
    interface.vues      fenêtres PySide6 (Qt)
"""

import os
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

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(TITRE_APP)
    app.setApplicationDisplayName(TITRE_APP)
    app.setStyle("Fusion")
    icone = Path(__file__).resolve().parent / "ressources" / "icone.png"
    if icone.exists():
        app.setWindowIcon(QIcon(str(icone)))
    police = QFont("Segoe UI" if sys.platform.startswith("win") else "Inter")
    police.setStyleHint(QFont.SansSerif)
    police.setPointSize(10)
    # symboles de l'interface : polices embarquées, les mêmes que l'application web (aspect identique partout)
    from .vues.theme import charger_polices_icones
    police.setFamilies(charger_polices_icones() + police.families())
    app.setFont(police)

    # écran de démarrage pendant le chargement (EXCEL2SUSO_SANS_DEMARRAGE=1 pour s'en passer)
    demarrage = None
    if not os.environ.get("EXCEL2SUSO_SANS_DEMARRAGE"):
        from .vues.demarrage import EcranDemarrage
        demarrage = EcranDemarrage()
        demarrage.montrer()
        demarrage.avancer("Chargement de l'interface…", 15)
    from .vues.fenetre import FenetrePrincipale
    fichier = next((a for a in sys.argv[1:] if a.lower().endswith(".xlsx")), None)
    if demarrage:
        from .modeles import Reglages
        a_ouvrir = fichier or Reglages.charger().get("last_file")
        demarrage.avancer(f"Ouverture de {Path(a_ouvrir).name}…" if a_ouvrir and Path(a_ouvrir).exists()
                          else "Préparation de l'espace de travail…", 55)
    fenetre = FenetrePrincipale()
    if fichier:
        fenetre.ouvrir(fichier)
    if demarrage:
        demarrage.terminer(fenetre)
    else:
        fenetre.show()
    if not fichier:
        fenetre.proposer_visite()
    return app.exec()
