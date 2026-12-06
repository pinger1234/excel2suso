"""Traductions : ce qui est traduisible, vérification de la feuille, remplissage du fichier du Designer."""

import io
import re

import openpyxl

from .choix import Modalites
from .constantes import TRAD_ENTETES, TRAD_NOMS_TYPES, TRAD_TYPES, TYPES_CHOIX, TYPES_QUESTION
from .outils import cellule, norm


class Traductions:
    """Règles de la feuille « traductions » : (variable, élément) -> texte à traduire."""

    PREFIXES_CLES = {"section": "sec", "sous_section": "ss", "texte_statique": "txt"}

    @classmethod
    def nommer_pour_traduction(cls, lignes):
        """Donne une variable aux sections, sous-sections et textes statiques qui n'en ont pas : c'est la clé
        qui rattache leur traduction. Nom tiré du titre (ex. « sec_composition_du_menage »), unique.
        Modifie les lignes (feuille « questions ») ; renvoie le nombre de variables ajoutées."""
        import unicodedata
        prises = {str(r.get("variable") or "").lower() for r in lignes}
        ajoutees = 0
        for r in lignes:
            prefixe = cls.PREFIXES_CLES.get(r.get("type"))
            if not prefixe or str(r.get("variable") or "").strip() or not str(r.get("texte") or "").strip():
                continue
            mots = unicodedata.normalize("NFKD", str(r["texte"])).encode("ascii", "ignore").decode().lower()
            base = prefixe
            for m in [m for m in re.findall(r"[a-z0-9]+", re.sub(r"%[^%]*%", " ", mots)) if len(m) > 1][:5]:
                if len(base) + 1 + len(m) > 32:
                    break
                base += "_" + m
            nom, k = base, 2
            while nom.lower() in prises:
                nom, k = f"{base[:32 - len(str(k)) - 1]}_{k}", k + 1
            r["variable"] = nom
            prises.add(nom.lower())
            ajoutees += 1
        return ajoutees

    @staticmethod
    def traduisibles(items, categories=None, regles=None):
        """{(variable, élément): texte original} pour tout ce qui peut être traduit."""
        sortie = {}
        for rec in items:
            v = rec.get("variable")
            if not v or rec["type"] in ("variable", "fin", "couverture"):
                continue
            if rec.get("texte"):
                sortie[(v, "texte")] = rec["texte"]
            if rec["type"] in TYPES_QUESTION and rec.get("instruction"):
                sortie[(v, "instruction")] = rec["instruction"]
            for k, (_, message, _) in enumerate(rec.get("_validations", []), start=1):
                sortie[(v, f"validation:{k}")] = message
            if rec["type"] in TYPES_CHOIX and not rec.get("_liee"):
                options = rec.get("_options", [])
                for valeur, libelle, parent in options:
                    sortie[(v, Modalites.element(options, valeur, parent))] = libelle
            for valeur, libelle, _ in rec.get("_fixes", []) or []:
                sortie[(v, f"liste_fixe:{valeur}")] = libelle
            for valeur, libelle, _ in rec.get("_speciales", []) or []:
                sortie[(v, f"valeur_speciale:{valeur}")] = libelle
        for nom, options in (categories or {}).items():
            for valeur, libelle, parent in options:
                sortie[(nom, Modalites.element(options, valeur, parent))] = libelle
        for r in regles or []:
            sortie[(r["nom"], "message")] = r["message"]
        return sortie

    @staticmethod
    def normaliser_element(element):
        """« Modalité : 11 » -> « modalite:11 », « validation » -> « validation:1 », « 11|1 » -> « 11$1 »."""
        element = str(element or "").strip()
        m = re.match(r"^([^:]+?)\s*:\s*(.*)$", element)
        genre, arg = (m.group(1), m.group(2).strip()) if m else (element, "")
        genre = norm(genre)
        m2 = re.match(r"^(modalite|liste_fixe|valeur_speciale|validation)_(-?\d.*)$", genre)
        if m2 and not arg:
            genre, arg = m2.group(1), m2.group(2)
        element = f"{genre}:{arg}" if arg else genre
        if element == "validation":
            element = "validation:1"
        return element.replace("|", "$")

    @classmethod
    def verifier(cls, feuille, items, categories, regles, erreurs):
        """Vérifie la feuille « traductions ». Renvoie {langue: [((variable, élément), texte)]}."""
        langues = [l for l in feuille.get("langues", []) if l.strip()]
        traduisibles = cls.traduisibles(items, categories, regles)
        par_variable = {r.get("variable"): r for r in items if r.get("variable")}
        noms_regles = {x["nom"] for x in regles}
        sortie = {l: [] for l in langues}
        for r in feuille.get("lignes", []):
            ou = f"feuille traductions, ligne {r['_ligne']}"
            if not any(r.get(l) for l in langues):
                continue
            v, el = r.get("variable", "").strip(), cls.normaliser_element(r.get("element", ""))
            if not v and el in ("titre", "texte"):
                cle = ("", "titre")
            else:
                cle = cls._cle_modalite(v, el, par_variable, categories, traduisibles)
                if cle not in traduisibles:
                    erreurs.append(cls._message_inconnu(ou, v, el, r.get("element"), par_variable, categories,
                                                        noms_regles))
                    continue
            for l in langues:
                if r.get(l):
                    sortie[l].append((cle, r[l]))
        return sortie

    @staticmethod
    def _cle_modalite(v, el, par_variable, categories, traduisibles):
        """Accepte « modalite:11 » sur une liste en cascade où 11 est unique (et l'inverse)."""
        cle = (v, el)
        if cle in traduisibles or not el.startswith("modalite:"):
            return cle
        options = None
        if v in par_variable and par_variable[v]["type"] in TYPES_CHOIX:
            options = par_variable[v].get("_options", [])
        elif v in categories:
            options = categories[v]
        index = Modalites.index(options or [], el.split(":", 1)[1]) if options else None
        if index:
            for candidat in ((v, "modalite:" + index.split("$")[0]), (v, "modalite:" + index)):
                if candidat in traduisibles:
                    return candidat
        return cle

    @staticmethod
    def _message_inconnu(ou, v, el, brut, par_variable, categories, noms_regles):
        if v not in par_variable and v not in categories and v not in noms_regles:
            return f"{ou} : « {v} » n'est ni une variable, ni une liste de catégories, ni une règle critique"
        if v in par_variable and par_variable[v].get("_liee") and el.startswith("modalite:"):
            return f"{ou} : « {v} » est une question liée : elle n'a pas de modalités à traduire"
        return (f"{ou} : « {brut} » n'existe pas pour « {v} » (texte, instruction, validation:N, "
                "modalite:<valeur>, liste_fixe:<valeur>, valeur_speciale:<valeur>, message)")

    @staticmethod
    def cles(projet_valide, qid_hex, ids_par_variable, ids_regles, entrees):
        """((variable, élément), texte) -> cibles dans le fichier du Designer :
        ("ent", (id, type, index), texte) ou ("cat", (liste, index), texte)."""
        par_variable = {r.get("variable"): r for r in projet_valide.items if r.get("variable")}
        regles = {r["nom"]: r for r in projet_valide.regles}
        sortie = []
        for (var, el), texte in entrees:
            if (var, el) == ("", "titre"):
                sortie.append(("ent", (qid_hex, "title", ""), texte))
                continue
            genre, _, arg = el.partition(":")
            if var in regles and el == "message":
                sortie.append(("ent", (ids_regles[var].replace("-", ""), "criticalrulemessage", ""), texte))
                continue
            rec = par_variable.get(var)
            if rec is None and var in projet_valide.categories:
                index = Modalites.index(projet_valide.categories[var], arg)
                if index:
                    sortie.append(("cat", (var.lower(), index), texte))
                continue
            if rec is None or var not in ids_par_variable:
                continue
            eid = ids_par_variable[var].replace("-", "")
            if genre == "modalite":
                index = Modalites.index(rec.get("_options", []), arg)
                if not index:
                    continue
                liste = Modalites.liste_de_categories(rec)
                if liste:
                    sortie.append(("cat", (liste.lower(), index), texte))
                else:
                    sortie.append(("ent", (eid, "optiontitle", index), texte))
            elif genre == "liste_fixe":
                sortie.append(("ent", (eid, "fixedrostertitle", arg), texte))
            elif genre == "valeur_speciale":
                sortie.append(("ent", (eid, "specialvalue", arg), texte))
            elif genre == "validation":
                sortie.append(("ent", (eid, "validationmessage", arg or "1"), texte))
            else:
                sortie.append(("ent", (eid, TRAD_TYPES.get(genre, "Title").lower(), ""), texte))
        return sortie


