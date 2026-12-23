#!/usr/bin/env python3
"""Captures d'écran réelles de l'application pour le guide d'utilisation (docs/Guide excel2suso.docx).

    python tests/captures_guide.py [dossier_de_sortie]        (défaut : docs/captures)

Lance la vraie application (PySide6) sans afficher de fenêtre (plate-forme Qt « offscreen »), charge l'exemple
et enregistre chaque écran et chaque boîte de dialogue en PNG. Aucune connexion n'est faite : les listes et
rapports affichés sont des exemples.
Variables : QT_SCALE_FACTOR (défaut 1.5, texte lisible une fois l'image réduite à la largeur d'une page A4).
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1.5")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from excel2suso.interface.modeles import Reglages  # noqa: E402
from excel2suso.moteur.compilation import ElementConcerne, MessageCompilation, ResultatCompilation  # noqa: E402
from excel2suso.moteur.pdf.assemblage import RapportImport  # noqa: E402

SORTIE = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "docs" / "captures")
SORTIE.mkdir(parents=True, exist_ok=True)
REGLAGES = Path(tempfile.mkdtemp()) / "reglages.json"
Reglages.chemin = staticmethod(lambda: REGLAGES)          # réglages vierges, sans toucher à ceux de l'utilisateur

app = QApplication(sys.argv)
app.setStyle("Fusion")
from excel2suso.interface.vues.theme import police_application  # noqa: E402
app.setFont(police_application())               # même police que l'application, icônes embarquées comprises

from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402
from excel2suso.interface.vues.import_pdf import (DialogueImportDesigner, DialogueImportHeadquarters,  # noqa: E402
                                                  DialogueRapportImport)

from excel2suso.interface.vues.demarrage import DialogueAPropos, EcranDemarrage, VisiteGuidee  # noqa: E402

f = FenetrePrincipale()
f.resize(1280, 800)
f.show()


def attendre(ms=400):
    fin = QTimer()
    fin.setSingleShot(True)
    fin.start(ms)
    while fin.isActive():
        app.processEvents()


def capturer(nom, widget=None):
    f.toast.hide()
    attendre()
    (widget or f).grab().save(str(SORTIE / f"{nom}.png"))
    print("capture :", SORTIE / f"{nom}.png")


def ligne(variable, defaut=5):
    return next((i for i, r in enumerate(f.document.questions.lignes) if r.get("variable") == variable), defaut)


def dialogue(nom, d, preparer=None, taille=None):
    d.show()
    if preparer:
        preparer(d)
    attendre(300)
    largeur = (taille or (d.width(), 0))[0]
    hauteur = max((taille or (0, 0))[1], d.layout().totalHeightForWidth(largeur) if d.layout().hasHeightForWidth()
                  else d.sizeHint().height())
    d.resize(largeur, hauteur)
    attendre(500)
    capturer(nom, d)
    d.close()


# écran de démarrage
ecran = EcranDemarrage()
ecran.show()
ecran.avancer("Ouverture de enquete_menages_2027.xlsx…", 55)
attendre(500)
ecran.grab().save(str(SORTIE / "demarrage.png"))
print("capture :", SORTIE / "demarrage.png")
ecran.close()

# accueil, avec deux classeurs récents
for nom in ("inspection_parcelles.xlsx", "enquete_menages_2027.xlsx"):
    fichier = REGLAGES.parent / nom
    fichier.write_bytes(b"")
    f.reglages.ajouter_recent(str(fichier))
f.afficher("accueil")
f.pages["accueil"].rafraichir()
capturer("accueil")

# page sans contenu : logo grisé et action proposée
f.afficher("macros")
capturer("vide")


def visite_derniere(d):
    d._aller(1)
    d._aller(1)


dialogue("visite_1", VisiteGuidee(f), taille=(640, 0))
dialogue("visite_3", VisiteGuidee(f), visite_derniere, taille=(640, 0))

# page Questions : une question de roster, puis une variable calculée, puis une liste déroulante
f.exemple()
f.problemes.hide()
f.pages["questions"].aller_a(ligne("age"))
capturer("questions")
f.pages["questions"].aller_a(ligne("nb_adultes"))
capturer("variable")
questions = f.document.questions.lignes
questions[ligne("profession")]["afficher_en_liste"] = "20"
f.pages["questions"].aller_a(ligne("nb_adultes"))
f.pages["questions"].aller_a(ligne("profession"))
capturer("choix")


def bas_du_formulaire():
    from PySide6.QtWidgets import QScrollArea
    for zone in f.pages["questions"].findChildren(QScrollArea):
        zone.verticalScrollBar().setValue(zone.verticalScrollBar().maximum())


questions[ligne("scolarise")]["masquer_si_desactive"] = "oui"
f.pages["questions"].aller_a(ligne("scolarise"))
attendre()
bas_du_formulaire()
capturer("affichage")
questions[ligne("scolarise")]["masquer_si_desactive"] = ""
questions[ligne("profession")]["afficher_en_liste"] = ""


# autocomplétion : la liste est une fenêtre flottante, superposée ici à la capture de la fenêtre
def capturer_avec_liste(nom, completion, cadre, marges=(130, 30, 150)):
    """Fenêtre et liste superposées, recadrées autour du champ et de la liste (sinon la liste est minuscule)."""
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QPainter
    f.toast.hide()
    attendre(120)                       # pendant la frappe, avant la vérification automatique (350 ms)
    image = f.grab()
    position = completion.liste.mapToGlobal(QPoint(0, 0)) - f.mapToGlobal(QPoint(0, 0))
    peintre = QPainter(image)
    peintre.drawPixmap(position, completion.liste.grab())
    peintre.end()
    champ = completion.editeur
    zone = QRect(champ.mapTo(f, QPoint(0, 0)), champ.size()).united(QRect(position, completion.liste.size()))
    haut, droite, bas = marges
    zone = zone.adjusted(0, -haut, droite, bas)
    zone.setLeft(cadre.mapTo(f, QPoint(0, 0)).x())         # à partir du bord du formulaire
    zone = zone.intersected(f.rect())
    r = image.devicePixelRatio()
    image.copy(QRect(round(zone.x() * r), round(zone.y() * r), round(zone.width() * r),
                     round(zone.height() * r))).save(str(SORTIE / f"{nom}.png"))
    print("capture :", SORTIE / f"{nom}.png")


from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
f.pages["questions"].aller_a(ligne("scolarise"))
attendre(200)
champ = f.pages["questions"].formulaire.champs["condition"]
ancienne = champ.widget.text()
f.pages["questions"].formulaire.ensureWidgetVisible(champ.widget, 50, 260)
f.activateWindow()
champ.widget.setFocus()
champ.widget.setCursorPosition(len(ancienne))
QTest.keyClicks(champ.widget, " && ag")
capturer_avec_liste("completion", champ.completion, f.pages["questions"].formulaire)
QTest.keyClick(champ.widget, Qt.Key_Escape)
champ.widget.setText(ancienne)
questions[ligne("scolarise")]["condition"] = ancienne

# pages en tableau
f.afficher("categories")
capturer("categories")
f.afficher("traductions")
capturer("traductions")

# vérification : une erreur d'expression signalée avant l'envoi
questions = f.document.questions.lignes
k = next((i for i, r in enumerate(questions) if r.get("condition")), None)
if k is not None:
    ancienne = questions[k]["condition"]
    questions[k]["condition"] = ancienne.replace(ancienne.split()[0], ancienne.split()[0] + "x", 1)
    f.verifier()
    f.montrer_problemes()
    f.pages["questions"].aller_a(k)
    capturer("verification")
    questions[k]["condition"] = ancienne
    f.verifier()
f.problemes.hide()

# page Envoyer
f.afficher("envoi")
pe = f.pages["envoi"]
pe.url.setText("https://designer.mysurvey.solutions")
pe.login.setText("mon.compte@exemple.org")
pe.choisir_mode("nouveau")
pe.titre_q.setText("Enquête ménages 2027")
pe.variable_q.setText("enquete_menages_2027")
f.activite_debut("Envoi en cours…")
attendre(300)
capturer("envoi")
f.activite.definir(None)

# erreur de compilation du Designer rattachée à sa ligne (résultat simulé)
cible = questions[ligne("age")]
resultat = ResultatCompilation(erreurs=[MessageCompilation(
    code="WB0017", gravite="erreur",
    message="La substitution fait référence à une question ou une variable inexistante.",
    elements=[ElementConcerne(genre="Question", titre=cible.get("texte", ""), variable=cible.get("variable", ""),
                              feuille="questions", ligne=questions.index(cible) + 2)])])
f.afficher("questions")
f.afficher_compilation(resultat)
f.pages["questions"].aller_a(questions.index(cible))
capturer("compilation")
f.compilation = []
f.problemes.hide()

# boîtes de dialogue d'import
reglages = {"designer": "https://designer.mysurvey.solutions", "login": "mon.compte@exemple.org",
            "last_questionnaire": "https://designer.mysurvey.solutions/q/details/3f2a9c4e1b7d4e8a9f0c2d5e6a7b8c9d"}
dialogue("import_designer", DialogueImportDesigner(f, reglages), taille=(620, 0))


def liste_hq(d):
    d.mdp.setText("motdepasse")
    d.questionnaires = [{"titre": "Enquête ménages 2027", "version": 3, "variable": "menages_2027",
                         "date": "2026-11-28"},
                        {"titre": "Enquête ménages 2027", "version": 2, "variable": "menages_2027",
                         "date": "2026-10-14"},
                        {"titre": "Inspection des parcelles", "version": 1, "variable": "inspection",
                         "date": "2026-09-02"}]
    from excel2suso.interface.vues.choix_questionnaire import libelle_headquarters
    d.choix.remplir(d.questionnaires, libelle_headquarters)
    d.choix.recherche.setText("ménages")          # la recherche filtre la liste
    d.message.setText("✓ 3 questionnaire(s) et version(s) dans l'espace « primary ».")


dialogue("import_headquarters", DialogueImportHeadquarters(
    f, {"hq_url": "https://monserveur.mysurvey.solutions", "hq_espace": "primary", "hq_login": "admin"}), liste_hq, taille=(680, 680))

rapport = RapportImport(titre="Enquête ménages 2027")
rapport.comptes = {"sections": (6, 6), "questions": (84, 84), "variables": (12, 12), "textes_statiques": (5, 5),
                   "rosters": (3, 3)}
rapport.completer("Macro « adulte_age » : contenu à recopier depuis le Designer (le PDF ne donne que son nom).")
rapport.hypothese("Question « commune » : cascade rattachée à « region » d'après les codes communs.")
rapport.hypothese("Question « revenu » : nombre décimal déduit du format des valeurs spéciales.")
rapport.revoir("Page 14 : texte de validation coupé en fin de page, à relire.")
dialogue("rapport", DialogueRapportImport(f, rapport), taille=(760, 0))

dialogue("a_propos", DialogueAPropos(f), taille=(520, 0))

# traduction automatique hors ligne (packs installés par le workflow si EXCEL2SUSO_PACKS est défini)
from excel2suso.interface.vues.traduction import DialogueLangue, DialogueTraduction, FilTraduction  # noqa: E402
from excel2suso.moteur import traduction as T  # noqa: E402
if os.environ.get("EXCEL2SUSO_PACKS"):
    T.installer(os.environ["EXCEL2SUSO_PACKS"])
pt = f.pages["traductions"]
dialogue("langue", DialogueLangue(f, "fr", pt.tableau.langues), taille=(620, 640))
if "Español" not in pt.tableau.langues:
    pt.tableau.ajouter_langue("Español")
dialogue("traduire", DialogueTraduction(f, list(pt.tableau.langues), "fr"), taille=(680, 0))
if T.moteur_disponible() and T.chemin("fr", "es") is not None:
    fil = FilTraduction(pt.tableau.lignes, "fr", [("Español", "es")], True)
    resultat = {}
    fil.fini.connect(lambda lignes, bilans: resultat.update(lignes=lignes))
    fil.run()
    pt.tableau.lignes = resultat.get("lignes", pt.tableau.lignes)
    f.afficher("traductions")
    pt.rafraichir(0, 3)
    capturer("traductions_auto")

# gestionnaire de langues : les deux onglets
from excel2suso.interface.vues.traduction import GestionnaireLangues  # noqa: E402


def onglet_modules(d):
    d.onglets.setCurrentIndex(1)


dialogue("langues_questionnaire", GestionnaireLangues(pt), taille=(860, 560))
dialogue("langues_modules", GestionnaireLangues(pt), onglet_modules, taille=(860, 560))

# conversion d'un formulaire ODK / KoboToolbox (formulaire de test de tests/xlsform_exemple.py)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import xlsform_exemple  # noqa: E402
formulaire = xlsform_exemple.ecrire(str(Path(tempfile.mkdtemp()) / "enquete_menages_kobo.xlsx"))
rapport_odk = f.document.importer_xlsform(formulaire)
f._apres_chargement()
f.afficher("questions")
f.problemes.hide()
f.pages["questions"].aller_a(ligne("ecole"))
capturer("odk_questions")
dialogue("rapport_odk", DialogueRapportImport(f, rapport_odk), taille=(760, 0))

print(f"{len(list(SORTIE.glob('*.png')))} captures dans {SORTIE}")
