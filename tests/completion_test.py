#!/usr/bin/env python3
"""Autocomplétion des noms existants pendant la saisie.

    python tests/completion_test.py                 logique (mêmes cas que tests/completion_test.mjs)
    python tests/completion_test.py --interface     en plus, l'application de bureau hors écran (PySide6) :
                                                    frappe au clavier, liste, insertion, page Macros
"""
import json
import os
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
for flux in (sys.stdout, sys.stderr):                   # console Windows (cp1252) : ↑ ↓ et accents
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")

from excel2suso.interface.modeles import completion as C  # noqa: E402

D = json.loads((RACINE / "tests" / "completion_cas.json").read_text(encoding="utf-8"))
total = echecs = 0


def verifier(nom, condition, detail=""):
    global total, echecs
    total += 1
    if condition:
        print("  ok  " + nom)
    else:
        echecs += 1
        print("ÉCHEC " + nom + (f"\n      {detail}" if detail else ""))


# ======================================================================= logique
verifier("champs, colonnes et types référençables", C.CHAMPS == D["champs"] and C.COLONNES == D["colonnes"]
         and list(C.TYPES_REFERENCABLES) == D["types_referencables"])
elements = C.elements(D["questions"], D["macros"], D["tables"], D["libelles"])
verifier("noms proposables (ordre, doublons, détails)", elements == D["elements"], elements)
for cas in D["cas"]:
    p = C.propositions(cas["texte"], cas["curseur"], cas["mode"], D["elements"], cas["force"])
    a = cas["attendu"]
    if a is None:
        verifier(cas["nom"], p is None, p)
        continue
    obtenu = None if p is None else {k: p[k] for k in ("debut", "fin", "prefixe", "genre", "avant", "apres")}
    if obtenu is not None:
        obtenu["noms"] = [e["nom"] for e in p["liste"]]
    attendu = {k: v for k, v in a.items() if k not in ("choix", "resultat")}
    verifier(cas["nom"], obtenu == attendu and C.completer(cas["texte"], p, a["choix"]) == a["resultat"],
             f"obtenu {obtenu}")

# document : noms tirés de l'exemple (questions, rosters, variables, macros), sans sections ni textes statiques
from excel2suso.interface.modeles.document import Document  # noqa: E402
doc = Document()
doc.exemple(tempfile.mkdtemp())
noms = {e["nom"]: e for e in doc.elements_completion()}
types = {r.get("variable"): r.get("type") for r in doc.questions.lignes if r.get("variable")}
verifier("exemple : questions, rosters et variables proposés",
         all(v in noms for v, t in types.items() if t in C.TYPES_REFERENCABLES)
         and not any(v in noms for v, t in types.items() if t in ("section", "sous_section", "texte_statique")))
verifier("exemple : macros proposées", all(m["nom"] in noms for m in doc.macros.lignes if m.get("nom")))

