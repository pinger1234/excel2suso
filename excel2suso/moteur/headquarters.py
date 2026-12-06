"""Récupération d'un questionnaire depuis un serveur Headquarters de Survey Solutions.

Utile quand le questionnaire n'est pas (ou plus) accessible dans le Designer : Headquarters garde, pour chaque
questionnaire importé et chaque version, le document complet du questionnaire.

Ce qui est lu, avec un compte « utilisateur API » (ou administrateur) de l'espace de travail :
  * API REST  GET {serveur}/{espace}/api/v1/questionnaires                   liste des questionnaires et versions
  * API REST  GET {serveur}/{espace}/api/v1/questionnaires/{id}/{version}/document   document complet
  * GraphQL   questionnaireItems(id, version, language)   listes de réponses complètes (y compris les listes de
              catégories réutilisables) et textes traduits des questions et réponses

Ce que ces API ne donnent pas est complété automatiquement, quand c'est possible :
  * depuis le Designer, si le questionnaire y est accessible avec les identifiants Designer connus de l'outil
    (même identifiant de questionnaire) : tables de correspondance, images en pleine qualité, traductions complètes ;
  * depuis le site de Headquarters, si le compte est un administrateur : Headquarters garde le PDF du questionnaire
    dans chaque langue, d'où les traductions complètes (sections, instructions, messages, textes statiques) et les
    images des textes statiques (en vignettes).
Le rapport d'import dit ce qui a été complété et ce qui reste à faire."""

import json
import re
import tempfile
import time
from difflib import SequenceMatcher
from pathlib import Path

from .designer import ErreurDesigner
from .designer_import import AFFICHAGES, GEOMETRIES, MODES, TYPES_VARIABLE, _cle, _n, _valeur, genre_ok
from .pdf.assemblage import RapportImport
from .projet import Projet

ESPACE_DEFAUT = "primary"
COUVERTURE = "c46ee8950e6e4063813631e6bfa7c3f8"         # identifiant fixe de la page de couverture
# énumérations du document (sérialisées en nombres)
QUESTIONS = {0: "SingleOption", 1: "YesNo", 3: "MultyOption", 4: "Numeric", 5: "DateTime", 6: "GpsCoordinates",
             7: "Text", 8: "AutoPropagate", 9: "TextList", 10: "QRBarcode", 11: "Multimedia", 12: "Area", 13: "Audio"}
PORTEES = {0: "", 1: "superviseur", 2: "cachee", 3: "cachee"}
VARIABLES = {1: "LongInteger", 2: "Double", 3: "Boolean", 4: "DateTime", 5: "String"}
AFFICHAGES_N = {0: "SubSection", 1: "Flat", 2: "Table", 3: "Matrix"}
GEOMETRIES_N = {0: "Polygon", 1: "Polyline", 2: "Point", 3: "Multipoint"}
MODES_N = {0: "Manual", 1: "Automatic", 2: "Semiautomatic"}
NON_REPRIS = "scénarios de test du Web Tester : ils ne font pas partie du questionnaire déployé"
LEGENDES_PDF = {(2100, 1362), (2100, 771)}              # images de légende en fin de PDF, à ignorer


class ErreurHeadquarters(ErreurDesigner):
    pass


def _enum(valeur, table):
    """Valeur d'énumération, en nombre (document de Headquarters) ou en nom."""
    if isinstance(valeur, bool):
        return valeur
    try:
        return table.get(int(valeur), str(valeur))
    except (TypeError, ValueError):
        return str(valeur)


def _genre(entite):
    """Genre d'une entité du document : groupe, roster, question, statique, variable.
    Le "$type" fait foi : dans le document, questions, textes statiques et variables ont aussi une liste
    "Children" (vide), comme les groupes."""
    t = str(entite.get("$type", "")).split(",")[0].strip()
    nom = t.rsplit(".", 1)[-1]
    if nom == "Group" or nom == "QuestionnaireDocument":
        return "roster" if _cle(entite, "isRoster") else "groupe"
    if nom == "StaticText":
        return "statique"
    if nom == "Variable":
        return "variable"
    if nom.endswith("Question") or "QuestionType" in entite or "questionType" in entite:
        return "question"
    # sans "$type" : d'après les propriétés propres à chaque genre
    if _cle(entite, "stataExportCaption") is not None or _cle(entite, "questionText") is not None:
        return "question"
    if _cle(entite, "expression") is not None and _cle(entite, "name") is not None:
        return "variable"
    if _cle(entite, "text") is not None and _cle(entite, "title") is None:
        return "statique"
    return "roster" if _cle(entite, "isRoster") else "groupe"


def _enfants(entite):
    enfants = _cle(entite, "children", defaut=[]) or []
    if isinstance(enfants, dict):                     # sérialisation avec "$values"
        enfants = enfants.get("$values", [])
    return enfants


def _dictionnaire(d):
    """Dictionnaire du document sans la clé "$type" ajoutée par la sérialisation."""
    if not isinstance(d, dict):
        return {}
    return {k: v for k, v in d.items() if not k.startswith("$")}


def _liste(v):
    if isinstance(v, dict):
        v = v.get("$values", [])
    return v or []


def identifiant(texte):
    """« id », « id$version » ou lien de Headquarters -> (id sans tirets, version ou None)."""
    texte = (texte or "").strip()
    m = re.search(r"([0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12})"
                  r"(?:[$/_ ]+(\d+))?", texte)
    if not m:
        return None, None
    return m.group(1).replace("-", "").lower(), (int(m.group(2)) if m.group(2) else None)


