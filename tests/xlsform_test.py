"""Conversion ODK / KoboToolbox (XLSForm) : expressions, classeur obtenu valide, envoi au faux Designer.

    python tests/xlsform_test.py"""
import os
import sys
import tempfile
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.join(RACINE, "tests"))

import xlsform_exemple  # noqa: E402
from excel2suso.moteur.classeur import Classeur  # noqa: E402
from excel2suso.moteur.xlsform import Traducteur, est_xlsform, importer_xlsform  # noqa: E402
from excel2suso.web import pont  # noqa: E402
from excel2suso.web.operations import moteur  # noqa: E402

# --- expressions XPath -> C#
ctx = {"age": {"variable": "age", "type": "entier", "codes": {}},
       "sexe": {"variable": "sexe", "type": "choix_unique", "codes": {"m": 1, "f": 2}},
       "biens": {"variable": "biens", "type": "choix_multiple", "codes": {"radio": 1, "tv": 2}},
       "nom": {"variable": "nom", "type": "texte", "codes": {}}}
t = Traducteur(ctx)
CAS = [
    ("${age} >= 15 and ${sexe} = 'f'", "age >= 15 && sexe == 2"),
    ("selected(${biens}, 'tv') or ${age} < '5'", "biens.Contains(2) || age < 5"),
    ("not(selected(${sexe}, 'm'))", "!(sexe == 1)"),
    ("count-selected(${biens}) > 1", "biens.Length > 1"),
    ("${nom} != ''", "IsAnswered(nom)"),
    (". >= 0 and . <= 120", "self >= 0 && self <= 120"),
    ("if(${age} > 17, 'adulte', 'enfant')", '(age > 17 ? "adulte" : "enfant")'),
    ("string-length(.) > 2", '(self ?? "").Length > 2'),
    ("${age} div 2 mod 3", "age / 2 % 3"),
    ("today()", "DateTime.Today"),
]
for xpath, attendu in CAS:
    obtenu, doutes = t.traduire(xpath, soi="age")
    assert obtenu == attendu, f"{xpath!r} -> {obtenu!r}, attendu {attendu!r}"
    assert not doutes, (xpath, doutes)
print(f"expressions : {len(CAS)} cas OK")

# --- conversion complète
dossier = tempfile.mkdtemp()
formulaire = xlsform_exemple.ecrire(os.path.join(dossier, "formulaire.xlsx"))
assert est_xlsform(formulaire)
projet, rapport = importer_xlsform(formulaire)
etat = pont.etat_depuis_projet(projet)
v = moteur("verifier", {"etat": etat, "images": {}})
assert v["ok"], v["problemes"][:5]
types = {l["variable"]: l["type"] for l in projet.questions if l.get("variable")}
assert types["commune"] == "choix_unique" and types["membres"] == "roster" and types["nb_enfants"] == "variable"
commune = next(l for l in projet.questions if l.get("variable") == "commune")
assert commune["cascade_de"] == "region" and "|1" in commune["modalites"], commune
assert projet.traductions["langues"] == ["English"] and projet.traductions["lignes"]
print(f"conversion : {len(projet.questions)} lignes, vérification OK, {len(projet.traductions['lignes'])} traductions")

# le classeur écrit se relit à l'identique et n'est pas pris pour un XLSForm
sortie = os.path.join(dossier, "questionnaire.xlsx")
Classeur.ecrire(sortie, projet)
assert not est_xlsform(sortie)
relu = Classeur.lire(sortie)
assert moteur("verifier", {"etat": pont.etat_depuis_projet(relu), "images": {}})["ok"]
print("classeur écrit et relu : OK")

# --- forme KoboToolbox : une seule langue sans suffixe, required « true », colonnes $kuid, pas de settings
import openpyxl  # noqa: E402
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "survey"
for ligne in (["type", "name", "label", "required", "relevant", "$kuid", "$autoname"],
              ["start", "start", "", "", "", "a1", "start"],
              ["select_one sn9xz71", "consent", "Acceptez-vous ?", "true", "", "a2", "consent"],
              ["integer", "Age-du-repondant", "Quel âge avez-vous ?", "true", "${consent} = 'yes'", "a3", "age"],
              ["text", "1commentaire", "Commentaires", "false", "${Age-du-repondant} > 17", "a4", "c"]):
    ws.append(ligne)
ch = wb.create_sheet("choices")
for ligne in (["list_name", "name", "label"], ["sn9xz71", "yes", "Oui"], ["sn9xz71", "no", "Non"]):
    ch.append(ligne)
kobo = os.path.join(dossier, "kobo.xlsx")
wb.save(kobo)
p2, r2 = importer_xlsform(kobo)
v2 = moteur("verifier", {"etat": pont.etat_depuis_projet(p2), "images": {}})
assert v2["ok"], v2["problemes"]
vars2 = {l.get("variable"): l for l in p2.questions}
assert vars2["Age_du_repondant"]["condition"] == "consent == 1", vars2["Age_du_repondant"]
assert vars2["v_1commentaire"]["condition"] == "Age_du_repondant > 17"
print("forme KoboToolbox : OK")

