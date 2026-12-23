"""Captures des fiches des boutiques (Chrome Web Store, addons.mozilla.org) : 1280×800, en français et en anglais,
prises dans Chromium avec l'extension construite, contre le faux Designer. Plus la petite vignette 440×280.

    python outils/extension/empaqueter.py /tmp/ext
    (cd site && python -m http.server 8000 &)        # application web générée par outils/site/generer.py
    python outils/extension/captures.py /tmp/ext/extension/chrome http://localhost:8000/app/

Résultat dans outils/extension/captures/ (fr-1-application.png…, vignette-440x280.png)."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "tests"))
SORTIE = Path(__file__).parent / "captures"
LARGEUR, HAUTEUR = 1280, 800
FOND, ENCRE, VIOLET = (246, 247, 251), (30, 27, 75), (79, 70, 229)
TEXTES = {
    "fr": {"1": "Envoyez vos questionnaires au Designer depuis le navigateur",
           "2": "Chaque serveur est autorisé une fois, adresse affichée",
           "3": "Les serveurs autorisés, retirables en un clic",
           "4": "Publiez sur KoboToolbox, récupérez vos formulaires"},
    "en": {"1": "Send your questionnaires to the Designer from the browser",
           "2": "Each server is allowed once, with its address shown",
           "3": "Allowed servers, removable in one click",
           "4": "Publish to KoboToolbox, retrieve your forms"},
}
# libellés de l'application, qui suit la langue du navigateur
LIBELLES = {
    "fr": {"exemple": "Partir de l'exemple", "tester": "Tester la connexion", "kobo": "Envoyer vers KoboToolbox…",
           "lister": "Afficher mes formulaires", "serveur": "Serveur KoboToolbox", "identifiant": "Identifiant KoboToolbox"},
    "en": {"exemple": "Start from the example", "tester": "Test the connection", "kobo": "Send to KoboToolbox…",
           "lister": "List my forms", "serveur": "KoboToolbox server", "identifiant": "KoboToolbox username"},
}


def police(taille, gras=False):
    for nom in (("DejaVuSans-Bold.ttf" if gras else "DejaVuSans.ttf"), "Arial.ttf"):
        for d in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts", "/Library/Fonts"):
            if os.path.exists(os.path.join(d, nom)):
                return ImageFont.truetype(os.path.join(d, nom), taille)
    return ImageFont.load_default()


def composer(fond_png, titre, sortie, encart=None):
    """Capture réduite sous un bandeau de titre ; encart : petite fenêtre de l'extension posée par-dessus."""
    toile = Image.new("RGB", (LARGEUR, HAUTEUR), FOND)
    d = ImageDraw.Draw(toile)
    d.rectangle((0, 0, LARGEUR, 92), fill=ENCRE)
    logo = Image.open(RACINE / "extension" / "icone-128.png").convert("RGBA").resize((52, 52))
    toile.paste(logo, (32, 20), logo)
    d.text((100, 46), titre, font=police(30, True), fill="white", anchor="lm")
    im = Image.open(fond_png).convert("RGB")
    im.thumbnail((LARGEUR - 64, HAUTEUR - 92 - 32))
    x, y = (LARGEUR - im.width) // 2, 92 + 16
    toile.paste(im, (x, y))
    d.rectangle((x - 1, y - 1, x + im.width, y + im.height), outline=(210, 213, 228))
    if encart:
        e = Image.open(encart).convert("RGB")
        e.thumbnail((560, 520))
        ex, ey = LARGEUR - e.width - 56, HAUTEUR - e.height - 40
        ombre = Image.new("RGBA", (e.width + 24, e.height + 24), (0, 0, 0, 0))
        ImageDraw.Draw(ombre).rounded_rectangle((0, 0, e.width + 23, e.height + 23), 14, fill=(0, 0, 0, 60))
        toile.paste(ombre, (ex - 8, ey - 4), ombre)
        toile.paste(e, (ex, ey))
        d.rectangle((ex - 1, ey - 1, ex + e.width, ey + e.height), outline=VIOLET, width=3)
    toile.save(sortie)


def vignette():
    toile = Image.new("RGB", (440, 280), ENCRE)
    d = ImageDraw.Draw(toile)
    logo = Image.open(RACINE / "extension" / "icone-128.png").convert("RGBA").resize((96, 96))
    toile.paste(logo, (172, 40), logo)
    d.text((220, 170), "excel2suso", font=police(34, True), fill="white", anchor="mm")
    d.text((220, 214), "Survey Solutions · KoboToolbox", font=police(17), fill=(199, 210, 254), anchor="mm")
    toile.save(SORTIE / "vignette-440x280.png")


