"""Faux Designer pour les tests (aucun lien avec le vrai service). Faux Designer complet : garde le paramétrage de chaque entité et répond aux lectures de l'éditeur
(chapter, Edit*, ExportOptions, ExportLookupTable, attachments) et à la compilation (verify)."""
import base64, json, re, uuid, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
S = {"qs": {}, "infos_incompletes": 0}   # infos_incompletes : nombre de lectures qui omettent la dernière section
CSRF_STRICT = True   # comme le vrai Designer : cookie SameSite=Strict + en-tête X-CSRF-TOKEN
PARE_FEU = set()     # envois de fichiers (attachment, categories…) arrêtés par un pare-feu (WAF) devant le Designer
ENVOIS = []          # requêtes d'envoi de fichier reçues : {"chemin", "entetes", "corps"}
PAGE_PARE_FEU = """<!doctype html> <html lang="en"> <head> <meta charset="utf-8" /> <title>Request Blocked by WAF</title>
<style> :root { --bg: #f6f8fb; --danger: #d32f2f; } * { box-sizing: border-box } </style></head>
<body><div class="card"><h1>Request blocked</h1><p>Your request was blocked by the web application firewall.</p>
<p>Request ID: 7f3a9c2e-51d4-4b8e-9a10-6c2f0e8b4d21</p></div></body></html>"""
def newq(qid):
    cover, ch = str(uuid.uuid4()), str(uuid.uuid4())
    S["qs"][qid] = {"cover": cover, "chapters": [cover, ch],
                    "ent": {cover: ("group", None), ch: ("group", None)},
                    "macros": {}, "tables": {}, "trans": {}, "cats": {}, "log": [], "att": {}, "rules": {}, "catdata": {}, "transdata": {},
                    "detail": {}, "titres": {cover: "Cover", ch: "New Section"}, "macrodata": {}, "tabledata": {}, "attdata": {},
                    "ruledata": {}, "combo": {}}
def children(q, gid): return [e for e, (k, p) in q["ent"].items() if p == gid]
def delete(q, gid):
    for c in children(q, gid): delete(q, c)
    q["ent"].pop(gid, None)
    if gid in q["chapters"]: q["chapters"].remove(gid)
