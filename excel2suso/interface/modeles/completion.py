"""Autocomplétion des noms existants pendant la saisie (indépendant de toute bibliothèque graphique).

Trois cas, communs à l'application de bureau et à l'application web (web/static/completion.js reprend exactement
la même logique ; tests/completion_cas.json vérifie que les deux donnent les mêmes résultats) :

- dans une expression C# (condition, validation, calcul, filtre, contenu d'une macro, règle critique) : le nom d'une
  question, d'un roster, d'une variable calculée ou d'une table de correspondance, dès la première lettre ;
- après « $ » dans une expression : le nom d'une macro ;
- après « % » dans un texte (question, instruction, message) : une substitution %variable%, refermée d'office.

Ctrl+Espace ouvre la liste à tout endroit ; dans un texte, le choix insère alors « %nom% » en entier.
Les positions sont des indices de caractères dans le texte."""

import re

# questions, rosters et variables calculées : les seuls noms qu'une expression peut citer
TYPES_REFERENCABLES = ("texte", "entier", "decimal", "choix_unique", "choix_multiple", "oui_non", "liste", "date",
                       "gps", "geographie", "code_barres", "photo", "audio", "roster", "variable")
# champs du formulaire des questions -> mode de complétion
CHAMPS = {"condition": "expression", "validation": "expression", "expression": "expression", "filtre": "expression",
          "texte": "texte", "instruction": "texte", "message_validation": "texte"}
# colonnes des pages en tableau -> mode de complétion
COLONNES = {"macros": {"contenu": "expression"}, "regles": {"expression": "expression", "message": "texte"}}
LIMITE = 50
LONGUEUR_DETAIL = 70
# toujours admise dans un texte (voir moteur/validation.py : _substitutions)
ROSTERTITLE = {"nom": "rostertitle", "genre": "variable", "type": "", "detail": "Titre de la ligne du roster"}

_IDENTIFIANT = re.compile(r"[A-Za-z0-9_]")
_FIN_IDENTIFIANT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")
_SUITE_IDENTIFIANT = re.compile(r"[A-Za-z0-9_]*")
_MACRO = re.compile(r"\$([A-Za-z0-9_]*)$")
_SUBSTITUTION = re.compile(r"%([A-Za-z_][A-Za-z0-9_]*)?$")
_ESPACES = " \t  "
_INTERDITS_AVANT_NOM = ".@$%"       # membre (x.Length), @optioncode, macro, substitution


def _court(texte):
    texte = " ".join(texte.split())
    return texte if len(texte) <= LONGUEUR_DETAIL else texte[:LONGUEUR_DETAIL - 1].rstrip() + "…"


def elements(questions, macros=(), tables=(), libelles=None):
    """Noms proposables, dans l'ordre du questionnaire, sans doublon.

    questions : [{"type", "variable", "texte"}] (texte : celui de la liste des questions) ;
    macros : [{"nom", "contenu"}] ; tables : [noms] ; libelles : {type: libellé affiché}.
    Renvoie [{"nom", "genre": "variable" | "macro" | "table", "type", "detail"}]."""
    libelles = libelles or {}
    vus, sortie = set(), []

    def ajouter(nom, genre, type_, detail):
        nom = (nom or "").strip()
        if nom and (genre, nom) not in vus:
            vus.add((genre, nom))
            sortie.append({"nom": nom, "genre": genre, "type": type_, "detail": _court(detail)})

    for q in questions:
        t = q.get("type") or ""
        if t in TYPES_REFERENCABLES:
            texte = " ".join((q.get("texte") or "").split())
            detail = libelles.get(t, t) + (" · " + texte if texte and texte != "(sans texte)" else "")
            ajouter(q.get("variable"), "variable", t, detail)
    for m in macros:
        ajouter(m.get("nom"), "macro", "", m.get("contenu") or "")
    for nom in tables:
        ajouter(nom, "table", "", "Table de correspondance")
    return sortie


def _dans_une_chaine(ligne):
    """Vrai si la fin de la ligne est à l'intérieur d'une chaîne C# "…"."""
    guillemets, i = 0, 0
    while i < len(ligne):
        if ligne[i] == "\\":
            i += 2
            continue
        if ligne[i] == '"':
            guillemets += 1
        i += 1
    return guillemets % 2 == 1


