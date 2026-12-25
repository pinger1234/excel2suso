"""Remplaçant minimal de `requests` pour le moteur exécuté dans le navigateur (Pyodide).

Les requêtes vers le Designer et Headquarters ne peuvent pas partir d'une page web (CORS) : elles sont confiées à
un « transport », une fonction synchrone qui reçoit la requête sous forme de dictionnaire et renvoie la réponse.
Dans le navigateur, le transport passe par l'extension excel2suso ; dans les tests, par urllib.

Seule la partie de l'API de requests utilisée par excel2suso est couverte : Session (headers, auth, cookies,
request/get/post avec params, data, json, files, headers, allow_redirects, timeout) et Response."""
import base64
import json as _json
import uuid
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

_transport = None


def definir_transport(fonction):
    global _transport
    _transport = fonction


class RequestException(Exception):
    pass


class ConnectionError(RequestException):  # noqa: A001 - même nom que dans requests
    pass


class Timeout(RequestException):
    pass


class HTTPError(RequestException):
    pass


class exceptions:  # noqa: N801 - imite le module requests.exceptions
    RequestException = RequestException
    ConnectionError = ConnectionError
    Timeout = Timeout
    HTTPError = HTTPError


class _Entetes(dict):
    """Dictionnaire insensible à la casse des clés (lecture)."""

    def __init__(self, d=None):
        super().__init__()
        for k, v in (d or {}).items():
            self[k] = v

    def __setitem__(self, k, v):
        super().__setitem__(k.lower(), v)

    def __getitem__(self, k):
        return super().__getitem__(k.lower())

    def get(self, k, defaut=None):
        return super().get(k.lower(), defaut)

    def __contains__(self, k):
        return super().__contains__(k.lower())


class Response:
    def __init__(self, statut, url, entetes, contenu, raison=""):
        self.status_code, self.url, self.headers, self.content, self.reason = statut, url, _Entetes(entetes), contenu, raison

    @property
    def ok(self):
        return self.status_code < 400

    @property
    def text(self):
        type_ = self.headers.get("content-type", "")
        jeu = "utf-8"
        if "charset=" in type_:
            jeu = type_.split("charset=")[-1].split(";")[0].strip() or "utf-8"
        return self.content.decode(jeu, errors="replace")

    def json(self):
        return _json.loads(self.content.decode("utf-8-sig"))

    def raise_for_status(self):
        if self.status_code >= 400:
            raise HTTPError(f"{self.status_code} {self.reason} pour {self.url}")


def _multipart(data, files):
    """Corps multipart/form-data, comme requests : champs de data, puis files (dict, ou liste ordonnée de paires) ;
    un fichier sans nom ((None, valeur)) est un champ simple."""
    limite = "----excel2suso" + uuid.uuid4().hex
    parties = []

    def champ(k, v):
        if isinstance(v, str):
            v = v.encode()
        parties.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n'.encode() + v + b"\r\n")
    for k, v in (data.items() if isinstance(data, dict) else data or ()):
        champ(k, str(v))
    for k, f in (files.items() if isinstance(files, dict) else files or ()):
        nom, contenu, type_ = (tuple(f) + ("application/octet-stream",))[:3]
        if hasattr(contenu, "read"):
            contenu = contenu.read()
        if isinstance(contenu, str):
            contenu = contenu.encode()
        if nom is None:
            champ(k, contenu)
            continue
        nom = str(nom).replace("\\", "\\\\").replace('"', "%22").replace("\r", "%0D").replace("\n", "%0A")
        parties.append(f'--{limite}\r\nContent-Disposition: form-data; name="{k}"; filename="{nom}"\r\n'
                       f'Content-Type: {type_}\r\n\r\n'.encode() + contenu + b"\r\n")
    return b"".join(parties) + f"--{limite}--\r\n".encode(), f"multipart/form-data; boundary={limite}"


