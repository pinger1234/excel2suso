#!/usr/bin/env python3
"""Génère le site d'excel2suso (dossier site/) : page de présentation, documentation, pages légales.

    python outils/site/generer.py

Sources (seuls fichiers à modifier) :
    outils/site/pages/*.html   contenu des pages simples (accueil, confidentialité, assistance)
    outils/site/docs/*.md      documentation, en Markdown (en-tête titre / resume)
    outils/site/assets/        feuille de style et script
    docs/captures/*.png        captures réelles de l'application (refaites par GitHub à chaque changement)

Syntaxe particulière dans les .md :
    ::capture nom.png | Légende | etroite      figure avec une capture d'écran
    !!! note "Titre"                           encadré (note, tip, warning, danger)

Demande le module « markdown » (pip install markdown). GitHub régénère le site à chaque publication."""

import html
import json
import os
import re
import shutil
import sys
import unicodedata
from pathlib import Path

import markdown

RACINE = Path(__file__).resolve().parents[2]
SOURCES = Path(__file__).resolve().parent
SORTIE = RACINE / "site"
__version__ = re.search(r'__version__ = "([^"]+)"', (RACINE / "excel2suso" / "__init__.py").read_text(encoding="utf-8")).group(1)

import hashlib  # noqa: E402
# empreinte des styles et du script : un changement force les navigateurs à recharger
EMPREINTE = hashlib.sha1(b"".join((SOURCES / "assets" / n).read_bytes() for n in ("site.css", "site.js"))).hexdigest()[:10]
DEPOT = "https://github.com/pinger1234/excel2suso"
VERSIONS = DEPOT + "/releases/latest"
NAVIGATION = [
    ("Démarrer", ["index", "installation", "prise-en-main"]),
    ("Concevoir le questionnaire", ["classeur", "questions", "choix-et-listes", "rosters", "expressions",
                                    "medias-et-tables", "parametres"]),
    ("Utiliser l'application", ["application-web", "interface", "apercu", "envoi", "kobotoolbox"]),
    ("Traduire", ["traductions", "traduction-automatique"]),
    ("Reprendre un questionnaire", ["import-designer", "import-headquarters", "import-pdf", "odk-kobotoolbox"]),
    ("Référence", ["ligne-de-commande", "depannage", "securite", "notes-de-version"]),
]

# documentation anglaise : mêmes pages (docs/en/<page>.md), publiées sous site/en/docs/
GROUPES_EN = {
    "Démarrer": "Getting started", "Concevoir le questionnaire": "Designing the questionnaire",
    "Utiliser l'application": "Using the app", "Traduire": "Translating",
    "Reprendre un questionnaire": "Reusing a questionnaire", "Référence": "Reference",
}
TEXTES = {
    "fr": {
        "nav": [("Fonctionnalités", "index.html#fonctionnalites"), ("Comment ça marche", "index.html#fonctionnement"),
                ("Application web", "app/"), ("Documentation", "docs/index.html"), ("Télécharger", "index.html#telecharger"),
                ("Assistance", "assistance.html")],
        "navigation": "Navigation principale", "telecharger": "Télécharger", "menu": "Menu",
        "contenu": "Aller au contenu", "autre": ("English", "en"),
        "slogan": "Conception de questionnaires Survey Solutions depuis Excel : vérification, envoi au Designer, "
                  "compilation et traduction hors ligne.",
        "produit": "Produit", "fonctionnalites": "Fonctionnalités", "notes": "Notes de version", "doc": "Documentation",
        "prise": "Prise en main", "reference": "Référence du classeur", "cli": "Ligne de commande", "depannage": "Dépannage",
        "ressources": "Ressources", "assistance": "Assistance", "chiffres": "Chiffres d'utilisation",
        "confidentialite": "Confidentialité",
        "bas": "outil indépendant pour Survey Solutions, non affilié à la Banque mondiale.",
        "bas2": "Survey Solutions est un produit de la Banque mondiale.",
        "permalien": "Lien vers cette section", "rechercher": "Rechercher…",
        "rechercher_aria": "Rechercher dans la documentation", "sommaire_doc": "☰ Sommaire de la documentation",
        "voisines": "Pages voisines", "precedent": "← Précédent", "suivant": "Suivant →",
        "meta": "Documentation d'excel2suso", "sur_page": "Sur cette page", "tableau": "Tableau", "titre": "Documentation excel2suso",
    },
    "en": {
        "nav": [("Features", "index.html#fonctionnalites"), ("How it works", "index.html#fonctionnement"),
                ("Web app", "app/"), ("Documentation", "en/docs/index.html"), ("Download", "index.html#telecharger"),
                ("Support", "assistance.html")],
        "navigation": "Main navigation", "telecharger": "Download", "menu": "Menu",
        "contenu": "Skip to content", "autre": ("Français", "fr"),
        "slogan": "Design Survey Solutions questionnaires in Excel: checking, sending to the Designer, "
                  "compilation and offline translation.",
        "produit": "Product", "fonctionnalites": "Features", "notes": "Release notes", "doc": "Documentation",
        "prise": "Getting started", "reference": "Workbook reference", "cli": "Command line", "depannage": "Troubleshooting",
        "ressources": "Resources", "assistance": "Support", "chiffres": "Usage figures", "confidentialite": "Privacy",
        "bas": "independent tool for Survey Solutions, not affiliated with the World Bank.",
        "bas2": "Survey Solutions is a product of the World Bank.",
        "permalien": "Link to this section", "rechercher": "Search…",
        "rechercher_aria": "Search the documentation", "sommaire_doc": "☰ Documentation contents",
        "voisines": "Neighbouring pages", "precedent": "← Previous", "suivant": "Next →",
        "meta": "excel2suso documentation", "sur_page": "On this page", "tableau": "Table", "titre": "excel2suso documentation",
    },
}
DOCS = {"fr": "docs/", "en": "en/docs/"}

