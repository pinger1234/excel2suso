"""Client HTTP du Designer de Survey Solutions (API interne de son interface web)."""

import json
import re
import time
import uuid

from .outils import lire_cle
from .traductions import RemplissageTraduction


class ErreurDesigner(RuntimeError):
    """Refus ou erreur du Designer (connexion, commande refusée…)."""


class ClientDesigner:
    """Connexion au Designer et envoi des commandes.

    journal : fonction appelée avec un message pour les informations non bloquantes."""

    TENTATIVES = 4                 # en cas de coupure réseau ou de Designer momentanément indisponible
    PAUSES = (2, 5, 15)
    DELAI = 120                    # secondes

    def __init__(self, url, login, mot_de_passe, journal=None):
        import requests
        self._requests = requests
        self.url = url.rstrip("/")
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "excel2suso/5.0"
        self.journal = journal or (lambda message: None)
        self.reprises = 0
        self._connecter(login, mot_de_passe)

    # ------------------------------------------------------------ réseau
    def _requete(self, methode, url, deja_applique=None, **kw):
        """Requête avec nouvelles tentatives (coupure réseau, délai dépassé, HTTP 429/502/503/504).
        deja_applique(réponse) : pour une commande renvoyée après une coupure, dit si le refus signifie
        qu'elle avait en fait été appliquée la première fois (« existe déjà »…)."""
        kw.setdefault("timeout", self.DELAI)
        derniere = None
        for essai in range(self.TENTATIVES):
            try:
                r = self.session.request(methode, url, **kw)
            except (self._requests.ConnectionError, self._requests.Timeout) as e:
                derniere = e
            else:
                if r.status_code not in (429, 502, 503, 504):
                    if essai and deja_applique and r.status_code != 200 and deja_applique(r):
                        r.status_code = 200
                    return r
                derniere = ErreurDesigner(f"Designer indisponible (HTTP {r.status_code})")
            if essai < self.TENTATIVES - 1:
                pause = self.PAUSES[min(essai, len(self.PAUSES) - 1)]
                self.reprises += 1
                self.journal(f"Connexion interrompue ({derniere}) : nouvelle tentative dans {pause} s…")
                time.sleep(pause)
        raise ErreurDesigner(f"Designer injoignable après {self.TENTATIVES} tentatives : {derniere}")

    def _get(self, url, **kw):
        return self._requete("GET", url, **kw)

    def _guid(self, qid):
        return str(uuid.UUID(qid.replace("-", "")))

    # -------------------------------------------------------------- connexion
    def _est_connecte(self):
        r = self._get(self.url + "/questionnaire/my", allow_redirects=False)
        return r.status_code == 200

    def _connecter(self, login, mot_de_passe):
        # 1) authentification Basic (acceptée par le Designer pour ses API)
        self.session.auth = (login, mot_de_passe)
        if self._est_connecte():
            return
        # 2) sinon, connexion par le formulaire, comme dans le navigateur
        self.session.auth = None
        try:
            r = self.session.get(self.url + "/Identity/Account/Login")
            jeton = self._jeton(r.text)
            self.session.post(self.url + "/Identity/Account/Login", data={
                "Input.Email": login, "Input.Password": mot_de_passe, "Input.RememberMe": "false",
                "__RequestVerificationToken": jeton})
            ok = self._est_connecte()
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            raise ErreurDesigner("connexion refusée : vérifiez login/mot de passe. Si votre compte a la "
                                 "double authentification ou si le Designer demande un captcha, "
                                 "le script ne peut pas se connecter.")

    @staticmethod
    def _jeton(html):
        m = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', html) or \
            re.search(r'value="([^"]+)"[^>]*name="__RequestVerificationToken"', html)
        if not m:
            raise ErreurDesigner("jeton anti-CSRF introuvable dans la page du Designer")
        return m.group(1)

    def _entete_csrf(self):
        jeton = self.session.cookies.get("CSRF-TOKEN-D")
        return {"X-CSRF-TOKEN": jeton} if jeton else {}

    # ---------------------------------------------------------- questionnaires
    def creer_questionnaire(self, titre, variable, public=False):
        """Crée un questionnaire vide et renvoie son identifiant."""
        r = self._get(self.url + "/questionnaire/create")
        r.raise_for_status()
        r = self._requete("POST", self.url + "/questionnaire/create", data={
            "Title": titre, "Variable": variable, "IsPublic": "true" if public else "false",
            "__RequestVerificationToken": self._jeton(r.text)})
        m = re.search(r"/q/details/([0-9a-fA-F]{32}|[0-9a-fA-F-]{36})", r.url)
        if not m:
            erreurs = re.findall(r'class="[^"]*(?:validation-summary|field-validation|error)[^"]*"[^>]*>([^<]+)<',
                                 r.text)
            raise ErreurDesigner("création refusée par le Designer : "
                                 + ("; ".join(e.strip() for e in erreurs if e.strip())
                                    or f"HTTP {r.status_code} sur {r.url}"))
        return m.group(1)

    def questionnaires(self, recherche="", maximum=500):
        """Questionnaires du compte (les siens et ceux partagés avec lui), les plus récents d'abord, filtrés par
        le titre : [{"id", "titre", "date", "proprietaire"}]. Même liste que celle de Headquarters à l'import."""
        sortie, page, taille = [], 1, 128
        while len(sortie) < maximum:
            r = self._get(f"{self.url}/api/hq/v3/questionnaires", headers={"Accept": "application/json"},
                          params={"filter": recherche or "", "sortOrder": "", "pageIndex": page, "pageSize": taille})
            if r.status_code != 200:
                raise ErreurDesigner(f"liste des questionnaires indisponible (HTTP {r.status_code})")
            j = r.json()
            items = lire_cle(j, "items", defaut=[]) or []
            for x in items:
                sortie.append({"id": str(lire_cle(x, "id") or "").replace("-", ""), "titre": lire_cle(x, "title") or "",
                               "date": (lire_cle(x, "lastModifiedDate", "lastEntryDate") or "")[:16].replace("T", " "),
                               "proprietaire": lire_cle(x, "ownerName") or ""})
            total = lire_cle(j, "totalCount", defaut=len(sortie)) or 0
            if not items or page * taille >= total:
                break
            page += 1
        sortie.sort(key=lambda q: q["date"], reverse=True)
        return sortie[:maximum]

    def homonymes(self, titre):
        """Questionnaires du compte qui portent déjà ce titre (casse et espaces ignorés)."""
        cle = " ".join((titre or "").split()).lower()
        try:
            return [q for q in self.questionnaires(" ".join((titre or "").split()))
                    if " ".join(q["titre"].split()).lower() == cle]
        except ErreurDesigner:
            return []

    def infos(self, qid):
        """Description du questionnaire : sections, macros, tables, traductions, catégories, images, règles."""
        r = self._get(f"{self.url}/api/questionnaire/get/{qid}", headers={"Accept": "application/json"})
        if r.status_code == 403:
            raise ErreurDesigner("vous n'avez pas accès à ce questionnaire")
        if r.status_code == 404:
            raise ErreurDesigner("questionnaire introuvable : vérifiez son identifiant")
        r.raise_for_status()
        return r.json()

    def elements_de_section(self, qid, section_id):
        """Éléments de premier niveau d'une section : [(genre, id)] ; genre = group/question/static/variable."""
        r = self._get(f"{self.url}/api/questionnaire/chapter/{qid}", params={"chapterId": section_id},
                      headers={"Accept": "application/json"})
        if r.status_code != 200:
            return []
        section = lire_cle(r.json(), "chapter", defaut={}) or {}
        sortie = []
        for el in lire_cle(section, "items", defaut=[]) or []:
            eid = lire_cle(el, "itemId", "id")
            if lire_cle(el, "isRoster") is not None or lire_cle(el, "groupsCount") is not None:
                genre = "group"
            elif lire_cle(el, "variableData") is not None:
                genre = "variable"
            elif lire_cle(el, "variable") is not None and lire_cle(el, "type") is not None:
                genre = "question"
            else:
                genre = "static"
            sortie.append((genre, eid))
        return sortie

    def base_traduction(self, qid, traduction_id=None):
        """Modèle de traduction du Designer (ou traduction existante) en .xlsx, ou None s'il est indisponible."""
        guid = str(uuid.UUID(qid.replace("-", "")))
        url = f"{self.url}/translations/{guid}/" + (f"xlsx/{traduction_id}" if traduction_id else "template")
        try:
            r = self._get(url)
        except Exception:  # noqa: BLE001
            return None
        return r.content if r.status_code == 200 and r.content[:2] == b"PK" else None

    # ---------------------------------------------------------------- commandes
    @staticmethod
    def _deja_applique(type_):
        """Une commande renvoyée après une coupure peut avoir été appliquée la première fois."""
        if type_.startswith("Add"):
            motif = r"already exists|exists|existe d[ée]j[àa]"
        elif type_.startswith("Delete"):
            motif = r"not found|introuvable|does not exist|doesn't exist"
        else:
            return None
        return lambda r: bool(re.search(motif, r.text, re.I))

    def commande(self, type_, charge):
        self._get(self.url + "/questionnaire/my")  # rafraîchit le cookie CSRF si besoin
        r = self._requete("POST", self.url + "/api/command", deja_applique=self._deja_applique(type_),
                          json={"type": type_, "command": json.dumps(charge)},
                          headers={"Accept": "application/json", **self._entete_csrf()})
        self._verifier(r, type_)

    def envoyer_fichier(self, type_, charge, envoi):
        fichiers = {"file": (envoi["filename"], envoi["content"], envoi.get("mime", "application/octet-stream"))}
        donnees = {"command": json.dumps(charge)}
        if envoi.get("fileName"):
            donnees["fileName"] = envoi["fileName"]
        r = self._requete("POST", f"{self.url}/api/command/{envoi['endpoint']}", files=fichiers, data=donnees,
                          headers={"Accept": "application/json"})
        self._verifier(r, type_)

    # ------------------------------------------------------------ lecture complète et compilation
    def _json(self, chemin, **params):
        r = self._get(f"{self.url}/{chemin}", params=params or None, headers={"Accept": "application/json"})
        if r.status_code == 403:
            raise ErreurDesigner("vous n'avez pas accès à ce questionnaire")
        if r.status_code == 404:
            raise ErreurDesigner(f"introuvable : {chemin}")
        if r.status_code != 200:
            raise ErreurDesigner(f"lecture refusée (HTTP {r.status_code}) : {chemin}")
        return r.json()

    def verifier(self, qid):
        """Compilation du Designer (bouton COMPILE) : {"errors": [...], "warnings": [...]}."""
        return self._json(f"api/questionnaire/verify/{qid.replace('-', '')}")

    def section(self, qid, section_id):
        """Arborescence complète d'une section (groupes, rosters, questions, textes, variables)."""
        return self._json(f"api/questionnaire/chapter/{qid.replace('-', '')}", chapterId=section_id)

    DETAILS = {"question": ("EditQuestion", "questionId"), "roster": ("EditRoster", "rosterId"),
               "groupe": ("EditGroup", "groupId"), "statique": ("EditStaticText", "staticTextId"),
               "variable": ("EditVariable", "variableId")}

    def detail(self, qid, genre, eid):
        """Tout le paramétrage d'un élément, tel que l'éditeur du Designer l'affiche."""
        route, param = self.DETAILS[genre]
        return self._json(f"api/questionnaire/{route}/{qid.replace('-', '')}", **{param: eid})

    def _texte(self, chemin, **params):
        r = self._get(f"{self.url}/{chemin}", params=params)
        if r.status_code != 200:
            raise ErreurDesigner(f"téléchargement refusé (HTTP {r.status_code}) : {chemin}")
        return r.content.decode("utf-8-sig")

    def options(self, qid, entite_id, categories=False, cascade=False):
        """Liste complète de réponses (d'une question, ou d'une liste de catégories) au format TSV."""
        return self._texte("questionnaire/ExportOptions", id=qid.replace("-", ""), type="tsv", entityId=entite_id,
                           isCategory=str(categories).lower(), isCascading=str(cascade).lower())

    def table(self, qid, table_id):
        """Contenu d'une table de correspondance (texte tabulé, première colonne rowcode)."""
        return self._texte("questionnaire/ExportLookupTable", id=qid.replace("-", ""), lookupTableId=table_id)

    def image(self, qid, image_id):
        r = self._get(f"{self.url}/attachments/{qid.replace('-', '')}/{image_id}")
        if r.status_code != 200:
            raise ErreurDesigner(f"image introuvable (HTTP {r.status_code})")
        return r.content, r.headers.get("Content-Type", "")

    def executer(self, etape):
        """Envoie une Etape (commande simple, fichier, ou traduction à remplir)."""
        envoi = etape.envoi
        if envoi and "translation" in envoi:
            base = self.base_traduction(etape.commande["questionnaireId"], envoi.get("base"))
            contenu, _, non_places = RemplissageTraduction(base, envoi["translation"]).produire()
            if non_places:
                self.journal(f"Traduction « {etape.commande['name']} » : {non_places} texte(s) de catégories n'ont "
                             "pas trouvé leur feuille dans le modèle du Designer.")
            self.envoyer_fichier(etape.type, etape.commande, dict(envoi, content=contenu))
        elif envoi:
            self.envoyer_fichier(etape.type, etape.commande, envoi)
        else:
            self.commande(etape.type, etape.commande)

    @staticmethod
    def _verifier(r, type_):
        if r.status_code != 200:
            message = r.text.strip()
            try:
                j = r.json()
                message = j.get("error") or j.get("message") or j.get("Message") or message
            except ValueError:
                pass
            raise ErreurDesigner(f"{type_} refusé (HTTP {r.status_code}) : {str(message)[:500]}")
