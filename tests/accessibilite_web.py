"""Accessibilité de l'application web : axe-core (WCAG 2.1 A et AA, bonnes pratiques) sur chaque page et sur les
dialogues principaux, thèmes clair et sombre ; puis chaque page du site et de la documentation (français et anglais),
si le site généré (site/) est servi à l'adresse parente. Aucun écart toléré.

    npm install --no-save axe-core@4
    python tests/accessibilite_web.py [URL]
"""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

RACINE = Path(__file__).resolve().parents[1]
AXE = next((p for p in (RACINE / "node_modules/axe-core/axe.min.js", Path("node_modules/axe-core/axe.min.js"))
            if p.exists()), None)
if AXE is None:
    sys.exit("axe-core manquant : npm install --no-save axe-core@4")
AXE = AXE.read_text(encoding="utf-8")
URL = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:8000/app/")
REGLES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]


async def auditer(pg):
    await pg.evaluate(AXE + "\n;0")
    return await pg.evaluate("""(regles) => axe.run(document, {runOnly: regles}).then(r => r.violations.map(v =>
        v.id + " [" + v.impact + "] " + v.help + " : " + v.nodes.slice(0, 3).map(n => n.target.join(" ")).join(" | ")))""", REGLES)


async def main():
    ecarts = []
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        for theme in ("clair", "sombre"):
            for langue in ("fr-FR", "en-US"):
                ctx = await nav.new_context(viewport={"width": 1440, "height": 900}, bypass_csp=True, locale=langue)
                pg = await ctx.new_page()
                await pg.add_init_script("localStorage.setItem('excel2suso-reglages', JSON.stringify({visite_vue: true, "
                                         "statistiques: false, theme: '%s'}))" % theme)
                await pg.goto(URL + "?brouillon=non")
                for _ in range(360):
                    if await pg.evaluate("!!(window.excel2suso && excel2suso.S.schema && !document.querySelector('#demarrage'))"):
                        break
                    await pg.wait_for_timeout(500)
                ecarts += [f"{theme}/{langue}/accueil : {v}" for v in await auditer(pg)]
                await pg.evaluate("excel2suso.Doc.op('exemple')")
                await pg.click(".carte >> nth=2")                     # « Partir de l'exemple »
                await pg.wait_for_timeout(3000)
                for page in ("questions", "categories", "macros", "tables", "images", "regles", "traductions", "envoi"):
                    await pg.evaluate(f"excel2suso.afficher('{page}')")
                    await pg.wait_for_timeout(700)
                    ecarts += [f"{theme}/{langue}/{page} : {v}" for v in await auditer(pg)]
                await ctx.close()
        # site et documentation : servis à l'adresse parente de l'application
        site = RACINE / "site"
        pages = [str(f.relative_to(site)) for d in (site, site / "docs", site / "en" / "docs") for f in sorted(d.glob("*.html"))
                 if f.name != "404.html"]
        base = URL.rstrip("/").rsplit("/", 1)[0] + "/"
        for schema in ("light", "dark"):
            ctx = await nav.new_context(viewport={"width": 1360, "height": 900}, color_scheme=schema)
            pg = await ctx.new_page()
            for chemin in pages:
                await pg.goto(base + chemin)
                ecarts += [f"site/{schema}/{chemin} : {v}" for v in await auditer(pg)]
            await ctx.close()
        await nav.close()
    for e in ecarts:
        print("ÉCART", e)
    if ecarts:
        sys.exit(f"{len(ecarts)} écart(s) d'accessibilité")
    print("OK : accessibilité de l'application web et du site (axe-core, WCAG 2.1 AA, thèmes clair et sombre, "
          "français et anglais)")


asyncio.run(main())
