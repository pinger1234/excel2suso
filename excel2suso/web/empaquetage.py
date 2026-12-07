"""Empaquetage du moteur Python pour le navigateur (Pyodide). Bibliothèque standard seulement :
utilisé aussi par le générateur du site, sans installer excel2suso."""
import io
import zipfile
from pathlib import Path


def zip_moteur(racine=None):
    """Le code Python nécessaire au moteur hors ligne (exécuté par Pyodide dans le navigateur)."""
    racine = Path(racine) if racine else Path(__file__).resolve().parents[1]
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(racine.rglob("*.py")):
            rel = f.relative_to(racine.parent).as_posix()
            if "/vues/" in rel or "__pycache__" in rel or rel.endswith(("serveur.py", "cli.py")):
                continue
            z.write(f, rel)
        for f in sorted((racine / "moteur" / "ressources").glob("*")):
            z.write(f, f.relative_to(racine.parent).as_posix())
    return tampon.getvalue()