def multipart(body, ctype):
    b = re.search(r"boundary=(.+)", ctype).group(1).encode()
    out = {}
    for part in body.split(b"--" + b)[1:-1]:
        head, _, data = part.partition(b"\r\n\r\n")
        name = re.search(rb'name="([^"]+)"', head).group(1).decode()
        out[name] = data[:-2]
    return out
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def auth(self): return self.headers.get("Authorization", "") == "Basic " + base64.b64encode(b"moi:secret").decode()
    def send(self, code, body="", ctype="text/html", headers=None):
        self.send_response(code)
        for k, v in (headers or {}).items(): self.send_header(k, v)
        self.send_header("Content-Type", ctype); self.end_headers(); self.wfile.write(body.encode())
    def err(self, msg): return self.send(406, json.dumps({"error": msg}), "application/json")
    def do_GET(self):
        if self.path.startswith("/Identity/Account/Login"): return self.send(200, '<form><input name="__RequestVerificationToken" value="L" /></form>')
        if not self.auth(): return self.send(302, headers={"Location": "/Identity/Account/Login"})
        u = urlparse(self.path)
        if u.path == "/questionnaire/my": return self.send(200, "ok", headers={"Set-Cookie": "CSRF-TOKEN-D=abc; Path=/; SameSite=Strict"})
        if u.path == "/questionnaire/create": return self.send(200, '<input name="__RequestVerificationToken" value="TOK" />')
        if u.path.startswith("/q/details/"): return self.send(200, "details")
        if u.path == "/api/hq/v3/questionnaires":   # liste utilisée par Headquarters (recherche par « filter »)
            a = parse_qs(u.query); f = (a.get("filter", [""])[0] or "").lower()
            items = [{"Id": str(uuid.UUID(k)), "Title": q.get("title", "Questionnaire"), "LastModifiedDate": "2026-12-20T10:00:00",
                      "OwnerName": "moi"} for k, q in S["qs"].items() if f in q.get("title", "Questionnaire").lower()]
            taille = int(a.get("pageSize", ["128"])[0]); page = int(a.get("pageIndex", ["1"])[0])
            return self.send(200, json.dumps({"Items": items[(page - 1) * taille:page * taille], "TotalCount": len(items)}), "application/json")
        m = re.match(r"/api/questionnaire/get/([\w-]+)", u.path)
        if m:
            q = S["qs"].get(m.group(1).replace("-", ""))
            if not q: return self.send(404)
            def count(g):
                n = 0
                for c in children(q, g): n += 1 + count(c)
                return n
            chs = [{"itemId": c, "title": q["titres"].get(c, ""), "isCover": c == q["cover"], "questionsCount": count(c), "groupsCount": 0, "rostersCount": 0} for c in q["chapters"]]
            if S["infos_incompletes"] > 0 and len(chs) > 2:   # lecture incomplète simulée
                S["infos_incompletes"] -= 1; chs = chs[:-1]
            return self.send(200, json.dumps({"chapters": chs,
                "title": q.get("title", "Questionnaire"), "variable": q.get("reglages", {}).get("variable", "questionnaire"),
                "isPublic": q.get("reglages", {}).get("isPublic", False),
                "hideIfDisabled": q.get("reglages", {}).get("hideIfDisabled", False),
                "defaultLanguageName": q.get("reglages", {}).get("defaultLanguageName"),
                "metadata": q.get("metadata", {}),
                "macros": [{"itemId": k, "name": v, "content": q["macrodata"].get(k, {}).get("content"), "description": q["macrodata"].get(k, {}).get("description")} for k, v in q["macros"].items()],
                "lookupTables": [{"itemId": k, "name": v, "fileName": (v or "") + ".txt"} for k, v in q["tables"].items()],
                "translations": [{"translationId": k, "name": v} for k, v in q["trans"].items()], "categories": [{"categoriesId": k, "name": v} for k, v in q["cats"].items()],
                "attachments": [{"attachmentId": k, "name": v} for k, v in q["att"].items()],
                "criticalityConditions": [{"id": k, "message": v, "expression": q["ruledata"].get(k, {}).get("expression"), "description": q["ruledata"].get(k, {}).get("description")} for k, v in q["rules"].items()]}), "application/json")
        m = re.match(r"/translations/([\w-]+)/(template|xlsx/([\w-]+))", u.path)
        if m:
            import io, openpyxl
            q = S["qs"][m.group(1).replace("-", "")]
            if m.group(3):
                data = q["transdata"].get(m.group(3))
                if data is None: return self.send(404)
                self.send_response(200); self.send_header("Content-Type", "application/octet-stream"); self.end_headers(); self.wfile.write(data); return
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Translations"
            ws.append(["Entity Id", "Variable", "Type", "Index", "Original text", "Translation"])
            for e, (k, par) in q["ent"].items():
                if k == "question": ws.append([str(uuid.UUID(e)), "v", "Title", None, "orig", None])
            for cid, name in q["cats"].items():
                w = wb.create_sheet("@@@_" + name[:27])
                w.append(["Entity Id", "Variable", "Type", "Index", "Original text", "Translation"])
                lines = q["catdata"][cid].splitlines()
                head = lines[0].split("\t")
                for l in lines[1:]:
                    vals = dict(zip(head, l.split("\t")))
                    idx = vals["value"] + ("$" + vals["parentvalue"] if vals.get("parentvalue") else "")
                    w.append([None, None, None, idx, vals["title"], None])
            buf = io.BytesIO(); wb.save(buf); data = buf.getvalue()
            self.send_response(200); self.send_header("Content-Type", "application/octet-stream"); self.end_headers(); self.wfile.write(data); return
        r = lectures(self, u)
        if r is not None: return r
        m = re.match(r"/api/questionnaire/chapter/([\w-]+)", u.path)
        if m:
            q = S["qs"][m.group(1).replace("-", "")]; cid = parse_qs(u.query)["chapterId"][0]
            items = []
            for c in children(q, cid):
                k = q["ent"][c][0]
                items.append({"group": {"itemId": c, "isRoster": False}, "question": {"itemId": c, "variable": "x", "type": 0},
                              "static": {"itemId": c, "text": "t"}, "variable": {"itemId": c, "variableData": {}}}[k])
            return self.send(200, json.dumps({"chapter": {"itemId": cid, "items": items}}), "application/json")
        self.send(404)
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not self.auth(): return self.send(401)
        if self.path == "/api/command" and CSRF_STRICT and (
                self.headers.get("X-CSRF-TOKEN") != "abc" or "CSRF-TOKEN-D=abc" not in (self.headers.get("Cookie") or "")):
            return self.send(400, "jeton anti-falsification absent")
        if self.path == "/questionnaire/create":
            qid = uuid.uuid4().hex; newq(qid)
            from urllib.parse import parse_qs as _pq
            S["qs"][qid]["title"] = _pq(body.decode()).get("Title", ["Questionnaire"])[0]
            return self.send(302, headers={"Location": "/q/details/" + qid})
        if self.path.startswith("/api/command/"):
            ENVOIS.append({"chemin": self.path, "entetes": dict(self.headers), "corps": body})
            if self.path.rsplit("/", 1)[1] in PARE_FEU:
                return self.send(403, PAGE_PARE_FEU)
            f = multipart(body, self.headers["Content-Type"]); cmd = json.loads(f["command"]); typ = self.path.rsplit("/", 1)[1]
            q = S["qs"][cmd["questionnaireId"].replace("-", "")]
            if typ == "categories":
                head = f["file"].decode().splitlines()[0].split("\t")
                if head[:2] != ["value", "title"]: return self.err("bad categories header")
                lignes = [l.split("\t") for l in f["file"].decode().splitlines()[1:] if l.strip()]
                ip = head.index("parentvalue") if "parentvalue" in head else None
                vus, dups = set(), []
                for k, l in enumerate(lignes, start=2):
                    cle = (l[1].strip(), l[ip] if ip is not None else None)
                    if cle in vus: dups.append(str(k))
                    vus.add(cle)
                if dups: return self.err("Found errors in provided file Duplicated categories in rows: " + ",".join(dups))
                q["cats"].pop(cmd.get("oldCategoriesId"), None)
                # comme le vrai Designer (ReusableCategoriesService.Store : AddRange) : les lignes envoyées s'ajoutent
                # à celles que garde déjà cet identifiant, même après DeleteCategories (rien ne les efface)
                deja = q["catdata"].get(cmd["categoriesId"])
                contenu = f["file"].decode()
                if deja:
                    contenu = deja.rstrip("\n") + "\n" + "\n".join(contenu.splitlines()[1:]) + "\n"
                q["cats"][cmd["categoriesId"]] = cmd["name"]; q["catdata"][cmd["categoriesId"]] = contenu
            elif typ == "translation":
                import io, openpyxl
                ws = openpyxl.load_workbook(io.BytesIO(f["file"]))["Translations"]
                if [c.value for c in ws[1]][:6] != ["Entity Id", "Variable", "Type", "Index", "Original text", "Translation"]: return self.err("bad header")
                q["trans"].pop(cmd.get("oldTranslationId"), None)
                # le vrai Designer ajoute aussi les lignes de traduction à celles de l'identifiant : envois comptés
                q.setdefault("transenvois", {})[cmd["translationId"]] = q.get("transenvois", {}).get(cmd["translationId"], 0) + 1
                q["trans"][cmd["translationId"]] = cmd["name"]; q["transdata"][cmd["translationId"]] = f["file"]
            elif typ == "attachment":
                import io
                try:
                    from PIL import Image; Image.open(io.BytesIO(f["file"])).load()
                except Exception: return self.err("Uploaded file is not an image")
                q["att"].pop(cmd.get("oldAttachmentId"), None); q["att"][cmd["attachmentId"]] = cmd["attachmentName"]
                q["attdata"][cmd["attachmentId"]] = f["file"]
            elif typ == "updateLookupTable":
                if not f["file"].decode().startswith("rowcode"): return self.err("rowcode missing")
                q["tables"].pop(cmd["oldLookupTableId"], None); q["tables"][cmd["lookupTableId"]] = cmd["lookupTableName"]
                q["tabledata"][cmd["lookupTableId"]] = f["file"].decode()
            q["log"].append(typ); return self.send(200, "{}")
        if self.path == "/api/command":
            j = json.loads(body); t = j["type"]; c = json.loads(j["command"])
            q = S["qs"][c["questionnaireId"].replace("-", "")]; q["log"].append(t)
            if t == "AddGroup":
                if c["groupId"] in q["ent"]: return self.err("Group already exists")
                q["ent"][c["groupId"]] = ("group", c["parentGroupId"]); q["detail"][c["groupId"]] = c; q["titres"][c["groupId"]] = c.get("title")
                if c["parentGroupId"] is None: q["chapters"].append(c["groupId"])
            elif t == "AddDefaultTypeQuestion":
                if c["questionId"] in q["ent"]: return self.err("Question already exists")
                if c["parentGroupId"] not in q["ent"]: return self.err("parent not found")
                q["ent"][c["questionId"]] = ("question", c["parentGroupId"])
            elif t == "AddStaticText":
                if c["entityId"] in q["ent"]: return self.err("exists")
                q["ent"][c["entityId"]] = ("static", c["parentId"]); q["detail"][c["entityId"]] = c
            elif t == "AddVariable":
                if c["entityId"] in q["ent"]: return self.err("exists")
                q["ent"][c["entityId"]] = ("variable", c["parentId"])
            elif t == "DeleteGroup":
                if c["groupId"] == q["cover"]: return self.err("cannot delete cover")
                if c["groupId"] not in q["ent"]: return self.err("not found")
                if c["groupId"] in q["chapters"] and len([x for x in q["chapters"] if x != q["cover"]]) == 1: return self.err("last chapter")
                delete(q, c["groupId"])
            elif t in ("DeleteQuestion",): delete(q, c["questionId"])
            elif t in ("DeleteStaticText", "DeleteVariable"): delete(q, c["entityId"])
            elif t == "AddMacro":
                if c["macroId"] in q["macros"]: return self.err("macro exists")
                q["macros"][c["macroId"]] = ""
            elif t == "UpdateMacro" and c["macroId"] in q["macros"]:
                q["macros"][c["macroId"]] = c["name"]; q["macrodata"][c["macroId"]] = c
            elif t == "DeleteMacro": q["macros"].pop(c["macroId"])
            elif t == "AddLookupTable": q["tables"][c["lookupTableId"]] = None
            elif t == "DeleteLookupTable": q["tables"].pop(c["lookupTableId"])
            elif t == "DeleteTranslation": q["trans"].pop(c["translationId"])
            elif t == "DeleteCategories": q["cats"].pop(c["categoriesId"])
            elif t == "DeleteAttachment": q["att"].pop(c["attachmentId"])
            elif t == "AddCriticalRule":
                if c["id"] in q["rules"]: return self.err("rule exists")
                q["rules"][c["id"]] = ""
            elif t == "UpdateCriticalRule": q["rules"][c["id"]] = c["message"]; q["ruledata"][c["id"]] = c
            elif t == "DeleteCriticalRule": q["rules"].pop(c["id"])
            elif t == "UpdateGroup":
                if c["groupId"] not in q["ent"]: return self.err("group not found")
                q["detail"][c["groupId"]] = c; q["titres"][c["groupId"]] = c["title"]
                if c.get("rosterTitleQuestionId") and c["rosterTitleQuestionId"] not in q["ent"]: return self.err("title question not found")
            elif t == "UpdateMetadata":
                q["metadata"] = c.get("metadata") or {}
            elif t == "UpdateQuestionnaire":
                q["reglages"] = c
                q["title"] = c.get("title", q.get("title"))
            elif t.startswith("Update"):
                key = c.get("questionId") or c.get("groupId") or c.get("entityId") or c.get("macroId")
                if key and key not in q["ent"] and key not in q["macros"]: return self.err(f"{t}: entity not found")
                if t == "UpdateSingleOptionQuestion" and c.get("categoriesId") and c["categoriesId"] not in q["cats"]: return self.err("categories not found")
                if t == "UpdateFilteredComboboxOptions" and not c["options"]: return self.err("no options")
                if t == "UpdateFilteredComboboxOptions": q["combo"][key] = c["options"]
                elif key: q["detail"][key] = dict(c, _type=t)
            return self.send(200, "")
        self.send(404)