def copie_de_demonstration(extension):
    """Copie de l'extension où deux serveurs sont déjà autorisés : sans écran, Chromium refuse toute demande de
    permission, et la fenêtre de l'extension montrerait une liste vide."""
    import json
    import shutil
    d = Path(tempfile.mkdtemp()) / "extension"
    shutil.copytree(extension, d)
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    m["host_permissions"] += ["https://designer.mysurvey.solutions/*", "https://kf.kobotoolbox.org/*"]
    (d / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    js = (d / "fenetre.js").read_text(encoding="utf-8")
    (d / "fenetre.js").write_text(js.replace("(manifeste.host_permissions || [])", '["http://localhost/*", "http://127.0.0.1/*"]'),
                                  encoding="utf-8")
    return str(d)


async def prendre(extension, url):
    from playwright.async_api import async_playwright
    extension = copie_de_demonstration(extension)

    import faux_designer
    import faux_kobo
    faux_designer.start(8766)
    faux_kobo.start(8796)
    tmp = Path(tempfile.mkdtemp())
    async with async_playwright() as p:
        for langue in ("fr", "en"):
            profil = tempfile.mkdtemp()
            ctx = await p.chromium.launch_persistent_context(
                profil, channel="chromium", headless=True, viewport={"width": 1440, "height": 900}, locale=langue,
                env=dict(os.environ, LANGUAGE=langue, LANG=f"{langue}_{'FR' if langue == 'fr' else 'US'}.UTF-8"),
                args=[f"--disable-extensions-except={extension}", f"--load-extension={extension}", f"--lang={langue}"])
            ctx.on("page", lambda pg: asyncio.ensure_future(_appairer(pg)))
            pg = await ctx.new_page()
            await pg.add_init_script("localStorage.setItem('excel2suso-reglages', JSON.stringify({visite_vue: true, "
                                     "statistiques: false}))")
            await pg.goto(url + "?brouillon=non")
            for _ in range(360):          # la politique de sécurité interdit wait_for_function (eval)
                if await pg.evaluate("!!(window.excel2suso && excel2suso.S.schema)"):
                    break
                await pg.wait_for_timeout(500)
            lib = LIBELLES[langue]
            await pg.click(f'.carte:has-text("{lib["exemple"]}")')
            for _ in range(120):
                if await pg.evaluate("excel2suso.S.vue && excel2suso.S.vue.questions.length > 20"):
                    break
                await pg.wait_for_timeout(500)
            await pg.evaluate("excel2suso.afficher('envoi')")
            await pg.wait_for_timeout(1500)
            await pg.fill("#e-url", "http://127.0.0.1:8766")
            await pg.fill("#e-login", "moi")                       # compte du faux Designer
            await pg.fill("#e-mdp", "secret")
            await pg.click(f"text={lib['tester']}")
            await pg.wait_for_timeout(4000)
            await pg.screenshot(path=tmp / "app.png")
            sw = ctx.service_workers[0] if ctx.service_workers else await ctx.wait_for_event("serviceworker")
            ident = sw.url.split("/")[2]
            for nom, chemin, taille in (("autoriser", "autoriser.html#" + "https%3A%2F%2Fdesigner.mysurvey.solutions", (460, 380)),
                                        ("fenetre", "fenetre.html", (352, 330))):
                e = await ctx.new_page()
                await e.set_viewport_size({"width": taille[0], "height": taille[1]})
                await e.goto(f"chrome-extension://{ident}/{chemin}")
                await e.wait_for_timeout(600)
                await e.screenshot(path=tmp / f"{nom}.png")
                await e.close()
            await pg.click(f"button:has-text('{lib['kobo']}')")
            await pg.wait_for_selector(f"dialog[open] >> text={lib['lister']}")
            await pg.fill(f"dialog[open] input[aria-label='{lib['serveur']}']", "https://kf.kobotoolbox.org")
            await pg.fill(f"dialog[open] input[aria-label='{lib['identifiant']}']", "enqueteur")
            await pg.wait_for_timeout(500)
            await pg.screenshot(path=tmp / "kobo.png")
            t = TEXTES[langue]
            SORTIE.mkdir(exist_ok=True)
            composer(tmp / "app.png", t["1"], SORTIE / f"{langue}-1-application.png")
            composer(tmp / "app.png", t["2"], SORTIE / f"{langue}-2-autorisation.png", encart=tmp / "autoriser.png")
            composer(tmp / "app.png", t["3"], SORTIE / f"{langue}-3-serveurs.png", encart=tmp / "fenetre.png")
            composer(tmp / "kobo.png", t["4"], SORTIE / f"{langue}-4-kobotoolbox.png")
            await ctx.close()
    vignette()
    print("captures :", ", ".join(sorted(f.name for f in SORTIE.glob("*.png"))))


async def _appairer(page):
    await page.wait_for_load_state()
    if "appairer.html" in page.url or "autoriser.html" in page.url and "designer.mysurvey" not in page.url:
        await page.click("#oui")


if __name__ == "__main__":
    asyncio.run(prendre(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000/app/"))