class RemplissageTraduction:
    """Remplit un classeur de traduction du Designer (modèle ou traduction existante) avec nos textes."""

    def __init__(self, base, cles):
        self.base = base            # contenu .xlsx téléchargé, ou None
        self.ent = {k: t for genre, k, t in cles if genre == "ent"}
        self.cat = {k: t for genre, k, t in cles if genre == "cat"}
        self.places = set()
        self.feuilles_categories = {}

    @staticmethod
    def _index(valeur):
        return cellule(valeur).rstrip("$")

    def _classeur(self):
        wb = None
        if self.base:
            try:
                wb = openpyxl.load_workbook(io.BytesIO(self.base))
            except Exception:  # noqa: BLE001
                wb = None
        if wb is None or "Translations" not in wb.sheetnames:
            wb = openpyxl.Workbook()
            wb.active.title = "Translations"
            wb.active.append(TRAD_ENTETES)
        return wb

    def produire(self):
        """-> (contenu .xlsx, nombre de textes placés, nombre de textes non placés)."""
        wb = self._classeur()
        for ws in wb.worksheets:
            entetes = {cellule(c.value): c.column for c in ws[1][:6]}
            if "Translation" not in entetes:
                continue
            if ws.title == "Translations" or (ws.title.startswith("@@_") and not ws.title.startswith("@@@_")):
                self._feuille_entites(ws, entetes)
            elif ws.title.startswith("@@@_") and entetes.get("Index"):
                self._feuille_categories(ws, entetes)
        self._ajouter_entites_manquantes(wb["Translations"])
        non_places = self._ajouter_categories_manquantes()
        tampon = io.BytesIO()
        wb.save(tampon)
        return tampon.getvalue(), len(self.places), non_places

    def _feuille_entites(self, ws, entetes):
        col_e, col_ty, col_i, col_t = (entetes.get("Entity Id"), entetes.get("Type"), entetes.get("Index"),
                                       entetes["Translation"])
        if not (col_e and col_ty):
            return
        for ligne in ws.iter_rows(min_row=2):
            cle = (cellule(ligne[col_e - 1].value).replace("-", "").lower(),
                   cellule(ligne[col_ty - 1].value).lower(),
                   self._index(ligne[col_i - 1].value) if col_i else "")
            if cle in self.ent:
                ligne[col_t - 1].value = self.ent[cle]
                self.places.add(("ent", cle))

    def _feuille_categories(self, ws, entetes):
        alias = ws.title[4:].lower()
        listes = {k[0] for k in self.cat}
        liste = next((c for c in listes if c == alias), None) or \
            next((c for c in listes if c.startswith(alias) or alias.startswith(c)), None)
        if not liste:
            return
        self.feuilles_categories[liste] = ws
        col_i, col_t = entetes["Index"], entetes["Translation"]
        for ligne in ws.iter_rows(min_row=2):
            cle = (liste, self._index(ligne[col_i - 1].value))
            if cle in self.cat:
                ligne[col_t - 1].value = self.cat[cle]
                self.places.add(("cat", cle))

    def _ajouter_entites_manquantes(self, feuille):
        for cle, texte in self.ent.items():
            if ("ent", cle) not in self.places:
                eid, genre, index = cle
                feuille.append([eid, None, TRAD_NOMS_TYPES[genre], index or None, None, texte])
                self.places.add(("ent", cle))

    def _ajouter_categories_manquantes(self):
        non_places = 0
        for cle, texte in self.cat.items():
            if ("cat", cle) in self.places:
                continue
            ws = self.feuilles_categories.get(cle[0])
            if ws is None:
                non_places += 1
                continue
            ws.append([None, None, None, cle[1], None, texte])
            self.places.add(("cat", cle))
        return non_places
