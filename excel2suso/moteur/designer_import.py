"""Import direct d'un questionnaire du Designer : lit tout son paramétrage par l'API de l'éditeur et le
convertit au format du classeur (feuilles questions, catégories, macros, tables, images, règles, traductions).

Contrairement à l'export PDF, rien n'est deviné : macros, cascades, listes complètes, étiquettes, masques…"""

import io
import mimetypes
import re
from pathlib import Path

from .pdf.assemblage import RapportImport
from .projet import Projet

LIMITE_CELLULE = 30000     # au-delà, une liste de réponses va dans la feuille categories (limite d'Excel)
TYPES_VARIABLE = {"LongInteger": "entier", "Double": "decimal", "Boolean": "booleen", "DateTime": "date",
                  "String": "texte", "1": "entier", "2": "decimal", "3": "booleen", "4": "date", "5": "texte"}
PORTEES = {"Interviewer": "", "Supervisor": "superviseur", "Hidden": "cachee", "Headquarter": "cachee"}
AFFICHAGES = {"SubSection": "", "Flat": "plat", "Table": "tableau", "Matrix": "matrice",
              "0": "", "1": "plat", "2": "tableau", "3": "matrice"}
GEOMETRIES = {"Polygon": "polygone", "Polyline": "ligne", "Point": "point", "Multipoint": "multipoint"}
MODES = {"Manual": "manuel", "Automatic": "automatique", "Semiautomatic": "semi_automatique"}
TYPES_TRADUCTION = {"Title": "texte", "Instruction": "instruction", "ValidationMessage": "validation",
                    "OptionTitle": "modalite", "FixedRosterTitle": "liste_fixe", "SpecialValue": "valeur_speciale",
                    "CriticalRuleMessage": "message"}
NON_REPRIS = "scénarios de test du Web Tester : ils restent dans le Designer et ne font pas partie du questionnaire"


def _n(g):
    return re.sub(r"[^0-9a-f]", "", str(g or "").lower())


def _cle(d, *noms, defaut=None):
    """Lecture tolérante d'une clé (camelCase ou PascalCase)."""
    for nom in noms:
        for k in (nom, nom[:1].upper() + nom[1:]):
            if isinstance(d, dict) and d.get(k) is not None:
                return d[k]
    return defaut


def _valeur(v):
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(v)


def lire_tsv(texte):
    """Liste de réponses exportée par le Designer -> [(valeur, libellé, parent, image)]."""
    lignes = [l for l in texte.replace("\r\n", "\n").split("\n") if l.strip()]
    if not lignes:
        return []
    entetes = [h.strip().lower() for h in lignes[0].split("\t")]

    def col(*noms):
        return next((entetes.index(n) for n in noms if n in entetes), None)
    iv, it, ip, ia = col("value", "id"), col("title", "text"), col("parentvalue", "parentid"), col("attachmentname")
    if iv is None or it is None:
        iv, it, debut = 0, 1, 0          # sans en-tête
    else:
        debut = 1
    sortie = []
    for l in lignes[debut:]:
        c = l.split("\t")
        get = lambda i: c[i].strip() if i is not None and i < len(c) else ""   # noqa: E731
        if get(iv) == "":
            continue
        sortie.append((_valeur(get(iv)), get(it), _valeur(get(ip)) if get(ip) else "", get(ia)))
    return sortie