# --- extensions propres à KoboToolbox : matrice, notation, classement, pourcentage, valeur cachée
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "survey"
for ligne in (["type", "name", "label", "required", "relevant", "constraint", "default", "kobo--matrix_list",
               "kobo--score-choices", "kobo--rank-items", "kobo--rank-constraint-message"],
              ["begin_kobomatrix", "M1", "Biens du ménage", "", "", "", "", "assets", "", "", ""],
              ["select_one yn", "Q1", "Possédé ?", "true", "", "", "", "", "", "", ""],
              ["integer", "Q2", "Combien ?", "", "${Q1} = 'yes'", ". > 0", "", "", "", "", ""],
              ["end_kobomatrix", "", "", "", "", "", "", "", "", "", ""],
              ["begin_score", "services", "Notez les services", "true", "", "", "", "", "note5", "", ""],
              ["score__row", "eau", "Eau", "", "", "", "", "", "", "", ""],
              ["score__row", "sante", "Santé", "", "", "", "", "", "", "", ""],
              ["end_score", "", "", "", "", "", "", "", "", "", ""],
              ["begin_rank", "besoins", "Classez vos 2 premiers besoins", "", "", "", "", "", "", "needs",
               "Chaque besoin une seule fois"],
              ["rank__level", "besoin_1", "1er besoin", "", "", "", "", "", "", "", ""],
              ["rank__level", "besoin_2", "2e besoin", "", "", "", "", "", "", "", ""],
              ["end_rank", "", "", "", "", "", "", "", "", "", ""],
              ["percentage", "part", "Part des revenus agricoles (%)", "", "", "", "", "", "", "", ""],
              ["hidden", "projet", "", "", "", "", "LOCAGRI", "", "", "", ""],
              ["hidden", "vague", "", "", "", "", "2", "", "", "", ""]):
    ws.append(ligne)
ch = wb.create_sheet("choices")
for ligne in (["list_name", "name", "label"], ["assets", "car", "Voiture"], ["assets", "bike", "Vélo"],
              ["assets", "tv", "Télévision"], ["yn", "yes", "Oui"], ["yn", "no", "Non"],
              ["note5", "1", "Très mauvais"], ["note5", "2", "Mauvais"], ["note5", "3", "Moyen"],
              ["note5", "4", "Bon"], ["note5", "5", "Très bon"],
              ["needs", "h2o", "Eau"], ["needs", "food", "Nourriture"], ["needs", "sh", "Abri"]):
    ch.append(ligne)
kobo3 = os.path.join(dossier, "kobo_extensions.xlsx")
wb.save(kobo3)
p3, r3 = importer_xlsform(kobo3)
v3 = moteur("verifier", {"etat": pont.etat_depuis_projet(p3), "images": {}})
assert v3["ok"], v3["problemes"]
q3 = {l.get("variable"): l for l in p3.questions if l.get("variable")}
assert q3["M1"]["type"] == "roster" and q3["M1"]["liste_fixe"] == "1=Voiture; 2=Vélo; 3=Télévision", q3["M1"]
assert q3["Q2"]["condition"] == "Q1 == 1" and q3["Q2"]["validation"] == "self > 0", q3["Q2"]
assert q3["eau"]["type"] == "choix_unique" and q3["eau"].get("critique") == "oui", q3["eau"]
assert q3["sante"].get("modalites", "").startswith("1=Très mauvais") or q3["sante"].get("categories"), q3["sante"]
assert q3["besoins"]["type"] == "choix_multiple" and q3["besoins"]["ordonne"] == "oui" \
    and q3["besoins"]["max_reponses"] == "2", q3["besoins"]
assert "besoin_1" not in q3
assert q3["part"]["type"] == "entier" and q3["part"]["validation"] == "self >= 0 && self <= 100", q3["part"]
assert q3["projet"]["type"] == "variable" and q3["projet"]["expression"] == '"LOCAGRI"', q3["projet"]
assert q3["vague"]["expression"] == "2" and q3["vague"]["type_variable"] == "entier", q3["vague"]
assert not [m for m in r3.a_revoir if "sans équivalent" in m], r3.a_revoir
print("extensions KoboToolbox (matrice, notation, classement, pourcentage, valeur cachée) : OK")

# --- envoi au faux Designer
import faux_designer  # noqa: E402
from excel2suso.web import taches  # noqa: E402


class Suivi:
    def __init__(self):
        self.messages, self.max, self.progres, self.ok = [], 0, 0, None
        self.arret = threading.Event()

    def journal(self, texte, style=None):
        self.messages.append(texte)


faux_designer.start(8796)
time.sleep(0.3)
s = Suivi()
r = taches.envoi({"etat": etat, "images": {}, "url": "http://127.0.0.1:8796", "login": "moi", "mdp": "secret",
                  "mode": "nouveau", "titre": rapport.titre_questionnaire, "variable": rapport.variable_questionnaire}, s)
assert s.ok and r["compilation"]["ok"], s.messages[-5:]
print("envoi au faux Designer :", r["compilation"]["resume"])
print("OK")