class ClientHeadquarters:
    """Lecture d'un serveur Headquarters avec un compte API (authentification Basic)."""

    TENTATIVES = 4
    PAUSES = (2, 5, 15)
    DELAI = 120

    def __init__(self, url, login, mot_de_passe, espace=ESPACE_DEFAUT, journal=None):
        import requests
        self._requests = requests
        self.url = url.rstrip("/")
        self.espace = (espace or ESPACE_DEFAUT).strip().strip("/")
        self.session = requests.Session()
        self.session.auth = (login, mot_de_passe)
        self.session.headers["User-Agent"] = "excel2suso"
        self.session.headers["Accept"] = "application/json"
        self.journal = journal or (lambda message: None)
        self.reprises = 0
        self._prefixe = None

    # ------------------------------------------------------------ réseau
    def _requete(self, methode, url, **kw):
        kw.setdefault("timeout", self.DELAI)
        derniere = None
        for essai in range(self.TENTATIVES):
            try:
                r = self.session.request(methode, url, **kw)
            except (self._requests.ConnectionError, self._requests.Timeout) as e:
                derniere = e
            else:
                if r.status_code not in (429, 502, 503, 504):
                    return r
                derniere = f"HTTP {r.status_code}"
            if essai + 1 < self.TENTATIVES:
                pause = self.PAUSES[min(essai, len(self.PAUSES) - 1)]
                self.reprises += 1
                self.journal(f"Connexion à Headquarters interrompue ({derniere}) : nouvelle tentative dans {pause} s…")
                time.sleep(pause)
        raise ErreurHeadquarters(f"Headquarters injoignable après {self.TENTATIVES} tentatives ({derniere})")

    def _verifier(self, r, quoi):
        if r.status_code == 401:
            raise ErreurHeadquarters(
                "identifiants refusés par Headquarters. Utilisez un compte « utilisateur API » de cet espace de "
                "travail (Headquarters → Équipes et rôles → Utilisateurs API) ou un compte administrateur.")
        if r.status_code == 403:
            raise ErreurHeadquarters(f"accès refusé à {quoi} : le compte n'a pas accès à l'espace de travail "
                                     f"« {self.espace} ».")
        if r.status_code == 404:
            raise ErreurHeadquarters(f"{quoi} introuvable sur ce serveur Headquarters.")
        if r.status_code >= 400:
            raise ErreurHeadquarters(f"{quoi} : refusé (HTTP {r.status_code}) {r.text[:200]}")
        try:
            return r.json()
        except ValueError:
            raise ErreurHeadquarters(f"{quoi} : réponse inattendue (ce n'est pas un serveur Headquarters ?)") from None

    def _get(self, chemin, quoi, **params):
        """GET d'une route de l'API publique, avec ou sans espace de travail dans l'adresse (anciens serveurs)."""
        prefixes = [self._prefixe] if self._prefixe is not None else [f"/{self.espace}", ""]
        dernier = None
        for prefixe in prefixes:
            r = self._requete("GET", f"{self.url}{prefixe}/api/v1/{chemin}", params=params or None)
            if r.status_code == 404 and prefixe != prefixes[-1]:
                dernier = r
                continue
            donnees = self._verifier(r, quoi)
            self._prefixe = prefixe
            return donnees
        return self._verifier(dernier, quoi)

    # ------------------------------------------------------------ lectures
    def questionnaires(self):
        """-> [{"id", "version", "titre", "variable"}] de l'espace de travail, du plus récent au plus ancien."""
        sortie, page = [], 1
        while True:
            d = self._get("questionnaires", "la liste des questionnaires", limit=40, offset=page)
            lot = _cle(d, "questionnaires", defaut=[]) or []
            for q in lot:
                sortie.append({"id": str(_cle(q, "questionnaireId", defaut="")).replace("-", ""),
                               "version": int(_cle(q, "version", defaut=0) or 0),
                               "titre": _cle(q, "title", defaut="") or "",
                               "variable": _cle(q, "variable", defaut="") or "",
                               "date": str(_cle(q, "lastEntryDate", defaut="") or "")[:10]})
            total = int(_cle(d, "totalCount", defaut=len(sortie)) or 0)
            if not lot or len(sortie) >= total or page > 250:
                break
            page += 1
        sortie.sort(key=lambda q: (q["date"], q["version"]), reverse=True)
        return sortie

    def versions(self, qid):
        return sorted((q["version"] for q in self.questionnaires() if q["id"] == qid.replace("-", "").lower()),
                      reverse=True)

    def document(self, qid, version):
        guid = _guid(qid)
        return self._get(f"questionnaires/{guid}/{version}/document", f"le questionnaire {guid} version {version}")

    def elements(self, qid, version, langue=None):
        """GraphQL questionnaireItems : variable, titre et listes de réponses complètes (éventuellement traduits)."""
        requete = ("query { questionnaireItems(id: %s, version: %d, workspace: %s%s) "
                   "{ variable title label options { value title parentValue } } }"
                   % (json.dumps(_guid(qid)), int(version), json.dumps(self.espace),
                      f", language: {json.dumps(langue)}" if langue else ""))
        r = self._requete("POST", f"{self.url}/graphql", json={"query": requete})
        d = self._verifier(r, "l'API GraphQL de Headquarters")
        if d.get("errors"):
            raise ErreurHeadquarters("GraphQL : " + "; ".join(str(e.get("message", e)) for e in d["errors"])[:300])
        return (d.get("data") or {}).get("questionnaireItems") or []


