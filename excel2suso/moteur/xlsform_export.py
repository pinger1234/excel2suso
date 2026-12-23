"""Export d'un questionnaire excel2suso (classeur, ou questionnaire lu dans le Designer ou Headquarters) en XLSForm,
le format de KoboToolbox, ODK Collect, SurveyCTO et Ona.

Le classeur produit a les feuilles « survey », « choices » et « settings ». Correspondances :
- types : texte → text, entier → integer, decimal → decimal, choix_unique → select_one, choix_multiple →
  select_multiple, oui_non → select_multiple (les « oui »), date → date (horodatage → datetime), gps → geopoint,
  geographie → geoshape / geotrace, code_barres → barcode, photo → image (signature : appearance signature),
  audio → audio, texte_statique → note, variable → calculate, liste → répétition d'une question texte ;
- sections et sous-sections → groupes ; rosters → répétitions (repeat_count : taille, nombre de choix cochés,
  nombre de lignes de la liste ou nombre de titres fixes) ;
- conditions → relevant, validations → constraint et constraint_message, question critique → required,
  instruction → hint, cascade et filtre → choice_filter, question liée → select_one ${question} ;
- expressions C# de Survey Solutions traduites en XPath d'ODK (==, &&, ||, !, ?:, IsAnswered, Contains, Length,
  InRange, InList, ContainsAny/All, Count/Sum sur un roster, DateTime.Now…) ; substitutions %x% → ${x} ;
- traductions → colonnes label::Langue, hint::Langue, constraint_message::Langue.
Ce qui n'a pas d'équivalent (avertissements, valeurs spéciales, portée superviseur, tables, macros non
traduisibles…) est listé dans le rapport, et l'expression d'origine est gardée en commentaire dans la colonne
« excel2suso_csharp »."""
import datetime
import re

import openpyxl
from openpyxl.styles import Font, PatternFill

from .choix import Modalites

TYPES = {"texte": "text", "entier": "integer", "decimal": "decimal", "date": "date", "gps": "geopoint",
         "code_barres": "barcode", "photo": "image", "audio": "audio", "texte_statique": "note",
         "variable": "calculate"}


class NonTraduisible(Exception):
    """Expression C# sans équivalent XPath (gardée telle quelle et signalée)."""


# --------------------------------------------------------------------------------------------- C# -> XPath
JETON = re.compile(r"\s*(?:(?P<nombre>\d+(?:\.\d+)?)[mMdDfFlL]?|(?P<chaine>@?\"(?:[^\"\\]|\\.)*\")|(?P<car>'(?:[^'\\]|\\.)')|"
                   r"(?P<nom>@?[A-Za-z_][A-Za-z0-9_]*)|(?P<op>=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.|[-+*/%<>!?:.,()\[\]{}=]))")


def _jetons(texte):
    sortie, i = [], 0
    while i < len(texte):
        m = JETON.match(texte, i)
        if not m:
            if texte[i:].strip() == "":
                break
            raise NonTraduisible(f"caractère inattendu « {texte[i]} »")
        i = m.end()
        genre = m.lastgroup
        sortie.append((genre, m.group(genre)))
    return sortie + [("fin", None)]


