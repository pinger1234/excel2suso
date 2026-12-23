"""Textes de l'interface à traduire : application de bureau, application web, aperçu, messages de vérification.

    python outils/traduction/extraire.py            -> outils/traduction/cles.json (liste ordonnée, sans doublon)

Chaque texte est une clé : chaîne littérale, ou motif où {} remplace une partie variable (f-string en Python,
concaténation "…" + x + "…" en JavaScript). Le catalogue anglais (excel2suso/moteur/ressources/en.json) associe à
chaque clé sa traduction ; verifier.py signale les clés sans traduction."""
import ast
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
PYTHON = (["excel2suso/interface/vues/*.py", "excel2suso/interface/modeles/*.py", "excel2suso/interface/*.py"]
          + [f"excel2suso/moteur/{n}.py" for n in ("validation", "statistiques", "kobo", "designer", "envoi", "compilation",
                                                    "choix", "traductions", "expressions", "outils", "projet")])
JS = ["excel2suso/web/static/app.js", "excel2suso/web/static/completion.js", "excel2suso/web/static/moteur.js",
      "excel2suso/web/static/travailleur.js"]
# l'aperçu (moteur/ressources/apercu.js) a son propre petit catalogue : APERCU_EN dans moteur/apercu.py
IGNORES = {"theme.py"}                                   # feuilles de style


def texte_utile(s):
    s2 = s.strip()
    if len(s2) < 2 or not re.search(r"[A-Za-zÀ-ÿ]{2}", s2):
        return False
    if re.fullmatch(r"[a-z0-9_.\-/:#%*]+", s2):                   # identifiant, chemin, clé
        return False
    if re.fullmatch(r"Q[A-Z]\w+.*|[a-z]+[A-Z]\w*|[A-Z_0-9]+", s2):  # classes Qt, camelCase, CONSTANTES
        return False
    if re.search(r"^(https?:|application/|text/|image/|\^|\\\\|\(\?)|[{};]\s*$|^\s*[.#][\w-]+\s*\{", s2):
        return False
    if s2.startswith(("<!", "<svg", "<?xml")) or "font-family" in s2 or "rgba(" in s2:
        return False
    return True


def cles_python(fichier):
    arbre = ast.parse(fichier.read_text(encoding="utf-8"))
    docs = set()
    for n in ast.walk(arbre):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    dans_fstring = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.JoinedStr):
            for v in n.values:
                dans_fstring.add(id(v))
    sortie = []
    for n in ast.walk(arbre):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and id(n) not in dans_fstring:
            if texte_utile(n.value):
                sortie.append((n.lineno, n.value))
        elif isinstance(n, ast.JoinedStr):
            parties = []
            for v in n.values:
                parties.append(v.value.replace("{", "{{").replace("}", "}}") if isinstance(v, ast.Constant) else "{}")
            cle = "".join(parties)
            if texte_utile(re.sub(r"\{\}", " ", cle)) and cle.strip("{} "):
                sortie.append((n.lineno, cle))
    return sortie


def jetons_js(source):
    """(type, valeur, ligne) : chaîne, opérateur +, autre ; commentaires et expressions régulières sautés."""
    i, n, ligne = 0, len(source), 1
    precedent = ""
    while i < n:
        c = source[i]
        if c == "\n":
            ligne += 1
        if source.startswith("//", i):
            j = source.find("\n", i)
            i = n if j < 0 else j
            continue
        if source.startswith("/*", i):
            j = source.find("*/", i + 2)
            ligne += source[i:j].count("\n")
            i = n if j < 0 else j + 2
            continue
        if c in "\"'`":
            j, valeur = i + 1, []
            while j < n and source[j] != c:
                if source[j] == "\\" and j + 1 < n:
                    suivant = source[j + 1]
                    valeur.append({"n": "\n", "t": "\t", "u": "\\u"}.get(suivant, suivant))
                    if suivant == "u":
                        valeur[-1] = chr(int(source[j + 2:j + 6], 16))
                        j += 4
                    j += 2
                    continue
                valeur.append(source[j])
                j += 1
            yield ("chaine", "".join(valeur), ligne)
            precedent = "chaine"
            i = j + 1
            continue
        if c == "/" and precedent in ("op", "") and not source.startswith("/=", i):     # expression régulière
            j, classe = i + 1, False
            while j < n and source[j] != "\n" and (classe or source[j] != "/"):
                if source[j] == "\\":
                    j += 2
                    continue
                classe = True if source[j] == "[" else False if source[j] == "]" else classe
                j += 1
            i = j + 1
            while i < n and source[i].isalpha():
                i += 1
            precedent = "autre"
            continue
        if c == "+":
            yield ("plus", "+", ligne)
            precedent = "op"
        elif c in "(,=:?[{;!&|":
            yield ("sep", c, ligne)
            precedent = "op"
        elif c in ")]}":
            yield ("ferme", c, ligne)
            precedent = "autre"
        elif not c.isspace():
            j = i
            while j < n and (source[j].isalnum() or source[j] in "_$."):
                j += 1
            if j > i:
                yield ("mot", source[i:j], ligne)
                precedent = "op" if source[i:j] in ("return", "typeof", "case", "in", "of", "new", "else") else "autre"
                i = j
                continue
            precedent = "autre"
        i += 1