def contexte(texte, curseur, mode, force=False):
    """Repère le nom en cours de saisie juste avant le curseur.

    mode « expression » : identifiant C# (hors chaîne, ni après « . » ni après « @ ») ou $macro ;
    mode « texte » : substitution %…% ouverte (pas un pourcentage comme « 50 % »).
    Renvoie {"debut", "fin", "prefixe", "genre": "variable" | "macro" | "substitution", "avant", "apres"}
    ou None. Le choix remplace texte[debut:fin] par avant + nom + apres."""
    curseur = max(0, min(int(curseur), len(texte)))
    avant_curseur = texte[:curseur]
    ligne = avant_curseur[avant_curseur.rfind("\n") + 1:]
    suite = len(_SUITE_IDENTIFIANT.match(texte, curseur).group(0))

    def resultat(prefixe, genre, avant="", apres=""):
        return {"debut": curseur - len(prefixe), "fin": curseur + (suite if prefixe else 0), "prefixe": prefixe,
                "genre": genre, "avant": avant, "apres": apres}

    if mode == "expression":
        if _dans_une_chaine(ligne):
            return None
        m = _MACRO.search(ligne)
        if m:
            return resultat(m.group(1), "macro")
        m = _FIN_IDENTIFIANT.search(ligne)
        if m:
            k = m.start()
            if k > 0 and (ligne[k - 1] in _INTERDITS_AVANT_NOM or _IDENTIFIANT.match(ligne[k - 1])):
                return None
            return resultat(m.group(0), "variable")
        if force and not (ligne and (ligne[-1] in _INTERDITS_AVANT_NOM or _IDENTIFIANT.match(ligne[-1]))):
            return resultat("", "variable")
        return None

    if mode == "texte":
        m = _SUBSTITUTION.search(ligne)
        if m:
            k = m.start()
            precedent = ligne[k - 1] if k > 0 else ""
            j = k - 1
            while j >= 0 and ligne[j] in _ESPACES:
                j -= 1
            pourcentage = j >= 0 and ligne[j] in "0123456789"
            if not precedent or (precedent != "%" and not _IDENTIFIANT.match(precedent) and not pourcentage):
                return resultat(m.group(1) or "", "substitution", apres="%")
        if force:
            return resultat("", "substitution", avant="%", apres="%")
    return None


def candidats(elements_, genre, prefixe, limite=LIMITE):
    """Noms du genre voulu qui commencent par le préfixe (casse respectée, puis ignorée), puis qui le contiennent."""
    p = prefixe.lower()
    rangs = ([], [], [])
    if genre == "substitution" and not any(e["nom"] == ROSTERTITLE["nom"] for e in elements_):
        elements_ = list(elements_) + [ROSTERTITLE]
    for e in elements_:
        if genre == "variable":
            garde = e["genre"] in ("variable", "table")
        elif genre == "substitution":
            garde = e["genre"] == "variable" and e.get("type") != "roster"
        else:
            garde = e["genre"] == genre
        if not garde:
            continue
        nom = e["nom"]
        if nom.startswith(prefixe):
            rangs[0].append(e)
        elif nom.lower().startswith(p):
            rangs[1].append(e)
        elif p and p in nom.lower():
            rangs[2].append(e)
    return (rangs[0] + rangs[1] + rangs[2])[:limite]


def propositions(texte, curseur, mode, elements_, force=False):
    """Contexte (voir contexte()) complété de sa "liste" de noms, ou None s'il n'y a rien à proposer
    (aucun nom, ou seul le nom déjà saisi en entier)."""
    ctx = contexte(texte, curseur, mode, force)
    if ctx is None:
        return None
    liste = candidats(elements_, ctx["genre"], ctx["prefixe"])
    if not liste or (not force and len(liste) == 1 and liste[0]["nom"] == ctx["prefixe"]):
        return None
    ctx["liste"] = liste
    return ctx


def completer(texte, ctx, nom):
    """Insère le nom choisi. Renvoie {"debut", "fin", "remplacement"} (modification à faire dans le champ, ce qui
    garde l'annulation du champ) et {"texte", "curseur"} (résultat)."""
    debut, fin = ctx["debut"], ctx["fin"]
    remplacement = ctx["avant"] + nom
    apres = ctx["apres"]
    if apres and not texte.startswith(apres, fin):
        remplacement += apres
    resultat = texte[:debut] + remplacement + texte[fin:]
    curseur = debut + len(remplacement) + (len(apres) if apres and texte.startswith(apres, fin) else 0)
    return {"debut": debut, "fin": fin, "remplacement": remplacement, "texte": resultat, "curseur": curseur}