class TraducteurXPath:
    """Traduit une expression C# (déjà sans macros) en XPath d'ODK.
    infos(nom) -> {"type": ..., "repetition": nom de la répétition englobante ou None} ou None."""

    PRIORITE = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4, "+": 5, "-": 5, "*": 6,
                "/": 6, "%": 6}
    OPS = {"||": "or", "&&": "and", "==": "=", "!=": "!=", "<": "<", ">": ">", "<=": "<=", ">=": ">=", "+": "+",
           "-": "-", "*": "*", "/": "div", "%": "mod"}

    def __init__(self, infos):
        self.infos = infos

    def traduire(self, texte, soi=None):
        self.j, self.k, self.soi, self.lambdas = _jetons(texte), 0, soi, {}
        x = self._ternaire()
        if self.j[self.k][0] != "fin":
            raise NonTraduisible(f"suite inattendue « {self.j[self.k][1]} »")
        return x["x"]

    # ---- lecture
    def _voir(self, d=0):
        return self.j[self.k + d]

    def _prendre(self, attendu=None):
        t = self.j[self.k]
        if attendu is not None and t[1] != attendu:
            raise NonTraduisible(f"« {attendu} » attendu")
        self.k += 1
        return t

    def _ternaire(self):
        c = self._binaire(1)
        if self._voir()[1] == "?":
            self._prendre()
            a = self._ternaire()
            self._prendre(":")
            b = self._ternaire()
            return {"x": f"if({c['x']}, {a['x']}, {b['x']})", "t": a["t"]}
        if self._voir()[1] == "??":
            self._prendre()
            b = self._ternaire()
            return {"x": f"coalesce({c['x']}, {b['x']})", "t": c["t"]}
        return c

    def _binaire(self, niveau):
        g = self._unaire()
        while True:
            op = self._voir()[1]
            p = self.PRIORITE.get(op) if self._voir()[0] == "op" else None
            if p is None or p < niveau:
                return g
            self._prendre()
            d = self._binaire(p + 1)
            if op == "+" and ("texte" in (g["t"], d["t"])):
                g = {"x": f"concat({g['x']}, {d['x']})", "t": "texte"}
            elif op in ("==", "!=") and ("null" in (g["t"], d["t"])):
                autre = d if g["t"] == "null" else g
                vide = self._vide(autre)
                g = {"x": vide if op == "==" else f"not({vide})", "t": "bool"}
            else:
                g = {"x": f"{g['x']} {self.OPS[op]} {d['x']}", "t": "bool" if p <= 4 else "nombre"}
                if p <= 2:
                    g["x"] = f"({g['x']})" if niveau > p else g["x"]

    def _unaire(self):
        t = self._voir()
        if t[1] == "!":
            self._prendre()
            x = self._unaire()
            return {"x": f"not({x['x']})", "t": "bool"}
        if t[1] == "-":
            self._prendre()
            x = self._unaire()
            return {"x": f"-{x['x']}", "t": "nombre"}
        if t[1] == "(" and self._voir(1)[0] == "nom" and self._voir(2)[1] in (")", "?") and \
                self._voir(1)[1] in ("int", "long", "double", "decimal", "string", "bool"):
            self._prendre()
            while self._prendre()[1] != ")":
                pass
            x = self._unaire()
            return x
        return self._suffixe(self._primaire())

    def _vide(self, e):
        if e.get("q") and e["q"]["type"] in ("choix_multiple", "oui_non"):
            return f"count-selected({e['x']}) = 0"
        return f"{e['x']} = ''"

    def _primaire(self):
        genre, v = self._prendre()
        if genre == "nombre":
            return {"x": v.rstrip("mMdDfFlL"), "t": "nombre"}
        if genre == "chaine":
            return {"x": "'" + v.lstrip("@")[1:-1].replace("'", "’") + "'", "t": "texte"}
        if genre == "car":
            return {"x": "'" + v[1:-1] + "'", "t": "texte"}
        if v == "(":
            x = self._ternaire()
            self._prendre(")")
            return {"x": f"({x['x']})", "t": x["t"], "q": x.get("q")}
        if genre != "nom":
            raise NonTraduisible(f"« {v} » inattendu")
        if v in ("true", "false"):
            return {"x": f"{v}()", "t": "bool"}
        if v == "null":
            return {"x": "''", "t": "null"}
        if v == "@optioncode":
            return {"x": "name", "t": "nombre"}
        if v in ("@rowcode", "@rowindex"):
            return {"x": "(position(..) - 1)", "t": "nombre"}
        if v == "self":
            q = self.infos(self.soi) if self.soi else None
            return {"x": ".", "t": self._t(q), "q": q}
        if v in self.lambdas:
            return {"x": "", "t": "ligne", "lambda": self.lambdas[v]}
        if v == "DateTime" and self._voir()[1] == ".":
            self._prendre()
            m = self._prendre()[1]
            if m in ("Now", "Today"):
                return {"x": "now()" if m == "Now" else "today()", "t": "date"}
            raise NonTraduisible(f"DateTime.{m}")
        if v == "Math" and self._voir()[1] == ".":
            self._prendre()
            m = self._prendre()[1]
            args = self._arguments()
            noms = {"Round": "round", "Abs": "abs", "Pow": "pow", "Sqrt": "sqrt", "Floor": "floor", "Ceiling": "ceiling",
                    "Min": "min", "Max": "max"}
            if m not in noms:
                raise NonTraduisible(f"Math.{m}")
            if m == "Round" and len(args) == 1:
                args.append({"x": "0"})
            return {"x": f"{noms[m]}({', '.join(a['x'] for a in args)})", "t": "nombre"}
        if v == "string" and self._voir()[1] == ".":
            self._prendre()
            m = self._prendre()[1]
            args = self._arguments()
            if m in ("IsNullOrEmpty", "IsNullOrWhiteSpace"):
                return {"x": f"normalize-space({args[0]['x']}) = ''", "t": "bool"}
            raise NonTraduisible(f"string.{m}")
        if self._voir()[1] == "(":
            return self._fonction(v, self._arguments())
        q = self.infos(v)
        if q is None:
            raise NonTraduisible(f"« {v} » n'est ni une question ni une variable")
        return {"x": "${" + v + "}", "t": self._t(q), "q": q, "nom": v}

    @staticmethod
    def _t(q):
        if not q:
            return "?"
        return {"texte": "texte", "liste": "liste", "date": "date", "roster": "roster", "choix_multiple": "multi",
                "oui_non": "multi"}.get(q["type"], "nombre")

    def _arguments(self):
        self._prendre("(")
        args = []
        while self._voir()[1] != ")":
            if self._voir()[0] == "nom" and self._voir(1)[1] == "=>":
                nom = self._prendre()[1]
                self._prendre("=>")
                args.append({"lambda_nom": nom, "debut": self.k})
                # le corps est relu par l'appelant, qui sait sur quel roster porte la lambda
                profondeur = 0
                while not (profondeur == 0 and self._voir()[1] in (",", ")")):
                    if self._voir()[1] == "(":
                        profondeur += 1
                    elif self._voir()[1] == ")":
                        profondeur -= 1
                    if self._voir()[0] == "fin":
                        raise NonTraduisible("lambda non terminée")
                    self.k += 1
                args[-1]["fin"] = self.k
            else:
                args.append(self._ternaire())
            if self._voir()[1] == ",":
                self._prendre()
        self._prendre(")")
        return args

    def _corps_lambda(self, arg, roster):
        """Corps d'une lambda « x => x.q > 5 » sur un roster : prédicat XPath relatif (q > 5)."""
        sauve = (self.j, self.k)
        self.j = self.j[arg["debut"]:arg["fin"]] + [("fin", None)]
        self.k = 0
        self.lambdas[arg["lambda_nom"]] = roster
        try:
            x = self._ternaire()
        finally:
            del self.lambdas[arg["lambda_nom"]]
            self.j, self.k = sauve
        return x

    def _fonction(self, nom, args):
        def v(i):
            return args[i]["x"]
        if nom == "IsAnswered":
            return {"x": f"not({self._vide(args[0])})", "t": "bool"}
        if nom == "InRange":
            return {"x": f"({v(0)} >= {v(1)} and {v(0)} <= {v(2)})", "t": "bool"}
        if nom == "InList":
            return {"x": "(" + " or ".join(f"{v(0)} = {a['x']}" for a in args[1:]) + ")", "t": "bool"}
        if nom in ("ContainsAny", "ContainsAll"):
            lien = " or " if nom == "ContainsAny" else " and "
            return {"x": "(" + lien.join(f"selected({v(0)}, {self._code(a)})" for a in args[1:]) + ")", "t": "bool"}
        if nom == "CountValue":
            return {"x": " + ".join(f"if({a['x']} = {v(0)}, 1, 0)" for a in args[1:]), "t": "nombre"}
        if nom == "IsValidEmail":
            return {"x": f"regex({v(0)}, '^[^@ ]+@[^@ ]+[.][^@ ]+$')", "t": "bool"}
        if nom == "Concat":
            return {"x": f"concat({', '.join(a['x'] for a in args)})", "t": "texte"}
        raise NonTraduisible(f"fonction {nom}()")

    @staticmethod
    def _code(a):
        x = a["x"]
        return x if x.startswith("'") else f"'{x}'"

    def _suffixe(self, e):
        while self._voir()[1] in (".", "?.", "["):
            if self._voir()[1] == "[":
                raise NonTraduisible("indexation [ ]")
            self._prendre()
            m = self._prendre()[1]
            appel = self._voir()[1] == "("
            args = self._arguments() if appel else []
            e = self._membre(e, m, args, appel)
        return e

    def _membre(self, e, m, args, appel):
        if e.get("lambda"):                          # x.q dans une lambda sur un roster
            q = self.infos(m)
            if q is None:
                raise NonTraduisible(f"« {m} » inconnu dans le roster")
            return {"x": m, "t": self._t(q), "q": q, "nom": m}
        t = e["t"]
        if m in ("Value",) and not appel:
            return e
        if m == "HasValue" and not appel:
            return {"x": f"not({self._vide(e)})", "t": "bool"}
        if t == "multi":
            if m == "Contains":
                return {"x": f"selected({e['x']}, {self._code(args[0])})", "t": "bool"}
            if m == "Length" or m == "Count":
                return {"x": f"count-selected({e['x']})", "t": "nombre"}
            if m in ("ContainsAny", "ContainsAll"):
                return self._fonction(m, [e] + args)
        if t == "texte":
            if m == "Length":
                return {"x": f"string-length({e['x']})", "t": "nombre"}
            if m == "Contains":
                return {"x": f"contains({e['x']}, {args[0]['x']})", "t": "bool"}
            if m == "StartsWith":
                return {"x": f"starts-with({e['x']}, {args[0]['x']})", "t": "bool"}
            if m in ("Trim", "ToUpper", "ToLower"):
                return {"x": {"Trim": f"normalize-space({e['x']})"}.get(m, e["x"]), "t": "texte"}
            if m == "InList":
                return self._fonction("InList", [e] + args)
        if t == "nombre" and m in ("InRange", "InList"):
            return self._fonction(m, [e] + args)
        if t == "date" and m in ("Year", "Month", "Day") and not appel:
            f = {"Year": "%Y", "Month": "%n", "Day": "%e"}[m]
            return {"x": f"int(format-date({e['x']}, '{f}'))", "t": "nombre"}
        if t == "date" and m == "AddDays":
            return {"x": f"date(decimal-date-time({e['x']}) + {args[0]['x']})", "t": "date"}
        if t == "roster" and e.get("nom"):
            if m == "Count" and not args:
                return {"x": f"count({e['x']})", "t": "nombre"}
            if m in ("Count", "Sum", "Any", "All", "Max", "Min") and args and "lambda_nom" in args[0]:
                corps = self._corps_lambda(args[0], e["nom"])
                if m == "Sum":
                    return {"x": f"sum(${{{corps['nom']}}})" if corps.get("nom") and corps["x"] == corps["nom"]
                            else self._echec(m), "t": "nombre"}
                if m in ("Max", "Min") and corps.get("nom") and corps["x"] == corps["nom"]:
                    return {"x": f"{m.lower()}(${{{corps['nom']}}})", "t": "nombre"}
                if m == "Count":
                    return {"x": f"count({e['x']}[{corps['x']}])", "t": "nombre"}
                if m == "Any":
                    return {"x": f"count({e['x']}[{corps['x']}]) > 0", "t": "bool"}
                if m == "All":
                    return {"x": f"count({e['x']}[not({corps['x']})]) = 0", "t": "bool"}
        raise NonTraduisible(f".{m}{'()' if appel else ''} sur {t}")

    @staticmethod
    def _echec(m):
        raise NonTraduisible(f"{m} avec une expression")


