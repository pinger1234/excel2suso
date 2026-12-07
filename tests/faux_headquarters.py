"""Faux serveur Headquarters pour les tests (aucun lien avec le vrai service) : sert, à partir de l'exemple de l'outil, un document de questionnaire
au format de Headquarters (Newtonsoft, "$type", PascalCase, énumérations en nombres), la liste des questionnaires
et l'API GraphQL questionnaireItems (avec langue)."""
import base64
import json
import re
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from excel2suso.moteur.exemple import projet_exemple  # noqa: E402
from excel2suso.moteur.outils import lire_modalites  # noqa: E402

QID = "1f2e3d4c5b6a79881726354a5b6c7d8e"
VERSION = 3
LOGIN, MDP = "api_user", "Secret123"
ADMIN, ADMIN_MDP = "admin", "AdminPass1"
PDFS = {}                      # None -> PDF d'origine ; id de traduction (sans tirets) -> PDF traduit
JETON = "jeton-anti-falsification"
ESPACE = "primary"
NS = uuid.UUID("12345678-1234-5678-1234-567812345678")
APPELS = []


def gid(cle):
    return str(uuid.uuid5(NS, cle))


T = {"q": "Main.Core.Entities.SubEntities.Question.{}, WB.Core.SharedKernels.Questionnaire"}
TYPES = {"choix_unique": (0, "SingleQuestion"), "choix_multiple": (3, "MultyOptionsQuestion"),
         "oui_non": (3, "MultyOptionsQuestion"), "entier": (4, "NumericQuestion"), "decimal": (4, "NumericQuestion"),
         "date": (5, "DateTimeQuestion"), "gps": (6, "GpsCoordinateQuestion"), "texte": (7, "TextQuestion"),
         "liste": (9, "TextListQuestion"), "code_barres": (10, "QRBarcodeQuestion"), "photo": (11, "MultimediaQuestion"),
         "geographie": (12, "AreaQuestion"), "audio": (13, "AudioQuestion")}


def _realiste(noeud):
    """Comme Headquarters : chaque entité a une liste Children (vide hors groupes) et un VariableName."""
    for e in noeud.get("Children", []):
        e.setdefault("Children", [])
        if "StaticText" in e.get("$type", ""):
            e.setdefault("VariableName", "")
        if e.get("$type", "").startswith("WB.Core.SharedKernels.QuestionnaireEntities.Variable"):
            e.setdefault("VariableName", e.get("Name", ""))
        _realiste(e)


def _meta(par):
    from excel2suso.moteur.constantes import METADONNEES, MODES_COLLECTE, TYPES_ETUDE
    m = {"$type": "QuestionnaireMetaInfo"}
    for cle, champ in METADONNEES.items():
        if par.get(cle):
            v = par[cle]
            if cle == "type_etude": v = TYPES_ETUDE.index(v) + 1
            elif cle == "mode_collecte": v = MODES_COLLECTE.index(v) + 1
            elif cle == "annee": v = int(v)
            m[champ[0].upper() + champ[1:]] = v
    return m


