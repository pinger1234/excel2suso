"""Interface en anglais : catalogue complet et à jour, traduction des textes et des motifs (messages de vérification
compris), application de bureau, application web et aperçu ; le contenu saisi par l'utilisateur n'est jamais
traduit, et l'interface française reste inchangée.

    python tests/langue_test.py [URL de l'application web]      (--sans-web : bureau et catalogue seulement)
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tests"))
ECHECS = []


def verifier(libelle, obtenu, attendu):
    if obtenu != attendu:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, "— obtenu", repr(obtenu)[:300], "attendu", repr(attendu)[:300])


# ------------------------------------------------------------------ catalogue
p = subprocess.run([sys.executable, str(RACINE / "outils/traduction/construire.py"), "--manque"], capture_output=True,
                   text=True)
verifier("catalogue : chaque texte de l'interface a une traduction (ou est marqué technique)", p.stdout.strip(), "")
catalogue = (RACINE / "excel2suso/moteur/ressources/en.json").read_text(encoding="utf-8")
subprocess.run([sys.executable, str(RACINE / "outils/traduction/construire.py")], capture_output=True)
verifier("catalogue en.json à jour (python outils/traduction/construire.py)",
         (RACINE / "excel2suso/moteur/ressources/en.json").read_text(encoding="utf-8"), catalogue)

from excel2suso.interface import i18n  # noqa: E402

i18n.LANGUE = "en"
i18n.charger()
for fr, en in [("Annuler", "Cancel"), ("⚠ 3 problème(s)", "⚠ 3 problem(s)"),
               ("ligne 12 : nom de variable invalide « 1abc » (lettre puis lettres/chiffres/_, 32 caractères max)",
                "row 12: invalid variable name “1abc” (a letter, then letters/digits/_, 32 characters max)"),
               ("nom de variable invalide « x y » (lettre puis lettres/chiffres/_, 32 caractères max)",
                "invalid variable name “x y” (a letter, then letters/digits/_, 32 characters max)"),
               ("feuille categories, ligne 4 : libellé vide", "categories sheet, row 4: empty label"),
               ("Prêt à envoyer : 3 section(s), 29 question(s), 2 variable(s) calculée(s), 1 macro(s)",
                "Ready to send: 3 section(s), 29 question(s), 2 calculated variable(s), 1 macro(s)"),
               ("$   Aucune macro", "$   No macro"), ("ESSENTIEL", "ESSENTIALS"),
               ("Enquête ménages 2027", "Enquête ménages 2027")]:
    verifier(f"tr({fr!r})", i18n.tr(fr), en)

# ------------------------------------------------------------------ application de bureau en anglais
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton  # noqa: E402

from excel2suso.interface.modeles import Reglages  # noqa: E402

REG = Path(tempfile.mkdtemp()) / "reglages.json"
Reglages.chemin = staticmethod(lambda: REG)
app = QApplication(sys.argv)
i18n.installer("en")
from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402

f = FenetrePrincipale()
f.show()
app.processEvents()
textes = {w.text() for w in f.findChildren(QLabel) + f.findChildren(QPushButton) if w.isVisible()}
verifier("bureau : accueil en anglais", {"Welcome to excel2suso", "New questionnaire"} <= textes, True)
verifier("bureau : plus de français à l'accueil", {"Bienvenue dans excel2suso", "Nouveau questionnaire"} & textes, set())
actions = {a.text() for m in f.findChildren(QMenu) for a in m.actions()}
verifier("bureau : menu en anglais", "Export to XLSForm (KoboToolbox, ODK)…" in actions, True)
f.exemple()
app.processEvents()
q = f.pages["questions"]
from excel2suso.interface.vues.page_questions import ROLE_INFO  # noqa: E402
textes_liste = [str((q.liste.item(i).data(ROLE_INFO) or {}).get("texte", "")) + q.liste.item(i).text()
                for i in range(q.liste.count())]
verifier("bureau : textes des questions tels quels (non traduits)", "Nom du chef de ménage" in " ".join(textes_liste), True)
f.verifier()
verifier("bureau : résumé de vérification en anglais", f.puce.text() if hasattr(f.puce, "text") else "", "✓ Ready to send")
f.close()

# ------------------------------------------------------------------ aperçu en anglais
import apercu_banc  # noqa: E402

from excel2suso.moteur.apercu import Apercu  # noqa: E402
from excel2suso.moteur.validation import Validateur  # noqa: E402

v = Validateur(apercu_banc.projet(tempfile.mkdtemp())).valider()
html_en, html_fr = Apercu(v, "Banc", langue="en").html(), Apercu(v, "Banc").html()
verifier("aperçu anglais : textes de l'interface", ("Questionnaire tester · nothing is sent" in html_en,
                                                     "Testeur du questionnaire" in html_en), (True, False))
verifier("aperçu français inchangé", "Testeur du questionnaire · rien n'est envoyé" in html_fr, True)
verifier("aperçu : deux empreintes pour la politique de sécurité", Apercu.empreintes_csp().count("'sha256-"), 2)

# ------------------------------------------------------------------ application web
if "--sans-web" not in sys.argv:
    import asyncio

    from playwright.async_api import async_playwright
    url = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:8000/app/")

    async def web():
        async with async_playwright() as p:
            nav = await p.chromium.launch()
            for langue, accueil, absent in (("en-US", "Welcome to excel2suso", "Bienvenue"),
                                            ("fr-FR", "Bienvenue dans excel2suso", "Welcome to")):
                ctx = await nav.new_context(locale=langue, viewport={"width": 1440, "height": 900})
                pg = await ctx.new_page()
                erreurs = []
                pg.on("pageerror", lambda e: erreurs.append(str(e)))
                await pg.add_init_script("localStorage.setItem('excel2suso-reglages', JSON.stringify({visite_vue: true, "
                                         "statistiques: false}))")
                await pg.goto(url + "?brouillon=non")
                for _ in range(360):
                    if await pg.evaluate("!!(window.excel2suso && excel2suso.S.schema && !document.querySelector('#demarrage'))"):
                        break
                    await pg.wait_for_timeout(500)
                corps = await pg.inner_text("body")
                verifier(f"web {langue} : accueil", (accueil in corps, absent in corps), (True, False))
                if langue == "en-US":
                    await pg.click(".carte:has-text('Start from the example')")
                    await pg.wait_for_timeout(3000)
                    liste = await pg.inner_text(".liste-q")
                    verifier("web en : textes des questions tels quels", "Nom du chef de ménage" in liste, True)
                    verifier("web en : pastille d'état", (await pg.inner_text("#puce")).strip(), "✓ Ready to send")
                    await pg.evaluate("excel2suso.afficher('envoi')")
                    await pg.wait_for_timeout(800)
                    verifier("web en : page Envoyer", "Connection to the Designer" in await pg.inner_text("body"), True)
                verifier(f"web {langue} : aucune erreur JavaScript", erreurs, [])
                await ctx.close()
            await nav.close()
    asyncio.run(web())

if ECHECS:
    sys.exit(f"{len(ECHECS)} échec(s)")
print("OK : interface en anglais (catalogue, bureau, aperçu, web), contenu non traduit, français inchangé")