# --------------------------------------------------------------------------------------------- export
class ExportXlsform:
    """ExportXlsform(projet_valide, titre, variable).ecrire(chemin) -> liste des remarques du rapport."""

    def __init__(self, valide, titre=None, variable=None, langue_origine=None):
        self.v = valide
        p = getattr(valide, "parametres", None) or {}
        self.titre = titre or p.get("title") or "Questionnaire"
        self.variable = re.sub(r"[^A-Za-z0-9_]", "_", variable or p.get("variable") or "questionnaire")[:60]
        self.langue = langue_origine or p.get("defaultLanguageName") or "Français"
        self.remarques = []
        self.survey, self.choices, self.listes = [], [], {}
        self.items = {it["variable"]: it for it in valide.items if it.get("variable")}
        self.macros = {m["nom"]: m["contenu"] for m in getattr(valide, "macros", []) or []}
        self.traductions = self._traductions()
        self._repetition = {}

    # ---- utilitaires
    def _noter(self, it, texte):
        ou = f"ligne {it.get('_ligne')} ({it.get('variable') or it['type']})" if it else "questionnaire"
        self.remarques.append(f"{ou} : {texte}")

    def _sans_macros(self, expr):
        for _ in range(10):
            nouveau = re.sub(r"\$(\w+)", lambda m: "(" + self.macros[m.group(1)] + ")" if m.group(1) in self.macros
                             else m.group(0), expr)
            if nouveau == expr:
                break
            expr = nouveau
        return expr

    def _infos(self, nom):
        it = self.items.get(nom)
        if it is None:
            return None
        return {"type": it["type"], "repetition": self._repetition.get(nom)}

    def _xpath(self, it, expr, champ, soi=None):
        """-> (XPath, note) ; la note garde le C# d'origine pour un retour exact dans excel2suso (colonne
        excel2suso_csharp), avec l'empreinte du XPath produit : si le XPath est modifié dans Kobo, c'est lui
        qui sera repris."""
        if not expr:
            return "", ""
        expr = self._sans_macros(expr)
        try:
            x = TraducteurXPath(self._infos).traduire(expr, soi)
        except NonTraduisible as e:
            self._noter(it, f"{champ} non traduite en XPath ({e}) : « {expr} » gardée dans excel2suso_csharp")
            return "", f"{champ}: {expr}"
        return x, f"{champ}#{empreinte(x)}: {expr}"

    @staticmethod
    def _texte(t):
        """Substitutions %x% -> ${x} ; balises HTML du Designer gardées (ODK accepte <b>, <i>, <font>)."""
        t = (t or "").replace("%rostertitle%", "").replace("%self%", "${.}")
        return re.sub(r"%(\w+)%", r"${\1}", t)

    def _traductions(self):
        sortie = {}
        for langue, lignes in (getattr(self.v, "traductions", None) or {}).items():
            for (var, el), texte in lignes:
                sortie.setdefault(langue, {})[(var, el)] = texte
        return sortie

    def _tr(self, var, el):
        return {lg: self._texte(d[(var, el)]) for lg, d in self.traductions.items() if (var, el) in d}

    def _liste(self, it, options, cle=None):
        """Nom de la liste de choix (une par liste distincte) ; codes et libellés traduits."""
        cle = cle or it.get("_categorie") or it["variable"]
        nom = re.sub(r"[^A-Za-z0-9_]", "_", cle)
        if nom not in self.listes:
            self.listes[nom] = True
            parent = it.get("_cascade")
            for v, lib, p in options:
                ligne = {"list_name": nom, "name": str(v), "label": lib}
                if parent:
                    ligne[parent] = "" if p is None else str(p)
                el = Modalites.element(options, v, p)
                for lg, texte in self._tr(it.get("_categorie") or it["variable"], el).items():
                    ligne[f"label::{lg}"] = texte
                self.choices.append(ligne)
        return nom

    # ---- parcours
    def executer(self):
        pile = []
        for it in self.v.items:
            t = it["type"]
            if t == "couverture":
                continue
            if t in ("section", "sous_section", "roster"):
                if t == "section":
                    while pile:
                        self.survey.append({"type": "end_repeat" if pile.pop() == "roster" else "end_group"})
                self._groupe(it, pile)
                pile.append(t)
                continue
            if t == "fin":
                if pile:
                    self.survey.append({"type": "end_repeat" if pile.pop() == "roster" else "end_group"})
                continue
            self._question(it, pile)
        while pile:
            self.survey.append({"type": "end_repeat" if pile.pop() == "roster" else "end_group"})
        for r in getattr(self.v, "regles", []) or []:
            self._noter(None, f"règle critique « {r.get('message')} » sans équivalent dans XLSForm (à vérifier à la main)")
        for nom in getattr(self.v, "tables", None) or {}:
            self._noter(None, f"table de correspondance « {nom} » : écrite dans {nom}.csv, à joindre au formulaire "
                              "(médias) ; dans ODK, lisez-la avec pulldata('" + nom + "', colonne, 'rowcode', code)")
        return self

    def _commun(self, it):
        ligne = {"name": it["variable"], "label": self._texte(it.get("texte"))}
        for lg, texte in self._tr(it["variable"], "texte").items():
            ligne[f"label::{lg}"] = texte
        if it.get("instruction"):
            ligne["hint"] = self._texte(it["instruction"])
            for lg, texte in self._tr(it["variable"], "instruction").items():
                ligne[f"hint::{lg}"] = texte
        relevant, csharp = self._xpath(it, it.get("condition"), "condition")
        if relevant:
            ligne["relevant"] = relevant
        notes = [csharp] if csharp else []
        erreurs = [(e, m) for e, m, g in it.get("_validations") or [] if g == "Error"]
        for e, m, g in it.get("_validations") or []:
            if g != "Error":
                self._noter(it, f"avertissement « {m} » sans équivalent (ODK n'a que des contraintes bloquantes)")
        if erreurs:
            parties, messages, toutes = [], [], True
            for k, (e, m) in enumerate(erreurs, start=1):
                x, c = self._xpath(it, e, "validation", soi=it["variable"])
                if x:
                    parties.append(f"({x})" if len(erreurs) > 1 else x)
                    messages.append(m)
                else:
                    toutes = False
                    notes.append(c)
            if parties:
                ligne["constraint"] = " and ".join(parties)
                ligne["constraint_message"] = " / ".join(messages)
                if toutes and len(erreurs) == 1:
                    notes.append(f"validation#{empreinte(ligne['constraint'])}: {erreurs[0][0]}")
        if it.get("critique") in ("oui", True, "True", "1") or it.get("_critique"):
            ligne["required"] = "yes"
        if it.get("_portee") in ("superviseur", "cachee"):
            self._noter(it, f"question {'du superviseur' if it['_portee'] == 'superviseur' else 'cachée'} : "
                            "exportée comme question ordinaire")
        if it.get("_speciales"):
            self._noter(it, "valeurs spéciales (" + ", ".join(f"{v}={l}" for v, l, _ in it["_speciales"])
                        + ") sans équivalent : ajoutez une question ou une liste")
        if notes:
            ligne["excel2suso_csharp"] = " | ".join(notes)
        return ligne

    @staticmethod
    def _garder(ligne, note):
        if note:
            ligne["excel2suso_csharp"] = " | ".join(filter(None, [ligne.get("excel2suso_csharp"), note]))

    def _groupe(self, it, pile):
        t = it["type"]
        ligne = self._commun(it)
        ligne["name"] = it.get("variable") or f"groupe_{it.get('_ligne')}"
        if t != "roster":
            ligne["type"] = "begin_group"
            if not ligne.get("label"):
                ligne["label"] = it.get("texte") or ligne["name"]
            self.survey.append(ligne)
            return
        ligne["type"] = "begin_repeat"
        source = it.get("taille_roster")
        src = self.items.get(source) if source else None
        if it.get("_fixes"):
            ligne["repeat_count"] = str(len(it["_fixes"]))
            self._noter(it, "titres fixes du roster (" + ", ".join(l for _, l, _ in it["_fixes"]) + ") : "
                            "la répétition a autant de lignes, sans leurs titres")
        elif src and src["type"] in ("entier",):
            ligne["repeat_count"] = "${" + source + "}"
        elif src and src["type"] in ("choix_multiple", "oui_non"):
            ligne["repeat_count"] = f"count-selected(${{{source}}})"
        elif src and src["type"] == "liste":
            ligne["repeat_count"] = f"count(${{{source}}})"
        self.survey.append(ligne)
        # questions du roster : retenues pour les lambdas et les filtres @current
        if src and src["type"] in ("choix_multiple", "oui_non"):
            self.survey.append({"type": "calculate", "name": f"{ligne['name']}_code",
                                "calculation": f"selected-at(${{{source}}}, position(..) - 1)"})

    def _question(self, it, pile):
        t, var = it["type"], it["variable"]
        if pile and pile[-1] == "roster":
            self._repetition[var] = True
        ligne = self._commun(it)
        if t == "variable":
            ligne["type"] = "calculate"
            x, c = self._xpath(it, it.get("expression"), "expression")
            ligne["calculation"] = x or "''"
            ligne.pop("label", None)
            if c:
                ligne["excel2suso_csharp"] = " | ".join(filter(None, [ligne.get("excel2suso_csharp"), c]))
        elif t in ("choix_unique", "choix_multiple", "oui_non"):
            pref = "select_one" if t == "choix_unique" else "select_multiple"
            if it.get("_liee"):
                source = self.items.get(it["_liee"])
                if source and source["type"] == "roster":
                    titre = source.get("titre_roster")
                    if not titre:
                        self._noter(it, "liée à un roster sans question titre : non exportable, liste vide")
                    ligne["type"] = f"{pref} ${{{titre or it['_liee']}}}"
                elif source and source["type"] == "liste":
                    ligne["type"] = f"{pref} ${{{it['_liee']}_texte}}"
                else:
                    ligne["type"] = f"{pref} ${{{it['_liee']}}}"
                if it.get("filtre"):
                    x, c = self._xpath(it, it["filtre"].replace("@current.", ""), "filtre")
                    if x:
                        ligne["choice_filter"] = x
                    self._garder(ligne, c.replace(it["filtre"].replace("@current.", ""), it["filtre"]) if c else c)
            else:
                nom = self._liste(it, it.get("_options") or [])
                ligne["type"] = f"{pref} {nom}"
                filtres = []
                if it.get("_cascade"):
                    filtres.append(f"{it['_cascade']} = ${{{it['_cascade']}}}")
                if it.get("filtre"):
                    x, c = self._xpath(it, it["filtre"], "filtre")
                    if x:
                        filtres.append(x)
                    if c and not it.get("_cascade"):
                        self._garder(ligne, c)
                if filtres:
                    ligne["choice_filter"] = " and ".join(filtres)
            if t == "oui_non":
                self._noter(it, "question oui/non exportée en choix multiple (les « oui ») : la réponse « non » "
                                "explicite n'existe pas dans XLSForm")
            if it.get("_combobox") in (True, "True"):
                ligne["appearance"] = "autocomplete" if t == "choix_unique" else "minimal"
            if it.get("max_reponses") and t != "choix_unique":
                c = f"count-selected(.) <= {it['max_reponses']}"
                ligne["constraint"] = f"({ligne['constraint']}) and {c}" if ligne.get("constraint") else c
        elif t == "liste":
            self.survey.append({"type": "begin_repeat", "name": var, "label": ligne["label"],
                                **({"relevant": ligne["relevant"]} if ligne.get("relevant") else {})})
            self.survey.append({"type": "text", "name": f"{var}_texte", "label": ligne["label"]})
            self.survey.append({"type": "end_repeat"})
            if it.get("max_reponses"):
                self._noter(it, f"liste : au plus {it['max_reponses']} éléments (limite non reprise)")
            return
        elif t == "geographie":
            ligne["type"] = {"ligne": "geotrace", "points": "geotrace"}.get(it.get("geometrie") or "", "geoshape")
        elif t == "date":
            ligne["type"] = "datetime" if it.get("heure_actuelle") in ("oui", True) else "date"
            if it.get("_date_defaut"):
                ligne["default"] = str(it["_date_defaut"])[:10]
        elif t == "photo":
            ligne["type"] = "image"
            if it.get("signature") in ("oui", True):
                ligne["appearance"] = "signature"
        else:
            ligne["type"] = TYPES.get(t, "text")
            if t == "texte" and it.get("masque"):
                rx = "".join("[0-9]" if c == "#" else "[A-Za-z]" if c == "~" else "." if c == "*" else re.escape(c)
                             for c in it["masque"])
                c = f"regex(., '^{rx}$')"
                ligne["constraint"] = f"({ligne['constraint']}) and {c}" if ligne.get("constraint") else c
                ligne.setdefault("constraint_message", f"Format attendu : {it['masque']}")
            if t == "entier" and it.get("non_negatif") in ("oui", True):
                c = ". >= 0"
                ligne["constraint"] = f"({ligne['constraint']}) and {c}" if ligne.get("constraint") else c
        if t == "texte_statique" and it.get("image"):
            ligne["image"] = f"{it['image']}.png"   # fichier copié à côté du XLSForm
            self._noter(it, f"image « {it['image']} » : joignez le fichier au formulaire (médias)")
        self.survey.append(ligne)

    # ---- écriture
    def ecrire(self, chemin):
        if not self.survey:
            self.executer()
        wb = openpyxl.Workbook()
        langues = sorted({k.split("::", 1)[1] for r in self.survey + self.choices for k in r if "::" in k})

        def feuille(nom, lignes, base):
            ws = wb.create_sheet(nom)
            colonnes = list(base)
            for r in lignes:
                for k in r:
                    if k not in colonnes:
                        colonnes.append(k)
            nommer = {c: (f"{c}::{code(self.langue)}" if c in ("label", "hint", "constraint_message", "image") and langues
                          else f"{c.split('::')[0]}::{code(c.split('::')[1])}" if "::" in c else c) for c in colonnes}
            ws.append([nommer[c] for c in colonnes])
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="4F46E5")
            for r in lignes:
                ws.append([r.get(c) for c in colonnes])
            ws.freeze_panes = "A2"
            for k, c in enumerate(colonnes, start=1):
                ws.column_dimensions[openpyxl.utils.get_column_letter(k)].width = 40 if c in ("label", "relevant", "constraint", "calculation") else 18
            return ws
        wb.remove(wb.active)
        feuille("survey", self.survey, ["type", "name", "label", "hint", "required", "relevant", "constraint",
                                         "constraint_message", "calculation", "choice_filter", "appearance",
                                         "repeat_count", "default"])
        feuille("choices", self.choices, ["list_name", "name", "label"])
        reglages = {"form_title": self.titre, "form_id": self.variable,
                    "version": datetime.datetime.now().strftime("%Y%m%d%H%M")}
        if langues:
            reglages["default_language"] = code(self.langue)
        ws = wb.create_sheet("settings")
        ws.append(list(reglages))
        ws.append(list(reglages.values()))
        wb.save(chemin)
        self.fichiers_joints = self._joints(chemin)
        return self.remarques

    def _joints(self, chemin):
        """Tables (CSV) et images à joindre au formulaire, écrites à côté du XLSForm : [chemins]."""
        import csv
        import shutil
        from pathlib import Path
        dossier, sortie = Path(chemin).parent, []
        for nom, t in (getattr(self.v, "tables", None) or {}).items():
            f = dossier / f"{nom}.csv"
            with open(f, "w", newline="", encoding="utf-8") as h:
                w = csv.writer(h)
                w.writerow(t["colonnes"])
                w.writerows(t["lignes"])
            sortie.append(str(f))
        images = getattr(self.v, "images", None) or {}
        for r in self.survey:
            nom = (r.get("image") or "")[:-4]
            if nom in images and Path(images[nom]).is_file():
                f = dossier / r["image"]
                if Path(images[nom]).resolve() != f.resolve():
                    shutil.copyfile(images[nom], f)
                sortie.append(str(f))
        return sorted(set(sortie))