class SiteHeadquarters:
    """Connexion au site web de Headquarters (comme un navigateur) pour télécharger les PDF du questionnaire.
    Réservé aux comptes administrateur (et Headquarter) : les comptes API ne peuvent pas se connecter au site."""

    def __init__(self, url, login, mot_de_passe, espace=ESPACE_DEFAUT):
        import requests
        self.url = url.rstrip("/")
        self.espace = (espace or ESPACE_DEFAUT).strip().strip("/")
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Mozilla/5.0 (excel2suso)"
        self.login, self.mot_de_passe = login, mot_de_passe

    def connecter(self):
        """-> None si connecté, sinon la raison (texte)."""
        try:
            page = self.session.get(f"{self.url}/Account/LogOn", timeout=60)
        except Exception as e:  # noqa: BLE001
            return f"site injoignable ({e})"
        jeton = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', page.text) or \
            re.search(r'value="([^"]+)"[^>]*name="__RequestVerificationToken"', page.text)
        donnees = {"UserName": self.login, "Password": self.mot_de_passe}
        if jeton:
            donnees["__RequestVerificationToken"] = jeton.group(1)
        try:
            r = self.session.post(f"{self.url}/Account/LogOn", data=donnees, allow_redirects=False, timeout=60)
        except Exception as e:  # noqa: BLE001
            return f"site injoignable ({e})"
        cible = r.headers.get("Location", "")
        if r.status_code in (301, 302, 303) and "LogOn2fa" in cible:
            return "le compte est protégé par la double authentification"
        if r.status_code in (301, 302, 303) and "LogOn" not in cible:
            return None
        texte = r.text or ""
        if "captcha" in texte.lower():
            return "le site demande un captcha (trop d'échecs de connexion récents)"
        return ("ce compte ne peut pas se connecter au site (les comptes « utilisateur API » n'y ont pas accès : "
                "il faut un compte administrateur)")

    def pdf(self, qid, version, traduction=None):
        """PDF du questionnaire conservé par Headquarters (dans une langue si traduction est donné) -> octets."""
        ident = f"{qid.replace('-', '').lower()}${int(version)}"
        params = {"translation": _guid(_n(traduction))} if traduction else None
        for prefixe in (f"/{self.espace}", ""):
            try:
                r = self.session.get(f"{self.url}{prefixe}/Questionnaires/Pdf/{ident}", params=params, timeout=300)
            except Exception:  # noqa: BLE001
                continue
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                return r.content
        return None


def _images_pdf(contenu):
    """Images d'un PDF du Designer, dans l'ordre de lecture, sans la légende -> [(octets, extension)]."""
    import io

    import pdfplumber
    sortie = []
    with pdfplumber.open(io.BytesIO(contenu)) as pdf:
        for k, page in enumerate(pdf.pages):
            if k == 0:
                continue
            for im in sorted(page.images, key=lambda i: (i["top"], i["x0"])):
                if tuple(im.get("srcsize", ())) in LEGENDES_PDF:
                    continue
                donnees = _image_brute(im)
                if donnees:
                    sortie.append(donnees)
    return sortie


def _image_brute(im):
    """Objet image de pdfplumber -> (octets, extension) ; JPEG tel quel, sinon reconstruit en PNG."""
    import io
    flux = im["stream"]
    filtre = str(flux.get("Filter", ""))
    try:
        if "DCT" in filtre:
            return flux.get_rawdata(), ".jpg"
        from PIL import Image
        largeur, hauteur = (int(x) for x in im["srcsize"])
        brut = flux.get_data()
        espace = str(flux.get("ColorSpace", ""))
        mode = "L" if "Gray" in espace else "RGB"
        if len(brut) < largeur * hauteur * (1 if mode == "L" else 3):
            return None
        image = Image.frombytes(mode, (largeur, hauteur), brut[:largeur * hauteur * (1 if mode == "L" else 3)])
        sortie = io.BytesIO()
        image.save(sortie, "PNG")
        return sortie.getvalue(), ".png"
    except Exception:  # noqa: BLE001 - image illisible : ignorée
        return None


def _guid(qid):
    h = qid.replace("-", "").lower()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


