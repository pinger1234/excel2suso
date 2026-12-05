"""Images : fabrication de PNG valides (exemple) et contrôle des fichiers avant envoi au Designer."""

import os
import struct
import zlib


def png(largeur, hauteur, couleur_de):
    """Fabrique un PNG RGB valide ; couleur_de(x, y) -> (r, g, b). Sans bibliothèque externe."""
    def bloc(genre, donnees):
        return (struct.pack(">I", len(donnees)) + genre + donnees
                + struct.pack(">I", zlib.crc32(genre + donnees) & 0xFFFFFFFF))
    brut = b"".join(b"\x00" + bytes(c for x in range(largeur) for c in couleur_de(x, y)) for y in range(hauteur))
    return (b"\x89PNG\r\n\x1a\n"
            + bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0))
            + bloc(b"IDAT", zlib.compress(brut, 9))
            + bloc(b"IEND", b""))


def _png_valide(contenu):
    """Vérifie la signature, les sommes de contrôle et la décompression d'un PNG -> message d'erreur ou None."""
    if not contenu.startswith(b"\x89PNG\r\n\x1a\n"):
        return "ce n'est pas un vrai fichier PNG"
    i, idat, vu_ihdr, vu_iend = 8, b"", False, False
    while i + 12 <= len(contenu):
        n = struct.unpack(">I", contenu[i:i + 4])[0]
        genre, donnees = contenu[i + 4:i + 8], contenu[i + 8:i + 8 + n]
        if i + 12 + n > len(contenu):
            return "fichier PNG tronqué"
        crc = struct.unpack(">I", contenu[i + 8 + n:i + 12 + n])[0]
        if zlib.crc32(genre + donnees) & 0xFFFFFFFF != crc:
            return f"fichier PNG endommagé (bloc {genre.decode('latin-1')})"
        vu_ihdr |= genre == b"IHDR"
        vu_iend |= genre == b"IEND"
        if genre == b"IDAT":
            idat += donnees
        i += 12 + n
    if not (vu_ihdr and idat and vu_iend):
        return "fichier PNG incomplet"
    try:
        zlib.decompress(idat)
    except zlib.error:
        return "fichier PNG endommagé (données d'image illisibles)"
    return None


SIGNATURES = {
    ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
    ".gif": (b"GIF87a", b"GIF89a"), ".bmp": (b"BM",),
}


def verifier_image(chemin):
    """-> None si le fichier est une image lisible, sinon la raison (en français)."""
    extension = os.path.splitext(chemin)[1].lower()
    try:
        with open(chemin, "rb") as f:
            contenu = f.read()
    except OSError as e:
        return f"lecture impossible ({e})"
    if not contenu:
        return "fichier vide"
    if extension == ".png":
        return _png_valide(contenu)
    if extension in SIGNATURES:
        if not contenu.startswith(SIGNATURES[extension]):
            return f"le contenu ne correspond pas à un fichier {extension[1:].upper()}"
        if extension in (".jpg", ".jpeg") and not contenu.rstrip(b"\x00").endswith(b"\xff\xd9"):
            return "fichier JPEG tronqué"
        return None
    if extension == ".svg":
        debut = contenu[:2048].lower()
        return None if b"<svg" in debut else "ce n'est pas un fichier SVG"
    return None
