"""Banc d'essai de l'aperçu dans Chromium (Playwright) : chaque widget, la navigation façon Testeur, les rosters
dans leurs quatre affichages, les questions liées, les traductions, les portées et la page « Terminer ».
Appelé par tests/apercu_banc.py ; sans Playwright installé, la vérification est sautée."""
import base64
import os

ECHECS = []


def _verifier(libelle, condition, detail=""):
    if not condition:
        ECHECS.append(libelle + (" — " + str(detail) if detail else ""))
        print("ÉCHEC navigateur :", libelle, detail)


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def navigateur(chemin_html, chemin_html_masque=None, captures=None):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright absent : vérification dans le navigateur sautée")
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, permissions=["geolocation"],
                            geolocation={"latitude": 5.3364, "longitude": -4.0267, "accuracy": 12})
        pg = ctx.new_page()
        erreurs = []
        pg.on("pageerror", lambda e: erreurs.append(str(e)))
        pg.on("dialog", lambda d: d.accept())
        pg.goto("file://" + chemin_html)
        pg.wait_for_selector(".ap-q")
        dossier = os.path.dirname(chemin_html)

        def carte(texte):
            return pg.locator(".ap-q").filter(has=pg.locator(".ap-texte", has_text=texte)).first

        def nav(nom):
            pg.locator(".ap-nav .ap-nav-item").filter(has_text=nom).first.click()
            pg.wait_for_selector("h1.ap-section")

        def saisir(texte, valeur, index=0):
            champ = carte(texte).locator("input.ap-champ").nth(index)
            champ.fill(valeur)
            champ.press("Tab")
            pg.wait_for_timeout(60)

        def capture(nom):
            if captures:
                hauteur = pg.evaluate("Math.max(...Array.from(document.querySelectorAll('*')).map(e => e.scrollHeight))")
                pg.set_viewport_size({"width": 1280, "height": min(hauteur + 40, 8000)})
                pg.screenshot(path=os.path.join(captures, nom + ".png"))
                pg.set_viewport_size({"width": 1280, "height": 900})

        # ---- couverture et navigation
        _verifier("navigation : sections et Terminer",
                  [t.split("\n")[0] for t in pg.locator(".ap-nav .ap-nav-item").all_inner_texts()][:6] ==
                  ["Couverture", "Types de questions", "Conditions et groupes", "Rosters", "Expressions", "Terminer"],
                  pg.locator(".ap-nav .ap-nav-item").all_inner_texts())
        _verifier("erreur d'exécution signalée dans la navigation", "1 erreur" in pg.locator(".ap-nav .ap-nav-item", has_text="Expressions").inner_text())
        _verifier("langue d'origine nommée", pg.locator("select[aria-label=Langue] option").first.inner_text() == "Français")
        _verifier("couverture : questions d'identification", pg.locator(".ap-badge", has_text="identification").count() == 2)
        saisir("Identifiant du banc", "B-001")
        carte("Zone").get_by_text("Urbaine").click()

        # ---- types de questions
        nav("Types de questions")
        saisir("Code avec masque", "1ab")
        _verifier("masque : réponse refusée", "masque" in carte("Code avec masque").inner_text())
        saisir("Code avec masque", "12-Éa")
        _verifier("masque : lettre accentuée acceptée", carte("Code avec masque").locator(".ap-msg").count() == 0,
                  carte("Code avec masque").inner_text())
        saisir("Adresse électronique", "awa@exemple")
        _verifier("validation : message d'erreur", "Adresse invalide" in carte("Adresse électronique").inner_text())
        saisir("Adresse électronique", "awa@exemple.ci")
        _verifier("validation levée", carte("Adresse électronique").locator(".ap-msg").count() == 0)
        saisir("Nombre avec séparateur", "-5")
        _verifier("nombre non négatif", "négatif" in carte("Nombre avec séparateur").inner_text())
        saisir("Nombre avec séparateur", "3000000000")
        _verifier("entier limité comme sur la tablette", "trop grand" in carte("Nombre avec séparateur").inner_text())
        saisir("Nombre avec séparateur", "1234567")
        _verifier("séparateur de milliers", carte("Nombre avec séparateur").locator("input").input_value().replace(" ", " ")
                  .replace(" ", " ") == "1 234 567", carte("Nombre avec séparateur").locator("input").input_value())
        carte("Âge déclaré").get_by_text("Refus").click()
        _verifier("valeur spéciale cochée", carte("Âge déclaré").locator("input[type=radio]").first.is_checked())
        saisir("Âge déclaré", "130")
        _verifier("validation d'un entier", "entre 0 et 120" in carte("Âge déclaré").inner_text())
        _verifier("valeur spéciale décochée après saisie", not carte("Âge déclaré").locator("input[type=radio]").first.is_checked())
        saisir("Poids (kg)", "60,55")
        _verifier("nombre de décimales", "décimale" in carte("Poids (kg)").inner_text())
        saisir("Poids (kg)", "160")
        _verifier("avertissement", carte("Poids (kg)").locator(".ap-msg.avert").count() == 1)
        saisir("Poids (kg)", "60,5")
        statique = pg.locator(".ap-statique").filter(has_text="Gras").first
        _verifier("texte statique activé et substitué", "60.5 kg" in statique.inner_text() and "desactive" not in
                  (statique.get_attribute("class") or ""), statique.inner_text())
        _verifier("HTML du Designer gardé", statique.locator("b").count() == 1 and statique.locator("font[color=red]").count() == 1)
        _verifier("balise interdite retirée", statique.locator("script").count() == 0 and "alert" not in statique.inner_html())
        _verifier("image d'un texte statique", statique.locator("img.ap-image").count() == 1)
        carte("Choix simple").get_by_text("Un", exact=True).click()
        _verifier("filtre d'options : D proposé", carte("Choix multiple filtré").locator(".ap-option").count() == 4)
        pays = carte("Pays (liste déroulante)")
        pays.locator("input.ap-cherche").fill("ivoire")
        _verifier("liste déroulante : filtre", pays.locator(".ap-option:visible").count() == 1)
        pays.locator(".ap-option:visible").first.click()
        _verifier("liste déroulante : réponse rappelée", "Côte d'Ivoire" in carte("Pays (liste déroulante)").locator(".ap-choisi").inner_text())
        _verifier("liste déroulante : filtre vidé après le choix", carte("Pays (liste déroulante)").locator("input.ap-cherche").input_value() == ""
                  and carte("Pays (liste déroulante)").locator(".ap-option:visible").count() == 15)
        _verifier("cascade : villes du pays", carte("Ville (cascade").locator(".ap-option").all_inner_texts() ==
                  ["Abidjan", "Bouaké", "Yamoussoukro"], carte("Ville (cascade").locator(".ap-option").all_inner_texts())
        _verifier("afficher en liste : pas de filtre", carte("Couleur (liste").locator("input.ap-cherche").count() == 0
                  and carte("Couleur (liste").locator(".ap-option").count() == 4)
        _verifier("réponses illustrées", carte("Toit (réponses").locator(".ap-option img").count() == 1)
        ordre = carte("Choix multiple ordonné")
        ordre.get_by_text("C", exact=True).click()
        ordre = carte("Choix multiple ordonné")
        ordre.get_by_text("A", exact=True).click()
        ordre = carte("Choix multiple ordonné")
        _verifier("choix ordonné : numéros d'ordre", ordre.locator(".ap-ordre").all_inner_texts() == ["2", "1"],
                  ordre.locator(".ap-ordre").all_inner_texts())
        _verifier("nombre maximal de réponses", ordre.locator("input[type=checkbox]:disabled").count() == 2)
        yn = carte("Équipements du logement")
        yn.locator("tr", has_text="Électricité").get_by_text("Oui").click()
        yn = carte("Équipements du logement")
        yn.locator("tr", has_text="Internet").get_by_text("Oui").click()
        yn = carte("Équipements du logement")
        _verifier("oui/non : maximum de « oui »", yn.locator("tr", has_text="Eau").locator("input").first.is_disabled())
        _verifier("oui/non ordonné", yn.locator(".ap-ordre").all_inner_texts() == ["1", "2"], yn.locator(".ap-ordre").all_inner_texts())
        for nom in ["Awa", "Ali", "Ina"]:
            champ = carte("Trois noms au plus").locator("input[placeholder^=Ajouter]")
            champ.fill(nom)
            champ.press("Enter")
            pg.wait_for_timeout(60)
        _verifier("liste : maximum atteint", carte("Trois noms au plus").locator("input[placeholder^=Ajouter]").count() == 0)
        carte("Trois noms au plus").locator(".ap-liste-item").nth(1).get_by_title("Retirer").click()
        _verifier("liste : élément retiré", [x.input_value() for x in carte("Trois noms au plus").locator(".ap-liste-item input").all()] == ["Awa", "Ina"])
        carte("Date de l'enquête").get_by_text("Date proposée").click()
        _verifier("date proposée", carte("Date de l'enquête").locator("input[type=date]").input_value() == "2027-01-15")
        carte("Heure de début").get_by_role("button").first.click()
        _verifier("horodatage", carte("Heure de début").locator(".ap-valeur").count() == 1)
        carte("Position du logement").get_by_role("button", name="Enregistrer la position").click()
        pg.wait_for_selector(".ap-gps-coord")
        _verifier("GPS de l'appareil", pg.locator(".ap-gps-coord").inner_text() == "5.336400, -4.026700")
        saisir("Contour de la parcelle", "1500")
        _verifier("géographie : surface", carte("Contour de la parcelle").locator("input").first.input_value() == "1500")
        saisir("Code-barres", "CI-0042")
        fichier = os.path.join(dossier, "photo.png")
        with open(fichier, "wb") as f:
            f.write(PNG)
        carte("Photo du logement").locator("input[type=file]").set_input_files(fichier)
        pg.wait_for_timeout(200)
        _verifier("photo", carte("Photo du logement").locator("img").count() == 1, carte("Photo du logement").inner_html()[:300])
        toile = carte("Signature du répondant").locator("canvas")
        boite = toile.bounding_box()
        pg.mouse.move(boite["x"] + 20, boite["y"] + 20)
        pg.mouse.down()
        pg.mouse.move(boite["x"] + 120, boite["y"] + 80, steps=5)
        pg.mouse.up()
        pg.wait_for_timeout(100)
        _verifier("signature enregistrée", "Effacer la réponse" in carte("Signature du répondant").inner_text())
        carte("Enregistrement de la dernière").get_by_role("button").first.click()
        _verifier("audio simulé", "5 s" in carte("Enregistrement de la dernière").inner_text())
        pg.locator(".ap-affichage summary").click()
        pg.get_by_label("Variables calculées").check()
        variables = {v.locator("code").inner_text(): v.locator("b").inner_text() for v in pg.locator(".ap-variable").all()}
        _verifier("variables calculées", variables.get("v_long") == "2469134" and variables.get("v_bool") == "False"
                  and variables.get("v_date") == "2027-01-22" and variables.get("v_texte") == "12-Éa/1", variables)
        capture("types")

        # ---- conditions et groupes
        nav("Conditions et groupes")
        _verifier("masquée si désactivée", carte("Masquée si désactivée").count() == 0)
        _verifier("grisée si désactivée", "desactive" in (carte("Grisée si désactivée").get_attribute("class") or ""))
        _verifier("groupe désactivé", pg.locator(".ap-groupe-btn", has_text="Groupe conditionnel").is_disabled())
        carte("Afficher le groupe").get_by_text("Oui").click()
        _verifier("question réactivée et affichée", carte("Masquée si désactivée").count() == 1)
        pg.locator(".ap-groupe-btn", has_text="Groupe conditionnel").click()
        _verifier("sous-groupe ouvert", "Groupe conditionnel" in pg.locator("h1.ap-section").inner_text())
        saisir("Question du groupe", "oui")
        pg.get_by_role("button", name="Retour").click()
        _verifier("retour à la section", "Conditions et groupes" in pg.locator("h1.ap-section").inner_text())
        _verifier("instruction repliée", "Instruction pour" not in carte("Instruction repliée").inner_text())
        carte("Instruction repliée").get_by_text("Afficher l'instruction").click()
        _verifier("instruction dépliée", "Instruction pour l'enquêteur" in carte("Instruction repliée").inner_text())
        saisir("Question critique", "-1")
        _verifier("question critique", "Doit être positif" in carte("Question critique").inner_text()
                  and carte("Question critique").locator(".ap-badge.critique").count() == 1)
        _verifier("portées masquées par défaut", carte("Question du superviseur").count() == 0 and carte("Question cachée").count() == 0)
        if not pg.locator(".ap-affichage[open]").count():
            pg.locator(".ap-affichage summary").click()
        pg.get_by_label("Questions du superviseur").check()
        pg.get_by_label("Questions cachées").check()
        _verifier("portées affichées sur demande", carte("Question du superviseur").count() == 1 and carte("Question cachée").count() == 1)
        variables = {v.locator("code").inner_text(): v.locator("b").inner_text() for v in pg.locator(".ap-variable").all()}
        _verifier("IsSectionAnswered / EnabledQuestionsCount", variables.get("k_sec_ok") == "True" and variables.get("k_sec_nb") == "6", variables)
        capture("conditions")

        # ---- rosters
        nav("Rosters")
        saisir("Nombre de personnes", "2")
        lignes = pg.locator(".ap-groupe-btn").filter(has_text="Ligne")
        _verifier("roster numérique : deux lignes", lignes.count() == 2, pg.locator(".ap-groupe-btn").all_inner_texts())
        lignes.first.click()
        saisir("Prénom de la personne", "Awa")
        saisir("Âge de Awa", "30")
        _verifier("substitution dans le roster", carte("Âge de Awa").count() == 1)
        _verifier("roster imbriqué affiché à plat", pg.locator(".ap-q .ap-texte", has_text="Nombre de Filles").count() == 1
                  and pg.locator(".ap-q .ap-texte", has_text="Nombre de Garçons").count() == 1, pg.locator(".ap-contenu").inner_text()[:600])
        _verifier("titre du roster imbriqué substitué", "Enfants de Awa" in pg.locator(".ap-contenu").text_content())
        pg.get_by_role("button", name="Ligne suivante").click()
        saisir("Prénom de la personne", "Ali")
        saisir("Âge de Ali", "12")
        pg.get_by_role("button", name="Retour").click()
        _verifier("titres des lignes", [t.split("\n")[0] for t in pg.locator(".ap-groupe-btn").all_inner_texts()][:2] == ["Awa", "Ali"],
                  pg.locator(".ap-groupe-btn").all_inner_texts())
        biens = carte("Biens possédés")
        biens.get_by_text("Vélo").click()
        carte("Biens possédés").get_by_text("Voiture").click()
        tableau = pg.locator("table.ap-tableau:not(.ap-matrice)").first
        _verifier("roster en tableau : une ligne par bien", tableau.locator("tbody tr").count() == 2, pg.locator(".ap-contenu").inner_html()[:300])
        _verifier("roster en tableau : en-tête sans titre de ligne", "Valeur" in tableau.locator("thead").inner_text()
                  and "Vélo" not in tableau.locator("thead").inner_text(), tableau.locator("thead").inner_text())
        _verifier("roster en tableau : titres des lignes", [t.strip() for t in tableau.locator("tbody th").all_inner_texts()] == ["Vélo", "Voiture"],
                  tableau.locator("tbody th").all_inner_texts())
        cellule = tableau.locator("tbody tr").nth(1).locator("input").first
        cellule.fill("500")
        cellule.press("Tab")
        pg.wait_for_timeout(60)
        _verifier("roster en tableau : saisie", pg.locator("table.ap-tableau:not(.ap-matrice)").first.locator("tbody tr").nth(1).locator("input").first.input_value() == "500")
        pg.locator("table.ap-tableau:not(.ap-matrice)").first.locator("tbody tr").first.locator("select").select_option(label="Bon")
        _verifier("roster en tableau : liste déroulante", pg.locator("table.ap-tableau:not(.ap-matrice)").first.locator("tbody tr").first.locator("select option:checked").inner_text() == "Bon")
        cultures = carte("Cultures pratiquées")
        cultures.locator("tr", has_text="Riz").get_by_text("Oui").click()
        carte("Cultures pratiquées").locator("tr", has_text="Manioc").get_by_text("Oui").click()
        matrice = pg.locator("table.ap-matrice").first
        _verifier("roster en matrice : lignes « oui »", [t.strip() for t in matrice.locator("tbody th").all_inner_texts()] == ["Riz", "Manioc"],
                  matrice.locator("tbody th").all_inner_texts() if matrice.count() else pg.locator(".ap-contenu").inner_html()[:400])
        matrice.locator("tbody tr").first.locator("input").first.check()
        _verifier("roster en matrice : réponse", pg.locator("table.ap-matrice").first.locator("tbody tr").first.locator("input").first.is_checked())
        for nom in ["Nord", "Sud"]:
            champ = carte("Noms des parcelles").locator("input[placeholder^=Ajouter]")
            champ.fill(nom)
            champ.press("Enter")
            pg.wait_for_timeout(60)
        _verifier("roster d'une liste : une page par élément", [t.split("\n")[0] for t in pg.locator(".ap-groupe-btn").all_inner_texts()][2:] == ["Nord", "Sud"],
                  pg.locator(".ap-groupe-btn").all_inner_texts())
        _verifier("liée filtrée (@current)", carte("Personne de référence").locator(".ap-option").all_inner_texts() == ["Awa"],
                  carte("Personne de référence").inner_text())
        _verifier("liée à un roster", carte("Personnes présentes").locator(".ap-option").all_inner_texts() == ["Awa", "Ali"],
                  carte("Personnes présentes").inner_text())
        _verifier("liée à une liste", carte("Parcelle principale").locator(".ap-option").all_inner_texts() == ["Nord", "Sud"],
                  carte("Parcelle principale").inner_text())
        carte("Parcelle principale").get_by_text("Sud").click()
        _verifier("liée à une liste : réponse", carte("Parcelle principale").locator("input:checked").count() == 1)
        capture("rosters")

        # ---- expressions
        nav("Expressions")
        saisir("Année de naissance", "2000")
        resume = pg.locator(".ap-statique").filter(has_text="table :").first.inner_text()
        _verifier("substitutions : variables, oui/non", "Âge : 26" in resume and "table : 80" in resume and "booléen : False" in resume
                  and "équipements : Électricité, Internet|" in resume, resume)

        # ---- traductions
        pg.select_option("select[aria-label=Langue]", "English")
        _verifier("traduction : titre", pg.locator(".ap-titre b").inner_text() == "Test bench")
        _verifier("traduction : section dans la navigation", pg.locator(".ap-nav .ap-nav-item", has_text="Question types").count() == 1)
        nav("Question types")
        _verifier("traduction : question et modalité", carte("Single choice").count() == 1 and "One" in carte("Single choice").inner_text())
        _verifier("traduction : liste de catégories", "Ivory Coast" in carte("Pays (liste").inner_text())
        _verifier("traduction : valeur spéciale", "Refused" in carte("Âge déclaré").inner_text())
        capture("anglais")
        pg.select_option("select[aria-label=Langue]", "")

        # ---- terminer
        pg.locator(".ap-nav-fin").click()
        pg.wait_for_selector(".ap-tuile")
        texte_fin = pg.locator(".ap-contenu").inner_text()
        _verifier("bilan : question critique", "Question critique" in texte_fin, texte_fin[:600])
        pg.get_by_role("button", name="Terminer l'entretien").click()
        _verifier("entretien bloqué par une question critique", pg.locator(".ap-bilan.err").count() == 1)
        capture("terminer")
        pg.locator(".ap-contenu a, .ap-contenu button.ap-lien").filter(has_text="Question critique").first.click()
        _verifier("lien du bilan vers la question", "Conditions et groupes" in pg.locator("h1.ap-section").inner_text())

        # ---- reprise et remise à zéro
        pg.reload()
        pg.wait_for_selector(".ap-q")
        _verifier("réponses gardées au rechargement", carte("Question critique").locator("input").input_value() == "-1")
        pg.get_by_role("button", name="Recommencer").click()
        pg.wait_for_timeout(100)
        _verifier("recommencer : tout est effacé", pg.locator("#ap-compteur").inner_text().startswith("0 /"), pg.locator("#ap-compteur").inner_text())
        _verifier("aucune erreur JavaScript", not erreurs, erreurs)
        ctx.close()

        # ---- réglage « masquer les questions désactivées » pour tout le questionnaire
        if chemin_html_masque:
            ctx = b.new_context(viewport={"width": 1280, "height": 900})
            pg = ctx.new_page()
            pg.goto("file://" + chemin_html_masque)
            pg.wait_for_selector(".ap-q")
            pg.locator(".ap-nav .ap-nav-item").filter(has_text="Conditions et groupes").first.click()
            pg.wait_for_selector("h1.ap-section")
            _verifier("masquer si désactivé (global) : question", pg.locator(".ap-q .ap-texte", has_text="Grisée si désactivée").count() == 0)
            _verifier("masquer si désactivé (global) : groupe", pg.locator(".ap-groupe-btn", has_text="Groupe conditionnel").count() == 0
                      and pg.locator(".ap-nav .ap-nav-item", has_text="Groupe conditionnel").count() == 0)
            ctx.close()
        b.close()
    if ECHECS:
        raise SystemExit("banc d'essai : %d échec(s) dans le navigateur" % len(ECHECS))
    print("navigateur : banc d'essai complet OK")