class ImportDesigner:
    """ImportDesigner(client, qid, dossier).executer() -> (Projet, RapportImport).
    dossier : où le classeur sera enregistré (les images y sont écrites, dans images/)."""

    def __init__(self, client, qid, dossier=None, progression=None):
        self.c, self.qid = client, qid.replace("-", "")
        self.dossier = dossier
        self.progression = progression or (lambda k, n: None)
        self.rapport = RapportImport()
        self.rapport.non_repris = NON_REPRIS
        self.variables = {}          # id normalisé -> variable
        self.lignes = []
        self.groupes_sans_cle = []           # sections et sous-sections sans variable : clé de traduction à donner
        self.categories = []         # lignes de la feuille categories
        self.noms_listes = {}        # id de liste -> nom
        self.cles_statiques = {}     # id de texte statique -> clé de traduction
        self.parametres = {}
        self.fait = self.total = 0

    # ------------------------------------------------------------ ensemble
    def executer(self):
        infos = self.c.infos(self.qid)
        self.rapport.titre = _cle(infos, "title", defaut="") or ""
        sections = _cle(infos, "chapters", defaut=[]) or []
        arbres = [(s, self.c.section(self.qid, _cle(s, "itemId", "chapterId"))) for s in sections]
        arbres = [(s, _cle(a, "chapter", defaut=a)) for s, a in arbres]
        for _, a in arbres:
            self._recenser(_cle(a, "items", defaut=[]) or [])
        self.total += len(arbres) + len(_cle(infos, "categories", defaut=[]) or [])
        self._categories(infos)
        for s, a in arbres:
            self._section(s, a)
        macros = [{"nom": _cle(m, "name", defaut=""), "contenu": _cle(m, "content", defaut="") or "",
                   "description": _cle(m, "description", defaut="") or ""} for m in _cle(infos, "macros", defaut=[]) or []]
        regles = self._regles(infos)
        tables = self._tables(infos)
        images = self._images(infos)
        from .traductions import Traductions
        if Traductions.nommer_pour_traduction([l for _, l in self.groupes_sans_cle] + self.lignes):
            for eid, ligne in self.groupes_sans_cle:     # leurs traductions se rattachent à cette variable
                self.variables[_n(eid)] = ligne["variable"]
        traductions = self._traductions(infos, regles)
        self._comptes()
        if _cle(infos, "hideIfDisabled"):
            self.parametres["masquer_si_desactive"] = "oui"
        if _cle(infos, "defaultLanguageName"):
            self.parametres["langue_par_defaut"] = _cle(infos, "defaultLanguageName")
        self.parametres.update(metadonnees(_cle(infos, "metadata", defaut={}) or {}))
        numerote = lambda rows: [dict(r, _ligne=i + 2) for i, r in enumerate(rows)]   # noqa: E731
        projet = Projet(questions=numerote(self.lignes), categories=numerote(self.categories),
                        macros=numerote(macros), regles=numerote(regles), images=numerote(images), tables=tables,
                        traductions=traductions, parametres=self.parametres, dossier=self.dossier or "")
        return projet, self.rapport

    def _avancer(self):
        self.fait += 1
        self.progression(self.fait, max(self.total, self.fait))

    def _recenser(self, items):
        """Premier passage : id -> variable (pour les cascades, liaisons, tailles et titres de rosters)."""
        for it in items:
            self.total += 1
            var = _cle(it, "variable", defaut="") or _cle(_cle(it, "variableData", defaut={}), "name", defaut="")
            if var:
                self.variables[_n(_cle(it, "itemId", "id"))] = var
            self._recenser(_cle(it, "items", defaut=[]) or [])

    def _var(self, eid):
        return self.variables.get(_n(eid), "") if eid else ""

    # ------------------------------------------------------------ structure
    # itemType du Designer (ChapterItemType), en texte ou en nombre
    TYPES_ELEMENTS = {"question": "question", "1": "question", "group": "groupe", "2": "groupe",
                      "statictext": "statique", "3": "statique", "chapter": "groupe", "4": "groupe",
                      "variable": "variable", "5": "variable", "roster": "roster", "6": "roster"}

    @classmethod
    def _genre(cls, it):
        """Genre d'un élément de l'arborescence d'une section. L'itemType fait foi : le Designer donne aussi une
        liste "items" (vide) aux questions, textes statiques et variables, pas seulement aux groupes."""
        genre = cls.TYPES_ELEMENTS.get(str(_cle(it, "itemType", defaut="")).strip().lower())
        if genre in ("groupe", "roster"):
            return "roster" if (genre == "roster" or _cle(it, "isRoster")) else "groupe"
        if genre:
            return genre
        # sans itemType : d'après les propriétés propres à chaque genre
        if _cle(it, "isRoster") is not None or _cle(it, "groupsCount", "questionsCount", "rostersCount") is not None:
            return "roster" if _cle(it, "isRoster") else "groupe"
        if _cle(it, "variableData") is not None:
            return "variable"
        if _cle(it, "type") is not None:
            return "question"
        if _cle(it, "text") is not None:
            return "statique"
        return "groupe" if _cle(it, "items") else "question"

    def _section(self, s, arbre):
        eid = _cle(s, "itemId", "chapterId")
        if _cle(s, "isCover"):
            self.lignes.append({"type": "couverture"})
        else:
            g = _cle(self.c.detail(self.qid, "groupe", eid), "group", defaut={})
            if _cle(g, "variableName"):
                self.variables[_n(eid)] = _cle(g, "variableName")
            self.lignes.append(self._masquer(g, {"type": "section", "texte": _cle(g, "title", defaut=_cle(s, "title", defaut="")),
                                                 "variable": _cle(g, "variableName", defaut=""),
                                                 "condition": _cle(g, "enablementCondition", defaut="")}))
            if not self.lignes[-1]["variable"]:
                self.groupes_sans_cle.append((eid, self.lignes[-1]))
        self._avancer()
        self._elements(_cle(arbre, "items", defaut=[]) or [])

    def _elements(self, items):
        for it in items:
            genre, eid = self._genre(it), _cle(it, "itemId", "id")
            d = self.c.detail(self.qid, genre, eid)
            n = len(self.lignes)
            if genre == "groupe":
                g = _cle(d, "group", defaut=d)
                self.lignes.append({"type": "sous_section", "texte": _cle(g, "title", defaut=""),
                                    "variable": _cle(g, "variableName", defaut=""),
                                    "condition": _cle(g, "enablementCondition", defaut="")})
                if not self.lignes[-1]["variable"]:
                    self.groupes_sans_cle.append((eid, self.lignes[-1]))
            elif genre == "roster":
                self.lignes.append(self._roster(d))
            elif genre == "statique":
                self.lignes.append(self._statique(d, eid))
            elif genre == "variable":
                self.lignes.append(self._variable(d, it))
            else:
                self.lignes.append(self._question(d, eid))
            if genre != "variable":
                self._masquer(_cle(d, "group", defaut=d), self.lignes[n])
            self._avancer()
            if genre in ("groupe", "roster"):
                self._elements(_cle(it, "items", defaut=[]) or [])
                self.lignes.append({"type": "fin"})

    @staticmethod
    def _masquer(d, ligne):
        """« masquer si désactivé » de l'élément (aussi dans commonQuestionParameters pour une question)."""
        if _cle(d, "hideIfDisabled") or _cle(_cle(d, "commonQuestionParameters", defaut={}) or {}, "hideIfDisabled"):
            ligne["masquer_si_desactive"] = "oui"
        return ligne

    @staticmethod
    def _validations(d, ligne):
        conds = _cle(d, "validationConditions", defaut=[]) or []
        if conds:
            ligne["validation"] = "\n".join(_cle(v, "expression", defaut="") for v in conds)
            ligne["message_validation"] = "\n".join(
                ("avertissement: " if str(_cle(v, "severity", defaut="")) in ("Warning", "1") else "")
                + (_cle(v, "message", defaut="") or "").replace("\n", " ") for v in conds)

    def _roster(self, d):
        ligne = {"type": "roster", "texte": _cle(d, "title", defaut=""), "variable": _cle(d, "variableName", defaut=""),
                 "condition": _cle(d, "enablementCondition", defaut=""),
                 "affichage": AFFICHAGES.get(str(_cle(d, "displayMode", defaut="")), "")}
        if str(_cle(d, "type", defaut="")) in ("Fixed", "3"):
            ligne["liste_fixe"] = "\n".join(f"{_valeur(_cle(f, 'value'))}={_cle(f, 'title', defaut='')}"
                                            for f in _cle(d, "fixedRosterTitles", defaut=[]) or [])
        else:
            source = _cle(d, "rosterSizeNumericQuestionId", "rosterSizeMultiQuestionId", "rosterSizeListQuestionId")
            ligne["taille_roster"] = self._var(source)
            ligne["titre_roster"] = self._var(_cle(d, "rosterTitleQuestionId"))
        return ligne

    def _statique(self, d, eid):
        ligne = {"type": "texte_statique", "texte": _cle(d, "text", defaut=""),
                 "condition": _cle(d, "enablementCondition", defaut=""), "image": _cle(d, "attachmentName", defaut="")}
        cle = f"texte_{len(self.cles_statiques) + 1}"
        self.cles_statiques[_n(eid)] = cle
        ligne["variable"] = cle               # clé des traductions (n'est pas envoyée au Designer)
        self._validations(d, ligne)
        return ligne

    @staticmethod
    def _variable(d, it=None):
        """Variable calculée. EditVariable donne ses champs à plat (variable, expression, type, label, doNotExport) ;
        l'arborescence de la section les donne dans variableData (name, expression…), qui sert de repli."""
        sources = [d, _cle(d, "variableData", defaut={}) or {}, _cle(it, "variableData", defaut={}) or {}, it or {}]

        def lire(*noms):
            for s in sources:
                v = _cle(s, *noms)
                if v is not None and v != "":
                    return v
            return None

        return {"type": "variable", "variable": lire("variable", "name") or "", "expression": lire("expression") or "",
                "type_variable": TYPES_VARIABLE.get(str(lire("type") or ""), "booleen"),
                "etiquette": lire("label") or "", "exporter": "non" if lire("doNotExport") else ""}

    def _question(self, d, eid):
        t = str(_cle(d, "type", defaut=""))
        ligne = {"variable": _cle(d, "variableName", defaut=""), "texte": _cle(d, "title", defaut=""),
                 "condition": _cle(d, "enablementCondition", defaut=""), "instruction": _cle(d, "instructions", defaut=""),
                 "etiquette": _cle(d, "variableLabel", defaut=""), "critique": "oui" if _cle(d, "isCritical") else "",
                 "portee": PORTEES.get(str(_cle(d, "questionScope", defaut="")), ""),
                 "masquer_instructions": "oui" if (_cle(d, "hideInstructions") or _cle(
                     _cle(d, "commonQuestionParameters", defaut={}) or {}, "hideInstructions")) else ""}
        if _cle(d, "isPreFilled") and self.lignes and not any(l["type"] == "section" for l in self.lignes):
            pass                               # dans la couverture : identification automatique
        elif _cle(d, "isPreFilled"):
            ligne["portee"] = "identification"
        self._validations(d, ligne)
        options = [(_valeur(_cle(o, "value")), _cle(o, "title", defaut=""),
                    _valeur(_cle(o, "parentValue")) if _cle(o, "parentValue") is not None else "")
                   for o in _cle(d, "options", defaut=[]) or []]
        self._images_options = {_valeur(_cle(o, "value")): _cle(o, "attachmentName", defaut="")
                                for o in _cle(d, "options", defaut=[]) or [] if _cle(o, "attachmentName")}
        if t == "Text":
            ligne.update(type="texte", masque=_cle(d, "mask", defaut=""))
        elif t == "Numeric":
            ligne["type"] = "entier" if _cle(d, "isInteger") else "decimal"
            if not _cle(d, "isInteger") and _cle(d, "countOfDecimalPlaces"):
                ligne["decimales"] = str(_cle(d, "countOfDecimalPlaces"))
            ligne["separateur_milliers"] = "oui" if _cle(d, "useFormatting") else ""
            ligne["non_negatif"] = "oui" if _cle(d, "isNonNegative") else ""
            if options:
                ligne["valeurs_speciales"] = "\n".join(f"{v}={l}" for v, l, _ in options)
        elif t == "DateTime":
            ligne["type"] = "date"
            ligne["heure_actuelle"] = "oui" if _cle(d, "isTimestamp") else ""
            defaut = str(_cle(d, "defaultDate", defaut="") or "")[:10]
            ligne["date_defaut"] = defaut if re.match(r"\d{4}-\d{2}-\d{2}$", defaut) else ""
        elif t == "GpsCoordinates":
            ligne["type"] = "gps"
        elif t == "TextList":
            ligne.update(type="liste", max_reponses=_valeur(_cle(d, "maxAnswerCount")) if _cle(d, "maxAnswerCount") else "")
        elif t == "QRBarcode":
            ligne["type"] = "code_barres"
        elif t == "Multimedia":
            ligne.update(type="photo", signature="oui" if _cle(d, "isSignature") else "")
        elif t == "Audio":
            ligne["type"] = "audio"
        elif t == "Area":
            ligne.update(type="geographie", geometrie=GEOMETRIES.get(str(_cle(d, "geometryType", defaut="")), ""),
                         mode_saisie=MODES.get(str(_cle(d, "geometryInputMode", defaut="")), ""),
                         chevauchement="oui" if _cle(d, "geometryOverlapDetection") else "")
        elif t in ("SingleOption", "MultyOption"):
            self._choix(d, eid, t, ligne, options)
        else:
            ligne["type"] = "texte"
            self.rapport.revoir(f"{ligne['variable']} : type « {t} » inconnu, importé en texte")
        return ligne

    def _choix(self, d, eid, t, ligne, options):
        if t == "SingleOption":
            ligne["type"] = "choix_unique"
            ligne["cascade_de"] = self._var(_cle(d, "cascadeFromQuestionId"))
        else:
            ligne["type"] = "oui_non" if _cle(d, "yesNoView") else "choix_multiple"
            ligne["ordonne"] = "oui" if _cle(d, "areAnswersOrdered") else ""
            if _cle(d, "maxAllowedAnswers"):
                ligne["max_reponses"] = _valeur(_cle(d, "maxAllowedAnswers"))
        ligne["combobox"] = "oui" if _cle(d, "isFilteredCombobox") and not ligne.get("cascade_de") else ""
        if t == "SingleOption" and _cle(d, "showAsList"):
            seuil = _cle(d, "showAsListThreshold")
            ligne["afficher_en_liste"] = _valeur(seuil) if seuil else "oui"
        liee = _cle(d, "linkedToEntityId")
        if liee:
            ligne["liee_a"] = self._var(liee)
            ligne["filtre"] = _cle(d, "linkedFilterExpression", defaut="") or ""
            return
        ligne["filtre"] = _cle(d, "optionsFilterExpression", defaut="") or ""
        cat = _cle(d, "categoriesId")
        if cat:
            ligne["categories"] = self.noms_listes.get(_n(cat), "")
            if not ligne["categories"]:
                self.rapport.revoir(f"{ligne['variable']} : liste de catégories introuvable")
            return
        if _cle(d, "wereOptionsTruncated"):
            options = [(v, l, p) for v, l, p, _ in lire_tsv(self.c.options(self.qid, eid,
                                                                             cascade=bool(ligne.get("cascade_de"))))]
        cascade = bool(ligne.get("cascade_de"))
        texte = "\n".join(f"{v}={l}" + (f"|{p}" if cascade and p else "") for v, l, p in options)
        images = getattr(self, "_images_options", {})
        if len(texte) > LIMITE_CELLULE or images:   # trop long pour une cellule, ou réponses illustrées
            nom = ("l_" + ligne["variable"])[:25]
            for v, l, p in options:
                self.categories.append({"categorie": nom, "valeur": v, "libelle": l, "parent": p if cascade else "",
                                        "image": images.get(v, "")})
            ligne["categories"] = nom
            raison = "réponses illustrées par des images" if images else "trop pour une cellule Excel"
            self.rapport.hypothese(f"{ligne['variable']} : {len(options)} réponses ({raison}) ; "
                                   f"placées dans la liste « {nom} » de la feuille categories")
        else:
            ligne["modalites"] = texte

    # ------------------------------------------------------------ annexes
    def _categories(self, infos):
        for c in _cle(infos, "categories", defaut=[]) or []:
            cid, nom = _cle(c, "categoriesId", "id"), _cle(c, "name", defaut="")
            self.noms_listes[_n(cid)] = nom
            for v, l, p, img in lire_tsv(self.c.options(self.qid, cid, categories=True, cascade=True)):
                self.categories.append({"categorie": nom, "valeur": v, "libelle": l, "parent": p, "image": img})
            self._avancer()

    def _regles(self, infos):
        regles = []
        for k, r in enumerate(_cle(infos, "criticalityConditions", "criticalRules", defaut=[]) or [], start=1):
            regles.append({"nom": f"regle_{k}", "message": _cle(r, "message", defaut="") or "",
                           "expression": _cle(r, "expression", defaut="") or "",
                           "description": _cle(r, "description", defaut="") or "", "_id": _n(_cle(r, "id"))})
        if regles:
            self.rapport.hypothese(f"{len(regles)} règle(s) critique(s) : le Designer ne leur donne pas de nom, "
                                   "elles sont nommées regle_1, regle_2…")
        return regles

    def _tables(self, infos):
        tables = {}
        for t in _cle(infos, "lookupTables", defaut=[]) or []:
            nom = _cle(t, "name", defaut="")
            try:
                texte = self.c.table(self.qid, _cle(t, "itemId", "id"))
            except Exception as e:  # noqa: BLE001
                self.rapport.revoir(f"table « {nom} » : contenu non téléchargé ({e})")
                continue
            lignes = [l.split("\t") for l in texte.replace("\r\n", "\n").split("\n") if l.strip()]
            if lignes:
                tables[nom] = {"colonnes": [c.strip() for c in lignes[0]],
                               "lignes": [[c.strip() for c in l] for l in lignes[1:]]}
        return tables

    def _images(self, infos):
        images = []
        for a in _cle(infos, "attachments", defaut=[]) or []:
            nom = _cle(a, "name", defaut="")
            try:
                contenu, type_mime = self.c.image(self.qid, _cle(a, "attachmentId", "id"))
            except Exception as e:  # noqa: BLE001
                self.rapport.revoir(f"image « {nom} » : non téléchargée ({e})")
                continue
            ext = mimetypes.guess_extension((type_mime or "").split(";")[0].strip()) or ".png"
            ext = ".jpg" if ext in (".jpe", ".jpeg") else ext
            dossier = Path(self.dossier or ".") / "images"
            dossier.mkdir(parents=True, exist_ok=True)
            fichier = dossier / f"{nom}{ext}"
            fichier.write_bytes(contenu)
            images.append({"nom": nom, "fichier": f"images/{fichier.name}" if self.dossier else str(fichier)})
        return images

    def _traductions(self, infos, regles):
        import openpyxl
        langues, lignes = [], {}
        par_id = dict(self.variables)
        par_id.update(self.cles_statiques)
        regles_par_id = {r.pop("_id"): r["nom"] for r in regles}
        listes = {nom.lower()[:27]: nom for nom in self.noms_listes.values()}
        ignorees = 0
        for t in _cle(infos, "translations", defaut=[]) or []:
            nom = _cle(t, "name", defaut="")
            contenu = self.c.base_traduction(self.qid, _cle(t, "translationId", "id"))
            if not contenu:
                self.rapport.revoir(f"traduction « {nom} » : non téléchargée")
                continue
            langues.append(nom)
            wb = openpyxl.load_workbook(io.BytesIO(contenu), read_only=True, data_only=True)
            for ws in wb.worksheets:
                rangees = ws.iter_rows(values_only=True)
                entetes = [str(h or "") for h in next(rangees, [])]
                if "Translation" not in entetes:
                    continue
                i = {h: k for k, h in enumerate(entetes)}
                liste = None
                if ws.title.startswith("@@@_"):
                    liste = listes.get(ws.title[4:].lower()[:27])
                for r in rangees:
                    get = lambda h: str(r[i[h]]).strip() if h in i and i[h] < len(r) and r[i[h]] is not None else ""  # noqa: E731
                    traduction = get("Translation")
                    if not traduction:
                        continue
                    if liste:
                        cle = (liste, f"modalite:{get('Index')}")
                    else:
                        genre = TYPES_TRADUCTION.get(get("Type"))
                        eid = _n(get("Entity Id"))
                        if genre == "message":
                            cle = (regles_par_id.get(eid, ""), "message")
                        elif eid == _n(self.qid) and genre == "texte":
                            cle = ("", "titre")
                        else:
                            v = par_id.get(eid, "")
                            index = get("Index")
                            cle = (v, f"{genre}:{index}" if index and genre not in ("texte", "instruction") else
                                   (f"{genre}:1" if genre == "validation" else genre))
                    if not genre_ok(cle):
                        ignorees += 1
                        continue
                    ligne = lignes.setdefault(cle, {"variable": cle[0], "element": cle[1], "original": get("Original text")})
                    ligne[nom] = traduction
        if ignorees:
            self.rapport.revoir(f"{ignorees} texte(s) traduit(s) non repris : élément sans nom de variable "
                                "(section ou sous-section sans variable)")
        return {"langues": langues, "lignes": list(lignes.values())}

    def _comptes(self):
        from .constantes import TYPES_QUESTION
        compte = {"sections": 0, "sous_sections": 0, "rosters": 0, "questions": 0, "variables": 0}
        for l in self.lignes:
            t = l["type"]
            compte["sections"] += t in ("section", "couverture")
            compte["sous_sections"] += t == "sous_section"
            compte["rosters"] += t == "roster"
            compte["questions"] += t in TYPES_QUESTION
            compte["variables"] += t == "variable"
        self.rapport.comptes = {k: (v, None) for k, v in compte.items()}


def metadonnees(meta):
    """Métadonnées du questionnaire (Designer ou Headquarters) -> clés de la feuille « parametres »."""
    from .constantes import METADONNEES, MODES_COLLECTE, TYPES_ETUDE
    sortie = {}
    for cle, champ in METADONNEES.items():
        v = _cle(meta, champ)
        if v in (None, "", 0):
            continue
        if cle in ("type_etude", "mode_collecte") and str(v).isdigit():
            choix = TYPES_ETUDE if cle == "type_etude" else MODES_COLLECTE
            v = choix[int(v) - 1] if 1 <= int(v) <= len(choix) else ""
        if str(v).strip():
            sortie[cle] = str(v).strip()
    return sortie


def genre_ok(cle):
    v, element = cle
    return bool(element) and (bool(v) or element == "titre")


def importer_designer(client, qid, dossier=None, progression=None):
    """-> (Projet, RapportImport)"""
    projet, rapport = ImportDesigner(client, qid, dossier, progression).executer()
    for ligne in projet.questions:
        for k in [k for k, v in ligne.items() if v in ("", None)]:
            del ligne[k]
    return projet, rapport

