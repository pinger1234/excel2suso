#!/usr/bin/env python3
"""Essai du moteur de traduction avec de vrais modèles (lancé par GitHub : workflow « Langues »).

    python tests/traduction_reelle.py DOSSIER_DES_PACKS

Installe les packs du dossier (fr_en, en_es…), traduit des textes de questionnaire et vérifie que les
%variables%, balises et $macros sont conservées et que le résultat n'est pas le texte d'origine."""
import sys
import tempfile
from pathlib import Path
import os

os.environ.setdefault("EXCEL2SUSO_LANGUES", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from excel2suso.moteur import traduction as T  # noqa: E402

paires = T.installer(sys.argv[1])
print("Packs installés :", ", ".join(sorted(paires)))
assert T.moteur_disponible(), T.MESSAGE_MOTEUR
TEXTES = ["Combien de personnes vivent dans ce ménage ?",
          "Quel âge a %nom_membre% ?",
          "<b>Important :</b> demandez à %nom_membre% s'il est allé à l'école. Notez la réponse exacte.",
          "Le chef de ménage est-il $adulte ?",
          "Ne sait pas",
          "Entre 1 et 30 personnes"]
echecs = 0
for cible in sorted({p.split("_")[1] for p in paires} - {"fr"}):
    trad = T.Traduction("fr", cible)
    print(f"\n=== fr → {cible} ===")
    for texte, (resultat, douteux) in zip(TEXTES, trad.traduire(TEXTES)):
        gardes = T.PROTEGES.findall(texte)
        ok = resultat.strip() and resultat != texte and all(g in resultat for g in gardes)
        echecs += not ok
        print(f"{'OK ' if ok else 'ÉCHEC'} {'(à vérifier) ' if douteux else ''}{texte}\n      → {resultat}")
lignes = [{"original": t} for t in TEXTES]
bilan = T.remplir(lignes, "English", "fr", "en")
assert bilan.traduites == len(TEXTES), bilan
sys.exit(1 if echecs else 0)
