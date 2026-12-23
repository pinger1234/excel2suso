"""Paquets de l'extension pour les boutiques : Chrome Web Store (Chrome, Edge) et addons.mozilla.org (Firefox).

    python outils/extension/empaqueter.py [DOSSIER]     (défaut : dist/)

Le manifeste du dépôt sert aux deux navigateurs (chargement « non empaqueté » pour le développement). Chaque paquet
reçoit un manifeste propre à son navigateur :
- Chrome / Edge : arrière-plan en service worker seul, sans browser_specific_settings ;
- Firefox : arrière-plan en script (Firefox n'a pas de service worker d'extension), identifiant gecko et
  déclaration de collecte de données.
Le manifeste est à la racine du zip, comme les boutiques l'exigent."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "extension"


def manifeste(navigateur):
    m = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))
    if navigateur == "chrome":
        m["background"] = {"service_worker": m["background"]["service_worker"]}
        m.pop("browser_specific_settings", None)
    else:
        m["background"] = {"scripts": m["background"]["scripts"]}
    return m


def fichiers():
    for f in sorted(SOURCE.rglob("*")):
        rel = f.relative_to(SOURCE).as_posix()
        if f.is_file() and rel != "manifest.json" and not any(p.startswith(".") for p in rel.split("/")):
            yield f, rel


def empaqueter(dossier=None, construire=True):
    dossier = Path(dossier or RACINE / "dist")
    dossier.mkdir(parents=True, exist_ok=True)
    version = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))["version"]
    sortie = []
    for nav in ("chrome", "firefox"):
        m = json.dumps(manifeste(nav), ensure_ascii=False, indent=2) + "\n"
        if construire:                                   # dossier dépaqueté : pour web-ext lint et les essais
            d = dossier / "extension" / nav
            d.mkdir(parents=True, exist_ok=True)
            (d / "manifest.json").write_text(m, encoding="utf-8")
            for f, rel in fichiers():
                (d / rel).parent.mkdir(parents=True, exist_ok=True)
                (d / rel).write_bytes(f.read_bytes())
        zz = dossier / f"excel2suso-extension-{nav}-{version}.zip"
        with zipfile.ZipFile(zz, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", m)
            for f, rel in fichiers():
                z.write(f, rel)
        sortie.append(zz)
        print(f"{zz.name} : {zz.stat().st_size // 1024} Ko, sha256 {hashlib.sha256(zz.read_bytes()).hexdigest()[:16]}…")
    return sortie


if __name__ == "__main__":
    empaqueter(sys.argv[1] if len(sys.argv) > 1 else None)
