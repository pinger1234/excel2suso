"""Pyodide et roues Python servis depuis l'origine de l'application, après vérification de leur empreinte.

L'application web charge Python (Pyodide) et quelques roues (openpyxl, pdfminer.six…) depuis le dossier « pyodide/ »
de son propre site, jamais directement d'un CDN :
  - sur le site (GitHub Pages), ce dossier est préparé au déploiement : python -m excel2suso.web.pyodide_local DOSSIER ;
  - avec le serveur excel2suso-web, chaque fichier est téléchargé à la première demande, vérifié, puis gardé en cache.
Chaque fichier est comparé à son empreinte SHA-256 (static/integrite.json pour Pyodide et les roues, pyodide-lock.json
— lui-même vérifié — pour les paquets de Pyodide). Un fichier dont l'empreinte diffère est refusé.
Seuls les noms connus sont servis : aucune autre adresse ne peut être demandée par ce biais."""
import hashlib
import io
import json
import os
import sys
import tarfile
import urllib.request
from pathlib import Path

STATIQUE = Path(__file__).resolve().parent / "static"
INTEGRITE = json.loads((STATIQUE / "integrite.json").read_text(encoding="utf-8"))
PYO = INTEGRITE["pyodide"]


class ErreurIntegrite(RuntimeError):
    """Fichier inconnu, injoignable ou dont l'empreinte ne correspond pas."""


def _cache():
    base = os.environ.get("EXCEL2SUSO_CACHE") or (Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".cache"))
    d = Path(base) / "excel2suso" / f"pyodide-{PYO['version']}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _telecharger(url, delai=120):
    req = urllib.request.Request(url, headers={"User-Agent": "excel2suso"})
    with urllib.request.urlopen(req, timeout=delai) as r:     # noqa: S310 - adresses fixées dans integrite.json
        return r.read()


def _verifier(nom, contenu, attendu):
    obtenu = hashlib.sha256(contenu).hexdigest()
    if obtenu != attendu:
        raise ErreurIntegrite(f"{nom} : empreinte {obtenu[:16]}… au lieu de {attendu[:16]}… — fichier refusé")
    return contenu


def _noyau():
    """Fichiers de base de Pyodide, pris dans le paquet npm officiel et vérifiés un par un."""
    tgz = _telecharger(PYO["npm"])
    sortie = {}
    with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as t:
        for nom, attendu in PYO["fichiers"].items():
            membre = t.extractfile(f"package/{nom}")
            if membre is None:
                raise ErreurIntegrite(f"{nom} absent du paquet npm de Pyodide")
            sortie[nom] = _verifier(nom, membre.read(), attendu)
    return sortie


def _verrou():
    return json.loads(fichier("pyodide-lock.json"))["packages"]


def paquets_necessaires():
    """Paquets de Pyodide demandés par l'application, avec leurs dépendances : {nom de fichier: sha256}."""
    verrou, vus, sortie = _verrou(), set(), {}

    def ajouter(n):
        n = n.lower()
        if n in vus:
            return
        vus.add(n)
        p = verrou[n]
        sortie[p["file_name"]] = p["sha256"]
        for d in p.get("depends", []):
            ajouter(d)
    for n in PYO["paquets"]:
        ajouter(n)
    return sortie


def connus():
    """Noms servis : fichiers de base, paquets nécessaires, roues."""
    return set(PYO["fichiers"]) | set(paquets_necessaires()) | {f"roues/{n}" for n in INTEGRITE["roues"]}


def fichier(nom):
    """Contenu vérifié d'un fichier de « pyodide/ » (téléchargé et mis en cache au premier appel)."""
    nom = nom.lstrip("/")
    cache = _cache() / nom.replace("/", "__")
    if nom in PYO["fichiers"]:
        attendu = PYO["fichiers"][nom]
    elif nom.startswith("roues/") and nom[6:] in INTEGRITE["roues"]:
        attendu = INTEGRITE["roues"][nom[6:]]["sha256"]
    else:
        attendu = paquets_necessaires().get(nom)
        if attendu is None:
            raise ErreurIntegrite(f"fichier inconnu : {nom}")
    if cache.is_file():
        contenu = cache.read_bytes()
        if hashlib.sha256(contenu).hexdigest() == attendu:
            return contenu
    if nom in PYO["fichiers"]:
        for n, c in _noyau().items():
            (_cache() / n).write_bytes(c)
        return (_cache() / nom).read_bytes()
    url = INTEGRITE["roues"][nom[6:]]["url"] if nom.startswith("roues/") else PYO["cdn"] + nom
    try:
        contenu = _telecharger(url)
    except OSError as e:
        raise ErreurIntegrite(f"{nom} : téléchargement impossible ({e})") from None
    cache.write_bytes(_verifier(nom, contenu, attendu))
    return contenu


def preparer(dossier):
    """Copie vérifiée de tout le nécessaire dans dossier (déploiement du site)."""
    d = Path(dossier)
    (d / "roues").mkdir(parents=True, exist_ok=True)
    noms = sorted(connus())
    for nom in noms:
        (d / nom).write_bytes(fichier(nom))
    taille = sum((d / n).stat().st_size for n in noms)
    print(f"Pyodide {PYO['version']} : {len(noms)} fichiers vérifiés dans {d} ({taille / 1e6:.1f} Mo)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage : python -m excel2suso.web.pyodide_local DOSSIER")
    preparer(sys.argv[1])
