"""Images : fabrication de PNG valides (exemple) et contrôle des fichiers avant envoi au Designer."""

import os
import re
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


# ---------------------------------------------------------------- préparation à l'envoi
# Blocs de texte d'un PNG (commentaires, métadonnées XMP d'Adobe, de Canva…) : sans effet sur l'image affichée.
_PNG_TEXTES = {b"tEXt", b"zTXt", b"iTXt"}
# Segments d'un JPEG sans effet sur l'image : XMP (texte XML), Photoshop (IPTC) et commentaires. EXIF est gardé
# (sens de la photo), comme le profil de couleurs.
_XMP = (b"http://ns.adobe.com/xap/1.0/\x00", b"http://ns.adobe.com/xmp/extension/\x00")


def _png_sans_textes(contenu):
    sortie, i = [contenu[:8]], 8
    while i + 12 <= len(contenu):
        n = struct.unpack(">I", contenu[i:i + 4])[0]
        bloc = contenu[i:i + 12 + n]
        if len(bloc) < 12 + n:
            return contenu                        # PNG tronqué : envoyé tel quel (la vérification l'a signalé)
        if contenu[i + 4:i + 8] not in _PNG_TEXTES:
            sortie.append(bloc)
        i += 12 + n
    return b"".join(sortie) + contenu[i:]


def _jpeg_sans_textes(contenu):
    sortie, i = [contenu[:2]], 2
    while i + 4 <= len(contenu) and contenu[i] == 0xFF:
        marqueur = contenu[i + 1]
        if marqueur == 0xFF:                      # octet de remplissage
            sortie.append(contenu[i:i + 1])
            i += 1
            continue
        if marqueur in (0xD8, 0x01) or 0xD0 <= marqueur <= 0xD7:
            sortie.append(contenu[i:i + 2])
            i += 2
            continue
        n = struct.unpack(">H", contenu[i + 2:i + 4])[0]
        segment = contenu[i:i + 2 + n]
        if marqueur == 0xDA:                      # début des données d'image : tout le reste est gardé
            return b"".join(sortie) + contenu[i:]
        charge = segment[4:]
        inutile = (marqueur == 0xFE or marqueur == 0xED
                   or (marqueur == 0xE1 and charge.startswith(_XMP)))
        if not inutile:
            sortie.append(segment)
        i += 2 + n
    return contenu                                # structure inattendue : envoyé tel quel


def sans_metadonnees(contenu):
    """Retire d'une image PNG ou JPEG ses métadonnées textuelles (XMP, commentaires, IPTC), sans toucher aux pixels.
    Ces textes n'apparaissent pas dans le questionnaire ; certains pare-feu de serveurs prennent leur XML pour une
    attaque et bloquent l'envoi. Les autres formats sont rendus tels quels."""
    try:
        if contenu.startswith(b"\x89PNG\r\n\x1a\n"):
            return _png_sans_textes(contenu)
        if contenu.startswith(b"\xff\xd8\xff"):
            return _jpeg_sans_textes(contenu)
    except (struct.error, IndexError):
        pass
    return contenu


def nom_de_fichier_sur(nom):
    """Nom de fichier en lettres ASCII, chiffres, « . », « _ » et « - » (« Carte d'école.PNG » -> « Carte_d_ecole.PNG »).
    Les apostrophes, guillemets, points-virgules et accents d'un nom de fichier font refuser l'envoi par certains
    pare-feu de serveurs."""
    import unicodedata
    base, extension = os.path.splitext(os.path.basename(nom))
    def nettoyer(texte):
        texte = "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))
        return re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9._-]", "_", texte)).strip("._")
    extension = nettoyer(extension[1:])
    return (nettoyer(base) or "image") + ("." + extension if extension else "")
