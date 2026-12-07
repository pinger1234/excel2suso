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
EXTENSION = os.path.join(RACINE, "extension")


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
    await pg.wait_for_function("excel2suso.S.vue.questions.length > 30 && excel2suso.S.page === 'questions'", timeout=120000)
    await pg.wait_for_timeout(800)
    print("exemple :", await attendre_texte(pg, "#puce", "Prêt à envoyer"))


async def test_moteur(ctx, hors_ligne):
    pg = await ctx.new_page()
    erreurs = []
    pg.on("pageerror", lambda e: erreurs.append(str(e)))
    await ouvrir(pg, URL + "?brouillon=non")
    await exemple(pg)
    await pg.click(".ligne-q[data-i='14']")
    await pg.fill("#c-condition", "agex > 3")
    print("erreur introduite :", await attendre_texte(pg, "#puce", "problème"))
    await pg.screenshot(path="web_erreur.png")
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
    ctx = await p.chromium.launch_persistent_context(profil, channel="chromium", headless=True, viewport={"width": 1440, "height": 900},
                                                     args=[f"--disable-extensions-except={EXTENSION}", f"--load-extension={EXTENSION}"])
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
    await pg.fill("input[placeholder='Ex. : Enquête ménages 2027']", "Enquête navigateur")
    await pg.click("button:has-text('Envoyer vers le Designer')")
    print("envoi :", (await attendre_texte(pg, ".journal", "Compilation réussie", 240))[-120:].replace("\n", " | "))
    await pg.screenshot(path="web_envoi_extension.png")
    print("mode après envoi : mise à jour =", await pg.evaluate("excel2suso.ENVOI.mode"))
    await pg.click("button:has-text('Compiler')")
    await attendre_texte(pg, ".envoi", "✓ Compilation réussie", 120)
    print("compilation : ok")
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
    await pg.click("dialog[open] button:text-is('Annuler')")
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
            ctx = await nav.new_context(viewport={"width": 1440, "height": 900})
            await test_moteur(ctx, "--hors-ligne" in sys.argv)
            await nav.close()
        print("OK")


asyncio.run(main())