def start(port=8766):
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ------------------------------------------------------------------ lectures de l'éditeur et compilation
TYPES_Q = {"UpdateTextQuestion": "Text", "UpdateNumericQuestion": "Numeric", "UpdateTextListQuestion": "TextList",
           "UpdateSingleOptionQuestion": "SingleOption", "UpdateMultiOptionQuestion": "MultyOption",
           "UpdateDateTimeQuestion": "DateTime", "UpdateGpsCoordinatesQuestion": "GpsCoordinates",
           "UpdateQRBarcodeQuestion": "QRBarcode", "UpdateMultimediaQuestion": "Multimedia",
           "UpdateAudioQuestion": "Audio", "UpdateAreaQuestion": "Area"}
VERIFY_EXTRA = {"errors": [], "warnings": []}   # erreurs supplémentaires imposées par un test

def _n(g): return (g or "").replace("-", "")

def _item(q, e):
    """Comme le Designer réel (ChapterInfo) : itemType en texte, "Group" aussi pour un roster (isRoster), et une
    liste "items" sur chaque élément, vide pour les questions, textes statiques et variables."""
    k = q["ent"][e][0]; d = q["detail"].get(e, {})
    commun = {"itemId": e, "hasCondition": False, "hideIfDisabled": False, "items": []}
    if k == "group":
        roster = bool(d.get("isRoster"))
        return dict(commun, itemType="Group", isRoster=roster, title=d.get("title", ""),
                    variable=d.get("variableName") or "", questionsCount=0, groupsCount=0, rostersCount=0,
                    items=[_item(q, c) for c in children(q, e)])
    if k == "question":
        cp = d.get("commonQuestionParameters", {})
        return dict(commun, itemType="Question", variable=cp.get("variableName", ""), title=cp.get("title", ""),
                    type=TYPES_Q.get(d.get("_type"), "Text"), hasValidation=False, isCritical=False)
    if k == "static":
        return dict(commun, itemType="StaticText", text=d.get("text", ""), hasValidation=False)
    vd = d.get("variableData", {})
    return dict(commun, itemType="Variable", variable=vd.get("name", ""), variableData=_donnees_variable(vd))


