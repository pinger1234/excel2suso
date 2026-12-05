"""Vérification des expressions C# (conditions, validations, variables, filtres, macros, règles critiques)
sans compilateur : chaînes et parenthèses équilibrées, macros définies, noms connus, questions de roster
utilisées hors de leur roster.

Les noms inconnus ne sont signalés que lorsqu'ils ne peuvent pas être autre chose qu'une question ou une
variable (pas après un point, pas un appel de fonction, pas un paramètre de lambda, pas un mot du langage)."""

import difflib
import re

CHAMPS = ("condition", "validation", "expression", "filtre")
MOTS_CS = set("""abstract as base bool break byte case catch char checked class const continue decimal default delegate
do double else enum event explicit extern false finally fixed float for foreach goto if implicit in int interface
internal is lock long namespace new null object operator out override params private protected public readonly ref
return sbyte sealed short sizeof stackalloc static string struct switch this throw true try typeof uint ulong
unchecked unsafe ushort using var virtual void volatile while and or not when let from where select orderby group by
into join on equals ascending descending nameof dynamic""".split())
CLASSES = {"DateTime", "Math", "Regex", "System", "Convert", "String", "Enumerable", "Int32", "Int64", "Double",
           "Decimal", "Guid", "TimeSpan", "CultureInfo", "StringComparison", "Array", "Char", "Boolean", "Text",
           "RegularExpressions", "Linq", "Globalization", "DayOfWeek", "Nullable", "List", "Dictionary",
           "HashSet", "Tuple", "Environment"}
FONCTIONS_SUSO = {"self", "IsAnswered", "InRange", "InList", "ContainsAny", "ContainsAll", "ContainsOnly",
                  "CountValue", "GpsDistance", "GpsDistanceKm", "InRectangle", "IsValidEmail", "ConsistsOf",
                  "IsNumber", "IsIntegerNumber", "IsDate", "IsMillitaryTime", "IsAlphaLatin", "FullYearsSince",
                  "YearsBetween", "Sum", "Count", "Any", "All", "Max", "Min", "Average", "Where", "Select",
                  "First", "FirstOrDefault", "Last", "LastOrDefault", "Contains", "Length", "Value", "HasValue",
                  "ToString", "Year", "Month", "Day", "Date", "Now", "Today", "Accuracy", "Latitude", "Longitude",
                  "Altitude", "Timestamp", "Area", "Length", "PointsCount", "Yes", "No", "Missing", "Item1",
                  "Item2", "Parse", "IsMatch", "Round", "Floor", "Ceiling", "Abs", "Pow", "Sqrt", "Trim",
                  "ToUpper", "ToLower", "StartsWith", "EndsWith", "Substring", "Split", "Replace", "IndexOf",
                  "AddDays", "AddMonths", "AddYears", "TotalDays", "Days", "GetValueOrDefault", "ToArray",
                  "ToList", "OrderBy", "OrderByDescending", "Distinct", "Skip", "Take", "Concat", "Join",
                  "IsNullOrEmpty", "IsNullOrWhiteSpace", "Format", "Compare", "Equals", "Except", "Intersect",
                  "Union", "Aggregate", "DistinctBy", "GroupBy", "SelectMany", "Zip", "SequenceEqual",
                  "rowcode", "rowindex", "rowname", "optioncode", "current"}


def _sans_chaines(expr):
    """Remplace le contenu des chaînes et caractères littéraux (pour ne pas y chercher de noms)."""
    expr = re.sub(r'@"(?:[^"]|"")*"', '""', expr)
    expr = re.sub(r'"(?:\\.|[^"\\])*"', '""', expr)
    return re.sub(r"'(?:\\.|[^'\\])'", "''", expr)


def equilibre(expr):
    """-> message d'erreur ou None : guillemets, parenthèses, crochets, accolades."""
    sans = re.sub(r'@"(?:[^"]|"")*"', "", expr)
    sans = re.sub(r'"(?:\\.|[^"\\])*"', "", sans)
    if sans.count('"') % 2:
        return "guillemets non fermés"
    sans = re.sub(r"'(?:\\.|[^'\\])'", "", sans)
    pile = []
    for ch in sans:
        if ch in "([{":
            pile.append(ch)
        elif ch in ")]}":
            if not pile or "([{"[")]}".index(ch)] != pile[-1]:
                return f"« {ch} » sans ouverture correspondante"
            pile.pop()
    if pile:
        return f"« {pile[-1]} » non fermée" if pile[-1] == "(" else f"« {pile[-1]} » non fermé"
    return None


