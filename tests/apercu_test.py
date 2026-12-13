"""Aperçu interactif : modèle produit par le moteur, page autonome, expressions et entretien en JavaScript
(Node), puis la page dans Chromium si Playwright est installé.

    python tests/apercu_test.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from excel2suso.moteur.apercu import Apercu  # noqa: E402
from excel2suso.moteur.classeur import Classeur  # noqa: E402
from excel2suso.moteur.cli import LigneDeCommande  # noqa: E402


def noeuds(sections):
    for n in sections:
        yield n
        yield from noeuds(n.get("enfants", []))


def verifier_modele(modele, html):
    tous = {n.get("v"): n for n in noeuds(modele["sections"]) if n.get("v")}
    assert modele["sections"][0].get("couverture"), "la couverture vient en premier"
    assert tous["profession"]["cond"] == "(age >= 18)", "macro remplacée dans la condition"
    assert tous["adulte"]["expression"] == "(age >= 18)" and tous["adulte"]["vtype"] == "Boolean"
    assert tous["commune"]["cascade"] == "region" and tous["repondant"]["liee"] == "nom_membre"
    assert tous["membres"]["taille"] == "taille_menage" and tous["membres"]["titreRoster"] == "nom_membre"
    assert tous["r_repas"]["fixes"] and tous["r_pieces"]["affichage"] == "Table"
    assert tous["verif_sup"]["portee"] == "superviseur" and tous["code_cache"]["portee"] == "cachee"
    assert modele["tables"]["prix"]["lignes"]["2"]["max"] == 80
    assert modele["images"].get("logo", "").startswith("data:image/png;base64,"), "images jointes à la page"
    assert modele["langues"] == ["English"] and modele["traductions"]["English"]
    assert modele["regles"][0]["nom"] == "chef_present"
    assert "</script>" not in html.split('id="modele-apercu">')[1].split("</script>")[0][:-1]
    assert "Content-Security-Policy" in html and "default-src 'none'" in html
    print(f"modèle : {len(tous)} éléments nommés, {len(modele['sections'])} sections, page de {len(html) // 1024} Ko")


def navigateur(chemin_html):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright absent : essai dans le navigateur sauté")
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, permissions=["geolocation"],
                            geolocation={"latitude": 5.3364, "longitude": -4.0267, "accuracy": 12})
        pg = ctx.new_page()
        erreurs = []
        pg.on("pageerror", lambda e: erreurs.append(str(e)))
        pg.goto("file://" + chemin_html)
        pg.wait_for_selector(".ap-q")
        pg.locator(".ap-q", has_text="Région").get_by_text("Centre", exact=True).click()
        pg.locator(".ap-q", has_text="Commune").get_by_text("Commune C", exact=True).click()
        pg.click(".ap-nav-item:has-text('Identification du ménage')")
        champ = pg.locator(".ap-q", has_text="Combien de personnes").locator("input.ap-nombre")
        champ.fill("2")
        champ.press("Tab")
        pg.wait_for_selector(".ap-groupe-btn >> nth=1")             # une ligne de roster = un bouton de groupe
        assert pg.locator(".ap-groupe-btn").count() == 2
        pg.locator(".ap-groupe-btn").first.click()                   # page de la ligne, comme dans le Testeur
        pg.wait_for_selector(".ap-ariane")
        pg.locator(".ap-q", has_text="Prénom").locator("input").fill("Awa")
        pg.locator(".ap-q", has_text="Prénom").locator("input").press("Tab")
        pg.wait_for_timeout(100)
        titre = pg.locator("h1.ap-section").inner_text()
        assert "Awa" in titre, titre
        age = pg.locator(".ap-q", has_text="Quel âge a Awa").locator("input")
        age.fill("200")
        age.press("Tab")
        pg.wait_for_timeout(100)
        assert pg.locator(".ap-msg.err", has_text="Âge entre 0 et 120 ans").count() == 1
        prof = pg.locator(".ap-q", has_text="Profession principale")
        options = prof.locator(".ap-option")                     # liste de catégories (combobox) visible
        assert options.count() == 11 and all(options.nth(i).is_visible() for i in range(11)), "liste non affichée"
        prof.locator("input[type=search]").fill("eleve")         # filtre sans accents : « Éleveur », « Élève »
        pg.wait_for_timeout(50)
        visibles = [options.nth(i).inner_text() for i in range(11) if options.nth(i).is_visible()]
        assert visibles == ["Éleveur", "Élève / étudiant"], visibles
        prof.get_by_text("Éleveur", exact=True).click()
        pg.wait_for_timeout(100)
        assert pg.evaluate("window.apercu.entretien.valeur(window.apercu.entretien.parNom.profession, [0])") == 2
        pg.reload()                                               # réponses gardées dans le navigateur
        pg.wait_for_selector("h1.ap-section")
        assert "Awa" in pg.locator("h1.ap-section").inner_text(), "réponses ou page perdues au rechargement"
        pg.get_by_role("button", name="Ligne suivante").click()      # ligne suivante, puis retour à la section
        assert pg.locator("h1.ap-section").inner_text().startswith("Ligne 2")
        pg.get_by_role("button", name="Retour").click()
        assert pg.locator("h1.ap-section").inner_text() == "Identification du ménage"
        gps = pg.locator(".ap-q", has_text="Coordonnées GPS")
        assert gps.locator("input").count() == 0, "pas de saisie manuelle d'un point GPS"
        gps.get_by_role("button", name="Enregistrer la position").click()          # position de l'appareil
        pg.wait_for_selector(".ap-gps-coord")
        point = pg.evaluate("window.apercu.entretien.valeur(window.apercu.entretien.parNom.position, [])")
        assert (point["Latitude"], point["Longitude"], point["Accuracy"]) == (5.3364, -4.0267, 12), point
        ctx.clear_permissions()
        ctx2 = b.new_context()                                     # sans autorisation : message, pas de réponse
        pg2 = ctx2.new_page()
        pg2.goto("file://" + chemin_html)
        pg2.click(".ap-nav-item:has-text('Identification du ménage')")
        pg2.locator(".ap-q", has_text="Coordonnées GPS").get_by_role("button", name="Enregistrer la position").click()
        pg2.wait_for_selector(".ap-msg.err:has-text('Accès à la position refusé')")
        ctx2.close()
        pg.click(".ap-nav-fin")
        assert pg.locator(".ap-tuile").count() == 4                  # compteurs de la page Terminer
        pg.get_by_role("button", name="Terminer l'entretien").click()
        assert pg.locator(".ap-bilan.err").count() == 1, "question critique sans réponse : fin refusée"
        pg.screenshot(path=os.path.join(os.path.dirname(chemin_html), "apercu_fin.png"))
        b.close()
        if erreurs:
            raise SystemExit("Erreurs JavaScript dans l'aperçu : " + "; ".join(erreurs))
    print("navigateur : saisie, roster, substitution, validation, liste de catégories filtrée, position GPS de l'appareil, rechargement et bilan OK")


def main():
    dossier = tempfile.mkdtemp(prefix="excel2suso-apercu-")
    try:
        classeur = os.path.join(dossier, "exemple.xlsx")
        Classeur.ecrire_modele(classeur)
        apercu = Apercu.depuis_classeur(classeur)
        modele = apercu.modele()
        html = apercu.html()
        verifier_modele(modele, html)
        chemin_modele = os.path.join(dossier, "modele.json")
        with open(chemin_modele, "w", encoding="utf-8") as f:
            json.dump(modele, f, ensure_ascii=False)
        chemin_html = os.path.join(dossier, "exemple_apercu.html")
        LigneDeCommande([classeur, "--apercu", chemin_html]).executer()     # ligne de commande
        assert os.path.getsize(chemin_html) > 20000
        if shutil.which("node"):
            subprocess.run(["node", os.path.join(RACINE, "tests", "apercu_test.mjs"), chemin_modele], check=True)
        else:
            print("node absent : tests JavaScript sautés")
        navigateur(chemin_html)
        if os.path.exists(os.path.join(dossier, "apercu_fin.png")):
            shutil.copy(os.path.join(dossier, "apercu_fin.png"), "apercu_fin.png")
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    print("OK")


if __name__ == "__main__":
    main()