def _type_variable(t):
    """VariableType du Designer, sérialisé en texte (StringEnumConverter)."""
    return {1: "LongInteger", 2: "Double", 3: "Boolean", 4: "DateTime", 5: "String"}.get(t, t) if isinstance(t, int) else t


def _donnees_variable(vd):
    return {"type": _type_variable(vd.get("type")), "name": vd.get("name", ""), "expression": vd.get("expression", ""),
            "label": vd.get("label"), "doNotExport": bool(vd.get("doNotExport"))}

def _type_question(q, gid):
    return TYPES_Q.get(q["detail"].get(gid, {}).get("_type"), "Text") if gid else None

def edit_question(q, e):
    d = q["detail"][e]; cp = d["commonQuestionParameters"]; t = TYPES_Q[d["_type"]]
    opts = d.get("options") or []
    if q["combo"].get(e):
        opts = q["combo"][e]
    tronque = len(opts) > 20
    vue = {"id": e, "type": t, "variableName": cp["variableName"], "variableLabel": cp.get("variableLabel"),
           "title": cp["title"], "enablementCondition": cp.get("enablementCondition"), "instructions": cp.get("instructions"),
           "questionScope": d.get("scope", "Interviewer"), "isPreFilled": d.get("isPreFilled", False),
           "validationConditions": d.get("validationConditions", []), "isCritical": cp.get("isCritical", False),
           "optionsFilterExpression": cp.get("optionsFilterExpression"), "geometryType": cp.get("geometryType") or "Polygon",
           "geometryInputMode": cp.get("geometryInputMode") or "Manual", "geometryOverlapDetection": cp.get("geometryOverlapDetection"),
           "options": [{"value": o["value"], "parentValue": o.get("parentValue"), "title": o["title"],
                        "attachmentName": o.get("attachmentName")} for o in opts[:20]],
           "wereOptionsTruncated": tronque, "optionsCount": len(opts),
           "hideIfDisabled": cp.get("hideIfDisabled", False), "hideInstructions": cp.get("hideInstructions", False)}
    for k in ("linkedToEntityId", "linkedFilterExpression", "areAnswersOrdered", "maxAllowedAnswers", "isInteger", "mask",
              "countOfDecimalPlaces", "maxAnswerCount", "yesNoView", "isFilteredCombobox", "isSignature", "isTimestamp",
              "isNonNegative", "defaultDate", "cascadeFromQuestionId", "useFormatting", "categoriesId",
              "showAsList", "showAsListThreshold"):
        if k in d:
            vue[k] = d[k]
    vue["isTimestamp"] = bool(d.get("isTimestamp"))
    return vue

