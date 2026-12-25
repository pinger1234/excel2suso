"""Envoi d'images au Designer derrière un pare-feu applicatif (WAF) : faux Designer, aucun réseau.

  1. métadonnées textuelles retirées des PNG et JPEG, pixels inchangés ; noms de fichiers sûrs ;
  2. forme de l'envoi d'une image, comme l'éditeur du Designer : « file » puis « command », sans « fileName » ni
     « oldAttachmentId » vide, nom de fichier ASCII ; même forme dans l'application web (requêtes du navigateur) ;
  3. images bloquées par le pare-feu : l'envoi continue sans elles, message clair avec la référence du blocage ;
  4. autre fichier bloqué (liste de catégories) : arrêt, message clair, sans la page HTML du pare-feu.

    python tests/pare_feu_test.py
"""
import io
import os
import re
import struct
import sys
import tempfile
import zlib

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import faux_designer  # noqa: E402
from excel2suso import Classeur, Validateur, __version__  # noqa: E402
from excel2suso.moteur.designer import ClientDesigner, ErreurDesigner  # noqa: E402
from excel2suso.moteur.envoi import Envoi  # noqa: E402
from excel2suso.moteur.images import nom_de_fichier_sur, sans_metadonnees  # noqa: E402
from excel2suso.web import requetes_navigateur  # noqa: E402

ECHECS = []


def verifier(libelle, condition, detail=""):
    if not condition:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, detail)


def bloc_png(genre, donnees):
    return struct.pack(">I", len(donnees)) + genre + donnees + struct.pack(">I", zlib.crc32(genre + donnees) & 0xFFFFFFFF)


XMP = (b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
       b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
       b'onload="alert(1)"/></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')


def images():
    from PIL import Image
    image = Image.new("RGB", (17, 9), (200, 30, 90))
    for x in range(17):
        image.putpixel((x, 4), (x * 10, 255 - x * 10, 40))
    # PNG avec XMP (iTXt), commentaire (tEXt) et texte compressé (zTXt)
    tampon = io.BytesIO()
    image.save(tampon, "PNG")
    png = tampon.getvalue()
    fin = png.index(b"IEND") - 4
    png = (png[:fin] + bloc_png(b"iTXt", b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + XMP)
           + bloc_png(b"tEXt", b"Comment\x00<script>x</script>") + bloc_png(b"zTXt", b"Note\x00\x00" + zlib.compress(b"'; --"))
           + png[fin:])
    net = sans_metadonnees(png)
    verifier("PNG : XMP et commentaires retirés", b"xmpmeta" not in net and b"<script>" not in net and b"zTXt" not in net)
    verifier("PNG : pixels inchangés", Image.open(io.BytesIO(net)).convert("RGB").tobytes() == image.tobytes())
    verifier("PNG sans métadonnées : rendu tel quel", sans_metadonnees(net) == net)

    # JPEG avec EXIF (gardé : sens de la photo), XMP (APP1), Photoshop (APP13) et commentaire (COM)
    exif = Image.Exif()
    exif[0x0112] = 6                       # orientation
    tampon = io.BytesIO()
    image.save(tampon, "JPEG", quality=90, exif=exif.tobytes())
    jpeg = tampon.getvalue()
    segment = lambda m, charge: b"\xff" + bytes([m]) + struct.pack(">H", len(charge) + 2) + charge  # noqa: E731
    jpeg = (jpeg[:2] + segment(0xE1, b"http://ns.adobe.com/xap/1.0/\x00" + XMP)
            + segment(0xED, b"Photoshop 3.0\x008BIM") + segment(0xFE, b"<svg onload=alert(1)>") + jpeg[2:])
    net = sans_metadonnees(jpeg)
    verifier("JPEG : XMP, Photoshop et commentaire retirés",
             b"xmpmeta" not in net and b"Photoshop" not in net and b"<svg" not in net)
    verifier("JPEG : EXIF gardé (orientation)", Image.open(io.BytesIO(net)).getexif().get(0x0112) == 6)
    verifier("JPEG : pixels inchangés", Image.open(io.BytesIO(net)).tobytes() == Image.open(io.BytesIO(jpeg)).tobytes())
    verifier("autre format : inchangé", sans_metadonnees(b"GIF89a...") == b"GIF89a...")

    for nom, attendu in (("Carte d'école.PNG", "Carte_d_ecole.PNG"), ("logo.png", "logo.png"),
                         ('Région ; "test".jpg', "Region_test.jpg"), ("photo 1 (copie).jpeg", "photo_1_copie.jpeg")):
        verifier(f"nom sûr : {nom}", nom_de_fichier_sur(nom) == attendu, nom_de_fichier_sur(nom))


def classeur(dossier):
    from excel2suso.moteur.cli import main as cli
    chemin = os.path.join(dossier, "exemple.xlsx")
    cli([chemin, "--modele", "--sans-statistiques"])
    os.rename(os.path.join(dossier, "images", "logo.png"), os.path.join(dossier, "images", "Logo d'école.png"))
    import openpyxl                         # nom de fichier avec apostrophe et accent, dans la feuille images
    classeur_xl = openpyxl.load_workbook(chemin)
    for ligne in classeur_xl["images"].iter_rows():
        for cellule in ligne:
            if isinstance(cellule.value, str) and cellule.value.endswith("logo.png"):
                cellule.value = cellule.value.replace("logo.png", "Logo d'école.png")
    classeur_xl.save(chemin)
    valide = Validateur(Classeur.lire(chemin)).valider()
    return valide