def cles_js(fichier):
    """Chaînes, et motifs « "a" + x + "b" » (x : identifiant, appel ou expression simple entre parenthèses)."""
    jetons = list(jetons_js(fichier.read_text(encoding="utf-8")))
    sortie, k = [], 0
    while k < len(jetons):
        t = jetons[k]
        if t[0] != "chaine":
            k += 1
            continue
        parties, ligne, j = [t[1]], t[2], k + 1
        if k >= 2 and jetons[k - 1][0] == "plus" and jetons[k - 2][0] in ("mot", "ferme"):
            parties.insert(0, None)             # « n + " ligne(s)" » : la partie variable vient en tête
        while j + 1 < len(jetons) and jetons[j][0] == "plus":
            nxt = jetons[j + 1]
            if nxt[0] == "chaine":
                parties.append(nxt[1])
                j += 2
                continue
            # expression : jusqu'au prochain « + » de même niveau suivi d'une chaîne, ou fin d'expression
            prof, m = 0, j + 1
            while m < len(jetons):
                if jetons[m][0] == "sep" and jetons[m][1] in ("(", "[", "{"):
                    prof += 1
                elif jetons[m][0] == "ferme":
                    if prof == 0:
                        break
                    prof -= 1
                elif prof == 0 and (jetons[m][0] == "plus" or jetons[m][0] == "sep" and jetons[m][1] in ",;:?"):
                    break
                elif jetons[m][0] == "chaine" and prof == 0:
                    break
                m += 1
            if m < len(jetons) and jetons[m][0] == "plus" and m + 1 < len(jetons) and jetons[m + 1][0] == "chaine":
                parties.append(None)
                j = m
                continue
            parties.append(None)
            j = m
            break
        if parties[0] is None and k >= 2 and jetons[k - 2][0] == "chaine":
            k += 1                               # suite d'une chaîne déjà traitée
            continue
        if any(p is None for p in parties):
            cle = "".join("{}" if p is None else p.replace("{", "{{").replace("}", "}}") for p in parties)
            cle = re.sub(r"(\{\})+", "{}", cle)
            if texte_utile(re.sub(r"\{\}", " ", cle)):
                sortie.append((ligne, cle))
        else:                                       # une chaîne seule (les morceaux d'un motif ne s'affichent pas seuls)
            if texte_utile(parties[0]):
                sortie.append((ligne, parties[0]))
        k = max(j, k + 1)
    return sortie


def extraire():
    vues = []
    for motif in PYTHON:
        for f in sorted(RACINE.glob(motif)):
            if f.name not in IGNORES:
                vues += [(str(f.relative_to(RACINE)), l, c) for l, c in cles_python(f)]
    for nom in JS:
        f = RACINE / nom
        vues += [(nom, l, c) for l, c in cles_js(f)]
    page = (RACINE / "excel2suso/web/static/index.html").read_text(encoding="utf-8")       # textes de la page fixe
    import html as _html
    corps = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", page, flags=re.S)
    for m in re.finditer(r'(?:title|placeholder|aria-label|alt)="([^"]+)"|>([^<>]+)<', corps):
        t = _html.unescape((m.group(1) or m.group(2) or "").strip())
        if t and texte_utile(t):
            vues.append(("excel2suso/web/static/index.html", page[:m.start()].count("\n") + 1, t))
    cles, vus = [], {}
    for fichier, ligne, cle in vues:
        if cle not in vus:
            vus[cle] = len(cles)
            cles.append({"cle": cle, "ou": f"{fichier}:{ligne}"})
    return cles


if __name__ == "__main__":
    cles = extraire()
    sortie = Path(__file__).parent / "cles.json"
    sortie.write_text(json.dumps(cles, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(cles)} clés, {sum(len(c['cle']) for c in cles)} caractères -> {sortie}", file=sys.stderr)
