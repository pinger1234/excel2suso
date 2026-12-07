"""Construit les polices d'icônes d'excel2suso, partagées par l'application de bureau et l'application web.

Les symboles de l'interface (⌂ ☰ 🖼 ⛔ 🌐 🚀 💾 …) étaient dessinés par la police du système : leur aspect changeait
d'un ordinateur et d'un navigateur à l'autre. Ce script en fait des polices embarquées, sous-ensembles des polices
libres Noto (licence SIL OFL 1.1), avec exactement les symboles utilisés par l'interface. Les deux applications les
placent en tête de leur liste de polices : chaque symbole a le même dessin partout.

    python outils/polices/construire_icones.py      (réseau nécessaire : téléchargement des polices Noto)

Sortie : excel2suso/interface/ressources/polices/ (x2s-icones-N.ttf, icones.css, OFL.txt)."""
import re
import sys
import tempfile
import unicodedata
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "excel2suso" / "interface" / "ressources" / "polices"
G = "https://github.com/google/fonts/raw/main/ofl/"
# ordre de priorité : la première police qui contient le symbole le dessine (les emoji d'abord par Noto Emoji)
SOURCES = [
    ("emoji", G + "notoemoji/NotoEmoji%5Bwght%5D.ttf", {"wght": 500}),
    ("symboles2", G + "notosanssymbols2/NotoSansSymbols2-Regular.ttf", None),
    ("symboles", G + "notosanssymbols/NotoSansSymbols%5Bwght%5D.ttf", {"wght": 400}),
    ("maths", G + "notosansmath/NotoSansMath-Regular.ttf", None),
    ("texte", G + "notosans/NotoSans%5Bwdth%2Cwght%5D.ttf", {"wdth": 100, "wght": 400}),
]
LICENCE = G + "notoemoji/OFL.txt"
FICHIERS = [RACINE / "excel2suso" / "web" / "static" / n for n in ("app.js", "index.html")] \
    + sorted((RACINE / "excel2suso" / "interface").rglob("*.py"))


def symboles():
    """Les symboles de l'interface : catégories Unicode So (symboles) et Sm (flèches, opérateurs), hors ASCII."""
    trouves = set()
    for f in FICHIERS:
        for c in f.read_text(encoding="utf-8"):
            if ord(c) > 0x7F and unicodedata.category(c) in ("So", "Sm") and c not in "±×÷¬°":
                trouves.add(ord(c))
    trouves |= {ord(c) for c in "•…→←↑↓✓✗✕ℹ§"}          # ℹ et § : symboles de types de lignes
    return sorted(trouves)


def telecharger(url, dossier):
    chemin = Path(dossier) / re.sub(r"[^A-Za-z0-9.]", "_", url.rsplit("/", 1)[1])
    with urllib.request.urlopen(url, timeout=120) as r:
        chemin.write_bytes(r.read())
    return chemin


ALIAS = {0xFF0B: 0x2B}          # ＋ (plus pleine chasse) : dessiné comme le + de Noto Sans Math


def rendre_couleur(police):
    """Déclare la police comme police « couleur » (table COLR v0), chaque glyphe étant sa propre couche peinte
    dans la couleur du texte (indice de palette 0xFFFF). L'aspect reste monochrome, mais les emoji
    (🌐 ⛔ 📄 🚀…) sont alors acceptés par les moteurs qui réservent les emoji aux polices couleur (Qt 6.9+)."""
    from fontTools.colorLib.builder import buildCOLR, buildCPAL
    glyphes = [g for g in police.getGlyphOrder() if g != ".notdef"]
    police["COLR"] = buildCOLR({g: [(g, 0xFFFF)] for g in glyphes}, version=0)
    police["CPAL"] = buildCPAL([[(0.0, 0.0, 0.0, 1.0)]])


def emoji_prioritaire(cp):
    return cp >= 0x1F000 or cp in (0x26D4, 0x2728, 0x2B50, 0x231B, 0x23F3)


def main():
    voulus = symboles()
    SORTIE.mkdir(parents=True, exist_ok=True)
    for vieux in SORTIE.glob("x2s-icones-*.ttf"):
        vieux.unlink()
    with tempfile.TemporaryDirectory() as tmp:
        polices = []
        for nom, url, axes in SOURCES:
            f = TTFont(telecharger(url, tmp))
            if axes:
                f = instancer.instantiateVariableFont(f, axes)
            polices.append((nom, f, set(f.getBestCmap())))
        attribution, absents = {}, []
        for cp in voulus:
            ordre = polices if emoji_prioritaire(cp) else polices[1:] + polices[:1]
            source = next((n for n, _, cmap in ordre if cp in cmap), None)
            alias = ALIAS.get(cp)
            if not source and alias:
                source = next((n for n, _, cmap in polices[1:] if alias in cmap), None)
            if source:
                attribution.setdefault(source, []).append(cp)
            else:
                absents.append(cp)
        css, numero = [], 0
        for nom, police, _ in polices:
            cps = attribution.get(nom)
            if not cps:
                continue
            numero += 1
            famille = f"x2s Icones {numero}"
            options = subset.Options()
            options.layout_features = ["*"]
            options.name_IDs = ["*"]
            options.notdef_outline = True
            options.drop_tables += ["DSIG"]
            s = subset.Subsetter(options)
            cmap_avant = police.getBestCmap()
            alias = {cp: ALIAS[cp] for cp in cps if cp not in cmap_avant and ALIAS.get(cp) in cmap_avant}
            s.populate(unicodes=cps + list(alias.values()))
            s.subset(police)
            for table in police["cmap"].tables:          # l'alias prend le dessin, l'original est retiré
                if table.isUnicode():
                    for cp, source in alias.items():
                        if source in table.cmap:
                            table.cmap[cp] = table.cmap.pop(source)
            for rec in police["name"].names:
                if rec.nameID in (1, 4, 16):
                    rec.string = famille
                elif rec.nameID == 6:
                    rec.string = famille.replace(" ", "")
                elif rec.nameID in (2, 17):
                    rec.string = "Regular"
            if nom == "emoji":
                rendre_couleur(police)
            fichier = SORTIE / f"x2s-icones-{numero}.ttf"
            police.save(fichier)
            plages = ",".join(f"U+{cp:X}" for cp in cps)
            css.append(f'@font-face {{ font-family: "x2s Icones"; src: url("{fichier.name}") format("truetype"); '
                       f'unicode-range: {plages}; font-display: block; }}')
            print(f"{fichier.name} ({nom}) : {''.join(chr(c) for c in cps)}")
        (SORTIE / "icones.css").write_text("/* généré par outils/polices/construire_icones.py */\n" + "\n".join(css) + "\n", encoding="utf-8")
        (SORTIE / "OFL.txt").write_bytes(Path(telecharger(LICENCE, tmp)).read_bytes())
        if absents:
            print("Absents des polices Noto :", " ".join(f"{chr(c)} U+{c:04X}" for c in absents))
    return 0


if __name__ == "__main__":
    sys.exit(main())