ICONES = {
    "github": '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M12 .5C5.65.5.5 5.65.5 12a11.5 11.5 0 0 0 7.86 10.92c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.53-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.56-.29-5.25-1.28-5.25-5.7 0-1.26.45-2.29 1.19-3.1-.12-.29-.52-1.47.11-3.06 0 0 .97-.31 3.18 1.18a11 11 0 0 1 5.79 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.77.11 3.06.74.81 1.19 1.84 1.19 3.1 0 4.43-2.7 5.4-5.27 5.69.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    "loupe": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
}


# ------------------------------------------------------------------ statistiques
def _module_statistiques():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_statistiques", RACINE / "excel2suso" / "moteur" / "statistiques.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


STATS = _module_statistiques().configuration()


def compter_telechargements():
    """Téléchargements des fichiers publiés (API GitHub des versions) ; None si l'API est injoignable.
    -> {"total", "versions": [{"version", "date", "total", "fichiers": {nom: n}}], "par_type": {type: n}}"""
    import urllib.request
    entetes = {"Accept": "application/vnd.github+json", "User-Agent": "excel2suso-site"}
    if os.environ.get("GITHUB_TOKEN"):
        entetes["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    versions, page_api = [], 1
    try:
        while page_api < 20:
            requete = urllib.request.Request(f"https://api.github.com/repos/{DEPOT.split('github.com/')[1]}/releases"
                                             f"?per_page=100&page={page_api}", headers=entetes)
            with urllib.request.urlopen(requete, timeout=20) as r:
                lot = json.loads(r.read().decode("utf-8"))
            if not lot:
                break
            versions += lot
            page_api += 1
    except Exception as e:  # noqa: BLE001 - site généré sans les chiffres
        print(f"Téléchargements : API GitHub injoignable ({e}) ; page générée sans les chiffres.")
        return None

    def genre(nom):
        n = nom.lower()
        return ("Windows" if "windows" in n else "Python (pip)" if n.endswith((".whl", ".tar.gz")) else
                "Langues" if "langue" in n or n.endswith(".argosmodel") else "Extension" if "extension" in n
                else "Empreintes" if n.startswith("sha256") else "Autre")
    sortie = {"total": 0, "versions": [], "par_type": {}}
    for v in versions:
        if v.get("draft"):
            continue
        fichiers = {a["name"]: a.get("download_count", 0) for a in v.get("assets", [])
                    if not a["name"].lower().startswith("sha256")}
        total = sum(fichiers.values())
        sortie["versions"].append({"version": v.get("tag_name", ""), "date": (v.get("published_at") or "")[:10],
                                   "total": total, "fichiers": fichiers})
        sortie["total"] += total
        for nom, n in fichiers.items():
            sortie["par_type"][genre(nom)] = sortie["par_type"].get(genre(nom), 0) + n
    return sortie


def page_chiffres(index_recherche):
    """chiffres.html : téléchargements par version et par type, fonctions comptées par les statistiques."""
    stats = _module_statistiques()
    c = compter_telechargements()
    if c is None:
        dl = "<p>Les chiffres de téléchargement n'ont pas pu être lus lors de la dernière mise à jour du site.</p>"
    elif not c["versions"]:
        dl = (f'<p>Aucune version n\'est encore publiée sur la <a href="{DEPOT}/releases">page des versions</a> : '
              "les téléchargements y seront comptés dès la première.</p>")
    else:
        types = "".join(f"<tr><td>{html.escape(t)}</td><td class=\"nombre\">{n:,}</td></tr>".replace(",", "\u202f")
                        for t, n in sorted(c["par_type"].items(), key=lambda x: -x[1]))
        lignes = "".join(f"<tr><td>{html.escape(v['version'])}</td><td>{v['date']}</td>"
                         f"<td class=\"nombre\">{v['total']:,}</td></tr>".replace(",", "\u202f") for v in c["versions"])
        dl = (f"<p class=\"chiffre-cle\"><b>{c['total']:,}</b> téléchargements des fichiers publiés</p>".replace(",", "\u202f")
              + f"<h3>Par type de fichier</h3><table><thead><tr><th>Type</th><th>Téléchargements</th></tr></thead>"
              f"<tbody>{types}</tbody></table>"
              f"<h3>Par version</h3><table><thead><tr><th>Version</th><th>Publiée le</th><th>Téléchargements</th>"
              f"</tr></thead><tbody>{lignes}</tbody></table>")
    fonctions = "".join(f"<li><code>{n}</code> : {html.escape(l)}</li>" for n, l in stats.FONCTIONS.items())
    if STATS.get("tableau"):
        usage = (f'<p>Le tableau de bord public des statistiques anonymes est ici : <a href="{html.escape(STATS["tableau"])}">'
                 "fonctions les plus utilisées, interfaces, versions et systèmes</a>.</p>")
    elif STATS.get("goatcounter"):
        usage = "<p>Les statistiques anonymes d'utilisation sont recueillies ; leur tableau de bord n'est pas public.</p>"
    else:
        usage = "<p>Les statistiques anonymes d'utilisation ne sont pas encore activées : aucun compteur n'est configuré.</p>"
    corps = f"""<div class="simple doc">
  <div class="fil"><a href="index.html">Accueil</a><span>/</span><span>Chiffres d'utilisation</span></div>
  <h1>Chiffres d'utilisation</h1>
  <p class="resume">Combien de fois excel2suso a été téléchargé, et quelles fonctions servent le plus, sans rien savoir de vous ni de vos questionnaires.</p>
  <h2 id="telechargements">Téléchargements</h2>
  {dl}
  <p class="aide">Mis à jour à chaque publication du site, et chaque semaine. Les installations depuis le dépôt ou les
  boutiques d'extensions ne sont pas comptées ici.</p>
  <h2 id="utilisation">Fonctions les plus utilisées</h2>
  {usage}
  <p>L'application compte, une fois par lancement et sauf refus, chacune de ces fonctions :</p>
  <ul>{fonctions}</ul>
  <p>Avec le nom de la fonction partent seulement l'interface (bureau, web, ligne de commande), la version et la famille
  du système. Rien sur vos questionnaires, vos serveurs ou votre identité. Voir la
  <a href="confidentialite.html#statistiques">politique de confidentialité</a> pour refuser.</p>
</div>"""
    (SORTIE / "chiffres.html").write_text(page("Chiffres d'utilisation — excel2suso", "Téléchargements et fonctions "
                                                "les plus utilisées d'excel2suso.", corps), encoding="utf-8")
    index_recherche.append({"titre": "Chiffres d'utilisation", "page": "Site", "url": "chiffres.html",
                            "texte": nettoyer(re.sub(r"<[^>]+>", " ", corps))[:600]})


# ------------------------------------------------------------------ outils
def ancre(texte):
    t = unicodedata.normalize("NFKD", re.sub(r"<[^>]+>", "", texte)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "section"


def lire_md(fichier):
    texte = fichier.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"^---\n(.*?)\n---\n", texte, re.S)
    if m:
        for ligne in m.group(1).splitlines():
            cle, _, valeur = ligne.partition(":")
            meta[cle.strip()] = valeur.strip()
        texte = texte[m.end():]
    return meta, texte


def envelopper_tableaux(corps, nom):
    """Tableaux défilants : région nommée et atteignable au clavier (nom unique : numéro et colonnes)."""
    compteur = iter(range(1, 1000))

    def region(m):
        entetes = [nettoyer(re.sub(r"<[^>]+>", "", c)) for c in re.findall(r"<th[^>]*>(.*?)</th>", m.group(0), re.S)]
        libelle = f"{nom} {next(compteur)}" + (" : " if nom == "Tableau" else ": ") + ", ".join(e for e in entetes if e)
        return (f'<div class="tableau" tabindex="0" role="region" aria-label="{html.escape(libelle)}">'
                + m.group(0) + "</div>")
    return re.sub(r"<table>.*?</table>", region, corps, flags=re.S)


def captures(texte, prefixe):
    def figure(m):
        parties = [p.strip() for p in m.group(1).split("|")]
        nom, legende = parties[0], parties[1] if len(parties) > 1 else ""
        classe = ' class="etroite"' if "etroite" in parties[2:] else ""
        return (f'<figure{classe} markdown="0"><img src="{prefixe}images/{nom}" alt="{html.escape(legende)}" loading="lazy">'
                f"<figcaption>{html.escape(legende)}</figcaption></figure>")
    return re.sub(r"^::capture (.+)$", figure, texte, flags=re.M)


def entete(racine, actif="", langue="fr", autre=None):
    t = TEXTES[langue]
    liens = [(n, racine + u) for n, u in t["nav"]]
    actifs = {n: ' class="actif"' if n == actif else "" for n, _ in liens}
    nav = "".join(f'<a href="{u}"{actifs[n]}>{n}</a>' for n, u in liens)
    nom, code = t["autre"]
    if autre is None:                                  # page sans équivalent : accueil de l'autre documentation
        autre = racine + DOCS[code] + "index.html"
    bascule = f'<a class="langue-site" href="{autre}" hreflang="{code}" lang="{code}">{nom}</a>'
    return f"""<header class="entete"><div class="wrap">
<a class="marque" href="{racine}index.html"><img src="{racine}icone-180.png" alt="" width="30" height="30">excel2suso</a>
<nav class="nav" aria-label="{t['navigation']}">{nav}</nav>
<div class="droite">{bascule}<a class="btn primaire petit" href="{VERSIONS}">{t['telecharger']}</a>
<button class="icone-lien menu-mobile" type="button" aria-label="{t['menu']}" aria-expanded="false" style="border:0;background:none;cursor:pointer">{ICONES['menu']}</button></div>
</div></header>"""


def pied(racine, langue="fr"):
    t, d = TEXTES[langue], racine + DOCS[langue]
    return f"""<footer class="pied"><div class="wrap">
<div class="colonnes">
<div><a class="marque" href="{racine}index.html"><img src="{racine}icone-180.png" alt="" width="30" height="30">excel2suso</a>
<p style="max-width:330px;margin:14px 0 0">{t['slogan']}</p></div>
<div><h2>{t['produit']}</h2><ul><li><a href="{racine}index.html#fonctionnalites">{t['fonctionnalites']}</a></li><li><a href="{racine}index.html#telecharger">{t['telecharger']}</a></li><li><a href="{d}notes-de-version.html">{t['notes']}</a></li></ul></div>
<div><h2>{t['doc']}</h2><ul><li><a href="{d}prise-en-main.html">{t['prise']}</a></li><li><a href="{d}questions.html">{t['reference']}</a></li><li><a href="{d}ligne-de-commande.html">{t['cli']}</a></li><li><a href="{d}depannage.html">{t['depannage']}</a></li></ul></div>
<div><h2>{t['ressources']}</h2><ul><li><a href="{racine}assistance.html">{t['assistance']}</a></li><li><a href="{racine}chiffres.html">{t['chiffres']}</a></li><li><a href="{racine}confidentialite.html">{t['confidentialite']}</a></li></ul></div>
</div>
<div class="bas"><span>excel2suso {__version__} — {t['bas']}</span><span>{t['bas2']}</span></div>
</div></footer>"""


def page(titre, description, corps, racine="", actif="", classe_corps="", langue="fr", autre=None):
    alternatives = ""
    if autre:                                          # page traduite : liens hreflang
        alternatives = f'\n<link rel="alternate" hreflang="{TEXTES[langue]["autre"][1]}" href="{autre}">'
    return f"""<!DOCTYPE html>
<html lang="{langue}" data-racine="{racine}"{f' data-statistiques="{STATS["goatcounter"]}"' if STATS.get("goatcounter") else ""}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titre)}</title>
<meta name="description" content="{html.escape(description)}">
<meta property="og:title" content="{html.escape(titre)}">
<meta property="og:description" content="{html.escape(description)}">
<meta property="og:image" content="{racine}icone-512.png">
<meta name="theme-color" content="#1e1b4b">
<link rel="icon" type="image/png" sizes="32x32" href="{racine}icone-32.png">
<link rel="apple-touch-icon" href="{racine}icone-180.png">
<link rel="stylesheet" href="{racine}assets/site.css?v={EMPREINTE}">{alternatives}
</head>
<body{f' class="{classe_corps}"' if classe_corps else ''}>
<a class="sr" href="#contenu">{TEXTES[langue]["contenu"]}</a>
{entete(racine, actif, langue, autre)}
<main id="contenu">
{corps}
</main>
{pied(racine, langue)}
<script src="{racine}assets/site.js?v={EMPREINTE}" defer></script>
</body>
</html>
"""


# ------------------------------------------------------------------ documentation
def documentation(langue="fr"):
    t = TEXTES[langue]
    source = SOURCES / "docs" if langue == "fr" else SOURCES / "docs" / langue
    sortie = SORTIE / DOCS[langue]
    racine = "../" * DOCS[langue].count("/")
    autre_doc = racine + DOCS[t["autre"][1]]
    groupes = (lambda g: g) if langue == "fr" else GROUPES_EN.get
    ordre = [slug for _, slugs in NAVIGATION for slug in slugs]
    pages, index_recherche = {}, []
    for slug in ordre:
        meta, texte = lire_md(source / f"{slug}.md")
        texte = texte.replace("{{version}}", __version__)
        md = markdown.Markdown(extensions=["tables", "fenced_code", "admonition", "md_in_html", "attr_list", "sane_lists",
                                           "toc"],
                               extension_configs={"toc": {"slugify": lambda v, _s: ancre(v), "toc_depth": "2-3",
                                                          "permalink": "#", "permalink_class": "ancre",
                                                          "permalink_title": t["permalien"]}})
        corps = md.convert(captures(texte, racine))
        corps = envelopper_tableaux(corps, t["tableau"])
        pages[slug] = (meta, corps, md.toc_tokens)
        # recherche : une entrée par page, puis par titre de section
        sections = re.split(r"^(#{2,3}) (.+)$", texte, flags=re.M)
        index_recherche.append({"titre": meta["titre"], "page": "Documentation", "url": f"{DOCS[langue]}{slug}.html",
                                "texte": nettoyer(meta.get("resume", "") + " " + sections[0])})
        jetons = [t for t in aplatir(md.toc_tokens)]
        for k in range(1, len(sections), 3):
            nom, contenu = sections[k + 1].strip(), sections[k + 2] if k + 2 < len(sections) else ""
            ident = next((t["id"] for t in jetons if t["name"] == nom or ancre(t["name"]) == ancre(nom)), ancre(nom))
            index_recherche.append({"titre": nom, "page": meta["titre"], "url": f"{DOCS[langue]}{slug}.html#{ident}",
                                    "texte": nettoyer(contenu)[:600]})
    sortie.mkdir(parents=True, exist_ok=True)
    for k, slug in enumerate(ordre):
        meta, corps, toc = pages[slug]
        groupe = groupes(next(g for g, s in NAVIGATION if slug in s))
        avant = ordre[k - 1] if k > 0 else None
        apres = ordre[k + 1] if k + 1 < len(ordre) else None
        barre = "".join(
            f'<div class="groupe-doc"><h2>{groupes(g)}</h2>' + "".join(
                f'<a href="{s}.html"{ACTIF if s == slug else ""}>{pages[s][0]["titre"]}</a>'
                for s in slugs) + "</div>" for g, slugs in NAVIGATION)
        sommaire = "".join(f'<li><a href="#{t["id"]}">{t["name"]}</a>' + (
            "<ul>" + "".join(f'<li><a href="#{e["id"]}">{e["name"]}</a></li>' for e in t["children"]) + "</ul>"
            if t["children"] else "") + "</li>" for t in toc)
        suite = f'<nav class="suite" aria-label="{t["voisines"]}">'
        if avant:
            suite += f'<a href="{avant}.html"><small>{t["precedent"]}</small>{pages[avant][0]["titre"]}</a>'
        if apres:
            suite += f'<a class="apres" href="{apres}.html"><small>{t["suivant"]}</small>{pages[apres][0]["titre"]}</a>'
        suite += "</nav>"
        contenu = f"""<div class="doc-cadre">
<aside class="barre-doc" aria-label="Documentation">
<div class="recherche">{ICONES['loupe']}<input id="recherche" type="search" placeholder="{t['rechercher']}" autocomplete="off" aria-label="{t['rechercher_aria']}"><kbd>Ctrl K</kbd>
<div id="resultats" class="resultats" role="listbox"></div></div>
{barre}
</aside>
<article class="doc">
<button class="btn petit bouton-barre" type="button" aria-expanded="false">{t['sommaire_doc']}</button>
<div class="fil"><a href="index.html">Documentation</a><span>/</span><span>{groupe}</span></div>
<h1>{meta['titre']}</h1>
<p class="resume">{meta.get('resume', '')}</p>
{corps}
{suite}
<p class="meta">{t['meta']} {__version__}</p>
</article>
<aside class="sommaire" aria-label="{t['sur_page']}">{f"<h2>{t['sur_page']}</h2><ul>" + sommaire + '</ul>' if sommaire else ''}</aside>
</div>"""
        (sortie / f"{slug}.html").write_text(
            page(f"{meta['titre']} — {t['titre']}", meta.get("resume", ""), contenu, racine=racine,
                 actif="Documentation", langue=langue, autre=f"{autre_doc}{slug}.html"), encoding="utf-8")
    return index_recherche


ACTIF = ' class="actif" aria-current="page"'


def aplatir(jetons):
    for t in jetons:
        yield t
        yield from aplatir(t.get("children", []))


def nettoyer(texte):
    texte = re.sub(r"^::capture .*$", "", texte, flags=re.M)
    texte = re.sub(r"<[^>]+>|[`*|#>!]|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


# ------------------------------------------------------------------ pages simples
def pages_simples(index_recherche):
    infos = {
        "index": ("excel2suso — Questionnaires Survey Solutions depuis Excel",
                  "Concevez vos questionnaires Survey Solutions dans Excel : excel2suso les vérifie, les envoie au Designer, "
                  "lance la compilation et les traduit hors ligne.", ""),
        "confidentialite": ("Confidentialité — excel2suso", "Politique de confidentialité d'excel2suso.", ""),
        "assistance": ("Assistance — excel2suso", "Obtenir de l'aide sur excel2suso.", "Assistance"),
        "extension": ("Extension excel2suso — envoyer depuis le navigateur",
                      "L'extension qui permet à l'application web d'excel2suso d'envoyer au Designer et de lire Headquarters.",
                      "Application web"),
        "404": ("Page introuvable — excel2suso", "Cette page n'existe pas.", ""),
    }
    for nom, (titre, description, actif) in infos.items():
        corps = (SOURCES / "pages" / f"{nom}.html").read_text(encoding="utf-8")
        corps = corps.replace("{{version}}", __version__).replace("{{depot}}", DEPOT).replace("{{versions}}", VERSIONS)
        racine = "/excel2suso/" if nom == "404" else ""          # la page 404 est servie à n'importe quelle adresse
        (SORTIE / f"{nom}.html").write_text(page(titre, description, corps, racine=racine, actif=actif), encoding="utf-8")
        if nom in ("confidentialite", "assistance", "extension"):
            index_recherche.append({"titre": titre.split(" — ")[0], "page": "Site", "url": f"{nom}.html",
                                    "texte": nettoyer(re.sub(r"<[^>]+>", " ", corps))[:600]})


def images():
    """Captures réelles de l'application, réduites pour le web."""
    from PIL import Image
    dest = SORTIE / "images"
    dest.mkdir(parents=True, exist_ok=True)
    for f in sorted((RACINE / "docs" / "captures").glob("*.png")):
        im = Image.open(f)
        if im.width > 1600:
            im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS)
        if im.mode == "RGBA":
            fond = Image.new("RGB", im.size, "white")
            fond.paste(im, mask=im.split()[3])
            im = fond
        im.convert("RGB").save(dest / f.name, optimize=True)


def application_web():
    """Copie l'application web (PWA) dans site/app, avec le moteur Python zippé pour Pyodide."""
    dest = SORTIE / "app"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(RACINE / "excel2suso" / "web" / "static", dest)
    shutil.copytree(RACINE / "excel2suso" / "interface" / "ressources" / "polices", dest / "polices")
    shutil.copy(RACINE / "excel2suso" / "moteur" / "ressources" / "en.json", dest / "en.json")   # interface en anglais
    sw = dest / "sw.js"
    sw.write_text(sw.read_text(encoding="utf-8").replace("__VERSION__", __version__), encoding="utf-8")
    # politique de sécurité : empreinte du script de l'aperçu (même calcul que Apercu.empreinte_script)
    import base64
    import hashlib
    source = (RACINE / "excel2suso" / "moteur" / "ressources" / "apercu.js").read_text(encoding="utf-8")
    chaines = json.loads((RACINE / "excel2suso" / "moteur" / "ressources" / "apercu_en.json").read_text(encoding="utf-8"))["chaines"]
    anglais = source                                   # même calcul que Apercu.script("en")
    for fr, en in sorted(chaines.items(), key=lambda x: -len(x[0])):
        anglais = anglais.replace(json.dumps(fr, ensure_ascii=False), json.dumps(en, ensure_ascii=False))
    empreintes = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(("\n" + s + "\n").encode("utf-8")).digest()).decode() + "'"
                          for s in (source, anglais))
    index = dest / "index.html"
    index.write_text(index.read_text(encoding="utf-8").replace("'__APERCU__'", empreintes)
                     .replace("__STATS__", STATS.get("goatcounter", "")), encoding="utf-8")
    sys.path.insert(0, str(RACINE))
    import importlib.util
    spec = importlib.util.spec_from_file_location("_zip_moteur", RACINE / "excel2suso" / "web" / "empaquetage.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    (dest / "moteur.zip").write_bytes(module.zip_moteur(RACINE / "excel2suso"))
    # extension du navigateur, téléchargeable : dossier à charger dans Chrome / Edge, paquet Firefox
    import zipfile
    ext = SORTIE / "extension"
    shutil.rmtree(ext, ignore_errors=True)
    ext.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("_paquets", SOURCES.parent / "extension" / "empaqueter.py")
    paquets = importlib.util.module_from_spec(spec); spec.loader.exec_module(paquets)
    with zipfile.ZipFile(ext / f"excel2suso-extension-{__version__}.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("excel2suso-extension/manifest.json",
                   json.dumps(paquets.manifeste("chrome"), ensure_ascii=False, indent=2) + "\n")
        for f, rel in paquets.fichiers():
            z.write(f, f"excel2suso-extension/{rel}")
    paquets.empaqueter(ext, construire=False)              # paquets des boutiques, au même endroit


def main():
    SORTIE.mkdir(exist_ok=True)
    for ancien in ("docs", "assets", "en"):
        shutil.rmtree(SORTIE / ancien, ignore_errors=True)
    shutil.copytree(SOURCES / "assets", SORTIE / "assets")
    images()
    application_web()
    index_recherche = documentation()
    index_anglais = documentation("en")
    pages_simples(index_recherche)
    page_chiffres(index_recherche)
    (SORTIE / "docs" / "recherche.json").write_text(json.dumps(index_recherche, ensure_ascii=False), encoding="utf-8")
    (SORTIE / "en" / "docs" / "recherche.json").write_text(json.dumps(index_anglais, ensure_ascii=False),
                                                            encoding="utf-8")
    (SORTIE / ".nojekyll").write_text("", encoding="utf-8")
    n = len(list((SORTIE / "docs").glob("*.html"))) + len(list((SORTIE / "en" / "docs").glob("*.html")))
    print(f"Site généré dans {SORTIE} : {n} pages de documentation, {len(index_recherche)} entrées de recherche.")


if __name__ == "__main__":
    main()
