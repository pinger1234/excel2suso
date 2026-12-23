"""Envoi vers le Designer, indépendant de l'affichage (l'interface l'exécute dans un fil séparé)."""

from excel2suso.moteur.compilation import compiler
from excel2suso.moteur.designer import ClientDesigner
from excel2suso.moteur.envoi import Envoi


class ProcessusEnvoi:
    """Connexion, création éventuelle du questionnaire, puis envoi.

    poster(genre, *valeurs) reçoit les messages :
      ("log", texte, style)   style : None, "ok" ou "err"
      ("max", n) puis ("progress", k)
      ("link", url), ("qid", identifiant du questionnaire créé),
      ("homonymes", [questionnaires]) puis ("done", None) : un questionnaire du compte porte déjà ce titre ;
                                      l'interface propose de le mettre à jour (ou relance avec cible["forcer"])
      ("compilation", ResultatCompilation)   après un envoi réussi, si compiler=True
      ("done", réussite)"""

    def __init__(self, url, login, mot_de_passe, cible, projet_valide, poster, annule=lambda: False, compiler=True):
        self.url, self.login, self.mot_de_passe = url.rstrip("/"), login, mot_de_passe
        self.cible, self.projet, self.poster, self.annule = cible, projet_valide, poster, annule
        self.compiler = compiler

    def executer(self):
        try:
            self.poster("log", "Connexion au Designer…", None)
            client = ClientDesigner(self.url, self.login, self.mot_de_passe,
                                    journal=lambda m: self.poster("log", m, None))
            self.poster("log", "Connecté.", "ok")
            if self.cible["mode"] == "nouveau" and not self.cible.get("forcer"):
                memes = client.homonymes(self.cible["title"])
                if memes:
                    self.poster("log", f"Votre compte a déjà un questionnaire « {self.cible['title']} » : "
                                       "mettez-le à jour plutôt que d'en créer un second.", None)
                    self.poster("homonymes", memes)
                    self.poster("done", None)
                    return
            if self.cible["mode"] == "nouveau":
                qid = client.creer_questionnaire(self.cible["title"], self.cible["variable"], self.cible["public"])
                self.poster("log", f"Questionnaire créé : {qid}", "ok")
                self.poster("qid", qid)
            else:
                qid = self.cible["qid"]
            self.poster("link", f"{self.url}/q/details/{qid}")
            dernier = [0]

            def progression(k, n):
                if k == 1:
                    self.poster("max", n)
                self.poster("progress", k)
                if k - dernier[0] >= 10 or k == n:
                    dernier[0] = k
                    self.poster("log", f"{k}/{n} commandes envoyées", None)
            ok = Envoi(client, self.projet, qid, self.cible["mode"], progression=progression, annule=self.annule,
                       journal=lambda m: self.poster("log", m, None)).executer()
            if ok and self.compiler:
                self.poster("log", "Envoi terminé. Compilation par le Designer…", "ok")
                try:
                    resultat = compiler(client, qid, self.projet)
                except Exception as e:  # noqa: BLE001 - l'envoi a réussi : la compilation reste facultative
                    self.poster("log", f"Compilation impossible ({e}) : lancez-la dans le Designer (COMPILE).", "err")
                else:
                    self.poster("log", resultat.resume(), "ok" if resultat.ok else "err")
                    self.poster("compilation", resultat)
            elif ok:
                self.poster("log", "Terminé. Ouvrez le questionnaire et lancez la compilation (COMPILE).", "ok")
            if client.reprises:
                self.poster("log", f"{client.reprises} reprise(s) après une coupure réseau.", None)
            self.poster("done", ok)
        except Exception as e:  # noqa: BLE001
            self.poster("log", f"Erreur : {e}", "err")
            self.poster("done", False)


def tester_connexion(url, login, mot_de_passe):
    """-> (réussite, message)"""
    try:
        ClientDesigner(url, login, mot_de_passe)
        return True, "Connexion réussie."
    except Exception as e:  # noqa: BLE001
        return False, str(e)


def compiler_seul(url, login, mot_de_passe, qid, projet_valide=None):
    """Compilation d'un questionnaire déjà envoyé. -> ResultatCompilation (lève une exception si impossible)."""
    client = ClientDesigner(url.rstrip("/"), login, mot_de_passe)
    return compiler(client, qid, projet_valide)


def importer_depuis_designer(url, login, mot_de_passe, qid, dossier, progression=None):
    """Lecture complète d'un questionnaire du Designer. -> (Projet, RapportImport)"""
    from excel2suso.moteur.designer_import import importer_designer
    client = ClientDesigner(url.rstrip("/"), login, mot_de_passe)
    return importer_designer(client, qid, dossier, progression)


