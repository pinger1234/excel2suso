"""Le moteur avec le remplaçant de requests du navigateur (excel2suso/web/requetes_navigateur.py), en CPython :
envoi, compilation, réimport et liste Headquarters contre les faux serveurs, avec le transport urllib."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from excel2suso.web import requetes_navigateur as R  # noqa: E402

sys.modules["requests"] = R
R.definir_transport(R.transport_urllib)

import threading  # noqa: E402

import faux_designer  # noqa: E402
from excel2suso.web import operations, taches  # noqa: E402


class Suivi:
    def __init__(self):
        self.messages, self.max, self.progres, self.ok = [], 0, 0, None
        self.arret = threading.Event()

    def journal(self, texte, style=None):
        self.messages.append(texte)


faux_designer.start(8799)
time.sleep(0.3)
URL = "http://127.0.0.1:8799"
assert taches.connexion({"url": URL, "login": "moi", "mdp": "secret"})["ok"]
assert not taches.connexion({"url": URL, "login": "moi", "mdp": "faux"})["ok"]
ex = operations.moteur("exemple", {})
t = Suivi()
r = taches.envoi({"etat": ex["etat"], "images": ex["images"], "url": URL, "login": "moi", "mdp": "secret",
                  "mode": "nouveau", "titre": "Test", "variable": "test"}, t)
assert t.ok, t.messages[-5:]
assert r["compilation"]["ok"], r["compilation"]
print("envoi :", r["qid"], r["compilation"]["resume"])
t = Suivi()
r2 = taches.compiler({"etat": ex["etat"], "images": ex["images"], "url": URL, "login": "moi", "mdp": "secret",
                      "qid": r["qid"]}, t)
assert r2["compilation"]["ok"], r2
print("compilation :", r2["compilation"]["resume"])
t = Suivi()
r3 = taches.envoi({"etat": ex["etat"], "images": ex["images"], "url": URL, "login": "moi", "mdp": "secret",
                   "mode": "remplacer", "qid": r["qid"]}, t)
assert t.ok, t.messages[-5:]
print("mise à jour (remplacer) :", r3["compilation"]["resume"])
t = Suivi()
imp = taches.import_designer({"url": URL, "login": "moi", "mdp": "secret", "lien": URL + "/q/details/" + r["qid"]}, t)
v = operations.moteur("verifier", {"etat": imp["etat"], "images": imp["images"]})
assert v["ok"], v["problemes"][:3]
# variables calculées : nom, expression, type et libellé repris tels qu'envoyés
CHAMPS_VAR = ("variable", "expression", "type_variable", "etiquette")
avant = [tuple(q.get(k, "") for k in CHAMPS_VAR) for q in ex["etat"]["questions"] if q.get("type") == "variable"]
apres = [tuple(q.get(k, "") for k in CHAMPS_VAR) for q in imp["etat"]["questions"] if q.get("type") == "variable"]
assert avant and apres == avant, (avant, apres)
print("réimport :", len(imp["etat"]["questions"]), "lignes, images :", sorted(imp["images"]),
      "; variables calculées :", ", ".join(f"{n} = {e}" for n, e, *_ in apres))
print("OK")

import faux_headquarters  # noqa: E402
faux_headquarters.start(8797)
time.sleep(0.3)
HQ = "http://127.0.0.1:8797"
liste = taches.lister_hq({"url": HQ, "login": faux_headquarters.LOGIN, "mdp": faux_headquarters.MDP})["questionnaires"]
assert liste and liste[0]["id"], liste
t = Suivi()
imp = taches.import_hq({"url": HQ, "login": faux_headquarters.LOGIN, "mdp": faux_headquarters.MDP,
                        "qid": liste[0]["id"], "version": liste[0]["version"]}, t)
print("Headquarters :", len(liste), "questionnaire(s), import de", len(imp["etat"]["questions"]), "lignes")
print("OK (Headquarters)")

# KoboToolbox par le même chemin que le navigateur : jeton demandé avec l'identifiant (auth de la requête),
# envoi multipart, fichiers joints, redéploiement (PATCH), sans les cookies du navigateur
import faux_kobo  # noqa: E402
faux_kobo.start(8796)
time.sleep(0.3)
KOBO = {"url": "http://127.0.0.1:8796", "login": faux_kobo.LOGIN, "mdp": faux_kobo.MDP}
requetes = []
R.definir_transport(lambda q: (requetes.append(q), R.transport_urllib(q))[1])
t = Suivi()
r = taches.kobo_envoi(dict(KOBO, etat=ex["etat"], images=ex["images"], titre="Formulaire web"), t)
assert r.get("uid") and faux_kobo.S["assets"][r["uid"]]["deployed_version"] == "v1", r
assert all(q.get("cookies") is False for q in requetes), "cookies du navigateur envoyés à KoboToolbox"
r2 = taches.kobo_envoi(dict(KOBO, etat=ex["etat"], images=ex["images"], titre="Formulaire web", uid=r["uid"]), t)
assert faux_kobo.S["assets"][r["uid"]]["deployed_version"] == "v2" and r2["uid"] == r["uid"]
assert taches.kobo_envoi(dict(KOBO, etat=ex["etat"], images=ex["images"], titre="Formulaire web"), Suivi())["homonymes"]
liste = taches.lister_kobo(KOBO)["formulaires"]
imp = taches.kobo_import(dict(KOBO, uid=liste[0]["id"]), Suivi())
assert len(imp["etat"]["questions"]) > 20 and "logo.png" in imp["images"], sorted(imp["images"])
print("KoboToolbox :", len(liste), "formulaire(s), envoi, redéploiement, récupération de", len(imp["etat"]["questions"]),
      "lignes")
print("OK (KoboToolbox)")
