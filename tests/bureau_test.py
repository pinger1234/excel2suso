"""Application de bureau sans écran (Qt « offscreen »), avec le faux Designer et le faux Headquarters :

  1. mot de passe gardé dans le trousseau, oublié après 2 jours sans utilisation, échéance repoussée à l'usage ;
  2. classeur lié à son questionnaire du Designer : le prochain envoi le met à jour ;
  3. « Nouveau » avec un titre déjà présent dans le compte : proposition de mise à jour (pas de doublon) ;
  4. listes de questionnaires du Designer et de Headquarters, avec recherche.

    python tests/bureau_test.py
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import keyring  # noqa: E402
from keyring.backend import KeyringBackend  # noqa: E402


class TrousseauMemoire(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.d = {}

    def get_password(self, service, nom):
        return self.d.get((service, nom))

    def set_password(self, service, nom, mdp):
        self.d[(service, nom)] = mdp

    def delete_password(self, service, nom):
        self.d.pop((service, nom), None)


TROUSSEAU = TrousseauMemoire()
keyring.set_keyring(TROUSSEAU)

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import faux_designer  # noqa: E402
from excel2suso.interface.modeles import Reglages, trousseau  # noqa: E402

ECHECS = []


def verifier(libelle, obtenu, attendu):
    if obtenu != attendu:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, "— obtenu", repr(obtenu), "attendu", repr(attendu))


def attendre(condition, ms=60000):
    fin = QTimer()
    fin.setSingleShot(True)
    fin.start(ms)
    while fin.isActive() and not condition():
        app.processEvents()
    return condition()


# ------------------------------------------------------------------ 1. mot de passe gardé 2 jours
maintenant = [1_800_000_000.0]
trousseau.HORLOGE = lambda: maintenant[0]
URL = "http://127.0.0.1:8794"
trousseau.memoriser(URL, "moi", "secret")
verifier("mot de passe relu", trousseau.lire(URL, "moi"), "secret")
maintenant[0] += 47 * 3600
verifier("encore là après 47 h", trousseau.lire(URL, "moi"), "secret")
trousseau.apres_connexion(URL, "moi", "secret", True)        # utilisation : échéance repoussée
maintenant[0] += 47 * 3600
verifier("échéance repoussée par l'utilisation", trousseau.lire(URL, "moi"), "secret")
maintenant[0] += 2 * 3600
verifier("oublié après 2 jours sans utilisation", trousseau.lire(URL, "moi"), "")
verifier("effacé du trousseau", TROUSSEAU.d, {})
trousseau.memoriser("https://hq.exemple", "api", "hq-secret", service="hq")
verifier("Headquarters : clé séparée", (trousseau.lire("https://hq.exemple", "api", "hq"),
                                         trousseau.lire("https://hq.exemple", "api")), ("hq-secret", ""))
trousseau.apres_connexion("https://hq.exemple", "api", "hq-secret", False, service="hq")
verifier("case décochée : oublié", trousseau.lire("https://hq.exemple", "api", "hq"), "")
TROUSSEAU.set_password("excel2suso", f"{URL}|ancien", "mdp-v2")       # format de la version 2.0
verifier("ancien format repris", trousseau.lire(URL, "ancien"), "mdp-v2")
maintenant[0] += 2 * 24 * 3600 + 1
verifier("ancien format : oublié 2 jours après", trousseau.lire(URL, "ancien"), "")

# ------------------------------------------------------------------ fenêtre
REGLAGES = Path(tempfile.mkdtemp()) / "reglages.json"
Reglages.chemin = staticmethod(lambda: REGLAGES)
app = QApplication(sys.argv)
faux_designer.start(8794)
from excel2suso.interface.vues import import_pdf  # noqa: E402
from excel2suso.interface.vues.fenetre import FenetrePrincipale  # noqa: E402

f = FenetrePrincipale()
f.show()
dossier = Path(tempfile.mkdtemp())
f.exemple()
chemin = dossier / "enquete.xlsx"
f.document.chemin = str(chemin)
f._ecrire(str(chemin))
f.verifier()
page = f.pages["envoi"]
page.actualiser(f.rapport)
page.url.setText(URL)
page.login.setText("moi")
page.mdp.setText("secret")
verifier("nouveau classeur : mode Nouveau", page.mode, "nouveau")
page.titre_q.setText("Enquête de test")
page.variable_q.setText("enquete_test")

# ------------------------------------------------------------------ 2. envoi puis lien classeur -> questionnaire
page.envoyer()
attendre(lambda: page.fil is None)
qid = page._qid()
verifier("questionnaire créé et lié", bool(qid) and page.mode == "remplacer", True)
verifier("mot de passe gardé après l'envoi", trousseau.lire(URL, "moi"), "secret")
lies = f.reglages.get("questionnaires_lies") or {}
verifier("lien enregistré pour ce classeur", lies.get(str(chemin.resolve())), qid)
page._classeur = None
page.qid.setText("")
page.choisir_mode("nouveau")
page.actualiser(f.rapport)
verifier("classeur rouvert : mise à jour de son questionnaire", (page.mode, page._qid()), ("remplacer", qid))
autre = dossier / "autre.xlsx"
f.document.chemin = str(autre)
page.actualiser(f.rapport)
verifier("autre classeur : pas de questionnaire repris par erreur", (page.mode, page.qid.text()), ("nouveau", ""))

# ------------------------------------------------------------------ 3. même titre déjà dans le compte
propositions = []
page._proposer_homonyme = lambda memes: propositions.append(memes)
page.titre_q.setText("Enquête de test")
page.variable_q.setText("enquete_test_2")
nb_avant = len(faux_designer.S["qs"])
page.envoyer()
attendre(lambda: page.fil is None)
verifier("homonyme proposé au lieu d'une copie", [p[0]["id"] for p in propositions], [qid])
verifier("aucun questionnaire créé", len(faux_designer.S["qs"]), nb_avant)

# ------------------------------------------------------------------ 4. listes avec recherche
faux_designer.S["qs"][next(iter(faux_designer.S["qs"]))]  # noqa: B018
from excel2suso.interface.vues.choix_questionnaire import DialogueChoixQuestionnaire, ListeRecherche, libelle_designer  # noqa: E402

import excel2suso.moteur.designer as module_designer  # noqa: E402
client = module_designer.ClientDesigner(URL, "moi", "secret")
client.creer_questionnaire("Recensement agricole 2027", "rga")
client.creer_questionnaire("Enquête ménages", "menages")
choisi = []


def accepter(self):
    self.liste.recherche.setText("agricole")
    choisi.append(self.liste.liste.count() - sum(self.liste.liste.item(i).isHidden()
                                                   for i in range(self.liste.liste.count())))
    return 1


DialogueChoixQuestionnaire.exec = accepter
q = import_pdf.choisir_dans_designer(f, URL, "moi", "secret")
verifier("liste du Designer filtrée par la recherche", (choisi, q and q["titre"]), ([1], "Recensement agricole 2027"))
lr = ListeRecherche()
lr.remplir([{"titre": "Enquête Ménages", "id": "1"}, {"titre": "Recensement", "id": "2"}], libelle_designer)
lr.recherche.setText("menages")
verifier("recherche sans accents ni casse", lr.selection()["id"], "1")
lr.recherche.setText("introuvable")
verifier("aucun résultat : aucune sélection", lr.selection(), None)

# ------------------------------------------------------------------ 4 bis. import depuis le Designer
# Fenêtre de connexion détruite dès sa fermeture, pendant que l'import tourne (cas vu sous Windows) : le mot de passe
# est quand même gardé et le classeur chargé, sans « Internal C++ object already deleted ».
import shiboken6  # noqa: E402
from PySide6.QtWidgets import QFileDialog  # noqa: E402
ERREURS_QT = []
_crochet = sys.excepthook
sys.excepthook = lambda t, v, tb: (ERREURS_QT.append(f"{t.__name__}: {v}"), _crochet(t, v, tb))


def detruire_a_la_fermeture(dialogue):
    QTimer.singleShot(0, lambda: shiboken6.isValid(dialogue) and shiboken6.delete(dialogue))


def import_designer_exec(self):
    self.url.setText(URL)
    self.login.setText("moi")
    self.mdp.setText("secret")
    self.memoire.setChecked(True)
    self.lien.setText(qid)
    detruire_a_la_fermeture(self)
    return 1


trousseau.oublier(URL, "moi", "designer")
import_pdf.DialogueImportDesigner.exec = import_designer_exec
import_pdf.DialogueRapportImport.exec = lambda self: 0
f._peut_abandonner = lambda: True
classeur_importe = dossier / "importe_designer.xlsx"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(classeur_importe), ""))
f.importer_designer()
attendre(lambda: f._fil_import.isFinished() and f.document.chemin == str(classeur_importe))
verifier("import Designer : fenêtre détruite pendant l'import, aucune erreur", ERREURS_QT, [])
verifier("import Designer : classeur chargé et enregistré", (f.document.chemin, classeur_importe.exists()),
         (str(classeur_importe), True))
verifier("import Designer : mot de passe gardé", trousseau.lire(URL, "moi", "designer"), "secret")

import faux_headquarters  # noqa: E402
faux_headquarters.start(8795)
d = import_pdf.DialogueImportHeadquarters(f, f.reglages)
d.url.setText("http://127.0.0.1:8795")
d.espace.setText(faux_headquarters.ESPACE)
d.login.setText(faux_headquarters.LOGIN)
d.mdp.setText(faux_headquarters.MDP)
d.lister()
total = d.choix.liste.count()
d.choix.recherche.setText("zzz-aucun")
verifier("Headquarters : liste puis recherche", (total > 0, d.selection()), (True, None))
d.choix.recherche.setText("")
verifier("Headquarters : sélection", d.selection() is not None, True)
verifier("Headquarters : mot de passe gardé après la liste",
         trousseau.lire("http://127.0.0.1:8795", faux_headquarters.LOGIN, "hq"), faux_headquarters.MDP)

# ------------------------------------------------------------------ 5. KoboToolbox
import faux_kobo  # noqa: E402
from excel2suso.interface.vues import kobo as vue_kobo  # noqa: E402
faux_kobo.start(8797)
URL_KOBO = "http://127.0.0.1:8797"
f.document.chemin = str(chemin)
remarques_vues = []
vue_kobo.dialogue_remarques = lambda parent, titre, remarques, lien=None: remarques_vues.append((titre, lien))
choix_kobo = {"remplacer": False, "titre": None}


def dialogue_kobo_exec(self):
    self.url.setEditText(URL_KOBO)
    self.login.setText(faux_kobo.LOGIN)
    self.mdp.setText(faux_kobo.MDP)
    self.lister()
    if self.mode == "envoi":
        if choix_kobo["remplacer"]:
            self.choix.liste.setCurrentRow(0)
            self._choix_change()
        else:
            self.nouveau.setChecked(True)
    if choix_kobo["titre"]:
        self.choix.recherche.setText(choix_kobo["titre"])
    self._valider()
    detruire_a_la_fermeture(self)                 # comme l'import depuis le Designer : fenêtre détruite pendant
    return self.result()


vue_kobo.DialogueKobo.exec = dialogue_kobo_exec
f.envoyer_kobo()
attendre(lambda: f._fil_import.isFinished() and bool(remarques_vues))
uid = next(iter(faux_kobo.S["assets"]), None)
verifier("bureau : formulaire envoyé à KoboToolbox et déployé",
         (uid is not None, uid and faux_kobo.S["assets"][uid]["deployed_version"]), (True, "v1"))
verifier("bureau : lien vers le formulaire", remarques_vues[-1][1], f"{URL_KOBO}/#/forms/{uid}/summary")
verifier("bureau : mot de passe KoboToolbox gardé", trousseau.lire(URL_KOBO, faux_kobo.LOGIN, "kobo"), faux_kobo.MDP)
choix_kobo["remplacer"] = True
f.envoyer_kobo()
attendre(lambda: f._fil_import.isFinished() and len(remarques_vues) == 2)
verifier("bureau : remplacement sans copie", (len(faux_kobo.S["assets"]), faux_kobo.S["assets"][uid]["deployed_version"]),
         (1, "v2"))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(dossier))
import_pdf.DialogueRapportImport.exec = lambda self: 0
avant = f.document.chemin
f.importer_kobo()
attendre(lambda: f._fil_import.isFinished() and f.document.chemin != avant)
verifier("bureau : classeur récupéré enregistré à côté de ses fichiers", Path(f.document.chemin).exists(), True)
f.verifier()
verifier("bureau : formulaire récupéré depuis KoboToolbox, valide", f.rapport.ok, True)
if not f.rapport.ok:
    print([p.message for p in f.rapport.problemes][:10])
verifier("bureau : XLSForm récupéré enregistré", (dossier / f"kobo_{uid}.xlsx").exists(), True)
verifier("KoboToolbox : fenêtres détruites pendant l'envoi et l'import, aucune erreur", ERREURS_QT, [])

if ECHECS:
    sys.exit(f"{len(ECHECS)} échec(s)")
print("OK : application de bureau (mot de passe, mise à jour, recherche, KoboToolbox)")