def edit_roster(q, e):
    d = q["detail"][e]
    vue = {"itemId": _n(e), "title": d["title"], "enablementCondition": d.get("condition"), "variableName": d.get("variableName"),
           "displayMode": d.get("displayMode", "SubSection"), "rosterTitleQuestionId": d.get("rosterTitleQuestionId"),
           "fixedRosterTitles": d.get("fixedRosterTitles") or [], "hideIfDisabled": d.get("hideIfDisabled", False)}
    if d.get("rosterSizeSource") == "FixedTitles":
        vue["type"] = "Fixed"
    else:
        src = d.get("rosterSizeQuestionId"); t = _type_question(q, src)
        vue["type"] = {"Numeric": "Numeric", "MultyOption": "Multi", "TextList": "List"}.get(t, "Numeric")
        vue[{"Numeric": "rosterSizeNumericQuestionId", "Multi": "rosterSizeMultiQuestionId",
             "List": "rosterSizeListQuestionId"}[vue["type"]]] = src
    return vue

def verify(q):
    """Compilation simulée : substitutions %x% vers une question ou variable inexistante (WB0017)."""
    noms = set()
    for e, (k, p) in q["ent"].items():
        d = q["detail"].get(e, {})
        if k == "question": noms.add(d.get("commonQuestionParameters", {}).get("variableName"))
        if k == "variable": noms.add(d.get("variableData", {}).get("name"))
    refs = []
    for e, (k, p) in q["ent"].items():
        d = q["detail"].get(e, {})
        titre = d.get("title") or d.get("text") or d.get("commonQuestionParameters", {}).get("title") or ""
        for nom in re.findall(r"%(\w+)%", titre):
            if nom != "rostertitle" and nom not in noms:
                genre = {"group": "Roster" if d.get("isRoster") else "Group", "question": "Question",
                         "static": "StaticText", "variable": "Variable"}[k]
                refs.append({"type": genre, "itemId": _n(e), "title": titre, "property": "Title",
                             "variable": d.get("variableName") or d.get("commonQuestionParameters", {}).get("variableName")})
    inconnus = []   # expressions : le test d'intégration y place un nom inexistant reconnaissable
    for e, (k, p) in q["ent"].items():
        d = q["detail"].get(e, {})
        cond = d.get("enablementCondition") or d.get("commonQuestionParameters", {}).get("enablementCondition") or ""
        if "variable_qui_n_existe_pas" in cond:
            inconnus.append({"type": "Question", "itemId": _n(e), "property": "EnablingCondition",
                             "variable": d.get("commonQuestionParameters", {}).get("variableName"), "title": ""})
    autres = [{"code": "WB0003", "message": "Erreur de syntaxe dans la condition d'activation", "isGroupedMessage": False,
               "errors": [{"compilationErrorMessages": ["CS0103: The name 'variable_qui_n_existe_pas' does not exist"],
                           "references": [r]}]} for r in inconnus]
    erreurs = autres + [{"code": "WB0017", "message": "La substitution fait référence à une question ou une variable inexistante.",
                "isGroupedMessage": True, "errors": [{"compilationErrorMessages": [], "references": refs}]}] if refs else autres
    return {"errors": erreurs + VERIFY_EXTRA["errors"], "warnings": list(VERIFY_EXTRA["warnings"])}

