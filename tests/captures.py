#!/usr/bin/env python3
"""Captures d'écran réelles de l'application, pour la fiche du Microsoft Store et le guide.

    python tests/captures.py [dossier_de_sortie]        (défaut : store/captures)

Lance la vraie application (PySide6) sans afficher de fenêtre (plate-forme Qt « offscreen »), charge l'exemple,
parcourt les pages et enregistre chaque écran en PNG 1920 × 1080 (taille acceptée par le Store).
Aucune connexion au Designer n'est faite.
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from excel2suso.interface.modeles import Reglages  # noqa: E402
from excel2suso.moteur.compilation import ElementConcerne, MessageCompilation, ResultatCompilation  # noqa: E402

SORTIE = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "store" / "captures")
SORTIE.mkdir(parents=True, exist_ok=True)
REGLAGES = Path(tempfile.mkdtemp()) / "reglages.json"
Reglages.chemin = staticmethod(lambda: REGLAGES)          # réglages vierges, sans toucher à ceux de l'utilisateur

app = QApplication(sys.argv)
app.setStyle("Fusion")
police = QFont("Segoe UI" if sys.platform.startswith("win") else "Inter")
police.setStyleHint(QFont.SansSerif)
police.setPointSize(10)
app.setFont(police)

from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402

LARGEUR, HAUTEUR = 1920, 1080
ECHELLE = float(os.environ.get("QT_SCALE_FACTOR", "1"))   # 1.25 : texte plus lisible dans la fiche du Store
f = FenetrePrincipale()
f.resize(round(LARGEUR / ECHELLE), round(HAUTEUR / ECHELLE))
f.show()


def attendre(ms=400):
    fin = QTimer()
    fin.setSingleShot(True)
    fin.start(ms)
    while fin.isActive():
        app.processEvents()


def capturer(nom):
    f.toast.hide()
    attendre()
    image = f.grab()
    if image.width() != LARGEUR:      # écran à haute densité : on revient à 1920 × 1080
        image = image.scaled(LARGEUR, HAUTEUR)
    chemin = SORTIE / f"{nom}.png"
    image.save(str(chemin))
    print("capture :", chemin)


def ligne(variable):
    return next(i for i, r in enumerate(f.document.questions.lignes) if r.get("variable") == variable)


# 1. accueil
f.afficher("accueil")
capturer("01_accueil")

# 2. page Questions sur l'exemple, une question de roster sélectionnée
f.exemple()
f.problemes.hide()
f.pages["questions"].aller_a(ligne("age") if any(r.get("variable") == "age" for r in f.document.questions.lignes)
                             else 5)
capturer("02_questions")

# 3. listes de catégories avec cascade
f.afficher("categories")
capturer("03_categories")

# 4. traductions
f.afficher("traductions")
capturer("04_traductions")

# 5. vérification : une erreur d'expression signalée avant l'envoi
questions = f.document.questions.lignes
k = next((i for i, r in enumerate(questions) if r.get("condition")), None)
ancienne = None
if k is not None:
    ancienne = questions[k]["condition"]
    questions[k]["condition"] = ancienne.replace(ancienne.split()[0], ancienne.split()[0] + "x", 1)
    f.verifier()
    f.montrer_problemes()
    f.pages["questions"].aller_a(k)
    capturer("05_verification")
    questions[k]["condition"] = ancienne
    f.verifier()
f.problemes.hide()

# 6. page Envoyer, prête pour un nouveau questionnaire
f.afficher("envoi")
pe = f.pages["envoi"]
pe.url.setText("https://designer.mysurvey.solutions")
pe.login.setText("mon.compte@exemple.org")
pe.choisir_mode("nouveau")
if hasattr(pe, "titre_q"):
    pe.titre_q.setText("Enquête ménages 2027")
capturer("06_envoi")

# 7. erreur de compilation du Designer rattachée à sa ligne (résultat simulé, sans connexion)
cible = questions[ligne("age")] if any(r.get("variable") == "age" for r in questions) else questions[5]
resultat = ResultatCompilation(erreurs=[MessageCompilation(
    code="WB0017", gravite="erreur",
    message="La substitution fait référence à une question ou une variable inexistante.",
    elements=[ElementConcerne(genre="Question", titre=cible.get("texte", ""), variable=cible.get("variable", ""),
                              feuille="questions", ligne=questions.index(cible) + 2)])])
f.afficher("questions")
f.afficher_compilation(resultat)
f.pages["questions"].aller_a(questions.index(cible))
capturer("07_compilation")
f.compilation = []
f.problemes.hide()

# 8. thème sombre
f.appliquer_theme("sombre")
f.afficher("questions")
capturer("08_theme_sombre")
f.appliquer_theme("clair")

print(f"{len(list(SORTIE.glob('*.png')))} captures dans {SORTIE}")