class ImportHeadquarters:
    """ImportHeadquarters(client, qid, version).executer() -> (Projet, RapportImport)"""

    def __init__(self, client, qid, version, dossier=None, progression=None):
        self.c, self.qid, self.version = client, qid.replace("-", "").lower(), int(version)
        self.dossier = dossier
        self.progression = progression or (lambda k, n: None)
        self.rapport = RapportImport()
        self.rapport.non_repris = NON_REPRIS
        self.variables, self.lignes, self.categories = {}, [], []
        self.noms_listes, self.options_par_variable = {}, {}
        self.images_retirees, self.parametres = [], {}
        self.fait, self.total = 0, 1

    def _avancer(self):
        self.fait += 1
        self.progression(self.fait, max(self.total, self.fait))

    # ------------------------------------------------------------ ensemble
    def executer(self):
        doc = self.c.document(self.qid, self.version)
        self.rapport.titre = f"{_cle(doc, 'title', defaut='')} (version {self.version} sur Headquarters)"
        self.rapport.titre_questionnaire = _cle(doc, "title", defaut="") or ""
        self.rapport.variable_questionnaire = _cle(doc, "variableName", defaut="") or ""
        traductions = [(_cle(t, "name", defaut=""), _cle(t, "id")) for t in _liste(_cle(doc, "translations"))]
        sections = _enfants(doc)
        self._recenser(sections)
        self.total += 1 + len(traductions)
        try:
            for it in self.c.elements(self.qid, self.version):
                if it.get("variable"):
                    self.options_par_variable[it["variable"]] = it.get("options") or []
        except ErreurHeadquarters as e:
            self.rapport.revoir(f"listes de réponses complètes non lues ({e}) : seules les réponses écrites dans "
                                "le document sont reprises")
        self._avancer()
        for c in _liste(_cle(doc, "categories")):
            self.noms_listes[_n(_cle(c, "id"))] = _cle(c, "name", defaut="")
        couverture = _cle(doc, "coverPageSectionId", defaut=COUVERTURE)
        for s in sections:
            self._section(s, _n(_cle(s, "publicKey")) == _n(couverture))
        self._listes_reutilisables()
        macros = [{"nom": _cle(m, "name", defaut=""), "contenu": _cle(m, "content", defaut="") or "",
                   "description": _cle(m, "description", defaut="") or ""}
                  for m in _dictionnaire(_cle(doc, "macros", defaut={})).values()]
        regles = [{"nom": f"regle_{k}", "message": _cle(r, "message", defaut="") or "",
                   "expression": _cle(r, "expression", defaut="") or "",
                   "description": _cle(r, "description", defaut="") or ""}
                  for k, r in enumerate(_liste(_cle(doc, "criticalRules")), start=1)]
        if regles:
            self.rapport.hypothese(f"{len(regles)} règle(s) critique(s) : sans nom dans le questionnaire, elles "
                                   "sont nommées regle_1, regle_2…")
        self.noms_tables = sorted(_cle(t, "tableName", defaut="") for t in
                                  _dictionnaire(_cle(doc, "lookupTables", defaut={})).values())
        self.noms_images = [_cle(a, "name", defaut="") for a in _liste(_cle(doc, "attachments"))]
        self.traductions_doc = traductions
        from .traductions import Traductions
        Traductions.nommer_pour_traduction(self.lignes)   # sections sans variable : clé pour leurs traductions
        lignes_traduction = self._traductions(traductions)
        if _cle(doc, "hideIfDisabled"):
            self.parametres["masquer_si_desactive"] = "oui"
        if _cle(doc, "defaultLanguageName"):
            self.parametres["langue_par_defaut"] = _cle(doc, "defaultLanguageName")
        from .designer_import import metadonnees
        self.parametres.update(metadonnees(_cle(doc, "metadata", defaut={}) or {}))
        self._comptes()
        numerote = lambda rows: [dict(r, _ligne=i + 2) for i, r in enumerate(rows)]   # noqa: E731
        projet = Projet(questions=numerote(self.lignes), categories=numerote(self.categories),
                        macros=numerote(macros), regles=numerote(regles), images=[], tables={},
                        traductions=lignes_traduction, parametres=self.parametres, dossier=self.dossier or "")
        return projet, self.rapport

    def _recenser(self, entites):
        for e in entites:
            self.total += 1
            g = _genre(e)
            var = (_cle(e, "variableName", defaut="") if g in ("groupe", "roster") else
                   _cle(e, "name", defaut="") if g == "variable" else _cle(e, "stataExportCaption", defaut=""))
            if var:
                self.variables[_n(_cle(e, "publicKey"))] = var
            self._recenser(_enfants(e))

    def _var(self, eid):
        return self.variables.get(_n(eid), "") if eid else ""

    # ------------------------------------------------------------ structure
    def _section(self, s, couverture):
        if couverture:
            self.lignes.append({"type": "couverture"})
        else:
            self.lignes.append(self._masquer(s, {"type": "section", "texte": _cle(s, "title", defaut=""),
                                                 "variable": _cle(s, "variableName", defaut=""),
                                                 "condition": _cle(s, "conditionExpression", defaut="")}))
        self._avancer()
        self._elements(_enfants(s), couverture)

    def _elements(self, entites, couverture=False):
        for e in entites:
            g = _genre(e)
            n = len(self.lignes)
            if g == "groupe":
                self.lignes.append({"type": "sous_section", "texte": _cle(e, "title", defaut=""),
                                    "variable": _cle(e, "variableName", defaut=""),
                                    "condition": _cle(e, "conditionExpression", defaut="")})
            elif g == "roster":
                self.lignes.append(self._roster(e))
            elif g == "statique":
                self.lignes.append(self._statique(e))
            elif g == "variable":
                self.lignes.append(self._variable(e))
            else:
                self.lignes.append(self._question(e, couverture))
            if g != "variable":
                self._masquer(e, self.lignes[n])
            self._avancer()
            if g in ("groupe", "roster"):
                self._elements(_enfants(e))
                self.lignes.append({"type": "fin"})

    @staticmethod
    def _masquer(e, ligne):
        if _cle(e, "hideIfDisabled"):
            ligne["masquer_si_desactive"] = "oui"
        return ligne

    @staticmethod
    def _validations(e, ligne):
        conds = _liste(_cle(e, "validationConditions"))
        if not conds and _cle(e, "validationExpression"):
            conds = [{"Expression": _cle(e, "validationExpression"), "Message": _cle(e, "validationMessage", defaut="")}]
        if conds:
            ligne["validation"] = "\n".join(_cle(v, "expression", defaut="") for v in conds)
            ligne["message_validation"] = "\n".join(
                ("avertissement: " if str(_cle(v, "severity", defaut="")) in ("1", "Warning") else "")
                + (_cle(v, "message", defaut="") or "").replace("\n", " ") for v in conds)

    def _roster(self, e):
        ligne = {"type": "roster", "texte": _cle(e, "title", defaut=""), "variable": _cle(e, "variableName", defaut=""),
                 "condition": _cle(e, "conditionExpression", defaut=""),
                 "affichage": AFFICHAGES.get(_enum(_cle(e, "displayMode", defaut=0), AFFICHAGES_N), "")}
        if str(_cle(e, "rosterSizeSource", defaut=0)) in ("1", "FixedTitles"):
            ligne["liste_fixe"] = "\n".join(f"{_valeur(_cle(f, 'value'))}={_cle(f, 'title', defaut='')}"
                                            for f in _liste(_cle(e, "fixedRosterTitles")))
        else:
            ligne["taille_roster"] = self._var(_cle(e, "rosterSizeQuestionId"))
            ligne["titre_roster"] = self._var(_cle(e, "rosterTitleQuestionId"))
        return ligne

    def _statique(self, e):
        ligne = {"type": "texte_statique", "texte": _cle(e, "text", defaut=""),
                 "condition": _cle(e, "conditionExpression", defaut=""),
                 "image": _cle(e, "attachmentName", defaut="") or "",
                 "variable": f"texte_{sum(1 for l in self.lignes if l['type'] == 'texte_statique') + 1}"}
        self._validations(e, ligne)
        return ligne

    @staticmethod
    def _variable(e):
        return {"type": "variable", "variable": _cle(e, "name", defaut=""), "expression": _cle(e, "expression", defaut=""),
                "type_variable": TYPES_VARIABLE.get(_enum(_cle(e, "type", defaut=3), VARIABLES), "booleen"),
                "etiquette": _cle(e, "label", defaut="") or "", "exporter": "non" if _cle(e, "doNotExport") else ""}

    def _question(self, e, couverture):
        t = _enum(_cle(e, "questionType", defaut=7), QUESTIONS)
        prop = _cle(e, "properties", defaut={}) or {}
        ligne = {"variable": _cle(e, "stataExportCaption", defaut=""), "texte": _cle(e, "questionText", defaut=""),
                 "condition": _cle(e, "conditionExpression", defaut=""), "instruction": _cle(e, "instructions", defaut=""),
                 "etiquette": _cle(e, "variableLabel", defaut=""),
                 "critique": "oui" if _cle(prop, "isCritical") else "",
                 "masquer_instructions": "oui" if _cle(prop, "hideInstructions") else "",
                 "portee": PORTEES.get(int(_cle(e, "questionScope", defaut=0) or 0)
                                       if str(_cle(e, "questionScope", defaut=0)).isdigit() else 0, "")}
        if _cle(e, "featured") and not couverture:
            ligne["portee"] = "identification"
        self._validations(e, ligne)
        reponses = [(_valeur(_cle(a, "answerValue", defaut=_cle(a, "answerCode", defaut=""))), _cle(a, "answerText", defaut=""),
                     _valeur(_cle(a, "parentValue", defaut=_cle(a, "parentCode"))) if _cle(a, "parentValue", "parentCode")
                     not in (None, "") else "", _cle(a, "attachmentName", defaut="") or "")
                    for a in _liste(_cle(e, "answers"))]
        if t == "Text":
            ligne.update(type="texte", masque=_cle(e, "mask", defaut=""))
        elif t == "Numeric":
            entier = _cle(e, "isInteger")
            ligne["type"] = "entier" if entier else "decimal"
            if not entier and _cle(e, "countOfDecimalPlaces"):
                ligne["decimales"] = str(_cle(e, "countOfDecimalPlaces"))
            ligne["separateur_milliers"] = "oui" if _cle(e, "useFormatting") or _cle(prop, "useFormatting") else ""
            ligne["non_negatif"] = "oui" if _cle(e, "isNonNegative") else ""
            if reponses:
                ligne["valeurs_speciales"] = "\n".join(f"{v}={l}" for v, l, _, _ in reponses)
        elif t == "DateTime":
            ligne["type"] = "date"
            ligne["heure_actuelle"] = "oui" if _cle(e, "isTimestamp") else ""
            defaut = str(_cle(prop, "defaultDate", defaut="") or "")[:10]
            ligne["date_defaut"] = defaut if re.match(r"\d{4}-\d{2}-\d{2}$", defaut) else ""
        elif t == "GpsCoordinates":
            ligne["type"] = "gps"
        elif t == "TextList":
            ligne.update(type="liste", max_reponses=_valeur(_cle(e, "maxAnswerCount")) if _cle(e, "maxAnswerCount") else "")
        elif t == "QRBarcode":
            ligne["type"] = "code_barres"
        elif t == "Multimedia":
            ligne.update(type="photo", signature="oui" if _cle(e, "isSignature") else "")
        elif t == "Audio":
            ligne["type"] = "audio"
        elif t == "Area":
            ligne.update(type="geographie",
                         geometrie=GEOMETRIES.get(_enum(_cle(prop, "geometryType", defaut=""), GEOMETRIES_N), ""),
                         mode_saisie=MODES.get(_enum(_cle(prop, "geometryInputMode", defaut=""), MODES_N), ""),
                         chevauchement="oui" if _cle(prop, "geometryOverlapDetection") else "")
        elif t in ("SingleOption", "MultyOption", "YesNo"):
            self._choix(e, t, ligne, reponses, prop)
        else:
            ligne["type"] = "texte"
            self.rapport.revoir(f"{ligne['variable']} : type « {t} » inconnu, importé en texte")
        return ligne

    def _choix(self, e, t, ligne, reponses, prop):
        if t == "SingleOption":
            ligne["type"] = "choix_unique"
            ligne["cascade_de"] = self._var(_cle(e, "cascadeFromQuestionId"))
        else:
            ligne["type"] = "oui_non" if _cle(e, "yesNoView") or t == "YesNo" else "choix_multiple"
            ligne["ordonne"] = "oui" if _cle(e, "areAnswersOrdered") else ""
            if _cle(e, "maxAllowedAnswers"):
                ligne["max_reponses"] = _valeur(_cle(e, "maxAllowedAnswers"))
        ligne["combobox"] = "oui" if _cle(e, "isFilteredCombobox") and not ligne.get("cascade_de") else ""
        if t == "SingleOption" and _cle(e, "showAsList"):
            seuil = _cle(e, "showAsListThreshold")
            ligne["afficher_en_liste"] = _valeur(seuil) if seuil else "oui"
        liee = _cle(e, "linkedToRosterId", "linkedToQuestionId")
        if liee:
            ligne["liee_a"] = self._var(liee)
            ligne["filtre"] = _cle(e, "linkedFilterExpression", defaut="") or ""
            return
        ligne["filtre"] = _cle(prop, "optionsFilterExpression", defaut="") or ""
        cat = _cle(e, "categoriesId")
        if cat:
            ligne["categories"] = self.noms_listes.get(_n(cat), "") or f"liste_{_n(cat)[:8]}"
            self.noms_listes.setdefault(_n(cat), ligne["categories"])
            ligne["_liste_id"] = _n(cat)
            return
        complet = self.options_par_variable.get(ligne["variable"])
        if complet and len(complet) > len(reponses):          # le document ne contenait qu'une partie des réponses
            reponses = [(_valeur(o.get("value")), o.get("title", ""),
                         _valeur(o["parentValue"]) if o.get("parentValue") is not None else "", "") for o in complet]
        illustrees = any(img for *_, img in reponses)
        cascade = bool(ligne.get("cascade_de"))
        texte = "\n".join(f"{v}={l}" + (f"|{p}" if cascade and p else "") for v, l, p, _ in reponses)
        if len(texte) > 30000 or illustrees:      # trop long pour une cellule, ou réponses illustrées
            nom = ("l_" + ligne["variable"])[:25]
            for v, l, p, img in reponses:
                self.categories.append({"categorie": nom, "valeur": v, "libelle": l, "parent": p if cascade else "",
                                        "image": img})
            ligne["categories"] = nom
            raison = "réponses illustrées par des images" if illustrees else "trop pour une cellule Excel"
            self.rapport.hypothese(f"{ligne['variable']} : {len(reponses)} réponses ({raison}) ; "
                                   f"placées dans la liste « {nom} » de la feuille categories")
        else:
            ligne["modalites"] = texte

    def _listes_reutilisables(self):
        """Listes de catégories réutilisables : contenu lu par GraphQL sur une question qui les utilise."""
        faites = set()
        for ligne in self.lignes:
            lid = ligne.pop("_liste_id", None)
            if not lid or lid in faites:
                continue
            faites.add(lid)
            options = self.options_par_variable.get(ligne.get("variable", ""))
            if not options:
                self.rapport.completer(f"liste de catégories « {ligne['categories']} » : contenu non disponible, "
                                       "à compléter dans la feuille categories")
                continue
            for o in options:
                self.categories.append({"categorie": ligne["categories"], "valeur": _valeur(o.get("value")),
                                        "libelle": o.get("title", ""),
                                        "parent": _valeur(o["parentValue"]) if o.get("parentValue") is not None else ""})

    # ------------------------------------------------------------ traductions
    def _traductions(self, traductions):
        """Textes des questions et des réponses dans chaque langue (GraphQL, paramètre language)."""
        langues, lignes = [], {}
        originaux = {l["variable"]: l for l in self.lignes if l.get("variable")}
        for nom, _ in traductions:
            if not nom:
                continue
            try:
                elements = self.c.elements(self.qid, self.version, langue=nom)
            except ErreurHeadquarters as e:
                self.rapport.revoir(f"traduction « {nom} » : non lue ({e})")
                self._avancer()
                continue
            langues.append(nom)
            for it in elements:
                v = it.get("variable")
                if not v or v not in originaux:
                    continue
                orig = originaux[v]
                if it.get("title") and it["title"] != orig.get("texte"):
                    cle = (v, "texte")
                    lignes.setdefault(cle, {"variable": v, "element": "texte", "original": orig.get("texte", "")})[nom] = it["title"]
                if orig.get("modalites") or orig.get("valeurs_speciales"):
                    genre = "modalite" if orig.get("modalites") else "valeur_speciale"
                    for o in it.get("options") or []:
                        cle = (v, f"{genre}:{_valeur(o.get('value'))}")
                        if genre_ok(cle):
                            lignes.setdefault(cle, {"variable": v, "element": cle[1], "original": ""})[nom] = o.get("title", "")
            self._avancer()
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