def parties(envoi):
    limite = re.search(r"boundary=(.+)", envoi["entetes"]["Content-Type"]).group(1).encode()
    sortie = []
    for partie in envoi["corps"].split(b"--" + limite)[1:-1]:
        tete = partie.partition(b"\r\n\r\n")[0].decode("utf-8", "replace")
        sortie.append((re.search(r'name="([^"]+)"', tete).group(1), re.search(r'filename="([^"]*)"', tete)))
    return sortie


def forme(libelle, envoi):
    champs = parties(envoi)
    noms = [n for n, _ in champs]
    verifier(f"{libelle} : « file » puis « command », sans « fileName »", noms == ["file", "command"], noms)
    fichier = champs[0][1].group(1) if champs and champs[0][1] else ""
    verifier(f"{libelle} : nom de fichier ASCII sûr", re.fullmatch(r"[A-Za-z0-9._-]+", fichier) is not None, fichier)
    commande = envoi["corps"].split(b'name="command"\r\n\r\n')[1].split(b"\r\n")[0]
    verifier(f"{libelle} : pas d'oldAttachmentId vide", b"oldAttachmentId" not in commande, commande)


def main():
    images()
    faux_designer.start(8796)
    url = "http://127.0.0.1:8796"
    dossier = tempfile.mkdtemp(prefix="excel2suso-waf-")
    valide = classeur(dossier)

    # 2. forme de l'envoi (application de bureau et ligne de commande : requests)
    client = ClientDesigner(url, "moi", "secret")
    qid = client.creer_questionnaire("Pare-feu", "pare_feu")
    del faux_designer.ENVOIS[:]
    assert Envoi(client, valide, qid, "nouveau").executer()
    image = next(e for e in faux_designer.ENVOIS if e["chemin"].endswith("/attachment"))
    forme("bureau", image)
    verifier("User-Agent : version réelle", image["entetes"].get("User-Agent") == f"excel2suso/{__version__}",
             image["entetes"].get("User-Agent"))
    verifier("images envoyées sans pare-feu", sorted(faux_designer.S["qs"][qid]["att"].values()) == ["logo", "toit_tole"])

    # même forme dans l'application web (requêtes du navigateur, via l'extension)
    corps, type_ = requetes_navigateur._multipart(None, [("file", ("Logo d'école.png", b"PNG", "image/png")),
                                                        ("command", (None, '{"attachmentName": "logo"}'))])
    noms = [n for n, _ in parties({"entetes": {"Content-Type": type_}, "corps": corps})]
    verifier("web : champs dans l'ordre donné", noms == ["file", "command"], noms)

    # 3. images bloquées : l'envoi continue sans elles
    faux_designer.PARE_FEU.add("attachment")
    journal = []
    qid = client.creer_questionnaire("Pare-feu 2", "pare_feu_2")
    envoi = Envoi(client, valide, qid, "nouveau", journal=journal.append)
    verifier("images bloquées : envoi terminé", envoi.executer() is True)
    q = faux_designer.S["qs"][qid]
    verifier("images bloquées : aucune image", not q["att"])
    verifier("images bloquées : le reste est envoyé", len(q["cats"]) >= 1 and len(q["ent"]) > 10, (len(q["cats"]), len(q["ent"])))
    verifier("images bloquées : deux images notées", [n for n, _, _ in envoi.images_bloquees] == ["logo", "toit_tole"],
             envoi.images_bloquees)
    texte = "\n".join(journal)
    verifier("images bloquées : message par image avec la référence",
             "Image « logo » (Logo d'école.png) non envoyée" in texte and "7f3a9c2e-51d4-4b8e-9a10-6c2f0e8b4d21" in texte, texte)
    verifier("images bloquées : résumé et conseil", "2 image(s) non envoyée(s)" in texte and "panneau Images" in texte, texte)
    verifier("images bloquées : pas de HTML dans le journal", "<" not in texte and "--bg" not in texte, texte)

    # 4. liste de catégories bloquée : arrêt avec un message clair
    faux_designer.PARE_FEU.clear()
    faux_designer.PARE_FEU.add("categories")
    qid = client.creer_questionnaire("Pare-feu 3", "pare_feu_3")
    try:
        Envoi(client, valide, qid, "nouveau").executer()
        verifier("catégories bloquées : arrêt", False)
    except ErreurDesigner as e:
        message = str(e)
        verifier("catégories bloquées : message clair",
                 "bloqué par le pare-feu du serveur du Designer" in message and "Request Blocked by WAF" in message
                 and "référence 7f3a9c2e-51d4-4b8e-9a10-6c2f0e8b4d21" in message and "commandes passées" in message, message)
        verifier("catégories bloquées : pas de HTML", "<" not in message and "--bg" not in message, message)
    faux_designer.PARE_FEU.clear()

    if ECHECS:
        sys.exit(f"{len(ECHECS)} échec(s)")
    print("OK : envoi d'images derrière un pare-feu (métadonnées retirées, forme de l'éditeur du Designer, images "
          "bloquées sautées, messages clairs)")


if __name__ == "__main__":
    main()