def construire(p=None, langues_doc=None):
    p = p or projet_exemple()
    cats = {}
    for c in p.categories:
        cats.setdefault(c["categorie"], []).append(c)
    noms_cat = {nom: gid("cat:" + nom) for nom in cats}
    ids = {r["variable"]: gid("e:" + r["variable"]) for r in p.questions if r.get("variable")}
    racine = {"$type": "Main.Core.Documents.QuestionnaireDocument, WB.Core.SharedKernels.Questionnaire",
              "PublicKey": gid("doc"), "Title": "Enquête ménages (HQ)", "VariableName": "menages_hq",
              "CoverPageSectionId": "c46ee895-0e6e-4063-8136-31e6bfa7c3f8", "Children": [],
              "Macros": {"$type": "System.Collections.Generic.Dictionary`2[[System.Guid],[Macro]], mscorlib"},
              "LookupTables": {"$type": "System.Collections.Generic.Dictionary`2[[System.Guid],[LookupTable]], mscorlib"},
              "Attachments": [], "Translations": [], "Categories": [], "CriticalRules": [],
              "HideIfDisabled": (p.parametres or {}).get("masquer_si_desactive") == "oui",
              "DefaultLanguageName": (p.parametres or {}).get("langue_par_defaut"),
              "Metadata": _meta(p.parametres or {})}
    for m in p.macros:
        racine["Macros"][gid("m:" + m["nom"])] = {"$type": "Macro", "Name": m["nom"], "Content": m.get("contenu", ""),
                                                    "Description": m.get("description", "")}
    for nom in p.tables:
        racine["LookupTables"][gid("t:" + nom)] = {"$type": "LookupTable", "TableName": nom, "FileName": nom + ".tab"}
    racine["Attachments"] = [{"$type": "Attachment", "AttachmentId": gid("a:" + i["nom"]), "Name": i["nom"],
                              "ContentId": "x"} for i in p.images]
    racine["Translations"] = [{"$type": "Translation", "Id": gid("tr:" + l), "Name": l}
                              for l in (langues_doc if langues_doc is not None else p.traductions["langues"])]
    racine["Categories"] = [{"$type": "Categories", "Id": noms_cat[n], "Name": n} for n in cats]
    racine["CriticalRules"] = [{"$type": "CriticalRule", "Id": gid("r:" + r["nom"]), "Message": r.get("message", ""),
                                "Expression": r.get("expression", ""), "Description": r.get("description", "")}
                               for r in p.regles]
    pile, options_graphql = [racine], {}
    for r in p.questions:
        t = r["type"]
        if t == "couverture":
            sec = {"$type": "Main.Core.Entities.SubEntities.Group, WB.Core.SharedKernels.Questionnaire",
                   "PublicKey": "c46ee895-0e6e-4063-8136-31e6bfa7c3f8", "Title": "Cover", "Children": []}
            racine["Children"].append(sec)
            pile = [racine, sec]
            continue
        if t == "section":
            sec = {"$type": "Main.Core.Entities.SubEntities.Group, WB.Core.SharedKernels.Questionnaire",
                   "PublicKey": ids.get(r["variable"]) or gid("s:" + r["texte"]), "Title": r.get("texte", ""),
                   "VariableName": r.get("variable", ""), "ConditionExpression": r.get("condition", ""),
                   "IsRoster": False, "DisplayMode": 0, "Children": [], "HideIfDisabled": r.get("masquer_si_desactive") == "oui"}
            racine["Children"].append(sec)
            pile = [racine, sec]
            continue
        if t == "fin":
            pile.pop()
            continue
        parent = pile[-1]["Children"]
        if t in ("sous_section", "roster"):
            g = {"$type": "Main.Core.Entities.SubEntities.Group, WB.Core.SharedKernels.Questionnaire",
                 "PublicKey": ids.get(r.get("variable")) or gid(f"g:{len(parent)}:{r.get('texte', '')}:{id(r)}"),
                 "Title": r.get("texte", ""), "VariableName": r.get("variable", ""),
                 "ConditionExpression": r.get("condition", ""), "IsRoster": t == "roster",
                 "HideIfDisabled": r.get("masquer_si_desactive") == "oui",
                 "DisplayMode": {"": 0, "sous_section": 0, "plat": 1, "tableau": 2, "matrice": 3}[r.get("affichage", "")], "Children": []}
            if t == "roster":
                if r.get("liste_fixe"):
                    g["RosterSizeSource"] = 1
                    g["FixedRosterTitles"] = [{"$type": "FixedRosterTitle", "Value": float(v), "Title": l}
                                              for v, l, *_ in lire_modalites(r["liste_fixe"], "x")]
                else:
                    g["RosterSizeSource"] = 0
                    g["RosterSizeQuestionId"] = ids[r["taille_roster"]]
                    if r.get("titre_roster"):
                        g["RosterTitleQuestionId"] = ids[r["titre_roster"]]
            parent.append(g)
            pile.append(g)
            continue
        conds = [{"$type": "ValidationCondition", "Expression": e,
                  "Message": m.replace("avertissement:", "").strip(), "Severity": 1 if m.startswith("avertissement") else 0}
                 for e, m in zip((r.get("validation") or "").split("\n"), (r.get("message_validation") or "").split("\n"))
                 if e.strip()]
        if t == "texte_statique":
            parent.append({"$type": "Main.Core.Entities.SubEntities.StaticText, WB.Core.SharedKernels.Questionnaire",
                           "PublicKey": gid("st:" + str(len(parent)) + r.get("variable", "") + r["texte"]), "Text": r["texte"],
                           "AttachmentName": r.get("image", ""), "ConditionExpression": r.get("condition", ""),
                           "HideIfDisabled": r.get("masquer_si_desactive") == "oui",
                           "ValidationConditions": conds})
            continue
        if t == "variable":
            parent.append({"$type": "WB.Core.SharedKernels.QuestionnaireEntities.Variable, WB.Core.SharedKernels.Questionnaire",
                           "PublicKey": ids[r["variable"]], "Name": r["variable"], "Expression": r["expression"],
                           "Label": r.get("etiquette", ""), "DoNotExport": r.get("exporter") == "non",
                           "Type": {"entier": 1, "decimal": 2, "booleen": 3, "date": 4, "texte": 5}[r.get("type_variable", "booleen")]})
            continue
        code, classe = TYPES[t]
        q = {"$type": T["q"].format(classe), "PublicKey": ids[r["variable"]], "QuestionType": code,
             "QuestionText": r.get("texte", ""), "StataExportCaption": r["variable"],
             "VariableLabel": r.get("etiquette"), "ConditionExpression": r.get("condition", ""),
             "Instructions": r.get("instruction"), "ValidationConditions": conds,
             "QuestionScope": {"": 0, "enqueteur": 0, "superviseur": 1, "cachee": 3, "identification": 0}[r.get("portee", "")],
             "Featured": r.get("portee") == "identification" or len(pile) == 2 and pile[-1]["Title"] == "Cover",
             "Answers": [], "Properties": {"$type": "QuestionProperties", "IsCritical": r.get("critique") == "oui",
                                           "OptionsFilterExpression": r.get("filtre") if not r.get("liee_a") else None}}
        if t in ("choix_unique", "choix_multiple", "oui_non"):
            if r.get("categories"):
                q["CategoriesId"] = noms_cat[r["categories"]]
                opts = cats[r["categories"]]
                options_graphql[r["variable"]] = [{"value": int(o["valeur"]), "title": o["libelle"],
                                                   "parentValue": int(o["parent"]) if o.get("parent") else None} for o in opts]
            elif r.get("modalites"):
                mods = lire_modalites(r["modalites"], "x", avec_parent=True)
                q["Answers"] = [{"$type": "Answer", "AnswerText": l, "AnswerValue": str(v),
                                 **({"ParentValue": str(par)} if par not in (None, "") else {})} for v, l, par in mods]
                options_graphql[r["variable"]] = [{"value": int(v), "title": l,
                                                   "parentValue": int(par) if par not in (None, "") else None} for v, l, par in mods]
            if r.get("cascade_de"):
                q["CascadeFromQuestionId"] = ids[r["cascade_de"]]
            if r.get("liee_a"):
                q["LinkedToRosterId" if r["liee_a"] in ids and any(x.get("variable") == r["liee_a"] and x["type"] == "roster" for x in p.questions) else "LinkedToQuestionId"] = ids[r["liee_a"]]
                q["LinkedFilterExpression"] = r.get("filtre")
            q["IsFilteredCombobox"] = r.get("combobox") == "oui"
            if t != "choix_unique":
                q["YesNoView"] = t == "oui_non"
                q["AreAnswersOrdered"] = r.get("ordonne") == "oui"
                if r.get("max_reponses"):
                    q["MaxAllowedAnswers"] = int(r["max_reponses"])
        if t in ("entier", "decimal"):
            q["IsInteger"] = t == "entier"
            if r.get("decimales"):
                q["CountOfDecimalPlaces"] = int(r["decimales"])
            q["UseFormatting"] = r.get("separateur_milliers") == "oui"
            q["IsNonNegative"] = r.get("non_negatif") == "oui"
            if r.get("valeurs_speciales"):
                mods = lire_modalites(r["valeurs_speciales"], "x")
                q["Answers"] = [{"$type": "Answer", "AnswerText": l, "AnswerValue": str(v)} for v, l, *_ in mods]
                options_graphql[r["variable"]] = [{"value": int(v), "title": l, "parentValue": None} for v, l, *_ in mods]
        if t == "texte" and r.get("masque"):
            q["Mask"] = r["masque"]
        if t == "liste" and r.get("max_reponses"):
            q["MaxAnswerCount"] = int(r["max_reponses"])
        if t == "photo":
            q["IsSignature"] = r.get("signature") == "oui"
        if t == "date":
            q["IsTimestamp"] = r.get("heure_actuelle") == "oui"
        if t == "geographie":
            q["Properties"].update(GeometryType={"polygone": 0, "ligne": 1, "point": 2, "multipoint": 3}.get(r.get("geometrie", ""), 0),
                                   GeometryInputMode={"manuel": 0, "automatique": 1, "semi_automatique": 2}.get(r.get("mode_saisie", ""), 0),
                                   GeometryOverlapDetection=r.get("chevauchement") == "oui")
        q["Children"] = []
        q["VariableName"] = r["variable"]
        q["HideIfDisabled"] = r.get("masquer_si_desactive") == "oui"
        q["Properties"]["HideInstructions"] = r.get("masquer_instructions") == "oui"
        if r.get("afficher_en_liste"):
            q["ShowAsList"] = True
            q["ShowAsListThreshold"] = int(r["afficher_en_liste"]) if r["afficher_en_liste"].isdigit() else None
        parent.append(q)
    _realiste(racine)
    traduit = {}
    for l in p.traductions["lignes"]:
        for langue in p.traductions["langues"]:
            if l.get(langue):
                traduit.setdefault(langue, {})[(l["variable"], l["element"])] = l[langue]
    return p, racine, options_graphql, traduit


