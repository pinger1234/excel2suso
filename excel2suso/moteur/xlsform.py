"""Conversion d'un formulaire XLSForm (ODK, KoboToolbox, SurveyCTO, Ona…) en classeur excel2suso.

Un XLSForm est un classeur Excel avec les feuilles « survey », « choices » et « settings ». La conversion :
- types de questions, groupes (sections, sous-sections) et répétitions (rosters) ;
- listes de choix : codes numériques (les codes texte d'ODK deviennent 1, 2, 3… et sont signalés),
  listes en cascade (choice_filter « colonne = ${question} ») ;
- expressions XPath d'ODK (relevant, constraint, calculation, choice_filter) traduites en C# de
  Survey Solutions : ${x} → x, = → ==, and/or/not(), selected(), count-selected(), if(), concat()…
- libellés : ${x} → %x% ; questions obligatoires (required) → questions critiques ;
- langues (label::English (en)…) : la langue par défaut donne les textes, les autres la feuille traductions.

Ce qui n'a pas d'équivalent dans Survey Solutions est signalé dans le rapport d'import (à compléter,
hypothèses, à revoir) : le classeur obtenu se vérifie ensuite comme n'importe quel classeur."""

import re
import unicodedata
from pathlib import Path

from .pdf.assemblage import RapportImport
from .projet import Projet

NON_REPRIS = ("métadonnées automatiques (start, end, today, deviceid…, enregistrées d'office par Survey Solutions), "
              "fichiers joints (media::image, select_one_from_file), valeurs par défaut (sauf hidden), apparences de mise en page")

METADONNEES = {"start", "end", "today", "deviceid", "imei", "subscriberid", "simserial", "phonenumber", "username",
               "email", "audit", "start-geopoint", "start_geopoint", "instanceid", "uuid", "_id", "_uuid",
               "background-geopoint", "background_geopoint", "xml-external", "csv-external", "deviceid"}
TYPES_SIMPLES = {
    "text": "texte", "string": "texte", "integer": "entier", "int": "entier", "decimal": "decimal",
    "date": "date", "datetime": "date", "dateTime": "date", "time": "texte",
    "geopoint": "gps", "geotrace": "geographie", "geoshape": "geographie",
    "image": "photo", "photo": "photo", "audio": "audio", "barcode": "code_barres",
    "note": "texte_statique", "calculate": "variable", "acknowledge": "choix_unique", "trigger": "choix_unique",
    "range": "entier", "percentage": "entier", "hidden": "variable",
}
NON_PRIS_EN_CHARGE = {"video", "file", "background-audio", "background_audio", "xml-external",
                      "csv-external", "osm", "rank_external"}
APPARENCES_COMBOBOX = ("minimal", "autocomplete", "search", "quick")


def _empreinte(xpath):
    import hashlib
    return hashlib.sha256(" ".join((xpath or "").split()).encode("utf-8")).hexdigest()[:8]


class ErreurXlsform(Exception):
    pass


