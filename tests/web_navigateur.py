"""Test de l'application web dans un vrai navigateur (Playwright, Chromium).

  python tests/web_navigateur.py URL_APPLI [--hors-ligne] [--extension] [--chrome]

- sans option : le moteur se charge, l'exemple se vérifie, une erreur est détectée puis annulée ;
- --hors-ligne : coupe le réseau, rouvre l'application (cache du service worker) : le brouillon est repris et
  le moteur vérifie toujours ;
- --extension : charge l'extension excel2suso (dossier extension/) et envoie l'exemple au faux Designer
  (tests/faux_designer.py, cookie anti-falsification SameSite=Strict, sur 127.0.0.1:8766, autre site que
  l'application), compile, réimporte depuis le Designer, puis liste le faux Headquarters (127.0.0.1:8797)."""
import asyncio
import os
import sys
import tempfile

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "http://localhost:8000/app/"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTENSION = os.environ.get("EXCEL2SUSO_EXTENSION") or os.path.join(RACINE, "extension")   # ou un paquet construit


async def attendre_texte(pg, selecteur, attendu, delai=90):
    for _ in range(delai * 2):
        try:
            t = await pg.inner_text(selecteur)
        except Exception:  # noqa: BLE001
            t = ""
        if attendu in t:
            return t
        await pg.wait_for_timeout(500)
    raise SystemExit(f"« {attendu} » attendu dans {selecteur}, obtenu « {await pg.inner_text(selecteur)} »")