class Session:
    def __init__(self):
        self.headers = _Entetes()
        self.auth = None
        self.cookies = {}
        self.cookies_navigateur = True      # False : ni les cookies du navigateur pour ce site, ni leur mise à jour

    def request(self, methode, url, params=None, data=None, json=None, files=None, headers=None,
                allow_redirects=True, timeout=None, auth=None, **_):
        if _transport is None:
            raise ConnectionError("Aucun moyen de joindre le serveur depuis le navigateur.")
        if params:
            p = urlsplit(url)
            requete = parse_qsl(p.query) + [(k, v) for k, v in params.items() if v is not None]
            url = urlunsplit(p._replace(query=urlencode(requete)))
        entetes = dict(self.headers)
        corps = None
        if files:
            corps, entetes["content-type"] = _multipart(data, files)
        elif json is not None:
            corps, entetes["content-type"] = _json.dumps(json).encode(), "application/json"
        elif isinstance(data, dict):
            corps, entetes["content-type"] = urlencode(data).encode(), "application/x-www-form-urlencoded"
        elif data is not None:
            corps = data.encode() if isinstance(data, str) else data
        for k, v in (headers or {}).items():
            entetes[k.lower()] = v
        auth = auth or self.auth
        if auth:
            jeton = base64.b64encode(f"{auth[0]}:{auth[1]}".encode("utf-8")).decode()
            entetes["authorization"] = "Basic " + jeton
        entetes.pop("user-agent", None)               # imposé par le navigateur
        reponse = _transport({
            "methode": methode.upper(), "url": url, "entetes": entetes,
            "corps": base64.b64encode(corps).decode() if corps else None,
            "redirections": bool(allow_redirects), "delai": timeout, "cookies": self.cookies_navigateur})
        if reponse.get("erreur"):
            if reponse.get("delai_depasse"):
                raise Timeout(reponse["erreur"])
            raise ConnectionError(reponse["erreur"])
        self.cookies.update(reponse.get("cookies") or {})
        return Response(reponse["statut"], reponse.get("url") or url, reponse.get("entetes") or {},
                        base64.b64decode(reponse.get("corps") or ""), reponse.get("raison", ""))

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)

    def patch(self, url, **kw):
        return self.request("PATCH", url, **kw)

    def delete(self, url, **kw):
        return self.request("DELETE", url, **kw)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def get(url, **kw):
    return Session().get(url, **kw)


def post(url, **kw):
    return Session().post(url, **kw)


def transport_urllib(requete):
    """Transport de test (CPython) : urllib, avec cookies, sans suivre les redirections si demandé.
    Sert aussi de référence au comportement attendu du transport du navigateur."""
    import http.cookiejar
    import urllib.error
    import urllib.request
    jarre = transport_urllib.jarre = getattr(transport_urllib, "jarre", None) or http.cookiejar.CookieJar()

    class SansRedirection(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    gestionnaires = [urllib.request.HTTPCookieProcessor(jarre)]
    if not requete["redirections"]:
        gestionnaires.append(SansRedirection())
    ouvreur = urllib.request.build_opener(*gestionnaires)
    corps = base64.b64decode(requete["corps"]) if requete["corps"] else None
    r = urllib.request.Request(requete["url"], data=corps, method=requete["methode"], headers=requete["entetes"])
    try:
        rep = ouvreur.open(r, timeout=requete["delai"] or 120)
    except urllib.error.HTTPError as e:
        rep = e
    except Exception as e:  # noqa: BLE001
        return {"erreur": str(e)}
    hote = urlsplit(requete["url"]).hostname
    cookies = {c.name: c.value for c in jarre if hote and hote.endswith(c.domain.lstrip("."))}
    return {"statut": rep.status if hasattr(rep, "status") else rep.code, "url": rep.geturl(),
            "entetes": dict(rep.headers.items()), "corps": base64.b64encode(rep.read()).decode(),
            "cookies": cookies}