def _texte(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _ascii(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def _cle_colonne(entete):
    """« label::English (en) » -> ("label", "English (en)") ; « label » -> ("label", "") ;
    « media::image::French » -> ("media::image", "French")."""
    h = _texte(entete)
    if not h:
        return None, ""
    parties = re.split(r"::?", h)
    base = parties[0].strip().lower().replace(" ", "_")
    if base == "media" and len(parties) > 1:
        base = "media::" + parties[1].strip().lower()
        parties = parties[1:]
    if base in ("jr", "bind", "body", "instance") and len(parties) > 1:      # bind::jr:… ignorés
        return h.lower(), ""
    langue = "::".join(p.strip() for p in parties[1:]) if len(parties) > 1 else ""
    return base, langue


def nom_langue(langue):
    """« English (en) » -> « English » (nom vu par les enquêteurs)."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", langue).strip() or langue


def est_xlsform(chemin):
    """Vrai si le classeur est un XLSForm (feuille « survey » avec une colonne « type »)."""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(chemin, read_only=True, data_only=True)
    except Exception:  # noqa: BLE001
        return False
    try:
        ws = next((w for w in wb.worksheets if w.title.strip().lower() == "survey"), None)
        if ws is None:
            return False
        entetes = next(ws.iter_rows(values_only=True, max_row=1), ())
        return any(_texte(h).lower() == "type" for h in entetes) and any(_texte(h).lower() == "name" for h in entetes)
    finally:
        wb.close()


def _lire_feuille(wb, nom):
    ws = next((w for w in wb.worksheets if w.title.strip().lower() == nom), None)
    if ws is None:
        return [], []
    rangs = ws.iter_rows(values_only=True)
    premiere = next(rangs, None)
    if not premiere:
        return [], []
    entetes = [_cle_colonne(h) for h in premiere]
    while entetes and entetes[-1][0] is None:        # colonnes vides en fin d'en-tête
        entetes.pop()
    sortie, vides = [], 0
    for k, r in enumerate(rangs, start=2):
        if not any(v not in (None, "") for v in r[:len(entetes)]):
            vides += 1
            if vides >= 500:          # feuille « formatée » jusqu'à la ligne 1 048 576 : on s'arrête
                break
            continue
        vides = 0
        d = {"_ligne": k}
        for (base, langue), v in zip(entetes, r):
            if base is None:
                continue
            t = _texte(v)
            if t:
                d.setdefault(base, {})[langue] = t
        if len(d) > 1:
            sortie.append(d)
    langues = sorted({lg for b, lg in entetes if b and lg})
    return sortie, langues


# --------------------------------------------------------------------------- expressions XPath -> C#

class _Lexeur:
    MOTIF = re.compile(r"""
        (?P<espace>\s+)
      | (?P<ref>\$\{\s*([^}\s]+)\s*\})
      | (?P<chaine>'[^']*'|"[^"]*")
      | (?P<nombre>\d+\.\d*|\.\d+|\d+)
      | (?P<op><=|>=|!=|=|<|>|\+|-|\*|\(|\)|,|\||\[|\])
      | (?P<point>\.\.|\.)
      | (?P<nom>[A-Za-z_][\w:.\-]*)
      | (?P<autre>.)
    """, re.X)

    def __init__(self, texte):
        self.jetons = []
        for m in self.MOTIF.finditer(texte):
            genre = m.lastgroup
            if genre == "espace":
                continue
            if genre == "ref":
                self.jetons.append(("ref", m.group(3)))
            elif genre == "nom" and m.group() in ("and", "or", "div", "mod"):
                self.jetons.append(("op", m.group()))
            else:
                self.jetons.append((genre, m.group()))
        self.i = 0

    def voir(self, k=0):
        return self.jetons[self.i + k] if self.i + k < len(self.jetons) else ("fin", "")

    def prendre(self):
        j = self.voir()
        self.i += 1
        return j


class ErreurExpression(Exception):
    pass


class Traducteur:
    """Traduit les expressions XPath d'un XLSForm en C# de Survey Solutions.

    contexte : {nom ODK: {"variable": nom SuSo, "type": type excel2suso, "codes": {code ODK: code SuSo}}}"""

    def __init__(self, contexte):
        self.tables_utilisees = set()
        self.contexte = contexte
        self.doutes = []

    def traduire(self, expr, soi=None):
        """-> (C#, liste de remarques) ; soi : question à laquelle se rapporte « . »."""
        self.doutes = []
        self.soi = soi
        lex = _Lexeur(expr)
        self.lex = lex
        noeud = self._ou()
        if lex.voir()[0] != "fin":
            raise ErreurExpression(f"fin d'expression inattendue : « {lex.voir()[1]} »")
        return self._emettre(noeud), self.doutes

    # --- analyse (arbre : tuples)
    def _binaire(self, suivant, ops):
        g = suivant()
        while self.lex.voir()[0] == "op" and self.lex.voir()[1] in ops:
            op = self.lex.prendre()[1]
            g = ("bin", op, g, suivant())
        return g

    def _ou(self):
        return self._binaire(self._et, ("or",))

    def _et(self):
        return self._binaire(self._egal, ("and",))

    def _egal(self):
        return self._binaire(self._rel, ("=", "!="))

    def _rel(self):
        return self._binaire(self._add, ("<", "<=", ">", ">="))

    def _add(self):
        return self._binaire(self._mul, ("+", "-"))

    def _mul(self):
        return self._binaire(self._unaire, ("*", "div", "mod"))

    def _unaire(self):
        if self.lex.voir() == ("op", "-"):
            self.lex.prendre()
            return ("neg", self._unaire())
        return self._union()

    def _union(self):
        return self._binaire(self._primaire, ("|",))

    def _primaire(self):
        genre, v = self.lex.prendre()
        if genre == "nombre":
            return ("nombre", v)
        if genre == "chaine":
            return ("chaine", v[1:-1])
        if genre == "ref":
            return ("ref", v)
        if genre == "point":
            return ("soi",) if v == "." else ("parent",)
        if genre == "op" and v == "(":
            e = self._ou()
            self._attendre(")")
            return ("paren", e)
        if genre == "nom":
            if self.lex.voir() == ("op", "("):
                self.lex.prendre()
                args = []
                if self.lex.voir() != ("op", ")"):
                    args.append(self._ou())
                    while self.lex.voir() == ("op", ","):
                        self.lex.prendre()
                        args.append(self._ou())
                self._attendre(")")
                return ("appel", v, args)
            return ("chemin", v)
        raise ErreurExpression(f"élément inattendu : « {v} »")

    def _attendre(self, symbole):
        j = self.lex.prendre()
        if j != ("op", symbole):
            raise ErreurExpression(f"« {symbole} » attendu")

    # --- émission
    def _info(self, noeud):
        if noeud[0] == "ref":
            return self.contexte.get(noeud[1])
        if noeud[0] == "soi" and self.soi:
            return self.contexte.get(self.soi)
        return None

    def _var(self, nom):
        info = self.contexte.get(nom)
        if not info:
            self.doutes.append(f"${{{nom}}} ne correspond à aucune question convertie")
            return nom
        return info["variable"]

    def _code(self, info, litteral):
        """Code SuSo d'une valeur de choix ODK."""
        codes = (info or {}).get("codes") or {}
        if litteral in codes:
            return str(codes[litteral])
        if re.fullmatch(r"-?\d+", litteral or ""):
            return litteral
        self.doutes.append(f"valeur « {litteral} » absente de la liste de choix")
        return f'"{litteral}"'

    def _chaine(self, t):
        return '"' + t.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def _emettre(self, n):
        g = n[0]
        if g == "nombre":
            return n[1] if not n[1].startswith(".") else "0" + n[1]
        if g == "chaine":
            return self._chaine(n[1])
        if g == "ref":
            return self._var(n[1])
        if g == "soi":
            return "self"
        if g == "parent":
            self.doutes.append("« .. » (élément parent) n'a pas d'équivalent direct")
            return "self"
        if g == "paren":
            return "(" + self._emettre(n[1]) + ")"
        if g == "neg":
            return "-" + self._emettre(n[1])
        if g == "chemin":
            if n[1] in ("true", "false"):
                return n[1]
            self.doutes.append(f"chemin XPath « {n[1]} » à remplacer par une question")
            return re.sub(r"\W", "_", n[1].split("/")[-1])
        if g == "bin":
            return self._binaire_cs(n)
        if g == "appel":
            return self._appel(n[1], n[2])
        raise ErreurExpression("expression non reconnue")

    def _binaire_cs(self, n):
        _, op, a, b = n
        if op in ("=", "!="):
            # comparaison à la chaîne vide : réponse donnée ou non
            for x, y in ((a, b), (b, a)):
                if y[0] == "chaine" and y[1] == "" and x[0] in ("ref", "soi"):
                    cs = f"IsAnswered({self._emettre(x)})"
                    return cs if op == "!=" else "!" + cs
            info_a, info_b = self._info(a), self._info(b)
            for x, y, info in ((a, b, info_a), (b, a, info_b)):
                if info and y[0] in ("chaine", "nombre") and info["type"] in ("choix_unique", "choix_multiple"):
                    code = self._code(info, y[1])
                    if info["type"] == "choix_multiple":
                        self.doutes.append("comparaison directe d'une question à choix multiples")
                        cs = f"{self._emettre(x)}.Contains({code})"
                        return cs if op == "=" else "!" + cs
                    return f"{self._emettre(x)} {'==' if op == '=' else '!='} {code}"
                if info and y[0] == "chaine" and info["type"] in ("entier", "decimal") and \
                        re.fullmatch(r"-?\d+(\.\d+)?", y[1]):
                    return f"{self._emettre(x)} {'==' if op == '=' else '!='} {y[1]}"
            return f"{self._emettre(a)} {'==' if op == '=' else '!='} {self._emettre(b)}"
        if op in ("<", "<=", ">", ">="):
            gauche, droite = self._emettre(a), self._emettre(b)
            for x, y in ((a, b), (b, a)):
                info = self._info(x)
                if info and info["type"] in ("entier", "decimal") and y[0] == "chaine" and \
                        re.fullmatch(r"-?\d+(\.\d+)?", y[1]):
                    if x is a:
                        droite = y[1]
                    else:
                        gauche = y[1]
            return f"{gauche} {op} {droite}"
        cs = {"and": "&&", "or": "||", "div": "/", "mod": "%", "+": "+", "-": "-", "*": "*"}.get(op)
        if cs is None:
            self.doutes.append(f"opérateur « {op} » sans équivalent")
            cs = op
        return f"{self._emettre(a)} {cs} {self._emettre(b)}"

    def _appel(self, nom, args):
        e = [self._emettre(a) for a in args]
        nom_court = nom.split(":")[-1]
        if nom_court == "selected" and len(args) == 2:
            info = self._info(args[0])
            litteral = args[1][1] if args[1][0] in ("chaine", "nombre") else None
            code = self._code(info, litteral) if litteral is not None else e[1]
            if info and info["type"] == "choix_unique":
                return f"{e[0]} == {code}"
            return f"{e[0]}.Contains({code})"
        if nom_court == "count-selected" and len(args) == 1:
            return f"{e[0]}.Length"
        if nom_court == "string-length":
            return f"({e[0] if e else 'self'} ?? \"\").Length"
        if nom_court == "not" and len(args) == 1:
            return f"!({e[0]})"
        if nom_court == "if" and len(args) == 3:
            return f"({e[0]} ? {e[1]} : {e[2]})"
        if nom_court in ("true", "false") and not args:
            return nom_court
        if nom_court == "today" and not args:
            return "DateTime.Today"
        if nom_court == "now" and not args:
            return "DateTime.Now"
        if nom_court == "concat":
            return "(" + " + ".join(f"{x}.ToString()" if a[0] not in ("chaine",) else x
                                    for x, a in zip(e, args)) + ")" if e else '""'
        if nom_court == "coalesce" and len(args) == 2:
            return f"({e[0]} ?? {e[1]})"
        if nom_court == "int" and len(args) == 1:
            return f"(long)Math.Floor((double)({e[0]}))"
        if nom_court == "number" and len(args) == 1:
            return f"(double)({e[0]})"
        if nom_court == "string" and len(args) == 1:
            return f"{e[0]}.ToString()"
        if nom_court == "round" and len(args) in (1, 2):
            return f"Math.Round((double)({e[0]}){', ' + e[1] if len(e) > 1 else ''})"
        if nom_court in ("abs", "sqrt", "floor", "ceiling", "exp", "log", "log10", "sin", "cos", "tan") and len(e) == 1:
            return f"Math.{nom_court.capitalize() if nom_court != 'log10' else 'Log10'}({e[0]})"
        if nom_court == "pow" and len(e) == 2:
            return f"Math.Pow({e[0]}, {e[1]})"
        if nom_court in ("min", "max") and len(e) >= 2:
            sortie = e[0]
            for x in e[1:]:
                sortie = f"Math.{nom_court.capitalize()}({sortie}, {x})"
            return sortie
        if nom_court == "regex" and len(e) == 2:
            return f"System.Text.RegularExpressions.Regex.IsMatch({e[0]} ?? \"\", {e[1]})"
        if nom_court in ("contains", "starts-with", "ends-with") and len(e) == 2:
            methode = {"contains": "Contains", "starts-with": "StartsWith", "ends-with": "EndsWith"}[nom_court]
            return f"({e[0]} ?? \"\").{methode}({e[1]})"
        if nom_court == "position" and len(args) <= 1:
            return "(@rowcode)"
        if nom_court == "selected-at" and len(e) == 2 and "@rowcode" in e[1]:
            return "@rowcode"                 # code de l'option de la ligne (roster d'un choix multiple)
        if nom_court == "indexed-repeat" and len(args) >= 3 and args[0][0] == "ref":
            info = self._info(args[0])
            roster = (info or {}).get("roster")
            if roster:
                return f"{roster}.Skip((int)({e[2]}) - 1).FirstOrDefault()?.{e[0]}"
        if nom_court == "pulldata" and len(args) == 4 and args[0][0] == "chaine":
            table = re.sub(r"\W", "_", args[0][1].strip("'\""))
            colonne = args[1][1].strip("'\"") if args[1][0] == "chaine" else "valeur"
            self.tables_utilisees.add(table)
            self.doutes.append(f"pulldata() → table de correspondance « {table} » (fichier {table}.csv joint au "
                               "formulaire, première colonne numérique = rowcode)")
            return f"({table}.ContainsKey((long)({e[3]})) ? {table}[(long)({e[3]})].{colonne} : null)"
        if nom_court in ("sum", "count", "max", "min") and len(args) == 1 and args[0][0] == "ref":
            info = self._info(args[0])
            roster = (info or {}).get("roster")
            if nom_court == "count" and info and info["type"] == "roster":
                return f"{e[0]}.Count()"
            if roster:
                methode = {"sum": "Sum", "count": "Count", "max": "Max", "min": "Min"}[nom_court]
                if nom_court == "count":
                    return f"{roster}.Count(x => IsAnswered(x.{e[0]}))"
                return f"{roster}.{methode}(x => x.{e[0]} ?? 0)"
        if nom_court == "today":
            return "DateTime.Today"
        if nom_court == "decimal-date-time" and len(e) == 1:
            self.doutes.append("decimal-date-time() : vérifier la conversion de date")
            return f"({e[0]})"
        if nom_court == "date" and len(e) == 1:
            return f"DateTime.Parse({e[0]}.ToString())"
        if nom_court == "format-date" and len(e) == 2:
            self.doutes.append("format-date() : format de date à vérifier")
            return f"{e[0]}.ToString()"
        if nom_court == "choice-name":
            self.doutes.append("jr:choice-name() : utilisez une substitution %question% ou une étiquette")
            return e[0] if e else '""'
        self.doutes.append(f"fonction ODK « {nom}() » sans équivalent automatique")
        return f"{nom_court.replace('-', '_')}({', '.join(e)})"


# --------------------------------------------------------------------------- conversion

class ConversionXlsform:
    """ConversionXlsform(chemin).executer() -> (Projet, RapportImport)."""

    def __init__(self, chemin):
        self.chemin = chemin
        self.rapport = RapportImport()
        self.rapport.non_repris = NON_REPRIS

    # --- lecture
    def executer(self):
        import openpyxl
        if str(self.chemin).lower().endswith(".xls"):
            raise ErreurXlsform("ce formulaire est au format Excel 97 (.xls) : ouvrez-le dans Excel et enregistrez-le "
                                "au format .xlsx, puis recommencez.")
        try:
            wb = openpyxl.load_workbook(self.chemin, read_only=True, data_only=True)
        except Exception as e:  # noqa: BLE001
            raise ErreurXlsform(f"classeur illisible : {e}") from e
        try:
            survey, langues_s = _lire_feuille(wb, "survey")
            choices, langues_c = _lire_feuille(wb, "choices")
            settings, _ = _lire_feuille(wb, "settings")
        finally:
            wb.close()
        if not survey:
            raise ErreurXlsform("pas de feuille « survey » : ce classeur n'est pas un formulaire XLSForm (ODK, "
                                "KoboToolbox).")
        self.reglages = {k: v.get("", next(iter(v.values()))) for k, v in (settings[0] if settings else {}).items()
                         if k != "_ligne"}
        self._langues(langues_s + langues_c, survey)
        self._listes(choices)
        survey = self._kobo(survey)
        projet = self._convertir(survey)
        return projet, self.rapport

    def _langues(self, langues, survey):
        toutes = sorted(set(langues))
        defaut = self.reglages.get("default_language", "")
        sans_langue = any("" in r.get("label", {}) for r in survey)
        if defaut and defaut in toutes:
            self.langue = defaut
        elif sans_langue or not toutes:
            self.langue = ""
        else:
            self.langue = toutes[0]
        self.autres = [lg for lg in toutes if lg != self.langue]
        self.nom_langue = nom_langue(self.langue) if self.langue else (nom_langue(defaut) if defaut else "")
        if self.autres:
            self.rapport.hypothese(f"langue d'origine : {self.nom_langue or 'colonnes sans langue'} ; "
                                   f"traductions reprises : {', '.join(nom_langue(l) for l in self.autres)}")

    def _txt(self, valeurs, langue=None):
        """Texte d'une colonne multilingue dans la langue voulue (par défaut : langue d'origine, sinon la 1re)."""
        if not valeurs:
            return ""
        langue = self.langue if langue is None else langue
        if langue in valeurs:
            return valeurs[langue]
        if langue == self.langue:
            return valeurs.get("", next(iter(valeurs.values())))
        return ""

    def _listes(self, choices):
        """Listes de choix : {liste: [(nom ODK, {langue: libellé}, {colonne: valeur})]}."""
        self.listes = {}
        for r in choices:
            liste = self._txt(r.get("list_name") or r.get("list name") or {})
            nom = self._txt(r.get("name") or r.get("value") or {})
            if not liste or nom == "":
                continue
            autres = {k: self._txt(v) for k, v in r.items() if k not in ("list_name", "list name", "name", "value",
                                                                           "label", "_ligne") and isinstance(v, dict)}
            self.listes.setdefault(liste, []).append((nom, r.get("label") or {}, autres))
        self.codes = {}          # {liste: {nom ODK: code SuSo}}
        for liste, choix in self.listes.items():
            noms = [c[0] for c in choix]
            if all(re.fullmatch(r"-?\d+", n) for n in noms) and len(set(noms)) == len(noms):
                self.codes[liste] = {n: int(n) for n in noms}
            else:
                self.codes[liste] = {n: k for k, n in enumerate(noms, start=1)}
                exemples = ", ".join(f"{n}→{k}" for n, k in list(self.codes[liste].items())[:4])
                self.rapport.hypothese(f"liste « {liste} » : codes texte remplacés par des numéros ({exemples}"
                                       f"{'…' if len(noms) > 4 else ''}) ; les données exportées utiliseront ces "
                                       "numéros")

    # --- extensions KoboToolbox (matrice, notation, classement)
    def _kobo(self, survey):
        """Réécrit les structures propres à KoboToolbox en XLSForm standard, comme le fait KoboToolbox lui-même :
        begin_kobomatrix (kobo--matrix_list) -> répétition sur les éléments de la liste (roster fixe) ;
        begin_score / score__row (kobo--score-choices) -> groupe de choix uniques sur la même échelle ;
        begin_rank / rank__level (kobo--rank-items) -> choix multiple ordonné, limité au nombre de rangs."""
        def genre(r):
            return re.sub(r"[\s_]+", " ", self._txt(r.get("type") or {}).strip().lower())

        def val(texte):
            return {"": texte}

        sortie, i = [], 0
        while i < len(survey):
            r, g = survey[i], genre(survey[i])
            nom = self._txt(r.get("name") or {})
            ou = f"ligne {r['_ligne']} ({nom or g})"
            if g == "begin kobomatrix":
                liste = self._txt(r.get("kobo--matrix_list") or {})
                d = {k: v for k, v in r.items() if k not in ("type", "kobo--matrix_list")}
                d["type"] = val("begin_repeat")
                d["_kobo_liste"] = liste
                sortie.append(d)
                if liste not in self.listes:
                    self.rapport.completer(f"{ou} : matrice sur la liste « {liste} » introuvable dans la feuille "
                                           "choices : complétez « liste_fixe » du roster")
                self.rapport.hypothese(f"{ou} : matrice KoboToolbox → roster fixe sur les éléments de « {liste} » "
                                       "(une ligne par élément ; KoboToolbox exportait une colonne par élément et "
                                       "par question, Survey Solutions exporte un fichier du roster)")
            elif g == "end kobomatrix":
                sortie.append({"_ligne": r["_ligne"], "type": val("end_repeat")})
            elif g == "begin score":
                liste = self._txt(r.get("kobo--score-choices") or {})
                requis = r.get("required")
                d = {k: v for k, v in r.items() if k not in ("type", "kobo--score-choices", "required")}
                d["type"] = val("begin_group")
                sortie.append(d)
                i += 1
                lignes = 0
                while i < len(survey) and genre(survey[i]) != "end score":
                    q = dict(survey[i])
                    if genre(q) == "score row":
                        q["type"] = val(f"select_one {liste}")
                        if requis and "required" not in q:
                            q["required"] = requis
                        lignes += 1
                    sortie.append(q)
                    i += 1
                sortie.append({"_ligne": survey[i]["_ligne"] if i < len(survey) else r["_ligne"],
                               "type": val("end_group")})
                self.rapport.hypothese(f"{ou} : notation KoboToolbox (rating) → {lignes} question(s) à choix unique "
                                       f"sur l'échelle « {liste} », regroupées dans une sous-section")
            elif g == "begin rank":
                liste = self._txt(r.get("kobo--rank-items") or {})
                niveaux = []
                i += 1
                while i < len(survey) and genre(survey[i]) != "end rank":
                    if genre(survey[i]) == "rank level":
                        niveaux.append(self._libelle(survey[i]) or self._txt(survey[i].get("name") or {}))
                    i += 1
                d = {k: v for k, v in r.items() if k not in ("type", "kobo--rank-items",
                                                              "kobo--rank-constraint-message")}
                d["type"] = val(f"rank {liste}")
                if niveaux:
                    d["_max_reponses"] = len(niveaux)
                sortie.append(d)
                self.rapport.hypothese(f"{ou} : classement KoboToolbox ({len(niveaux)} rang(s)) → choix multiple "
                                       "ordonné : l'ordre des réponses cochées donne le rang (KoboToolbox exportait "
                                       "une colonne par rang)")
            else:
                sortie.append(r)
            i += 1
        return sortie

    # --- noms
    def _variable(self, nom, prises, noter=True):
        v = re.sub(r"[^A-Za-z0-9_]", "_", _ascii(nom))
        if not v or not v[0].isalpha():
            v = "v_" + v
        v = v[:32]
        base, k = v, 2
        while v.lower() in prises:
            v = f"{base[:32 - len(str(k)) - 1]}_{k}"
            k += 1
        prises.add(v.lower())
        if v != nom and noter:
            self.renommees.append(f"{nom} → {v}")
        return v

    def _nom_groupe(self, nom, prefixe, prises):
        """Nom d'un groupe : celui du formulaire s'il est libre (les expressions qui le citent restent justes),
        sinon préfixé (sec_, grp_)."""
        if not nom:
            return ""
        libre = re.sub(r"[^A-Za-z0-9_]", "_", _ascii(nom))[:32]
        if libre and libre[0].isalpha() and libre.lower() not in prises:
            prises.add(libre.lower())
            return libre
        return self._variable(prefixe + nom, prises, False)

    def _nom_liste(self, nom):
        v = re.sub(r"[^A-Za-z0-9_]", "_", _ascii(nom))
        if not v or not v[0].isalpha():
            v = "l_" + v
        v = v[:25]
        base, k = v, 2
        while v.lower() in self.noms_listes_pris and self.noms_listes.get(nom) != v:
            v = f"{base[:25 - len(str(k)) - 1]}_{k}"
            k += 1
        return v

    # --- questions
    @staticmethod
    def _listes_texte(survey, txt):
        """begin_repeat X (sans repeat_count) / text Y / end_repeat -> une question « liste » X ; ${Y} désigne X."""
        sortie, alias, i = [], {}, 0
        def t(r):
            return txt(r.get("type") or {}).replace(" ", "_").lower()
        while i < len(survey):
            r = survey[i]
            if t(r) == "begin_repeat" and i + 2 < len(survey) and t(survey[i + 1]) in ("text", "string") \
                    and t(survey[i + 2]) == "end_repeat" and not txt(r.get("repeat_count") or r.get("jr:count") or {}):
                q = dict(survey[i + 1])
                q["type"] = {"": "__liste"}
                q["name"] = r.get("name")
                q["label"] = r.get("label") or q.get("label")
                if r.get("relevant"):
                    q["relevant"] = r["relevant"]
                alias[txt(survey[i + 1].get("name") or {})] = txt(r.get("name") or {})
                sortie.append(q)
                i += 3
                continue
            sortie.append(r)
            i += 1
        return sortie, alias

    def _convertir(self, survey):
        survey, self.alias_listes = self._listes_texte(survey, self._txt)
        self.images = []
        self.renommees = []
        prises = set()
        lignes_type = []
        # 1er passage : noms, types, contexte des expressions
        self.contexte = {}
        pile_rosters = []
        utilisations = {}
        for r in survey:
            brut = self._txt(r.get("type") or {})
            nom = self._txt(r.get("name") or {})
            t, liste, ou_autre = self._type(brut)
            if t in ("debut_groupe", "debut_roster", "fin_groupe", "fin_roster"):
                if t == "debut_roster" and nom:
                    pile_rosters.append(self._variable(nom, prises))
                    self.contexte[nom] = {"variable": pile_rosters[-1], "type": "roster"}
                elif t == "fin_roster" and pile_rosters:
                    pile_rosters.pop()
                lignes_type.append((r, brut, nom, t, liste, ou_autre, None))
                continue
            variable = self._variable(nom, prises) if nom and t not in ("ignore", "metadonnee") else ""
            if nom and variable:
                self.contexte[nom] = {"variable": variable, "type": t, "codes": self.codes.get(liste, {}),
                                      "roster": pile_rosters[-1] if pile_rosters else None, "liste": liste}
            if liste:
                utilisations[liste] = utilisations.get(liste, 0) + 1
            lignes_type.append((r, brut, nom, t, liste, ou_autre, variable))
        self.trad = Traducteur(self.contexte)
        self.noms_listes, self.noms_listes_pris = {}, set()
        self.categories, self.lignes, self.traductions = [], [], {}
        self.listes_categories = {l for l, n in utilisations.items() if n > 1 or len(self.listes.get(l, [])) > 60}
        metadonnees, non_pris, obligatoires = [], [], 0
        pile = []                 # "section" | "sous_section" | "roster" (pour les fins)
        section_ouverte = False
        compteur_sections = 0
        for r, brut, nom, t, liste, ou_autre, variable in lignes_type:
            ou = f"ligne {r['_ligne']} ({nom or brut})"
            if t == "metadonnee":
                metadonnees.append(nom or brut)
                continue
            if t == "ignore":
                if brut:
                    non_pris.append(f"{ou} : type « {brut} »")
                continue
            if t == "debut_groupe":
                texte = self._libelle(r) or nom or "Groupe"
                condition = self._expr(r, "relevant", ou, nom)
                if not pile:
                    self.lignes.append({"type": "section", "texte": texte, "condition": condition,
                                        "variable": self._nom_groupe(nom, "sec_", prises)})
                    section_ouverte = True
                    compteur_sections += 1
                    pile.append("section")
                else:
                    self.lignes.append({"type": "sous_section", "texte": texte, "condition": condition,
                                        "variable": self._nom_groupe(nom, "grp_", prises)})
                    pile.append("sous_section")
                self._traductions_ligne(self.lignes[-1], r)
                continue
            if t == "debut_roster":
                if not pile and not section_ouverte:
                    self.lignes.append({"type": "section", "texte": self._libelle(r) or nom or "Section"})
                    section_ouverte = True
                    compteur_sections += 1
                roster = self.contexte.get(nom, {}).get("variable") or self._variable(nom or "roster", prises)
                ligne = {"type": "roster", "variable": roster, "texte": self._libelle(r) or nom,
                         "condition": self._expr(r, "relevant", ou, nom)}
                self._taille_roster(r, ligne, ou, prises)
                self.lignes.append(ligne)
                pile.append("roster")
                self._traductions_ligne(ligne, r)
                continue
            if t in ("fin_groupe", "fin_roster"):
                if not pile:
                    self.rapport.revoir(f"{ou} : fin de groupe sans début")
                    continue
                genre = pile.pop()
                if genre in ("sous_section", "roster"):
                    self.lignes.append({"type": "fin"})
                continue
            if t == "non_pris":
                non_pris.append(f"{ou} : type « {brut} » sans équivalent dans Survey Solutions")
                continue
            if not section_ouverte:
                self.lignes.append({"type": "section", "texte": self.reglages.get("form_title") or "Questionnaire"})
                section_ouverte = True
                compteur_sections += 1
            ligne = {"type": t, "variable": variable, "texte": self._libelle(r) or nom}
            instruction = self._txt(r.get("hint") or {}) or self._txt(r.get("guidance_hint") or {})
            if instruction:
                ligne["instruction"] = self._substitutions(instruction)
            if t != "texte_statique" or r.get("relevant"):
                ligne["condition"] = self._expr(r, "relevant", ou, nom)
            if t not in ("texte_statique", "variable", "photo", "audio"):
                ligne["validation"] = self._expr(r, "constraint", ou, nom)
                message = self._txt(r.get("constraint_message") or r.get("constraint message") or {})
                if message and ligne["validation"]:
                    ligne["message_validation"] = message
            if self._txt(r.get("required") or {}).lower() in ("yes", "true", "true()", "1", "oui") and \
                    t not in ("texte_statique", "variable"):
                ligne["critique"] = "oui"
                obligatoires += 1
            elif r.get("required") and self._txt(r.get("required") or {}).lower() not in ("no", "false", "false()", "0", ""):
                self.rapport.revoir(f"{ou} : réponse obligatoire sous condition (« {self._txt(r['required'])} ») "
                                    "non reprise")
            self._details(r, brut, t, liste, ou_autre, ligne, ou, nom)
            self._image_et_defaut(r, t, ligne, ou)
            self.lignes.append(ligne)
            self._traductions_ligne(ligne, r, liste if liste not in self.listes_categories else None)
        while pile:
            if pile.pop() in ("sous_section", "roster"):
                self.lignes.append({"type": "fin"})
                self.rapport.revoir("groupe ou répétition non fermé à la fin du formulaire : fermé automatiquement")
        if metadonnees:
            self.rapport.hypothese(f"métadonnées non reprises ({', '.join(sorted(set(metadonnees)))}) : Survey "
                                   "Solutions enregistre lui-même les dates, l'enquêteur et l'appareil")
        if obligatoires:
            self.rapport.hypothese(f"{obligatoires} question(s) obligatoire(s) (required) converties en questions "
                                   "critiques : l'entretien ne peut être terminé sans réponse")
        for m in non_pris:
            self.rapport.revoir(m)
        if self.renommees:
            self.rapport.hypothese(f"{len(self.renommees)} nom(s) adapté(s) aux règles de Survey Solutions : "
                                   + ", ".join(self.renommees[:8]) + ("…" if len(self.renommees) > 8 else ""))
        titre = self.reglages.get("form_title", "")
        self.rapport.titre = titre
        self.rapport.titre_questionnaire = titre
        identifiant = re.sub(r"[^a-z0-9_]", "_", _ascii(self.reglages.get("form_id", "")).lower()).strip("_")
        self.rapport.variable_questionnaire = (identifiant if identifiant[:1].isalpha() else "q_" + identifiant)[:32] \
            if identifiant else ""
        nq = sum(1 for l in self.lignes if l["type"] not in ("section", "sous_section", "roster", "fin",
                                                               "texte_statique", "variable"))
        self.rapport.comptes = {"sections": (compteur_sections, None),
                                "rosters": (sum(1 for l in self.lignes if l["type"] == "roster"), None),
                                "questions": (nq, None),
                                "variables": (sum(1 for l in self.lignes if l["type"] == "variable"), None),
                                "listes_de_choix": (len(self.listes), None)}
        parametres = {}
        if self.nom_langue:
            parametres["langue_par_defaut"] = self.nom_langue
        if self.reglages.get("version"):
            parametres["version"] = self.reglages["version"]
        numerote = lambda rows: [dict({k: v for k, v in r.items() if v not in (None, "")}, _ligne=i + 2)  # noqa: E731
                                 for i, r in enumerate(rows)]
        langues = [nom_langue(l) for l in self.autres]
        trad_lignes = [dict(variable=v, element=el, original=orig, **tr) for (v, el), (orig, tr) in self.traductions.items()
                       if any(tr.values())]
        return Projet(questions=numerote(self.lignes), categories=numerote(self.categories),
                      traductions={"langues": langues, "lignes": numerote(trad_lignes) if langues else []},
                      parametres=parametres, dossier=str(Path(self.chemin).parent),
                      tables=self._tables_jointes(), images=numerote(self.images))

    # --- fichiers joints au formulaire (à côté du XLSForm, ou dans un dossier « media »)
    def _joint(self, nom):
        if not nom:
            return None
        base = Path(self.chemin).parent
        for p in (base / nom, base / "media" / nom, base / f"{Path(self.chemin).stem}-media" / nom):
            if p.is_file():
                return p
        return None

    @staticmethod
    def _csv(chemin):
        import csv
        texte = chemin.read_bytes().decode("utf-8-sig", errors="replace")
        separateur = ";" if texte.count(";") > texte.count(",") else ","
        lignes = [l for l in csv.reader(texte.splitlines(), delimiter=separateur) if any(c.strip() for c in l)]
        return lignes[0] if lignes else [], lignes[1:]

    def _tables_jointes(self):
        """pulldata('fichier', …) : fichier.csv joint -> table de correspondance (première colonne numérique)."""
        tables = {}
        for nom in sorted(getattr(self.trad, "tables_utilisees", set())):
            chemin = self._joint(f"{nom}.csv")
            if not chemin:
                self.rapport.completer(f"pulldata() : fichier « {nom}.csv » non trouvé à côté du formulaire : "
                                       "créez la table de correspondance à la main")
                continue
            entete, lignes = self._csv(chemin)
            if not lignes or not all(re.fullmatch(r"-?\d+", (l[0] or "").strip()) for l in lignes):
                self.rapport.completer(f"pulldata() : « {nom}.csv » n'a pas une première colonne de codes entiers : "
                                       "Survey Solutions cherche les lignes par un code numérique (rowcode)")
                continue
            colonnes = ["rowcode"] + [re.sub(r"\W", "_", c.strip()) or f"col{k}" for k, c in enumerate(entete[1:], 2)]
            tables[nom] = {"colonnes": colonnes, "lignes": [[c.strip() for c in l[:len(colonnes)]] for l in lignes]}
            self.rapport.hypothese(f"pulldata() : « {nom}.csv » repris en table de correspondance ({len(lignes)} lignes)")
        return tables

    def _type(self, brut):
        """-> (type excel2suso | debut_groupe… | metadonnee | ignore | non_pris, liste, or_other)."""
        mots = brut.replace("_", " ").split() if brut.lower().startswith(("begin", "end")) else brut.split()
        if not mots:
            return "ignore", None, False
        tete = mots[0]
        bas = " ".join(m.lower() for m in mots)
        if bas in ("begin group", "begin_group"):
            return "debut_groupe", None, False
        if bas in ("end group", "end_group"):
            return "fin_groupe", None, False
        if bas in ("begin repeat", "begin_repeat"):
            return "debut_roster", None, False
        if bas in ("end repeat", "end_repeat"):
            return "fin_roster", None, False
        ou_autre = len(mots) > 2 and mots[-1].lower() == "or_other"
        if tete == "__liste":
            return "liste", None, False
        if tete.lower() in ("select_one", "select1", "select_one_external"):
            return "choix_unique", mots[1] if len(mots) > 1 else None, ou_autre
        if tete.lower() in ("select_multiple", "select_all_that_apply", "rank"):
            return "choix_multiple", mots[1] if len(mots) > 1 else None, ou_autre
        if tete.lower() in ("select_one_from_file", "select_multiple_from_file"):
            return ("choix_unique" if "one" in tete.lower() else "choix_multiple"), \
                ("@fichier:" + mots[1]) if len(mots) > 1 else None, False
        if tete.lower() in METADONNEES or tete in METADONNEES:
            return "metadonnee", None, False
        if tete in TYPES_SIMPLES or tete.lower() in TYPES_SIMPLES:
            return TYPES_SIMPLES.get(tete, TYPES_SIMPLES.get(tete.lower())), None, False
        if tete.lower() in NON_PRIS_EN_CHARGE:
            return "non_pris", None, False
        return "non_pris", None, False

    def _libelle(self, r):
        return self._substitutions(self._txt(r.get("label") or {}))

    def _substitutions(self, texte):
        def remplacer(m):
            info = self.contexte.get(m.group(1))
            return f"%{info['variable']}%" if info else m.group(0)
        return re.sub(r"\$\{\s*([^}\s]+)\s*\}", remplacer, texte)

    CSHARP = {"relevant": "condition", "constraint": "validation", "calculation": "expression", "choice_filter": "filtre"}

    def _expr(self, r, colonne, ou, nom, valeur=None):
        brut = valeur if valeur is not None else self._txt(r.get(colonne) or {})
        champ = self.CSHARP.get(colonne, "")
        gardees = self._csharp(r)
        if champ in gardees and (not brut or brut == "''"):
            return gardees[champ]             # expression d'origine (sans équivalent XPath), gardée par l'export
        if brut and gardees.get(f"{champ}#{_empreinte(brut)}"):
            return gardees[f"{champ}#{_empreinte(brut)}"]   # XPath inchangé depuis l'export : C# d'origine exact
        if not brut:
            return ""
        try:
            cs, doutes = self.trad.traduire(brut, soi=nom)
        except ErreurExpression as e:
            self.rapport.completer(f"{ou} : {colonne} « {brut} » non converti ({e}) : à écrire en C#")
            return ""
        for d in doutes:
            self.rapport.revoir(f"{ou} : {colonne} « {brut} » → « {cs} » : {d}")
        return cs

    def _csharp(self, r):
        """Colonne « excel2suso_csharp » d'un XLSForm exporté par excel2suso : « condition: … | validation: … »."""
        brut = self._txt(r.get("excel2suso_csharp") or {})
        if brut and hasattr(self, "trad"):         # tables citées par le C# gardé : CSV joints
            for mot in re.findall(r"\b([A-Za-z_]\w*)\s*(?:\[|\.ContainsKey)", brut):
                if self._joint(f"{mot}.csv"):
                    self.trad.tables_utilisees.add(mot)
        sortie = {}
        for partie in brut.split(" | ") if brut else []:
            cle, _, expr = partie.partition(": ")
            if expr:
                sortie[cle.strip()] = expr.strip()
        return sortie

    def _taille_roster(self, r, ligne, ou, prises):
        liste_kobo = r.get("_kobo_liste")
        if liste_kobo in self.listes:
            codes = self.codes[liste_kobo]
            ligne["liste_fixe"] = "; ".join(f"{codes[n]}={(self._txt(lib) or n).replace(';', ',')}"
                                            for n, lib, _ in self.listes[liste_kobo])
            return
        if liste_kobo is not None:
            return
        brut = self._txt(r.get("repeat_count") or r.get("jr:count") or {})
        if not brut:
            liste = self._variable((ligne["variable"] or "roster")[:26] + "_liste", prises, False)
            self.lignes.append({"type": "liste", "variable": liste,
                                "texte": f"Énumérez : {ligne['texte']}",
                                "instruction": "Une ligne par élément de la répétition."})
            ligne["taille_roster"] = liste
            self.rapport.hypothese(f"{ou} : répétition sans nombre fixe (repeat_count) → une question « liste » "
                                   f"({liste}) en fixe les éléments")
            return
        if re.fullmatch(r"\d+", brut):
            ligne["liste_fixe"] = "; ".join(f"{k}={k}" for k in range(1, int(brut) + 1))
            return
        m = re.fullmatch(r"\$\{\s*([^}\s]+)\s*\}", brut) or \
            re.fullmatch(r"count-selected\(\s*\$\{\s*([^}\s]+)\s*\}\s*\)", brut) or \
            re.fullmatch(r"count\(\s*\$\{\s*([^}\s]+)\s*\}\s*\)", brut)
        info = self.contexte.get(m.group(1)) if m else None
        if info and info["type"] in ("entier", "choix_multiple", "liste"):
            ligne["taille_roster"] = info["variable"]
            return
        self.rapport.completer(f"{ou} : nombre de répétitions « {brut} » : indiquez dans « taille_roster » une "
                               "question (nombre entier, choix multiples ou liste) qui fixe ce nombre")

    def _details(self, r, brut, t, liste, ou_autre, ligne, ou, nom):
        apparence = self._txt(r.get("appearance") or {}).lower()
        if t == "variable" and brut.split()[0].lower() == "hidden":
            defaut = self._txt(r.get("default") or {})
            if re.fullmatch(r"-?\d+", defaut):
                ligne["expression"], ligne["type_variable"] = defaut, "entier"
            elif re.fullmatch(r"-?\d*\.\d+", defaut):
                ligne["expression"], ligne["type_variable"] = defaut, "decimal"
            else:
                ligne["expression"], ligne["type_variable"] = '"' + defaut.replace('"', '\\"') + '"', "texte"
            self.rapport.hypothese(f"{ou} : valeur cachée (hidden) → variable constante {ligne['expression']}")
            return
        if t == "variable":
            ligne["expression"] = self._expr(r, "calculation", ou, nom)
            ligne["type_variable"] = self._type_variable(ligne["expression"])
            if not ligne["expression"]:
                self.rapport.completer(f"{ou} : calcul vide ou non converti : complétez « expression »")
            return
        if brut.split()[0] == "decimal" or t == "decimal":
            return
        if brut.split()[0] in ("datetime", "dateTime"):
            self.rapport.hypothese(f"{ou} : date et heure → question date")
            return
        if brut.split()[0] == "time":
            ligne["masque"] = "##:##"
            self.rapport.hypothese(f"{ou} : heure → texte au format ##:##")
            return
        if brut.split()[0].lower() == "percentage":
            ligne["validation"] = " && ".join(([f"({ligne['validation']})"] if ligne.get("validation") else [])
                                              + ["self >= 0", "self <= 100"])
            ligne.setdefault("message_validation", "Pourcentage attendu entre 0 et 100")
            return
        if brut.split()[0] == "range":
            p = self._txt(r.get("parameters") or {})
            debut = re.search(r"start\s*=\s*(-?[\d.]+)", p)
            fin = re.search(r"end\s*=\s*(-?[\d.]+)", p)
            pas = re.search(r"step\s*=\s*(-?[\d.]+)", p)
            if (pas and "." in pas.group(1)) or (debut and "." in debut.group(1)):
                ligne["type"] = "decimal"
            bornes = [f"self >= {debut.group(1)}" if debut else "", f"self <= {fin.group(1)}" if fin else ""]
            bornes = [b for b in bornes if b]
            if bornes:
                ligne["validation"] = " && ".join(([f"({ligne['validation']})"] if ligne.get("validation") else []) + bornes)
                ligne.setdefault("message_validation", f"Valeur attendue entre {debut.group(1) if debut else '…'} "
                                                       f"et {fin.group(1) if fin else '…'}")
            return
        if t == "geographie":
            ligne["geometrie"] = "ligne" if brut.split()[0] == "geotrace" else "polygone"
            return
        if t == "photo" and "signature" in apparence:
            ligne["signature"] = "oui"
            return
        if brut.split()[0] in ("acknowledge", "trigger"):
            ligne["modalites"] = "1=OK; 2=Pas encore"
            self.rapport.hypothese(f"{ou} : confirmation (acknowledge) → choix « OK / Pas encore »")
            return
        if t in ("choix_unique", "choix_multiple"):
            if brut.split()[0].endswith("_from_file"):
                self._choix_fichier(liste, ligne, ou, brut)
                return
            if brut.split()[0] == "rank":
                ligne["ordonne"] = "oui"
                if r.get("_max_reponses"):
                    ligne["max_reponses"] = str(r["_max_reponses"])
            lie = re.fullmatch(r"\$\{\s*([^}\s]+)\s*\}", liste or "")
            if lie:
                source = self.alias_listes.get(lie.group(1), lie.group(1))
                info = self.contexte.get(source)
                if not info:
                    self.rapport.completer(f"{ou} : choix tirés de « {source} », question introuvable")
                    return
                ligne["liee_a"] = info["variable"]
                filtre = self._txt(r.get("choice_filter") or {})
                if filtre:
                    cs = self._expr(r, "choice_filter", ou, nom)
                    # questions de la ligne proposée : @current.question (comme le filtre du Designer)
                    ligne_source = {c["variable"] for c in self.contexte.values()
                                    if c.get("roster") and c.get("roster") == info.get("roster")}
                    for v in sorted(ligne_source, key=len, reverse=True):
                        cs = re.sub(rf"(?<![\w.@]){re.escape(v)}\b", "@current." + v, cs)
                    ligne["filtre"] = cs
                return
            if liste not in self.listes:
                self.rapport.completer(f"{ou} : liste de choix « {liste} » introuvable dans la feuille choices")
                return
            if t == "choix_unique" and any(a in apparence for a in APPARENCES_COMBOBOX):
                ligne["combobox"] = "oui"
            parent = self._cascade(r, ligne, liste, ou, nom)
            codes = self.codes[liste]
            choix = [(codes[n], self._substitutions(self._txt(lib)) or n,
                      (str(self._parent_code(parent, autres)) if parent else "")) for n, lib, autres in self.listes[liste]]
            if ou_autre:
                autre = max([c for c, _, _ in choix] + [0]) + 1
                choix.append((autre, "Autre", ""))
                self.rapport.hypothese(f"{ou} : option « Autre » ajoutée (code {autre}) ; ajoutez au besoin une "
                                       "question texte pour la préciser")
            if liste in self.listes_categories:
                nom_liste = self.noms_listes.get(liste)
                if not nom_liste:
                    nom_liste = self._nom_liste(liste)
                    self.noms_listes[liste] = nom_liste
                    self.noms_listes_pris.add(nom_liste.lower())
                    for (code, lib, par), (n, libs, _) in zip(choix, self.listes[liste]):
                        self.categories.append({"categorie": nom_liste, "valeur": code, "libelle": lib, "parent": par})
                        self._traduire_textes((nom_liste, f"modalite:{code}"), libs, lib)
                ligne["categories"] = nom_liste
                if ou_autre:
                    self.rapport.revoir(f"{ou} : « Autre » (or_other) non ajouté à la liste partagée « {nom_liste} »")
            else:
                ligne["modalites"] = "; ".join(f"{c}={l.replace(';', ',')}" + (f"|{p}" if p else "")
                                               for c, l, p in choix)
            return

    def _image_et_defaut(self, r, t, ligne, ou):
        """media::image / image -> image d'un texte statique ; default -> date proposée (seule valeur par défaut
        de Survey Solutions), signalé sinon."""
        image = next((self._txt(r.get(k) or {}) for k in ("media::image", "image", "media::big-image") if r.get(k)), "")
        if image:
            chemin = self._joint(image)
            if chemin and t == "texte_statique":
                nom = re.sub(r"\W", "_", Path(image).stem)[:32]
                if nom not in {i["nom"] for i in self.images}:
                    self.images.append({"nom": nom, "fichier": str(chemin.relative_to(Path(self.chemin).parent))})
                ligne["image"] = nom
            elif chemin:
                self.rapport.revoir(f"{ou} : image « {image} » sur une question : Survey Solutions n'affiche des "
                                    "images que dans les textes statiques et les réponses")
            else:
                self.rapport.completer(f"{ou} : image « {image} » non trouvée à côté du formulaire")
        defaut = self._txt(r.get("default") or {})
        if defaut and t == "date" and re.fullmatch(r"\d{4}-\d{2}-\d{2}", defaut):
            ligne["date_defaut"] = defaut
        elif defaut and t not in ("variable",):
            self.rapport.revoir(f"{ou} : valeur par défaut « {defaut} » non reprise (Survey Solutions ne pré-remplit "
                                "pas les réponses ; utilisez une variable ou une instruction)")

    def _choix_fichier(self, liste, ligne, ou, brut):
        """select_one_from_file fichier.csv (colonnes name, label) : liste de catégories."""
        fichier = (liste or "")[len("@fichier:"):]
        chemin = self._joint(fichier)
        if not chemin or not fichier.lower().endswith(".csv"):
            self.rapport.completer(f"{ou} : choix lus dans « {fichier or brut} », fichier non trouvé à côté du "
                                   "formulaire (ou pas en CSV) : saisissez la liste dans la feuille categories")
            return
        entete, lignes = self._csv(chemin)
        bas = [c.strip().lower() for c in entete]
        i_nom = bas.index("name") if "name" in bas else 0
        i_lib = next((k for k, c in enumerate(bas) if c.startswith("label")), 1 if len(bas) > 1 else 0)
        noms = [l[i_nom].strip() for l in lignes if len(l) > i_nom and l[i_nom].strip()]
        numeriques = all(re.fullmatch(r"-?\d+", n) for n in noms)
        codes = {n: (int(n) if numeriques else k) for k, n in enumerate(noms, 1)}
        categorie = self._nom_liste(Path(fichier).stem)
        self.noms_listes_pris.add(categorie.lower())
        for l in lignes:
            if len(l) > i_nom and l[i_nom].strip():
                self.categories.append({"categorie": categorie, "valeur": codes[l[i_nom].strip()],
                                        "libelle": (l[i_lib] if len(l) > i_lib else "").strip() or l[i_nom].strip()})
        ligne["categories"] = categorie
        self.rapport.hypothese(f"{ou} : choix lus dans « {fichier} » ({len(noms)} lignes) → catégories « {categorie} »"
                               + ("" if numeriques else " ; codes texte remplacés par 1, 2, 3…"))

    def _cascade(self, r, ligne, liste, ou, nom):
        """choice_filter « colonne = ${question} » -> cascade ; autre filtre -> filtre SuSo. -> (colonne, liste
        parent) ou None."""
        filtre = self._txt(r.get("choice_filter") or {})
        if not filtre:
            return None
        m = re.fullmatch(r"\s*([\w.\-]+)\s*=\s*\$\{\s*([^}\s]+)\s*\}\s*", filtre) or \
            re.fullmatch(r"\s*\$\{\s*([^}\s]+)\s*\}\s*=\s*([\w.\-]+)\s*", filtre)
        if m:
            colonne, question = (m.group(1), m.group(2)) if filtre.strip().startswith(m.group(1)) and \
                not filtre.strip().startswith("$") else (m.group(2), m.group(1))
            info = self.contexte.get(question)
            if info and info["type"] == "choix_unique" and info.get("liste") in self.codes:
                ligne["cascade_de"] = info["variable"]
                return colonne, info["liste"]
        gardee = self._csharp(r).get(f"filtre#{_empreinte(filtre)}")
        if gardee:
            ligne["filtre"] = gardee            # filtre d'origine, gardé par l'export d'excel2suso
            return None
        cs = ""
        try:                                  # « name » désigne le code de l'option : @optioncode
            cs, doutes = self.trad.traduire(re.sub(r"(?<![\w$.{])name\b", "${__optioncode}", filtre), soi=nom)
        except ErreurExpression:
            cs = ""
        if cs and "__optioncode" in cs:
            ligne["filtre"] = cs.replace("__optioncode", "@optioncode")
            self.rapport.revoir(f"{ou} : filtre de choix « {filtre} » → « {ligne['filtre']} » (à vérifier)")
        else:
            self.rapport.revoir(f"{ou} : filtre de choix « {filtre} » : à traduire dans la colonne « filtre » "
                                "(@optioncode)")
        return None

    def _parent_code(self, parent, autres):
        colonne, liste_parent = parent
        valeur = autres.get(colonne, "")
        return self.codes.get(liste_parent, {}).get(valeur, valeur)

    def _type_variable(self, expr):
        if re.search(r'"|\.ToString\(\)', expr):
            return "texte"
        if re.search(r"==|!=|<=|>=|&&|\|\||(?<![=!<>])[<>](?!=)|IsAnswered|\.Contains\(", expr):
            return "booleen"
        if "DateTime" in expr:
            return "date"
        if re.search(r"[./]|Math\.", expr):
            return "decimal"
        return "decimal"

    # --- traductions
    def _traduire_textes(self, cle, valeurs, original):
        if not self.autres or not valeurs:
            return
        tr = {nom_langue(l): self._substitutions(valeurs.get(l, "")) for l in self.autres}
        if any(tr.values()):
            self.traductions[cle] = (original, tr)

    def _traductions_ligne(self, ligne, r, liste=None):
        v = ligne.get("variable")
        if not v or not self.autres:
            return
        self._traduire_textes((v, "texte"), r.get("label") or {}, ligne.get("texte", ""))
        if ligne.get("instruction"):
            self._traduire_textes((v, "instruction"), r.get("hint") or r.get("guidance_hint") or {}, ligne["instruction"])
        if ligne.get("message_validation"):
            self._traduire_textes((v, "validation:1"), r.get("constraint_message") or {}, ligne["message_validation"])
        if liste and liste in self.listes:
            for n, libs, _ in self.listes[liste]:
                code = self.codes[liste][n]
                self._traduire_textes((v, f"modalite:{code}"), libs, self._txt(libs) or n)


def importer_xlsform(chemin):
    """Convertit un formulaire XLSForm (ODK, KoboToolbox…) -> (Projet, RapportImport)."""
    return ConversionXlsform(chemin).executer()


__all__ = ["ErreurXlsform", "Traducteur", "est_xlsform", "importer_xlsform", "nom_langue"]