# ====================================================================== compléments
def _cle_alignement(r):
    t = r["type"]
    if t in ("couverture", "section", "sous_section", "fin", "texte_statique"):
        return t
    return "v:" + str(r.get("variable", "")).lower()


def _aligner(lignes_a, lignes_b):
    """Paires (a, b) de lignes qui se correspondent dans deux lectures du même questionnaire."""
    ka, kb = [_cle_alignement(r) for r in lignes_a], [_cle_alignement(r) for r in lignes_b]
    paires = []
    for bloc in SequenceMatcher(None, ka, kb, autojunk=False).get_matching_blocks():
        paires.extend((lignes_a[bloc.a + k], lignes_b[bloc.b + k]) for k in range(bloc.size))
    return paires


def _messages(texte):
    return [re.sub(r"^\s*avertissement\s*:\s*", "", m).strip() for m in str(texte or "").split("\n")]


def _traductions_pdf(lignes_hq, lignes_pdf, titre_pdf, langue, existantes):
    """Lignes de traduction tirées du PDF d'une langue, alignées sur le questionnaire récupéré."""
    from .outils import lire_modalites
    ajout, sans_cle = 0, 0

    def poser(var, element, original, texte):
        nonlocal ajout
        texte = (texte or "").strip()
        if not texte or texte == (original or "").strip():
            return
        ligne = existantes.setdefault((var, element), {"variable": var, "element": element, "original": original or ""})
        if not ligne.get(langue):
            ligne[langue] = texte
            ajout += 1
    if titre_pdf:
        poser("", "titre", "", titre_pdf)
    for h, t in _aligner(lignes_hq, lignes_pdf):
        if h["type"] in ("couverture", "fin"):
            continue
        var = h.get("variable", "")
        if not var:
            sans_cle += 1
            continue
        poser(var, "texte", h.get("texte", ""), t.get("texte", ""))
        if h.get("instruction"):
            poser(var, "instruction", h["instruction"], t.get("instruction", ""))
        if h.get("message_validation") and t.get("message_validation"):
            for k, (mh, mt) in enumerate(zip(_messages(h["message_validation"]), _messages(t["message_validation"])), 1):
                poser(var, f"validation:{k}", mh, mt)
        if h.get("liste_fixe") and t.get("liste_fixe"):
            try:
                fh = {str(v): l for v, l, *_ in lire_modalites(h["liste_fixe"], "x")}
                ft = {str(v): l for v, l, *_ in lire_modalites(t["liste_fixe"], "x")}
            except Exception:  # noqa: BLE001
                fh = ft = {}
            for code, libelle in ft.items():
                if code in fh:
                    poser(var, f"liste_fixe:{code}", fh[code], libelle)
    return ajout, sans_cle