PROJET, DOCUMENT, OPTIONS, TRADUIT = construire()


def configurer(projet=None, langues_doc=None, pdfs=None):
    """Remplace le questionnaire servi (et les PDF du site)."""
    global PROJET, DOCUMENT, OPTIONS, TRADUIT
    PROJET, DOCUMENT, OPTIONS, TRADUIT = construire(projet, langues_doc)
    PDFS.clear()
    PDFS.update(pdfs or {})


def items(langue=None):
    tr = TRADUIT.get(langue, {}) if langue else {}
    sortie = []
    for r in PROJET.questions:
        if r["type"] in ("couverture", "section", "sous_section", "roster", "fin", "texte_statique"):
            continue
        v = r["variable"]
        opts = [dict(o, title=tr.get((v, f"modalite:{o['value']}"), tr.get((v, f"valeur_speciale:{o['value']}"), o["title"])))
                for o in OPTIONS.get(v, [])]
        sortie.append({"variable": v, "title": tr.get((v, "texte"), r.get("texte")), "label": r.get("etiquette"),
                       "options": opts})
    return sortie


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _auth(self):
        attendus = {"Basic " + base64.b64encode(f"{u}:{m}".encode()).decode() for u, m in ((LOGIN, MDP), (ADMIN, ADMIN_MDP))}
        if self.headers.get("Authorization") not in attendus:
            self.send_response(401)
            self.end_headers()
            return False
        return True

    def _json(self, d, code=200):
        b = json.dumps(d).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _page(self, html, code=200, entetes=()):
        b = html.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html")
        for k, v in entetes:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        APPELS.append(("GET", self.path))
        if self.path.startswith("/Account/LogOn"):
            return self._page(f'<form><input name="__RequestVerificationToken" type="hidden" value="{JETON}" /></form>',
                              entetes=[("Set-Cookie", "af=1; Path=/")])
        m = re.match(rf"/{ESPACE}/Questionnaires/Pdf/([0-9a-f]+)(?:\$|%24)(\d+)(?:\?translation=([0-9a-f-]+))?$", self.path)
        if m:
            if "auth=admin" not in (self.headers.get("Cookie") or ""):
                return self._page("connexion", 302, [("Location", "/Account/LogOn")])
            cle = m.group(3).replace("-", "") if m.group(3) else None
            if m.group(1) != QID or int(m.group(2)) != VERSION or cle not in PDFS:
                return self._page("introuvable", 404)
            b = open(PDFS[cle], "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if not self._auth():
            return
        m = re.match(rf"/{ESPACE}/api/v1/questionnaires(\?.*)?$", self.path)
        if m:
            return self._json({"Questionnaires": [
                {"QuestionnaireIdentity": f"{QID}${VERSION}", "QuestionnaireId": str(uuid.UUID(QID)), "Version": VERSION,
                 "Title": DOCUMENT["Title"], "Variable": "menages_hq", "LastEntryDate": "2026-11-20T10:00:00"},
                {"QuestionnaireIdentity": f"{QID}$1", "QuestionnaireId": str(uuid.UUID(QID)), "Version": 1,
                 "Title": DOCUMENT["Title"], "Variable": "menages_hq", "LastEntryDate": "2026-05-01T10:00:00"}],
                "TotalCount": 2, "Limit": 40, "Offset": 1})
        m = re.match(rf"/{ESPACE}/api/v1/questionnaires/([0-9a-f-]+)/(\d+)/document$", self.path)
        if m and m.group(1).replace("-", "") == QID and int(m.group(2)) == VERSION:
            b = json.dumps(DOCUMENT, indent=2).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b)
            return
        self._json({"message": "introuvable"}, 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        brut = self.rfile.read(n)
        if self.path.startswith("/Account/LogOn"):
            from urllib.parse import parse_qs
            f = {k: v[0] for k, v in parse_qs(brut.decode()).items()}
            APPELS.append(("POST", self.path, f.get("UserName")))
            if f.get("__RequestVerificationToken") == JETON and (f.get("UserName"), f.get("Password")) == (ADMIN, ADMIN_MDP):
                return self._page("", 302, [("Location", "/"), ("Set-Cookie", "auth=admin; Path=/")])
            return self._page("<div>Les utilisateurs API ne peuvent pas se connecter</div>")
        corps = json.loads(brut or b"{}")
        APPELS.append(("POST", self.path, corps.get("query", "")))
        if not self._auth():
            return
        if self.path != "/graphql":
            return self._json({}, 404)
        q = corps.get("query", "")
        langue = re.search(r'language:\s*"([^"]*)"', q)
        if f'workspace: "{ESPACE}"' not in q or str(uuid.UUID(QID)) not in q:
            return self._json({"errors": [{"message": "questionnaire inconnu"}]})
        return self._json({"data": {"questionnaireItems": items(langue.group(1) if langue else None)}})


def start(port):
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