def empreinte(xpath):
    import hashlib
    return hashlib.sha256(" ".join((xpath or "").split()).encode("utf-8")).hexdigest()[:8]


CODES_LANGUES = {"français": "fr", "francais": "fr", "french": "fr", "english": "en", "anglais": "en", "español": "es",
                 "espagnol": "es", "spanish": "es", "português": "pt", "portugais": "pt", "portuguese": "pt",
                 "arabe": "ar", "arabic": "ar", "العربية": "ar", "kiswahili": "sw", "swahili": "sw", "wolof": "wo",
                 "hausa": "ha", "bambara": "bm", "lingala": "ln", "malagasy": "mg", "deutsch": "de", "russe": "ru"}


def code(langue):
    """« Français » -> « Français (fr) » : nom de langue d'XLSForm avec son code (ODK le demande)."""
    if re.search(r"\(([a-z]{2,3})\)\s*$", langue):
        return langue
    c = CODES_LANGUES.get(langue.strip().lower())
    return f"{langue} ({c})" if c else langue


def exporter_xlsform(valide, chemin, titre=None, variable=None):
    """Écrit le XLSForm et renvoie les remarques (ce qui n'a pas d'équivalent)."""
    return ExportXlsform(valide, titre, variable).executer().ecrire(chemin)