async def attendre_vrai(pg, expression, timeout=30000):
    """Comme wait_for_function, sans eval dans la page (interdit par sa politique de sécurité, CSP)."""
    for _ in range(max(1, timeout // 250)):
        if await pg.evaluate(f"() => !!({expression})"):
            return
        await pg.wait_for_timeout(250)
    raise SystemExit(f"condition jamais vraie : {expression}")


async def ouvrir(pg, url):
    await pg.goto(url)
    await pg.wait_for_selector("#fenetre:not([hidden])", timeout=240000)
    await pg.wait_for_timeout(800)
    if await pg.query_selector("dialog[open]"):          # visite guidée du premier lancement
        await pg.keyboard.press("Escape")
        await pg.wait_for_timeout(300)


async def exemple(pg):
    await pg.evaluate("excel2suso.afficher('accueil')")
    await pg.click("text=Partir de l'exemple")
    await attendre_vrai(pg, "excel2suso.S.vue.questions.length > 30 && excel2suso.S.page === 'questions'", timeout=120000)
    await pg.wait_for_timeout(800)
    print("exemple :", await attendre_texte(pg, "#puce", "Prêt à envoyer"))


def pdf_minimal(texte="Questionnaire de test"):
    """Un petit PDF valide (une page, une ligne de texte), pour vérifier que la lecture des PDF fonctionne."""
    flux = f"BT /F1 18 Tf 72 720 Td ({texte}) Tj ET".encode()
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
              b"/Resources << /Font << /F1 5 0 R >> >> >>",
              b"<< /Length " + str(len(flux)).encode() + b" >>\nstream\n" + flux + b"\nendstream",
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    sortie, positions = b"%PDF-1.4\n", []
    for k, o in enumerate(objets, start=1):
        positions.append(len(sortie))
        sortie += f"{k} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(sortie)
    sortie += f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n".encode()
    sortie += b"".join(f"{p:010d} 00000 n \n".encode() for p in positions)
    sortie += f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return sortie


async def test_imports(pg):
    """Formulaire ODK converti et PDF lu par le moteur du navigateur (sans serveur)."""
    sys.path.insert(0, os.path.join(RACINE, "tests"))
    import xlsform_exemple
    dossier = tempfile.mkdtemp()
    formulaire = xlsform_exemple.ecrire(os.path.join(dossier, "formulaire_odk.xlsx"))
    await pg.evaluate("excel2suso.afficher('accueil')")
    async with pg.expect_file_chooser(timeout=60000) as fc:
        await pg.click("text=Convertir un formulaire ODK / KoboToolbox…")
        await pg.wait_for_timeout(600)
        if await pg.query_selector("dialog[open] >> text=Enregistrer les modifications"):
            await pg.click("dialog[open] button:text-is('Ne pas enregistrer')")
    await (await fc.value).set_files(formulaire)
    await pg.wait_for_selector("dialog[open] >> text=Enquête ménages ODK", timeout=120000)
    await pg.click("dialog[open] button:text-is('Fermer')")
    print("formulaire ODK converti :", await attendre_texte(pg, "#puce", "Prêt à envoyer"), "|",
          await pg.inner_text("#nom-fichier"))
    await pg.screenshot(path="web_odk.png")
    chemin_pdf = os.path.join(dossier, "questionnaire.pdf")
    with open(chemin_pdf, "wb") as f:
        f.write(pdf_minimal())
    await pg.evaluate("excel2suso.afficher('accueil')")
    async with pg.expect_file_chooser(timeout=60000) as fc:
        await pg.click("text=Importer un PDF du Designer…")
        await pg.wait_for_timeout(600)
        if await pg.query_selector("dialog[open] >> text=Enregistrer les modifications"):
            await pg.click("dialog[open] button:text-is('Ne pas enregistrer')")
    await (await fc.value).set_files(chemin_pdf)
    for _ in range(240):                       # première fois : installation de pdfminer.six et pdfplumber
        await pg.wait_for_timeout(1000)
        texte = await pg.inner_text("dialog[open]") if await pg.query_selector("dialog[open]") else ""
        if ("Import impossible" in texte or "Rapport" in texte or "Fermer" in texte) and "Lecture de" not in texte:
            break
    texte = await pg.inner_text("dialog[open]") if await pg.query_selector("dialog[open]") else ""
    await pg.screenshot(path="web_pdf.png")
    if "préparée" in texte or "pdfplumber" in texte or "No module" in texte:
        raise SystemExit("Lecture des PDF indisponible dans le navigateur : " + texte)
    print("PDF lu dans le navigateur :", " ".join(texte.split())[:160])


async def test_completion(pg):
    """Autocomplétion des noms existants : formulaire (expression, texte, $macro, Ctrl+Espace) et page Macros."""
    async def liste():
        await pg.wait_for_timeout(150)
        if not await pg.is_visible("#completion-liste"):
            return []
        return await pg.eval_on_selector_all("#completion-liste .choix .nom", "els => els.map(e => e.textContent)")

    async def choisi():
        return await pg.inner_text("#completion-liste .choix[aria-selected='true'] .nom")

    i = await pg.evaluate("excel2suso.S.vue.questions.findIndex(q => q.variable === 'scolarise')")
    await pg.click(f".ligne-q[data-i='{i}']")
    await pg.wait_for_selector("#c-condition")
    await pg.fill("#c-condition", "")
    await pg.click("#c-condition")
    await pg.keyboard.type("ag")
    noms = await liste()
    assert noms and noms[0] == "age", noms
    await pg.wait_for_timeout(900)                      # vérification automatique : bandeau d'erreur en haut
    champ = await pg.eval_on_selector("#c-condition", "e => { const r = e.getBoundingClientRect(); return [r.top, r.bottom]; }")
    boite = await pg.eval_on_selector("#completion-liste", "e => { const r = e.getBoundingClientRect(); return e.hidden ? null : [r.top, r.bottom]; }")
    assert champ[1] <= 901, ("champ sorti de l'écran", champ)          # au pixel près (bord arrondi)
    assert boite is not None and (champ[1] - 1 <= boite[0] <= champ[1] + 12 or champ[0] - 12 <= boite[1] <= champ[0] + 1), \
        ("liste décalée du champ", champ, boite)            # dessous, ou dessus faute de place
    await pg.keyboard.press("ArrowDown")
    second = await choisi()
    assert second == noms[1], (second, noms)
    await pg.keyboard.press("Tab")
    assert not await pg.is_visible("#completion-liste")
    assert await pg.input_value("#c-condition") == second, await pg.input_value("#c-condition")
    assert await pg.evaluate("document.activeElement.id") == "c-condition"
    await pg.keyboard.type(" && $")
    macros = await liste()
    assert macros, "aucune macro proposée après $"
    await pg.keyboard.press("Escape")
    assert not await pg.is_visible("#completion-liste")
    await pg.fill("#c-condition", "")
    await pg.keyboard.press("Control+Space")
    assert len(await liste()) > 10, "Ctrl+Espace : liste attendue"
    await pg.keyboard.press("Escape")
    await pg.fill("#c-condition", "age > 3")
    # texte : substitution %…% refermée, sans saut de ligne
    await pg.click("#c-texte")
    await pg.keyboard.press("Control+End")
    await pg.keyboard.type(" (%nom_m")
    assert (await liste())[:1] == ["nom_membre"], await liste()
    await pg.keyboard.press("Enter")
    texte = await pg.input_value("#c-texte")
    assert texte.endswith("(%nom_membre%") and "\n" not in texte, texte
    await pg.keyboard.type(" 50 %")
    assert not await liste(), "pas de liste après un pourcentage"
    # enregistré dans le document : la ligne est relue depuis le moteur
    await pg.click(f".ligne-q[data-i='{i - 1}']")
    await pg.click(f".ligne-q[data-i='{i}']")
    await attendre_vrai(pg, "document.querySelector('#c-condition') && document.querySelector('#c-condition').value === 'age > 3'")
    assert (await pg.input_value("#c-texte")).endswith("(%nom_membre% 50 %"), await pg.input_value("#c-texte")
    # page Macros : la cellule « contenu » propose les variables ; Entrée insère sans quitter la cellule
    await pg.evaluate("excel2suso.afficher('macros')")
    j = await pg.evaluate("excel2suso.S.vue.tableaux.macros.cles.indexOf('contenu')")
    cellule = f"input.cellule[data-i='0'][data-j='{j}']"
    await pg.click(cellule)
    origine = await pg.input_value(cellule)
    await pg.fill(cellule, "")
    await pg.keyboard.type("nb_a")
    assert "nb_adultes" in await liste(), await liste()
    await pg.keyboard.press("Enter")
    assert await pg.input_value(cellule) == "nb_adultes", await pg.input_value(cellule)
    assert await pg.evaluate("document.activeElement.dataset.i") == "0"
    await pg.screenshot(path="web_completion.png")
    await pg.fill(cellule, origine)                     # l'exemple doit rester valide pour la suite
    await pg.evaluate("excel2suso.afficher('questions')")
    print("autocomplétion : formulaire, substitutions, macros et tableaux OK")


async def test_apercu(ctx, pg):
    """Bouton Aperçu : la page autonome s'ouvre dans un nouvel onglet et réagit aux réponses (rosters)."""
    async with ctx.expect_page(timeout=90000) as attente:
        await pg.click("#b-apercu")
    ap = await attente.value
    erreurs = []
    ap.on("pageerror", lambda e: erreurs.append(str(e)))
    await ap.wait_for_selector(".ap-q", timeout=90000)
    await ap.click(".ap-nav-item:has-text('Identification du ménage')")
    champ = ap.locator(".ap-q", has_text="Combien de personnes").locator("input.ap-nombre")
    await champ.fill("2")
    await champ.press("Tab")
    await ap.wait_for_selector(".ap-groupe-btn >> nth=1", timeout=10000)
    lignes = await ap.locator(".ap-groupe-btn").count()
    await ctx.grant_permissions(["geolocation"])                 # point GPS : position de l'appareil
    await ctx.set_geolocation({"latitude": 5.3364, "longitude": -4.0267, "accuracy": 10})
    await ap.locator(".ap-q", has_text="Coordonnées GPS").get_by_role("button", name="Enregistrer la position").click()
    await ap.wait_for_selector(".ap-gps-coord", timeout=30000)
    point = await ap.locator(".ap-gps-coord").inner_text()
    await ctx.clear_permissions()
    print("aperçu :", await ap.title(), "—", lignes, "lignes de roster après « 2 », point GPS", point)
    if point != "5.336400, -4.026700":
        raise SystemExit("Aperçu : point GPS inattendu " + point)
    await ap.screenshot(path="web_apercu.png")
    await ap.close()
    if erreurs or lignes != 2:
        raise SystemExit("Aperçu : " + ("; ".join(erreurs) or f"{lignes} lignes au lieu de 2"))


async def test_moteur(ctx, hors_ligne):
    pg = await ctx.new_page()
    erreurs = []
    pg.on("pageerror", lambda e: erreurs.append(str(e)))
    await ouvrir(pg, URL + "?brouillon=non")
    await exemple(pg)
    await test_completion(pg)
    await test_apercu(ctx, pg)
    await pg.click(".ligne-q[data-i='14']")
    await pg.fill("#c-condition", "agex > 3")
    print("erreur introduite :", await attendre_texte(pg, "#puce", "problème"))
    await pg.screenshot(path="web_erreur.png")
    if not hors_ligne and "--imports" in sys.argv:
        await test_imports(pg)
    if hors_ligne:
        await pg.wait_for_timeout(2500)                          # brouillon écrit dans IndexedDB
        await ctx.set_offline(True)
        await ouvrir(pg, URL)
        print("hors ligne, brouillon repris :", await attendre_texte(pg, "#puce", "problème"))
        await pg.evaluate("excel2suso.afficher('questions')")
        await pg.click(".ligne-q[data-i='14']")
        await pg.fill("#c-condition", "")
        print("hors ligne, corrigé :", await attendre_texte(pg, "#puce", "Prêt à envoyer"))
        await pg.screenshot(path="web_hors_ligne.png")
        await ctx.set_offline(False)
    if erreurs:
        raise SystemExit("Erreurs JavaScript : " + "; ".join(erreurs))


async def test_extension(p):
    sys.path.insert(0, os.path.join(RACINE, "tests"))
    import faux_designer
    import faux_headquarters
    faux_designer.start(8766)
    faux_headquarters.start(8797)
    profil = tempfile.mkdtemp(prefix="excel2suso-profil-")
    ctx = await p.chromium.launch_persistent_context(profil, channel="chromium", headless=True, viewport={"width": 1440, "height": 900}, locale="fr-FR",
                                                     args=[f"--disable-extensions-except={EXTENSION}", f"--load-extension={EXTENSION}"])
    appairages = []

    async def fenetre_extension(nouvelle):     # application locale : l'utilisateur l'appaire une fois
        await nouvelle.wait_for_load_state()
        if "appairer.html" in nouvelle.url:
            appairages.append(nouvelle.url)
            await nouvelle.click("#oui")
    ctx.on("page", lambda nouvelle: asyncio.ensure_future(fenetre_extension(nouvelle)))
    pg = await ctx.new_page()
    p._extension_pages = [pg]
    erreurs = []
    pg.on("pageerror", lambda e: (erreurs.append(str(e)), print("ERREUR JS :", e)))
    pg.on("console", lambda m: print("console:", m.text) if m.type == "error" else None)
    await pg.add_init_script("window.showSaveFilePicker = undefined;")
    await ouvrir(pg, URL + "?brouillon=non")
    await attendre_texte(pg, "body", "Accueil")
    print("extension :", await pg.evaluate("Moteur.etat.extension"), "| envoi direct (JSPI) :", await pg.evaluate("Moteur.etat.envoiDirect"))
    await exemple(pg)
    await pg.evaluate("excel2suso.afficher('envoi')")
    print("voie réseau :", await pg.evaluate("Moteur.voieReseau()"))
    await pg.wait_for_timeout(500)
    await pg.screenshot(path="web_envoi_avant.png")
    await pg.fill("#e-url", "http://127.0.0.1:8766")
    await pg.fill("#e-login", "moi")
    await pg.fill("#e-mdp", "secret")
    await pg.click("text=Tester la connexion")
    print("connexion :", await attendre_texte(pg, ".envoi", "Connecté", 60))
    if await pg.evaluate("Moteur.voieReseau()") == "navigateur":      # l'extension joint le Designer
        print("appairage de l'application locale :", len(appairages), "fois")
        assert len(appairages) == 1, appairages
    await pg.fill("input[placeholder='Ex. : Enquête ménages 2027']", "Enquête navigateur")
    await pg.click("button:has-text('Envoyer vers le Designer')")
    print("envoi :", (await attendre_texte(pg, ".journal", "Compilation réussie", 240))[-120:].replace("\n", " | "))
    await pg.screenshot(path="web_envoi_extension.png")
    print("mode après envoi : mise à jour =", await pg.evaluate("excel2suso.ENVOI.mode"))
    await pg.click("button:has-text('Compiler')")
    await attendre_texte(pg, ".envoi", "✓ Compilation réussie", 120)
    print("compilation : ok")
    # même titre en « Nouveau » : proposition de mise à jour, aucune copie créée
    nb = len(faux_designer.S["qs"])
    await pg.click(".carte-mode:has-text('Nouveau questionnaire')")
    await pg.fill("input[placeholder='Ex. : Enquête ménages 2027']", "Enquête navigateur")
    await pg.click("button:has-text('Envoyer vers le Designer')")
    await attendre_texte(pg, "dialog[open]", "a déjà un questionnaire", 120)
    await pg.click("dialog[open] button:has-text('Mettre à jour ce questionnaire')")
    await attendre_texte(pg, ".journal", "Compilation réussie", 240)
    assert len(faux_designer.S["qs"]) == nb, "un second questionnaire a été créé"
    print("même titre : mis à jour, pas de copie ; mode =", await pg.evaluate("excel2suso.ENVOI.mode"))
    # liste de mes questionnaires du Designer, avec recherche
    await pg.click(".envoi button:text-is('Choisir…')")
    await attendre_texte(pg, "dialog[open]", "Mes questionnaires du Designer", 60)
    await pg.fill("dialog[open] input[type=search]", "navigateur")
    assert await pg.locator("dialog[open] .liste-recherche-items li").count() == 1
    await pg.fill("dialog[open] input[type=search]", "zzz")
    assert await pg.locator("dialog[open] .liste-recherche-items li").count() == 0
    await pg.click("dialog[open] button:text-is('Annuler')")
    print("liste du Designer : recherche ok")
    # mot de passe gardé (chiffré) puis oublié après 2 jours sans utilisation
    await pg.reload()
    await attendre_texte(pg, "body", "Accueil")
    await pg.evaluate("excel2suso.afficher('envoi')")
    await attendre_vrai(pg, "document.querySelector('#e-mdp') && document.querySelector('#e-mdp').value === 'secret'", timeout=20000)
    print("mot de passe gardé : prérempli après rechargement")
    await pg.evaluate("""() => new Promise(ok => { const r = indexedDB.open('excel2suso-secrets', 1); r.onsuccess = () => {
        const db = r.result, tx = db.transaction('mdp', 'readwrite'), st = tx.objectStore('mdp'), c = st.openCursor();
        c.onsuccess = () => { const x = c.result; if (x) { const v = x.value; v.dernier -= 49 * 3600 * 1000; x.update(v); x.continue(); } };
        tx.oncomplete = () => { db.close(); ok(); }; }; })""")
    await pg.reload()
    await attendre_texte(pg, "body", "Accueil")
    await pg.evaluate("excel2suso.afficher('envoi')")
    await pg.wait_for_timeout(1500)
    assert await pg.input_value("#e-mdp") == "", "mot de passe encore là après 2 jours"
    print("mot de passe : oublié après 2 jours sans utilisation")
    await pg.fill("#e-mdp", "secret")
    # réimport depuis le Designer
    await pg.evaluate("excel2suso.afficher('accueil')")
    await pg.click("text=Importer depuis le Designer…")
    await pg.wait_for_selector("dialog[open]")
    d = pg.locator("dialog[open] input")
    await d.nth(0).fill("http://127.0.0.1:8766")
    await d.nth(1).fill("moi")
    await d.nth(2).fill("secret")
    await pg.click("dialog[open] button:text-is('Importer')")
    await pg.wait_for_selector("dialog[open] >> text=Fermer", timeout=240000)
    await pg.click("dialog[open] button:text-is('Fermer')")
    print("réimport :", await attendre_texte(pg, "#puce", "Prêt à envoyer"))
    # Headquarters : liste des questionnaires
    await pg.evaluate("excel2suso.afficher('accueil')")
    await pg.click("text=Récupérer depuis Headquarters…")
    await pg.wait_for_selector("dialog[open]")
    if "Enregistrer les modifications" in await pg.inner_text("dialog[open]"):
        await pg.click("dialog[open] button:text-is('Ne pas enregistrer')")
        await pg.wait_for_selector("dialog[open] >> text=Afficher les questionnaires")
    d = pg.locator("dialog[open] input")
    await d.nth(0).fill("http://127.0.0.1:8797")
    await d.nth(2).fill(faux_headquarters.LOGIN)
    await d.nth(3).fill(faux_headquarters.MDP)
    await pg.click("dialog[open] button:text-is('Afficher les questionnaires')")
    texte = await attendre_texte(pg, "dialog[open]", "questionnaire(s)", 120)
    print("Headquarters :", [l for l in texte.splitlines() if "questionnaire(s)" in l][0])
    total = await pg.locator("dialog[open] .liste-recherche-items li").count()
    await pg.fill("dialog[open] input[type=search]", "zzz-aucun")
    assert await pg.locator("dialog[open] .liste-recherche-items li").count() == 0
    await pg.fill("dialog[open] input[type=search]", "")
    assert await pg.locator("dialog[open] .liste-recherche-items li").count() == total
    print("Headquarters : recherche ok sur", total, "version(s)")
    await pg.click("dialog[open] button:text-is('Annuler')")
    # KoboToolbox : envoi (création, déploiement), même titre, récupération
    import faux_kobo
    faux_kobo.start(8796)

    async def connexion_kobo():
        await pg.wait_for_selector("dialog[open] >> text=Afficher mes formulaires")
        await pg.fill("dialog[open] input[aria-label='Serveur KoboToolbox']", "http://127.0.0.1:8796")
        await pg.fill("dialog[open] input[aria-label='Identifiant KoboToolbox']", faux_kobo.LOGIN)
        await pg.fill("dialog[open] input[aria-label='Mot de passe KoboToolbox']", faux_kobo.MDP)
    await pg.evaluate("excel2suso.afficher('envoi')")
    await pg.click("button:has-text('Envoyer vers KoboToolbox…')")
    await connexion_kobo()
    await pg.fill("dialog[open] input[aria-label='Titre du formulaire']", "Formulaire navigateur")
    await pg.click("dialog[open] button:text-is('Envoyer')")
    await attendre_texte(pg, "dialog[open]", "Envoyé vers KoboToolbox", 180)
    uid = next(iter(faux_kobo.S["assets"]))
    assert faux_kobo.S["assets"][uid]["deployed_version"] == "v1", faux_kobo.S["assets"]
    await pg.click("dialog[open] button:text-is('Fermer')")
    print("KoboToolbox : formulaire envoyé et déployé")
    await pg.click("button:has-text('Envoyer vers KoboToolbox…')")
    await connexion_kobo()
    await pg.fill("dialog[open] input[aria-label='Titre du formulaire']", "Formulaire navigateur")
    await pg.click("dialog[open] button:text-is('Envoyer')")
    await attendre_texte(pg, "dialog[open]", "a déjà un formulaire", 120)
    await pg.click("dialog[open] button:has-text('Remplacer ce formulaire')")
    await attendre_texte(pg, "dialog[open]", "Envoyé vers KoboToolbox", 180)
    assert len(faux_kobo.S["assets"]) == 1 and faux_kobo.S["assets"][uid]["deployed_version"] == "v2"
    await pg.click("dialog[open] button:text-is('Fermer')")
    print("KoboToolbox : même titre remplacé et redéployé, pas de copie")
    await pg.evaluate("excel2suso.afficher('accueil')")
    await pg.click("text=Récupérer depuis KoboToolbox…")
    await pg.wait_for_selector("dialog[open]")
    if "Enregistrer les modifications" in await pg.inner_text("dialog[open]"):
        await pg.click("dialog[open] button:text-is('Ne pas enregistrer')")
    await connexion_kobo()
    await pg.click("dialog[open] button:text-is('Afficher mes formulaires')")
    await attendre_texte(pg, "dialog[open]", "1 formulaire(s)", 120)
    await pg.click("dialog[open] button:text-is('Récupérer')")
    await attendre_texte(pg, "dialog[open]", "Éléments importés", 240)
    await pg.click("dialog[open] button:text-is('Fermer')")
    print("KoboToolbox : récupéré,", await attendre_texte(pg, "#puce", "Prêt à envoyer"))
    if erreurs:
        raise SystemExit("Erreurs JavaScript : " + "; ".join(erreurs))
    await ctx.close()


async def main():
    async with async_playwright() as p:
        if "--extension" in sys.argv:
            try:
                await test_extension(p)
            except BaseException:
                for pg in p._extension_pages if hasattr(p, "_extension_pages") else []:
                    await pg.screenshot(path="web_echec.png")
                    print("ÉTAT :", await pg.evaluate("""() => JSON.stringify({page: excel2suso.S.page,
                        dialogue: !!document.querySelector('dialog[open]') && document.querySelector('dialog[open]').innerText.slice(0, 300),
                        pile: document.querySelector('#pile').innerText.slice(0, 400), url: !!document.querySelector('#e-url')})"""))
                raise
        else:
            options = {"executable_path": "/usr/bin/google-chrome", "args": ["--no-sandbox"]} if "--chrome" in sys.argv else {}
            nav = await p.chromium.launch(**options)
            ctx = await nav.new_context(viewport={"width": 1440, "height": 900}, locale="fr-FR")
            await test_moteur(ctx, "--hors-ligne" in sys.argv)
            await nav.close()
        print("OK")


asyncio.run(main())
