"""Catalogue anglais de l'interface (excel2suso/moteur/ressources/en.json) à partir de la mémoire de traduction
outils/traduction/fr_en.json ({texte français ou motif: traduction}).

    python outils/traduction/construire.py           écrit en.json
    python outils/traduction/construire.py --manque  liste les textes extraits du code sans traduction

Un motif contient {} pour chaque partie variable ; la traduction doit en contenir autant, dans le même ordre."""
import json
import sys
from pathlib import Path

ICI = Path(__file__).parent
RACINE = ICI.parents[1]
MEMOIRE = ICI / "fr_en.json"
CATALOGUE = RACINE / "excel2suso" / "moteur" / "ressources" / "en.json"


def construire():
    memoire = json.loads(MEMOIRE.read_text(encoding="utf-8"))
    exact, motifs, refus = {}, [], []
    for fr, en in sorted(memoire.items()):
        if not en or fr == en and "{}" not in fr:          # un motif identique sert à traduire ses parties
            continue
        if "{{" in fr or "}}" in fr:
            refus.append(fr)
            continue
        if "{}" in fr:
            if fr.count("{}") != en.count("{}"):
                raise SystemExit(f"nombre de {{}} différent : {fr!r} -> {en!r}")
            if fr.strip("{} ,.:;") == "":
                continue
            motifs.append([fr, en])
            if fr.startswith("{} : ") and en.startswith("{}: "):       # message court, sans l'emplacement
                motifs.append([fr[5:], en[4:]])
        else:
            exact[fr] = en
    CATALOGUE.write_text(json.dumps({"langue": "en", "exact": exact, "motifs": motifs}, ensure_ascii=False,
                                    indent=0, sort_keys=False) + "\n", encoding="utf-8")
    print(f"{CATALOGUE.relative_to(RACINE)} : {len(exact)} textes, {len(motifs)} motifs", file=sys.stderr)


def manquants():
    sys.path.insert(0, str(ICI))
    import extraire
    memoire = json.loads(MEMOIRE.read_text(encoding="utf-8"))
    manque = [c for c in extraire.extraire() if c["cle"] not in memoire]
    for c in manque:
        print(f"{c['ou']}\t{c['cle']!r}")
    print(f"{len(manque)} texte(s) sans traduction (une valeur vide dans fr_en.json : texte technique, laissé tel quel)",
          file=sys.stderr)
    return manque


if __name__ == "__main__":
    if "--manque" in sys.argv:
        manquants()
    else:
        construire()
