"""Test de l'application web dans un vrai navigateur (Playwright, Chromium).

Usage : python tests/web_navigateur.py http://localhost:8000/app/ [--hors-ligne]

Avec un serveur statique (site/ servi tel quel), seul le moteur Pyodide est disponible : le test vérifie qu'il se
charge, vérifie l'exemple, détecte une erreur, puis — avec --hors-ligne — que l'application se rouvre et vérifie
toujours sans réseau, depuis le cache du service worker."""
import asyncio
import sys

from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000/app/"
HORS_LIGNE = "--hors-ligne" in sys.argv


async def attendre_moteur(pg, delai=240):
    for _ in range(delai):
        texte = await pg.inner_text("#etat-moteur")
        if "prêt" in texte or "prend le relais" in texte:      # moteur du navigateur, ou serveur excel2suso
            return texte
        if "indisponible" in texte:
            raise SystemExit("Moteur hors ligne en échec : " + texte)
        await pg.wait_for_timeout(1000)
    raise SystemExit("Moteur hors ligne non prêt après %d s : %s" % (delai, await pg.inner_text("#etat-moteur")))


async def attendre_pastille(pg, attendu, delai=60):
    for _ in range(delai * 2):
        t = await pg.inner_text("#pastille")
        if attendu in t:
            return t
        await pg.wait_for_timeout(500)
    raise SystemExit(f"Pastille « {attendu} » attendue, obtenu « {await pg.inner_text('#pastille')} »")


async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(**({"executable_path": "/usr/bin/google-chrome", "args": ["--no-sandbox"]} if "--chrome" in sys.argv else {}))
        ctx = await nav.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        erreurs = []
        pg.on("pageerror", lambda e: erreurs.append(str(e)))
        await pg.goto(URL + "?brouillon=non")
        print("moteur :", await attendre_moteur(pg))
        await pg.click("text=Partir de l'exemple")
        print("exemple :", await attendre_pastille(pg, "Prêt à envoyer"))
        await pg.click(".ligne-q[data-i='5']")
        await pg.fill("#c-condition", "agex > 3")
        print("erreur introduite :", await attendre_pastille(pg, "problème"))
        await pg.screenshot(path="web_erreur.png")
        if HORS_LIGNE:
            await pg.wait_for_timeout(1500)                       # brouillon écrit dans IndexedDB
            await ctx.set_offline(True)
            await pg.goto(URL)                                     # sans ?brouillon=non : le brouillon est repris
            print("hors ligne, moteur :", await attendre_moteur(pg, 120))
            print("hors ligne, brouillon repris :", await attendre_pastille(pg, "problème"))
            await pg.click("#b-annuler") if not await pg.is_disabled("#b-annuler") else None
            await pg.click(".ligne-q[data-i='5']")
            await pg.fill("#c-condition", "")
            print("hors ligne, corrigé :", await attendre_pastille(pg, "Prêt à envoyer"))
            await pg.screenshot(path="web_hors_ligne.png")
        if erreurs:
            raise SystemExit("Erreurs JavaScript : " + "; ".join(erreurs))
        await nav.close()
        print("OK")


asyncio.run(main())
