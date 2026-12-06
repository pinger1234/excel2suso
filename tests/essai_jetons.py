"""Quels jetons de protection survivent aux modèles ? (diagnostic, lancé par le workflow Langues)"""
import sys, os, tempfile
from pathlib import Path
os.environ.setdefault("EXCEL2SUSO_LANGUES", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from excel2suso.moteur import traduction as T
T.installer(sys.argv[1])
PHRASES = {"fr": ["Quel âge a {0} ?", "Le chef de ménage est-il {0} ?", "Demandez à {0} si {1} est allé à l'école.",
                  "{0} habite-t-il ici depuis plus de {1} mois ?"],
           "en": ["How old is {0}?", "Is the head of household {0}?", "Ask {0} whether {1} went to school.",
                  "Has {0} lived here for more than {1} months?"]}
STYLES = {"X0X": "X{k}X", "nombre": "7000{k}", "nombre9": "9{k}{k}9{k}", "souligné": "_{k}_", "tilde": "~{k}~",
          "étoile": "*{k}*", "pipe": "|{k}|", "double": "[[{k}]]", "dollar": "${k}$", "num": "N°{k}", "Q": "Q{k}Q{k}"}
for src, dst in [("en", "ar"), ("en", "es"), ("fr", "en")]:
    if T.chemin(src, dst) is None:
        continue
    t = T._Traducteur.charger(T.chemin(src, dst)[0])
    for nom, style in STYLES.items():
        jetons = [style[k] if isinstance(style, list) else style.format(k=k) for k in range(3)]
        textes = [p.format(*jetons) for p in PHRASES[src]]
        sortie = t.traduire(textes)
        ok = sum(all(j in s for j in jetons[:p.count("{")]) for p, s in zip(PHRASES[src], sortie))
        print(f"{src}->{dst} {nom:10s} {ok}/{len(textes)}  | " + " | ".join(sortie))