def lectures(h, u):
    qs = parse_qs(u.query)
    def json_(o):
        h.send(200, json.dumps(o, default=str), "application/json"); return True
    def envoi(code, corps="", ctype="text/html"):
        h.send(code, corps, ctype); return True
    m = re.match(r"/api/questionnaire/verify/([\w-]+)", u.path)
    if m: return json_(verify(S["qs"][_n(m.group(1))]))
    m = re.match(r"/api/questionnaire/(EditQuestion|EditRoster|EditGroup|EditStaticText|EditVariable)/([\w-]+)", u.path)
    if m:
        q = S["qs"][_n(m.group(2))]
        cle = next(iter(qs.values()))[0]
        e = next((x for x in q["ent"] if _n(x) == _n(cle)), None)
        if e is None: return envoi(404)
        # comme le Designer réel : 404 si l'élément n'est pas du genre de la route (EditGroup sur une question…)
        attendu = {"EditQuestion": "question", "EditRoster": "group", "EditGroup": "group", "EditStaticText": "static",
                   "EditVariable": "variable"}[m.group(1)]
        if q["ent"][e][0] != attendu: return envoi(404)
        d = q["detail"].get(e, {})
        if m.group(1) == "EditQuestion": return json_(edit_question(q, e))
        if m.group(1) == "EditRoster": return json_(edit_roster(q, e))
        if m.group(1) == "EditGroup":
            return json_({"group": {"id": e, "title": q["titres"].get(e, d.get("title")), "enablementCondition": d.get("condition"),
                                    "variableName": d.get("variableName"), "displayMode": d.get("displayMode", "SubSection"),
                                    "hideIfDisabled": d.get("hideIfDisabled", False)}})
        if m.group(1) == "EditStaticText":
            return json_({"id": e, "text": d.get("text", ""), "attachmentName": d.get("attachmentName"),
                          "enablementCondition": d.get("enablementCondition"), "validationConditions": d.get("validationConditions", []),
                          "hideIfDisabled": d.get("hideIfDisabled", False)})
        # EditVariable du Designer réel : champs à plat, sans variableData
        vd = _donnees_variable(d.get("variableData", {}))
        return json_({"id": e, "expression": vd["expression"], "variable": vd["name"], "typeOptions": [],
                      "type": vd["type"], "breadcrumbs": [], "label": vd["label"], "doNotExport": vd["doNotExport"]})
    m = re.match(r"/api/questionnaire/chapter/([\w-]+)", u.path)
    if m:
        q = S["qs"][_n(m.group(1))]; cid = qs["chapterId"][0]
        cid = next(x for x in q["chapters"] if _n(x) == _n(cid))
        return json_({"chapter": {"itemId": cid, "title": q["titres"].get(cid, ""), "items": [_item(q, c) for c in children(q, cid)]}})
    if u.path == "/questionnaire/ExportOptions":
        q = S["qs"][_n(qs["id"][0])]; e = qs["entityId"][0]
        if qs.get("isCategory", ["false"])[0] == "true":
            cid = next((c for c in q["cats"] if _n(c) == _n(e)), None)
            return envoi(200, q["catdata"][cid], "text/csv") if cid else envoi(404)
        x = next((x for x in q["ent"] if _n(x) == _n(e)), None)
        opts = q["combo"].get(x) or q["detail"].get(x, {}).get("options") or []
        casc = any(o.get("parentValue") is not None for o in opts)
        lignes = ["value\ttitle" + ("\tparentvalue" if casc else "")]
        lignes += [f"{o['value']}\t{o['title']}" + (f"\t{o.get('parentValue')}" if casc else "") for o in opts]
        return envoi(200, "\n".join(lignes) + "\n", "text/csv")
    if u.path == "/questionnaire/ExportLookupTable":
        q = S["qs"][_n(qs["id"][0])]; t = next((t for t in q["tables"] if _n(t) == _n(qs["lookupTableId"][0])), None)
        return envoi(200, q["tabledata"][t], "text/csv") if t else envoi(404)
    m = re.match(r"/attachments/([\w-]+)/([\w-]+)$", u.path)
    if m:
        q = S["qs"][_n(m.group(1))]; a = next((a for a in q["att"] if _n(a) == _n(m.group(2))), None)
        if not a: return envoi(404)
        h.send_response(200); h.send_header("Content-Type", "image/png"); h.end_headers(); h.wfile.write(q["attdata"][a]); return True
    return None


if __name__ == "__main__":
    import sys, time
    start(int(sys.argv[1]) if len(sys.argv) > 1 else 8766)
    print("Faux Designer sur http://127.0.0.1:%s (moi / secret)" % (sys.argv[1] if len(sys.argv) > 1 else 8766), flush=True)
    while True:
        time.sleep(3600)
