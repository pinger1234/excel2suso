"""KoboToolbox (faux serveur KPI v2) : connexion par jeton ou par identifiants, envoi d'un classeur (création,
fichiers joints, déploiement), formulaire de même titre, remplacement et redéploiement, liste avec recherche,
récupération d'un formulaire en classeur excel2suso valide.

    python tests/kobo_test.py
"""
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import apercu_banc  # noqa: E402
import faux_kobo  # noqa: E402
from excel2suso.interface.modeles.envoi import envoyer_vers_kobo, importer_depuis_kobo, lister_kobo  # noqa: E402
from excel2suso.moteur.kobo import ClientKobo, ErreurKobo  # noqa: E402
from excel2suso.moteur.validation import Validateur  # noqa: E402

ECHECS = []


def verifier(libelle, obtenu, attendu):
    if obtenu != attendu:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, "— obtenu", repr(obtenu), "attendu", repr(attendu))


faux_kobo.start(8799)
URL = "http://127.0.0.1:8799"
JETON = {"url": URL, "jeton": faux_kobo.JETON}
IDENTIFIANTS = {"url": URL, "login": faux_kobo.LOGIN, "mdp": faux_kobo.MDP}

# connexion
verifier("jeton obtenu avec l'identifiant et le mot de passe", ClientKobo(URL, login="kobo", mot_de_passe="motdepasse").jeton,
         faux_kobo.JETON)
for mauvais in ({"jeton": "faux"}, {"login": "kobo", "mot_de_passe": "non"}):
    try:
        ClientKobo(URL, **mauvais)
        verifier(f"connexion refusée {mauvais}", "acceptée", "refusée")
    except ErreurKobo as e:
        verifier(f"connexion refusée {mauvais}", "refusé" in str(e), True)

# envoi : création, fichiers joints, déploiement
valide = Validateur(apercu_banc.projet(tempfile.mkdtemp())).valider()
r = envoyer_vers_kobo(JETON, valide, titre="Banc d'essai", variable="banc")
uid = r.get("uid")
a = faux_kobo.S["assets"].get(uid, {})
verifier("formulaire créé", bool(uid) and a.get("name") == "Banc d'essai", True)
verifier("fichiers joints (table et image)", sorted(f["nom"] for f in a.get("files", {}).values()), ["logo.png", "prix.csv"])
verifier("formulaire déployé", a.get("deployed_version"), "v1")
verifier("lien vers le formulaire", r["lien"], f"{URL}/#/forms/{uid}/summary")
verifier("remarques de conversion", any("avertissement" in m for m in r["remarques"]), True)

# même titre : proposition au lieu d'une copie
r2 = envoyer_vers_kobo(IDENTIFIANTS, valide, titre="  banc d'essai ", variable="banc")
verifier("même titre : homonyme proposé", [h["id"] for h in r2.get("homonymes", [])], [uid])
verifier("même titre : rien de créé", len(faux_kobo.S["assets"]), 1)

# remplacement et redéploiement (PATCH avec version_id)
r3 = envoyer_vers_kobo(JETON, valide, uid=uid, titre="Banc d'essai", variable="banc")
verifier("remplacement du même formulaire", (r3["uid"], len(faux_kobo.S["assets"])), (uid, 1))
verifier("redéployé dans sa nouvelle version", faux_kobo.S["assets"][uid]["deployed_version"], "v2")
verifier("fichiers joints remplacés, pas doublés", len(faux_kobo.S["assets"][uid]["files"]), 2)

# liste avec recherche
faux_kobo.nouvel_asset("Enquête ménages", faux_kobo.S["assets"][uid]["xlsform"])
verifier("liste des formulaires", sorted(f["titre"] for f in lister_kobo(JETON)), ["Banc d'essai", "Enquête ménages"])
verifier("recherche dans la liste", [f["titre"] for f in lister_kobo(JETON, "ménages")], ["Enquête ménages"])

# récupération : classeur excel2suso valide, fichiers joints compris
dossier = tempfile.mkdtemp()
projet, rapport = importer_depuis_kobo(JETON, uid, dossier)
v2 = Validateur(projet).valider()
verifier("récupération : classeur valide avec table et image", ("prix" in v2.tables, "logo" in v2.images), (True, True))
verifier("récupération : questions reprises", sum(1 for it in v2.items if it.get("variable") == "r_adultes"), 1)
try:
    importer_depuis_kobo(JETON, "inexistant", dossier)
    verifier("formulaire inconnu", "importé", "erreur")
except ErreurKobo as e:
    verifier("formulaire inconnu : message clair", "introuvable" in str(e) or "classeur" in str(e), True)

# ligne de commande : export XLSForm, envoi (jeton dans KOBO_TOKEN), liste, récupération
import subprocess  # noqa: E402
d = tempfile.mkdtemp()
classeur = os.path.join(d, "exemple.xlsx")
env = dict(os.environ, KOBO_TOKEN=faux_kobo.JETON, PYTHONPATH=RACINE)


def cli(*args):
    return subprocess.run([sys.executable, "-m", "excel2suso", *args], capture_output=True, text=True, env=env, cwd=d)


cli(classeur, "--modele")
p = cli(classeur, "--xlsform", os.path.join(d, "formulaire.xlsx"))
verifier("CLI --xlsform", (p.returncode, os.path.exists(os.path.join(d, "formulaire.xlsx"))), (0, True))
p = cli(classeur, "--vers-kobo", "--kobo", URL, "--titre", "Exemple CLI")
verifier("CLI --vers-kobo", (p.returncode, "Formulaire envoyé" in p.stdout), (0, True))
p = cli(classeur, "--vers-kobo", "--kobo", URL, "--titre", "Exemple CLI")
verifier("CLI --vers-kobo, même titre : refus expliqué", (p.returncode != 0, "--kobo-formulaire" in p.stderr), (True, True))
p = cli(classeur, "--depuis-kobo", "liste", "--kobo", URL)
verifier("CLI --depuis-kobo liste", "Exemple CLI" in p.stdout, True)
uid_cli = next(f["id"] for f in lister_kobo(JETON, "Exemple CLI"))
p = cli(os.path.join(d, "recupere.xlsx"), "--depuis-kobo", f"{URL}/#/forms/{uid_cli}/summary", "--kobo", URL)
verifier("CLI --depuis-kobo (lien)", (p.returncode, os.path.exists(os.path.join(d, "recupere.xlsx"))), (0, True))
if p.returncode:
    print(p.stdout[-800:], p.stderr[-800:])

if ECHECS:
    sys.exit(f"{len(ECHECS)} échec(s)")
print("OK : KoboToolbox (envoi, remplacement, déploiement, fichiers joints, liste, récupération)")