# ======================================================================= application de bureau
if "--interface" in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit, QWidget, QVBoxLayout

    app = QApplication.instance() or QApplication(sys.argv)
    from excel2suso.interface.modeles import Reglages
    REGLAGES = Path(tempfile.mkdtemp()) / "reglages.json"
    Reglages.chemin = staticmethod(lambda: REGLAGES)            # réglages vierges
    from excel2suso.interface.vues.completion import Completion

    def attendre(ms=30):
        QTest.qWait(ms)

    # --- champs isolés
    fenetre = QWidget()
    lay = QVBoxLayout(fenetre)
    ligne, zone = QLineEdit(), QPlainTextEdit()
    lay.addWidget(ligne)
    lay.addWidget(zone)
    fenetre.resize(500, 300)
    fenetre.show()
    fenetre.activateWindow()
    QTest.qWaitForWindowExposed(fenetre)
    insertions = []
    c1 = Completion(ligne, "expression", lambda: D["elements"])
    c1.insere.connect(lambda: insertions.append(ligne.text()))
    c2 = Completion(zone, "texte", lambda: D["elements"])

    ligne.setFocus()
    QTest.keyClicks(ligne, "x && ag")
    attendre()
    verifier("bureau : la liste s'ouvre à la frappe", c1.ouverte() and c1.noms() == ["age", "age_mois", "agences"],
             c1.noms())
    QTest.keyClick(ligne, Qt.Key_Down)
    verifier("bureau : ↓ choisit le nom suivant", c1.nom_choisi() == "age_mois", c1.nom_choisi())
    QTest.keyClick(ligne, Qt.Key_Tab)
    attendre()
    verifier("bureau : Tab insère le nom choisi et ferme la liste",
             ligne.text() == "x && age_mois" and not c1.ouverte() and ligne.cursorPosition() == 13, ligne.text())
    verifier("bureau : l'insertion est signalée (enregistrement du champ)", insertions == ["x && age_mois"], insertions)
    verifier("bureau : le champ garde le clavier", ligne.hasFocus())

    QTest.keyClicks(ligne, " && $")
    attendre()
    verifier("bureau : $ propose les macros", c1.noms() == ["adulte", "age_valide"], c1.noms())
    QTest.keyClick(ligne, Qt.Key_Escape)
    verifier("bureau : Échap ferme la liste", not c1.ouverte() and ligne.text().endswith("$"))

    ligne.clear()
    QTest.keyClick(ligne, Qt.Key_Space, Qt.ControlModifier)
    attendre()
    verifier("bureau : Ctrl+Espace ouvre la liste complète", c1.ouverte() and len(c1.noms()) == 10, c1.noms())
    QTest.keyClick(ligne, Qt.Key_Up)
    QTest.keyClick(ligne, Qt.Key_Return)
    verifier("bureau : ↑ revient au dernier nom, Entrée l'insère", ligne.text() == "agences", ligne.text())

    ligne.setText("nom_chef == ")
    ligne.setCursorPosition(len(ligne.text()))
    QTest.keyClicks(ligne, '"ag')
    attendre()
    verifier("bureau : rien dans une chaîne", not c1.ouverte())

    zone.setFocus()
    QTest.keyClicks(zone, "Au moins 50 %")
    attendre()
    verifier("bureau : pas de liste après un pourcentage", not c2.ouverte())
    zone.clear()
    QTest.keyClicks(zone, "Bonjour %pr")
    attendre()
    verifier("bureau : % propose les substitutions", c2.ouverte() and c2.noms() == ["Prenom"], c2.noms())
    QTest.keyClick(zone, Qt.Key_Return)
    verifier("bureau : Entrée insère %Prenom% sans saut de ligne",
             zone.toPlainText() == "Bonjour %Prenom%" and zone.textCursor().position() == 16, zone.toPlainText())
    QTest.keyClicks(zone, " a %ag")
    attendre()
    item = c2.liste.item(1)
    QTest.mouseClick(c2.liste.viewport(), Qt.LeftButton, pos=c2.liste.visualItemRect(item).center())
    verifier("bureau : un clic sur un nom l'insère", zone.toPlainText() == "Bonjour %Prenom% a %age_mois%",
             zone.toPlainText())
    zone.setPlainText("")
    zone.insertPlainText("😀 é %Pr")    # un émoji (deux unités dans Qt) et un accent avant le curseur
    QTest.keyClicks(zone, "e")
    attendre()
    ouverte = c2.ouverte() and c2.noms() == ["Prenom"]
    QTest.keyClick(zone, Qt.Key_Return)
    attendu = "😀 é %Prenom%"
    verifier("bureau : positions justes après un émoji et un accent",
             ouverte and zone.toPlainText() == attendu
             and zone.textCursor().position() == len(attendu.encode("utf-16-le")) // 2, zone.toPlainText())
    fenetre.close()

    # --- dans l'application : formulaire des questions et page Macros
    from excel2suso.interface.vues.theme import police_application
    app.setFont(police_application())
    from excel2suso.interface.vues.fenetre import FenetrePrincipale
    f = FenetrePrincipale()
    f.resize(1280, 800)
    f.show()
    f.activateWindow()
    QTest.qWaitForWindowExposed(f)
    f.exemple()
    f.problemes.hide()
    attendre(200)
    pq = f.pages["questions"]
    lignes = f.document.questions.lignes
    i = next(k for k, r in enumerate(lignes) if r.get("variable") == "age")
    pq.aller_a(i)
    attendre(100)
    champ = pq.formulaire.champs["condition"]
    w = champ.widget
    pq.formulaire.ensureWidgetVisible(w, 50, 200)       # on tape dans un champ visible
    attendre(100)
    w.setFocus()
    w.setText("")
    QTest.keyClicks(w, "nb_")
    attendre(700)                                       # la vérification automatique est passée (350 ms)
    from PySide6.QtCore import QPoint
    haut = w.mapToGlobal(QPoint(0, 0)).y()
    y, h = champ.completion.liste.y(), champ.completion.liste.height()
    milieu = haut + w.height() // 2
    dessous = milieu <= y <= haut + w.height() + 30
    dessus = haut - 30 <= y + h <= milieu                 # au-dessus quand la place manque en bas de l'écran
    verifier("application : après la vérification automatique, la liste reste ouverte contre son champ",
             champ.completion.ouverte() and (dessous or dessus), (champ.completion.ouverte(), haut, w.height(), y, h))
    proposes = champ.completion.noms()
    verifier("application : la condition propose les noms du questionnaire",
             champ.completion.ouverte() and proposes and all(n.lower().startswith("nb_") or "nb_" in n.lower()
                                                             for n in proposes), proposes)
    choisi = champ.completion.nom_choisi()
    QTest.keyClick(w, Qt.Key_Tab)
    attendre()
    verifier("application : le nom inséré est enregistré dans le document",
             lignes[i].get("condition") == choisi, (lignes[i].get("condition"), choisi))

    f.afficher("macros")
    attendre(100)
    pm = f.pages["macros"]
    if not pm.tableau.nb_lignes():
        pm.ajouter_ligne()
    j = pm.tableau.colonnes().index("contenu")
    index = pm.modele_qt.index(0, j)
    pm.vue.setCurrentIndex(index)
    pm.vue.edit(index)
    attendre(100)
    editeur = pm.vue.indexWidget(index) or next((e for e in pm.vue.viewport().findChildren(QLineEdit)
                                                 if e.isVisible()), None)
    verifier("macros : éditeur de cellule ouvert", editeur is not None)
    if editeur is not None:
        editeur.setText("")
        QTest.keyClicks(editeur, "ag")
        attendre()
        cm = editeur.findChild(Completion)
        verifier("macros : la cellule « contenu » propose les variables",
                 cm is not None and cm.ouverte() and "age" in cm.noms(), cm and cm.noms())
        QTest.keyClick(editeur, Qt.Key_Return)          # 1re Entrée : insertion, l'éditeur reste ouvert
        attendre()
        verifier("macros : Entrée insère sans quitter la cellule", editeur.isVisible() and editeur.text() == "age",
                 editeur.text())
        QTest.keyClick(editeur, Qt.Key_Return)          # 2e Entrée : validation de la cellule
        attendre(100)
        verifier("macros : la cellule est enregistrée", pm.tableau.valeur(0, j) == "age", pm.tableau.valeur(0, j))
    f.document.modifie = False
    f.close()

print(f"\n{total - echecs}/{total} vérifications passées.")
sys.exit(1 if echecs else 0)