def lister_designer(url, login, mot_de_passe, recherche=""):
    """Questionnaires du compte Designer (les siens et ceux partagés) -> [{"id", "titre", "date", "proprietaire"}]"""
    return ClientDesigner(url.rstrip("/"), login, mot_de_passe).questionnaires(recherche)


def lister_headquarters(url, espace, login, mot_de_passe):
    """Questionnaires d'un espace de travail de Headquarters -> [{"id", "version", "titre", "variable", "date"}]"""
    from excel2suso.moteur.headquarters import ClientHeadquarters
    return ClientHeadquarters(url, login, mot_de_passe, espace).questionnaires()


def importer_depuis_headquarters(url, espace, login, mot_de_passe, qid, version, dossier, progression=None,
                                 designer=None):
    """Récupération d'un questionnaire depuis Headquarters. -> (Projet, RapportImport)
    designer : (url, identifiant, mot de passe) du Designer s'ils sont connus, pour compléter le questionnaire."""
    from excel2suso.moteur.headquarters import ClientHeadquarters, importer_headquarters
    client = ClientHeadquarters(url, login, mot_de_passe, espace)
    return importer_headquarters(client, qid, version, dossier, progression, designer=designer)


def identifiants_designer(reglages):
    """Identifiants du Designer connus de l'application (mot de passe mémorisé dans le trousseau), ou None."""
    from excel2suso.moteur.constantes import DESIGNER_URL
    from . import trousseau
    url, login = reglages.get("designer", DESIGNER_URL), reglages.get("login", "")
    mdp = trousseau.lire(url, login) if login else ""
    return (url, login, mdp) if login and mdp else None


# ------------------------------------------------------------------ KoboToolbox (XLSForm)
def _client_kobo(c, journal=None):
    from excel2suso.moteur.kobo import ClientKobo
    return ClientKobo(c.get("url"), jeton=c.get("jeton") or None, login=c.get("login") or None,
                      mot_de_passe=c.get("mdp") or None, journal=journal)


def lister_kobo(connexion, recherche=""):
    """Formulaires du compte KoboToolbox -> [{"id", "titre", "date", "deploye", "proprietaire"}]"""
    return _client_kobo(connexion).formulaires(recherche)


def exporter_xlsform(projet_valide, chemin, titre=None, variable=None):
    """Classeur excel2suso -> XLSForm (tables et images écrites à côté). -> (remarques, fichiers joints)"""
    from excel2suso.moteur.xlsform_export import ExportXlsform
    e = ExportXlsform(projet_valide, titre, variable).executer()
    remarques = e.ecrire(chemin)
    return remarques, e.fichiers_joints


def envoyer_vers_kobo(connexion, projet_valide, uid=None, titre=None, variable=None, deployer=True, journal=None,
                      forcer=False):
    """XLSForm envoyé à KoboToolbox (création, ou remplacement si uid), fichiers joints, déploiement.
    -> {"uid", "lien", "remarques"} ; {"homonymes": [...]} si un formulaire du compte porte déjà ce titre."""
    import tempfile
    from pathlib import Path
    journal = journal or (lambda m: None)
    client = _client_kobo(connexion, journal)
    if not uid and not forcer:
        memes = client.homonymes(titre)
        if memes:
            return {"homonymes": memes}
    dossier = Path(tempfile.mkdtemp(prefix="excel2suso-kobo-"))
    chemin = dossier / f"{(variable or 'questionnaire')}.xlsx"
    journal("Conversion en XLSForm…")
    remarques, joints = exporter_xlsform(projet_valide, str(chemin), titre, variable)
    uid = client.envoyer(str(chemin), uid=uid, joints=joints, deployer=deployer)
    return {"uid": uid, "lien": client.lien(uid), "remarques": remarques}


def importer_depuis_kobo(connexion, uid, dossier):
    """Formulaire KoboToolbox -> (Projet, RapportImport) ; XLSForm et fichiers joints enregistrés dans dossier."""
    from pathlib import Path
    from excel2suso.moteur.xlsform import importer_xlsform
    client = _client_kobo(connexion)
    contenu = client.telecharger_xlsform(uid)
    if contenu[:2] != b"PK":
        from excel2suso.moteur.kobo import ErreurKobo
        raise ErreurKobo("KoboToolbox a renvoyé un classeur .xls ancien format : téléchargez le formulaire depuis "
                         "KoboToolbox (XLS), enregistrez-le en .xlsx dans Excel, puis « Importer un XLSForm »")
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    chemin = d / f"kobo_{uid}.xlsx"
    chemin.write_bytes(contenu)
    client.recuperer_joints(uid, d)
    return importer_xlsform(str(chemin))
