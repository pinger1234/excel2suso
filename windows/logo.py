"""Logo excel2suso : monogramme x2s (blanc, « 2 » ambre) sur carré arrondi bleu nuit."""
from PIL import Image, ImageDraw, ImageFont
NUIT, AMBRE, BLANC = (30, 27, 75), (251, 191, 36), (255, 255, 255)
POLICE = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"

def monogramme(taille, fond=True, petit=None):
    petit = taille <= 32 if petit is None else petit
    S = 1024                                         # dessin à 1024 px puis réduction
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if fond:
        d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * (0.16 if petit else 0.22)), fill=NUIT)
    hauteur = 0.56 if petit else 0.44                # en petit, les lettres prennent plus de place
    f = ImageFont.truetype(POLICE, int(S * hauteur))
    morceaux = [("x", BLANC), ("2", AMBRE), ("s", BLANC)]
    serre = -int(S * (0.035 if petit else 0.02))
    largeurs = [d.textlength(t, font=f) for t, _ in morceaux]
    total = sum(largeurs) + serre * 2
    if petit:                                        # tenir dans 92 % de la largeur
        while total > S * 0.92:
            f = ImageFont.truetype(POLICE, int(f.size * 0.97))
            largeurs = [d.textlength(t, font=f) for t, _ in morceaux]
            total = sum(largeurs) + serre * 2
    x = (S - total) / 2
    _, haut, _, bas = d.textbbox((0, 0), "x2s", font=f, anchor="ls")
    y = S / 2 - (haut + bas) / 2
    for (t, c), l in zip(morceaux, largeurs):
        d.text((x, y), t, font=f, fill=c, anchor="ls")
        x += l + serre
    return im.resize((taille, taille), Image.LANCZOS)

if __name__ == "__main__":
    import sys
    sortie = sys.argv[1] if len(sys.argv) > 1 else "."
    apercu = Image.new("RGB", (760, 300), (244, 245, 250))
    x = 20
    for t in (256, 128, 64, 48, 32, 24, 16):
        apercu.paste(monogramme(t), (x, 20), monogramme(t)); x += t + 16
    x = 20
    for t in (48, 32, 24, 16):
        g = monogramme(t).resize((t * 4, t * 4), Image.NEAREST)
        apercu.paste(g, (x, 300 - t * 4 - 10 if t*4 < 280 else 20), g); x += t * 4 + 16
    apercu.save(f"{sortie}/apercu.png")
