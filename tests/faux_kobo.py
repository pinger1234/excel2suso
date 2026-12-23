"""Faux KoboToolbox (API KPI v2) pour les tests : aucun lien avec le vrai service.
Jeton : « jeton-kobo » ; identifiant / mot de passe : « kobo » / « motdepasse »."""
import base64
import io
import json
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

JETON, LOGIN, MDP = "jeton-kobo", "kobo", "motdepasse"
S = {"assets": {}, "imports": {}, "journal": []}


def multipart(body, ctype):
    b = re.search(r"boundary=(.+)", ctype).group(1).encode()
    out = {}
    for part in body.split(b"--" + b)[1:-1]:
        head, _, data = part.partition(b"\r\n\r\n")
        name = re.search(rb'name="([^"]+)"', head).group(1).decode()
        fichier = re.search(rb'filename="([^"]*)"', head)
        out[name] = (data[:-2], fichier.group(1).decode() if fichier else None)
    return out


def nouvel_asset(nom, contenu):
    uid = "a" + uuid.uuid4().hex[:21]
    S["assets"][uid] = {"uid": uid, "name": nom, "xlsform": contenu, "version_id": "v1", "deployed_version": None,
                        "files": {}, "date_modified": "2026-12-23T10:00:00"}
    return uid


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _auth(self):
        return self.headers.get("Authorization") == f"Token {JETON}"

    def _json(self, o, code=200):
        corps = json.dumps(o).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _asset_json(self, a):
        return {"uid": a["uid"], "name": a["name"], "asset_type": "survey", "date_modified": a["date_modified"],
                "has_deployment": a["deployed_version"] is not None, "version_id": a["version_id"],
                "deployed_version_id": a["deployed_version"], "owner__username": LOGIN}

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/token/":
            attendu = "Basic " + base64.b64encode(f"{LOGIN}:{MDP}".encode()).decode()
            if self.headers.get("Authorization") != attendu:
                return self._json({"detail": "Invalid username/password."}, 401)
            return self._json({"token": JETON})
        if not self._auth():
            return self._json({"detail": "Authentication credentials were not provided."}, 401)
        if u.path == "/api/v2/assets/":
            tous = [self._asset_json(a) for a in S["assets"].values()]
            limite = int((q.get("limit") or ["100"])[0])
            depart = int((q.get("offset") or ["0"])[0])
            suite = f"http://{self.headers['Host']}/api/v2/assets/?limit={limite}&offset={depart + limite}" \
                if depart + limite < len(tous) else None
            return self._json({"count": len(tous), "next": suite, "results": tous[depart:depart + limite]})
        m = re.fullmatch(r"/api/v2/assets/(\w+)\.xls", u.path)
        if m and m.group(1) in S["assets"]:
            corps = S["assets"][m.group(1)]["xlsform"]
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.ms-excel")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            return self.wfile.write(corps)
        m = re.fullmatch(r"/api/v2/assets/(\w+)/", u.path)
        if m and m.group(1) in S["assets"]:
            return self._json(self._asset_json(S["assets"][m.group(1)]))
        m = re.fullmatch(r"/api/v2/assets/(\w+)/files/", u.path)
        if m and m.group(1) in S["assets"]:
            hote = self.headers["Host"]
            return self._json({"results": [{"uid": k, "metadata": {"filename": v["nom"]},
                                            "content": f"http://{hote}/api/v2/assets/{m.group(1)}/files/{k}/content/"}
                                           for k, v in S["assets"][m.group(1)]["files"].items()]})
        m = re.fullmatch(r"/api/v2/assets/(\w+)/files/(\w+)/content/", u.path)
        if m and m.group(1) in S["assets"] and m.group(2) in S["assets"][m.group(1)]["files"]:
            corps = S["assets"][m.group(1)]["files"][m.group(2)]["contenu"]
            self.send_response(200)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            return self.wfile.write(corps)
        m = re.fullmatch(r"/api/v2/imports/(\w+)/", u.path)
        if m and m.group(1) in S["imports"]:
            imp = S["imports"][m.group(1)]
            if imp["status"] == "processing":
                imp["status"] = "processing2"
                return self._json({"status": "processing"})
            return self._json({"status": imp["final"], "messages": imp["messages"]})
        return self._json({"detail": "Not found."}, 404)

    def do_POST(self):  # noqa: N802
        if not self._auth():
            return self._json({"detail": "Authentication credentials were not provided."}, 401)
        corps = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        u = urlparse(self.path)
        if u.path == "/api/v2/imports/":
            f = multipart(corps, self.headers["Content-Type"])
            contenu, nom_fichier = f["file"]
            iuid = "i" + uuid.uuid4().hex[:21]
            try:
                import openpyxl
                wb = openpyxl.load_workbook(io.BytesIO(contenu))
                if "survey" not in wb.sheetnames:
                    raise ValueError("no survey sheet")
                titre = next((r[0] for r in wb["settings"].iter_rows(min_row=2, values_only=True)), None) \
                    if "settings" in wb.sheetnames else None
            except Exception as e:  # noqa: BLE001
                S["imports"][iuid] = {"status": "processing", "final": "error", "messages": {"error": str(e)}}
                return self._json({"uid": iuid, "status": "processing"}, 201)
            destination = f.get("destination", (b"", None))[0].decode()
            m = re.search(r"/api/v2/assets/(\w+)/", destination)
            if m and m.group(1) in S["assets"]:
                a = S["assets"][m.group(1)]
                a["xlsform"] = contenu
                a["version_id"] = "v" + str(int(a["version_id"][1:]) + 1)
                messages = {"updated": [{"uid": a["uid"], "kind": "asset"}]}
            else:
                messages = {"created": [{"uid": nouvel_asset(titre or nom_fichier, contenu), "kind": "asset"}]}
            S["imports"][iuid] = {"status": "processing", "final": "complete", "messages": messages}
            S["journal"].append(("import", destination or "nouveau"))
            return self._json({"uid": iuid, "status": "processing"}, 201)
        m = re.fullmatch(r"/api/v2/assets/(\w+)/files/", u.path)
        if m and m.group(1) in S["assets"]:
            f = multipart(corps, self.headers["Content-Type"])
            meta = json.loads(f["metadata"][0].decode())
            S["assets"][m.group(1)]["files"]["f" + uuid.uuid4().hex[:8]] = {"nom": meta["filename"],
                                                                            "contenu": f["content"][0]}
            return self._json({"uid": "f"}, 201)
        m = re.fullmatch(r"/api/v2/assets/(\w+)/deployment/", u.path)
        if m and m.group(1) in S["assets"]:
            a = S["assets"][m.group(1)]
            if a["deployed_version"] is not None:
                return self._json({"detail": "already deployed: use PATCH"}, 400)
            a["deployed_version"] = a["version_id"]
            return self._json({"active": True}, 200)
        return self._json({"detail": "Not found."}, 404)

    def do_PATCH(self):  # noqa: N802
        if not self._auth():
            return self._json({"detail": "Authentication credentials were not provided."}, 401)
        corps = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        m = re.fullmatch(r"/api/v2/assets/(\w+)/deployment/", urlparse(self.path).path)
        if m and m.group(1) in S["assets"]:
            d = {k: v[0] for k, v in parse_qs(corps).items()}
            a = S["assets"][m.group(1)]
            if d.get("version_id") != a["version_id"]:
                return self._json({"detail": "version_id manquant ou périmé"}, 400)
            a["deployed_version"] = a["version_id"]
            return self._json({"active": True})
        return self._json({"detail": "Not found."}, 404)

    def do_DELETE(self):  # noqa: N802
        m = re.fullmatch(r"/api/v2/assets/(\w+)/files/(\w+)/", urlparse(self.path).path)
        if self._auth() and m and m.group(1) in S["assets"]:
            S["assets"][m.group(1)]["files"].pop(m.group(2), None)
            self.send_response(204)
            self.end_headers()
            return
        return self._json({"detail": "Not found."}, 404)


def start(port=8798):
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