class Completion:
    """Complète un questionnaire récupéré de Headquarters : tables, images, traductions."""

    def __init__(self, imp, projet, client, designer=None, progression=None):
        self.imp, self.projet, self.client, self.designer = imp, projet, client, designer
        self.rapport = imp.rapport
        self.progression = progression or (lambda k, n: None)
        self.fait = set()
        self.sources = {}

    def executer(self):
        if self.designer and all(self.designer):
            self._designer()
        manque_trad = "traductions" not in self.fait and self.imp.traductions_doc
        manque_img = "images" not in self.fait and any(l.get("image") for l in self.projet.questions)
        if manque_trad or manque_img:
            self._site(manque_trad, manque_img)
        self._bilan()

    # ------------------------------------------------------------ Designer
    def _designer(self):
        from .designer import ClientDesigner
        from .designer_import import ImportDesigner
        url, login, mdp = self.designer
        try:
            c = ClientDesigner(url, login, mdp)
            c.infos(self.imp.qid)
        except Exception as e:  # noqa: BLE001 - questionnaire absent ou non partagé : pas de complément
            self.rapport.revoir(f"complément depuis le Designer impossible : questionnaire introuvable ou non "
                                f"partagé avec le compte {login} ({str(e)[:120]})")
            return
        try:
            pd, _ = ImportDesigner(c, self.imp.qid, self.imp.dossier).executer()
        except Exception as e:  # noqa: BLE001
            self.rapport.revoir(f"complément depuis le Designer interrompu ({str(e)[:160]})")
            return
        identique = ([_cle_alignement(r) for r in pd.questions] ==
                     [_cle_alignement(r) for r in self.projet.questions])
        if not identique:
            self.rapport.hypothese("la version actuelle du Designer diffère de la version déployée sur Headquarters : "
                                   "tables, images et traductions viennent du Designer, vérifiez qu'elles "
                                   "correspondent toujours")
        if pd.tables:
            self.projet.tables = pd.tables
            self.fait.add("tables")
        if pd.images:
            self.projet.images = pd.images
            self.fait.add("images")
            images = {(c_["categorie"], str(c_["valeur"])): c_.get("image") for c_ in pd.categories if c_.get("image")}
            for c_ in self.projet.categories:
                if (c_["categorie"], str(c_["valeur"])) in images:
                    c_["image"] = images[(c_["categorie"], str(c_["valeur"]))]
        if pd.traductions.get("langues"):
            connus = ({l.get("variable") for l in self.projet.questions} | {c_["categorie"] for c_ in self.projet.categories}
                      | {r_["nom"] for r_ in self.projet.regles} | {""})
            gardees = [l for l in pd.traductions["lignes"] if l.get("variable", "") in connus]
            if len(gardees) < len(pd.traductions["lignes"]):
                self.rapport.revoir(f"{len(pd.traductions['lignes']) - len(gardees)} texte(s) traduit(s) du Designer "
                                    "sans correspondance dans la version de Headquarters : non repris")
            self.projet.traductions = {"langues": pd.traductions["langues"], "lignes": gardees}
            self.fait.add("traductions")
        for k in ("tables", "images", "traductions"):
            if k in self.fait:
                self.sources[k] = "le Designer"

    # ------------------------------------------------------------ site de Headquarters (PDF)
    def _site(self, traductions, images):
        site = SiteHeadquarters(self.client.url, *self.client.session.auth, espace=self.client.espace)
        raison = site.connecter()
        if raison:
            self.rapport.revoir(f"compléments depuis le site de Headquarters impossibles : {raison}")
            return
        if images:
            self._images_pdf(site)
        if traductions:
            self._traductions_pdf(site)

    def _images_pdf(self, site):
        contenu = site.pdf(self.imp.qid, self.imp.version)
        if not contenu:
            self.rapport.revoir("PDF du questionnaire non disponible sur Headquarters : images non récupérées")
            return
        statiques = [l for l in self.projet.questions if l.get("type") == "texte_statique" and l.get("image")]
        trouvees = _images_pdf(contenu)
        if len(trouvees) != len(statiques):
            self.rapport.revoir(f"images : {len(trouvees)} trouvée(s) dans le PDF pour {len(statiques)} texte(s) "
                                "statique(s) illustré(s) ; correspondance incertaine, images non reprises")
            return
        dossier = Path(self.imp.dossier or ".") / "images"
        dossier.mkdir(parents=True, exist_ok=True)
        deja = {i["nom"] for i in self.projet.images}
        for ligne, (octets, ext) in zip(statiques, trouvees):
            nom = ligne["image"]
            if nom in deja:
                continue
            fichier = dossier / f"{nom}{ext}"
            fichier.write_bytes(octets)
            self.projet.images.append({"nom": nom, "fichier": f"images/{fichier.name}" if self.imp.dossier
                                       else str(fichier)})
            deja.add(nom)
        self.fait.add("images")
        self.sources["images"] = "le PDF conservé par Headquarters (vignettes, qualité réduite)"

    def _traductions_pdf(self, site):
        from .pdf import importer_pdf
        existantes = {(l["variable"], l["element"]): l for l in self.projet.traductions.get("lignes", [])}
        langues = list(self.projet.traductions.get("langues", []))
        lues = []
        for nom, tid in self.imp.traductions_doc:
            contenu = site.pdf(self.imp.qid, self.imp.version, tid)
            if not contenu:
                self.rapport.revoir(f"traduction « {nom} » : PDF non disponible sur Headquarters")
                continue
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
                f.write(contenu)
                chemin = f.name
            try:
                pp, rp = importer_pdf(chemin)
            except Exception as e:  # noqa: BLE001
                self.rapport.revoir(f"traduction « {nom} » : PDF illisible ({str(e)[:120]})")
                continue
            finally:
                Path(chemin).unlink(missing_ok=True)
            _traductions_pdf(self.projet.questions, pp.questions, rp.titre, nom, existantes)
            if nom not in langues:
                langues.append(nom)
            lues.append(nom)
        if lues:
            self.projet.traductions = {"langues": langues, "lignes": list(existantes.values())}
            self.fait.add("traductions")
            self.sources["traductions"] = "les PDF traduits conservés par Headquarters"
            self.rapport.revoir("traductions lues dans les PDF : les titres des sections et sous-sections y sont en "
                                "majuscules, et les textes longs peuvent contenir des coupures de mots à relire")

    # ------------------------------------------------------------ bilan
    def _bilan(self):
        for k, source in self.sources.items():
            self.rapport.hypothese(f"{k} complété(e)s depuis {source}")
        if "tables" not in self.fait and self.imp.noms_tables:
            self.rapport.completer(f"tables de correspondance ({', '.join(self.imp.noms_tables)}) : contenu non "
                                   "disponible (ni Headquarters ni le Designer). Recréez les feuilles table_<nom> "
                                   "avant d'envoyer, sinon les expressions qui les utilisent seront refusées.")
        connues = {i["nom"] for i in self.projet.images}
        retirees = set()
        for l in self.projet.questions + self.projet.categories:      # renvois vers des images non récupérées
            if l.get("image") and l["image"] not in connues:
                retirees.add(l.pop("image"))
        if retirees:
            self.rapport.completer(f"images ({', '.join(sorted(retirees))}) : fichiers non disponibles ; les renvois "
                                   "ont été retirés. Ajoutez-les dans la feuille images si besoin.")
        if "traductions" not in self.fait and self.imp.traductions_doc:
            self.rapport.completer("traductions : seuls les textes des questions et des réponses ont pu être lus ; "
                                   "titres des sections, instructions, messages de validation et textes statiques "
                                   "restent à traduire (connectez-vous avec un compte administrateur pour les "
                                   "récupérer aussi).")


def importer_headquarters(client, qid, version=None, dossier=None, progression=None, designer=None):
    """-> (Projet, RapportImport). version None : la plus récente importée sur Headquarters.
    designer : (url, identifiant, mot de passe) du Designer, pour compléter tables, images et traductions."""
    qid = qid.replace("-", "").lower()
    if version is None:
        versions = client.versions(qid)
        if not versions:
            raise ErreurHeadquarters("questionnaire introuvable dans cet espace de travail de Headquarters")
        version = versions[0]
    imp = ImportHeadquarters(client, qid, version, dossier, progression)
    projet, rapport = imp.executer()
    Completion(imp, projet, client, designer, progression).executer()
    for ligne in projet.questions:
        for k in [k for k, v in ligne.items() if v in ("", None)]:
            del ligne[k]
    return projet, rapport