def noms_utilises(expr):
    """Identifiants qui désignent forcément une question, une variable, un roster ou une table."""
    e = _sans_chaines(expr)
    e = re.sub(r"@\w+", " ", e)                       # @rowcode, @optioncode, @current…
    e = re.sub(r"\$\w+", " ", e)                      # macros (vérifiées à part)
    parametres = set()
    for m in re.finditer(r"\(?\s*([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s*\)?\s*=>", e):
        parametres.update(n.strip() for n in m.group(1).split(","))
    noms = []
    for m in re.finditer(r"(?<![\w.])([A-Za-z_]\w*)", e):
        nom, apres = m.group(1), e[m.end():]
        if re.match(r"\s*\(", apres) or re.match(r"\s*<\w", apres) or re.match(r"\s*=>", apres):
            continue                                   # appel de fonction, générique, paramètre de lambda
        if re.match(r"\d", nom) or nom in MOTS_CS or nom in CLASSES or nom in FONCTIONS_SUSO or nom in parametres:
            continue
        noms.append(nom)
    return noms


class VerificateurExpressions:
    def __init__(self, items, macros, tables, erreurs):
        self.items, self.erreurs = items, erreurs
        self.macros = {m["nom"].lower(): m["nom"] for m in macros}
        self.tables = {t.lower() for t in tables}
        self.noms = {r["variable"] for r in items if r.get("variable")}
        self.minuscules = {n.lower(): n for n in self.noms}
        self.roster_de = self._rosters()

    def _rosters(self):
        """variable -> chaîne des rosters qui la contiennent (du plus extérieur au plus intérieur)."""
        sortie, pile = {}, []
        for r in self.items:
            t = r["type"]
            if t in ("section", "couverture"):
                pile = []
            elif t == "fin":
                if pile:
                    pile.pop()
                continue
            if r.get("variable"):
                sortie[r["variable"]] = tuple(g for g in pile if g)
            if t in ("sous_section", "roster"):
                pile.append(r.get("variable") if t == "roster" else None)
        return {k: tuple(x for x in v if x) for k, v in sortie.items()}

    def verifier(self, macros_bruts, regles):
        for rec in self.items:
            for champ in CHAMPS:
                valeur = rec.get(champ) or ""
                for expr in (valeur.split("\n") if champ == "validation" else [valeur]):
                    if expr.strip():
                        self._expression(expr, f"ligne {rec['_ligne']} ({champ})", rec)
        for m in macros_bruts:
            if m.get("contenu"):
                self._expression(m["contenu"], f"macro « {m['nom']} »", None)
        for r in regles:
            if r.get("expression"):
                self._expression(r["expression"], f"règle critique « {r['nom']} »", None)

    def _expression(self, expr, ou, rec):
        probleme = equilibre(expr)
        if probleme:
            self.erreurs.append(f"{ou} : expression mal formée, {probleme} : {expr[:80]}")
            return
        for nom in re.findall(r"\$(\w+)", _sans_chaines(expr)):
            if nom.lower() not in self.macros:
                self.erreurs.append(f"{ou} : la macro « ${nom} » n'est pas définie dans la feuille macros")
            elif self.macros[nom.lower()] != nom:
                self.erreurs.append(f"{ou} : écrivez « ${self.macros[nom.lower()]} » (la casse compte)")
        vus = set()
        for nom in noms_utilises(expr):
            if nom in vus or nom in self.noms or nom.lower() in self.tables:
                if nom in self.noms and rec is not None:
                    self._portee(nom, ou, rec)
                vus.add(nom)
                continue
            vus.add(nom)
            if nom.lower() in self.minuscules:
                self.erreurs.append(f"{ou} : « {nom} » : écrivez « {self.minuscules[nom.lower()]} » (la casse compte)")
                continue
            proches = difflib.get_close_matches(nom, list(self.noms), n=1, cutoff=0.8)
            self.erreurs.append(f"{ou} : « {nom} » ne correspond à aucune question, variable ou table"
                                + (f" (vouliez-vous dire « {proches[0]} » ?)" if proches else ""))

    def _portee(self, nom, ou, rec):
        """Une question d'un roster n'est utilisable directement qu'à l'intérieur de ce roster."""
        chaine = self.roster_de.get(nom, ())
        if not chaine:
            return
        ici = self.roster_de.get(rec.get("variable"), ()) if rec.get("variable") else self._chaine_ligne(rec)
        if rec.get("type") == "roster" and rec.get("variable"):
            ici = ici + (rec["variable"],)
        if ici[:len(chaine)] != chaine:
            self.erreurs.append(f"{ou} : « {nom} » est dans le roster « {chaine[-1]} » : hors de ce roster, "
                                f"passez par le roster (ex. {chaine[-1]}.Any(x => x.{nom} …))")

    def _chaine_ligne(self, rec):
        pile = []
        for r in self.items:
            t = r["type"]
            if r is rec:
                return tuple(x for x in pile if x)
            if t in ("section", "couverture"):
                pile = []
            elif t == "fin":
                if pile:
                    pile.pop()
            elif t in ("sous_section", "roster"):
                pile.append(r.get("variable") if t == "roster" else None)
        return ()
