"""Client de KoboToolbox (API KPI v2) : liste des formulaires, téléchargement en XLSForm, envoi d'un XLSForm
(création ou remplacement), fichiers joints (CSV, images) et déploiement.

Authentification : jeton d'API (Compte → Paramètres → Clé d'API, ou https://<serveur>/token/), ou identifiant et
mot de passe (le jeton est alors demandé au serveur). Serveurs : https://kf.kobotoolbox.org (global),
https://eu.kobotoolbox.org (Europe), ou celui de votre organisation."""
import json
import mimetypes
import time
from pathlib import Path

SERVEURS = {"Serveur global (kf.kobotoolbox.org)": "https://kf.kobotoolbox.org",
            "Serveur européen (eu.kobotoolbox.org)": "https://eu.kobotoolbox.org"}
KOBO_URL = "https://kf.kobotoolbox.org"


class ErreurKobo(RuntimeError):
    """Refus ou erreur de KoboToolbox."""


class ClientKobo:
    DELAI = 120
    ATTENTE_IMPORT = 180          # secondes au plus pour qu'un XLSForm envoyé soit traité

    def __init__(self, url=KOBO_URL, jeton=None, login=None, mot_de_passe=None, journal=None):
        import requests
        self._requests = requests
        self.url = (url or KOBO_URL).rstrip("/")
        self.journal = journal or (lambda m: None)
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json", "User-Agent": "excel2suso"})
        if hasattr(self.session, "cookies_navigateur"):      # moteur du navigateur : pas la session Kobo ouverte
            self.session.cookies_navigateur = False
        if not jeton:
            if not (login and mot_de_passe):
                raise ErreurKobo("indiquez le jeton d'API, ou l'identifiant et le mot de passe")
            jeton = self._jeton(login, mot_de_passe)
        self.session.headers["Authorization"] = f"Token {jeton}"
        self.jeton = jeton
        self._verifier(self._get("/api/v2/assets/", params={"limit": 1, "format": "json"}), "connexion")

    # ---- réseau
    def _req(self, methode, chemin, **kw):
        kw.setdefault("timeout", self.DELAI)
        url = chemin if chemin.startswith("http") else self.url + chemin
        try:
            return self.session.request(methode, url, **kw)
        except (self._requests.ConnectionError, self._requests.Timeout) as e:
            raise ErreurKobo(f"KoboToolbox injoignable ({self.url}) : {e}") from None

    def _get(self, chemin, **kw):
        return self._req("GET", chemin, **kw)

    @staticmethod
    def _verifier(r, quoi):
        if r.status_code in (401, 403):
            raise ErreurKobo(f"{quoi} refusé(e) : jeton ou identifiants incorrects, ou droits insuffisants")
        if r.status_code == 404:
            raise ErreurKobo(f"{quoi} : introuvable sur ce serveur")
        if r.status_code >= 400:
            try:
                detail = r.json()
                detail = detail.get("detail") or detail.get("error") or json.dumps(detail, ensure_ascii=False)[:300]
            except ValueError:
                detail = r.text[:300]
            raise ErreurKobo(f"{quoi} refusé(e) par KoboToolbox (HTTP {r.status_code}) : {detail}")
        return r

    def _jeton(self, login, mot_de_passe):
        r = self._get("/token/", params={"format": "json"}, auth=(login, mot_de_passe))
        self._verifier(r, "connexion")
        try:
            return r.json()["token"]
        except (ValueError, KeyError):
            raise ErreurKobo("connexion : jeton d'API introuvable dans la réponse de KoboToolbox") from None

    # ---- formulaires
    def formulaires(self, recherche="", maximum=1000):
        """Formulaires (projets) du compte, les plus récents d'abord : [{"id", "titre", "date", "deploye",
        "proprietaire"}]."""
        sortie, url = [], "/api/v2/assets/"
        params = {"q": "asset_type:survey", "format": "json", "limit": 200}
        while url and len(sortie) < maximum:
            j = self._verifier(self._get(url, params=params), "liste des formulaires").json()
            for a in j.get("results", []):
                sortie.append({"id": a.get("uid", ""), "titre": a.get("name") or "(sans titre)",
                               "date": (a.get("date_modified") or "")[:16].replace("T", " "),
                               "deploye": bool(a.get("has_deployment")), "proprietaire": a.get("owner__username", "")})
            url, params = j.get("next"), None
        cle = " ".join((recherche or "").split()).lower()
        if cle:
            sortie = [f for f in sortie if all(m in f["titre"].lower() for m in cle.split())]
        return sorted(sortie, key=lambda f: f["date"], reverse=True)

    def homonymes(self, titre):
        cle = " ".join((titre or "").split()).lower()
        return [f for f in self.formulaires() if " ".join(f["titre"].split()).lower() == cle]

    def telecharger_xlsform(self, uid):
        """Formulaire au format XLSForm (octets d'un classeur Excel)."""
        for chemin, params in ((f"/api/v2/assets/{uid}.xls", None), (f"/api/v2/assets/{uid}/", {"format": "xls"})):
            r = self._get(chemin, params=params, headers={"Accept": "*/*"})
            if r.status_code == 200 and r.content[:2] in (b"PK", b"\xd0\xcf"):
                return r.content
        self._verifier(r, "téléchargement du formulaire")
        raise ErreurKobo("téléchargement du formulaire : KoboToolbox n'a pas renvoyé de classeur XLSForm")

    def _attendre_import(self, iuid):
        fin = time.time() + self.ATTENTE_IMPORT
        while True:
            j = self._verifier(self._get(f"/api/v2/imports/{iuid}/", params={"format": "json"}), "import").json()
            statut = j.get("status")
            if statut == "complete":
                messages = j.get("messages") or {}
                for genre in ("created", "updated"):
                    for m in messages.get(genre) or []:
                        if m.get("uid"):
                            return m["uid"]
                raise ErreurKobo("import terminé sans identifiant de formulaire")
            if statut == "error":
                messages = j.get("messages") or {}
                detail = messages.get("error") or messages.get("error_type") or json.dumps(messages, ensure_ascii=False)
                raise ErreurKobo(f"KoboToolbox a refusé le XLSForm : {detail}")
            if time.time() > fin:
                raise ErreurKobo("KoboToolbox n'a pas fini de traiter le XLSForm (délai dépassé)")
            time.sleep(1.5)

    def envoyer(self, chemin_xlsform, uid=None, joints=(), deployer=True):
        """Crée (uid=None) ou remplace un formulaire, joint les fichiers (tables CSV, images), puis le déploie.
        -> uid du formulaire."""
        contenu = Path(chemin_xlsform).read_bytes()
        donnees = {"library": "false"}
        if uid:
            donnees["destination"] = f"{self.url}/api/v2/assets/{uid}/"
        self.journal("Envoi du XLSForm à KoboToolbox…")
        r = self._req("POST", "/api/v2/imports/", data=donnees, files={
            "file": (Path(chemin_xlsform).name, contenu,
                     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
        j = self._verifier(r, "envoi du formulaire").json()
        uid = self._attendre_import(j.get("uid"))
        self.journal(f"Formulaire {'remplacé' if donnees.get('destination') else 'créé'} : {uid}")
        for f in joints:
            self.joindre(uid, f)
        if deployer:
            self.deployer(uid)
        return uid

    def joindre(self, uid, chemin):
        """Fichier joint au formulaire (média : CSV de pulldata ou de select_one_from_file, image…), remplacé
        s'il existe déjà."""
        nom = Path(chemin).name
        existants = self._verifier(self._get(f"/api/v2/assets/{uid}/files/", params={"format": "json"}),
                                   "fichiers du formulaire").json().get("results", [])
        for e in existants:
            if (e.get("metadata") or {}).get("filename") == nom and e.get("uid"):
                self._req("DELETE", f"/api/v2/assets/{uid}/files/{e['uid']}/")
        r = self._req("POST", f"/api/v2/assets/{uid}/files/", data={
            "file_type": "form_media", "description": "excel2suso", "metadata": json.dumps({"filename": nom})},
            files={"content": (nom, Path(chemin).read_bytes(), mimetypes.guess_type(nom)[0] or "application/octet-stream")})
        self._verifier(r, f"envoi du fichier joint « {nom} »")
        self.journal(f"Fichier joint : {nom}")

    def recuperer_joints(self, uid, dossier):
        """Télécharge les fichiers joints du formulaire (CSV, images) dans dossier : [chemins]."""
        sortie = []
        j = self._verifier(self._get(f"/api/v2/assets/{uid}/files/", params={"format": "json"}),
                           "fichiers du formulaire").json()
        for e in j.get("results", []):
            nom = Path((e.get("metadata") or {}).get("filename") or "").name
            lien = e.get("content")
            if not nom or not lien:
                continue
            r = self._get(lien, headers={"Accept": "*/*"})
            if r.status_code == 200:
                (Path(dossier) / nom).write_bytes(r.content)
                sortie.append(str(Path(dossier) / nom))
        return sortie

    def deployer(self, uid):
        a = self._verifier(self._get(f"/api/v2/assets/{uid}/", params={"format": "json"}), "formulaire").json()
        if a.get("has_deployment"):
            r = self._req("PATCH", f"/api/v2/assets/{uid}/deployment/",
                          data={"active": "true", "version_id": a.get("version_id", "")})
        else:
            r = self._req("POST", f"/api/v2/assets/{uid}/deployment/", data={"active": "true"})
        self._verifier(r, "déploiement")
        self.journal("Formulaire déployé : prêt pour la collecte.")

    def lien(self, uid):
        return f"{self.url}/#/forms/{uid}/summary"
