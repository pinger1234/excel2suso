#!/usr/bin/env python3
"""Test d'intégration avec un vrai Designer (facultatif, à lancer à la main avant une diffusion).

À utiliser avec un compte de TEST : le script crée un questionnaire « excel2suso – test d'intégration … »
(il ne touche à aucun autre questionnaire) et le laisse dans le compte pour qu'on puisse l'inspecter.

    set SUSO_TEST_URL=https://designer.mysurvey.solutions
    set SUSO_TEST_LOGIN=mon_compte_de_test
    set SUSO_PASSWORD=...
    python tests/integration_designer.py

Étapes vérifiées :
  1. création d'un questionnaire et envoi de l'exemple complet (tous les types, cascades, rosters,
     macros, tables, images, traductions, règles critiques) ;
  2. compilation par le Designer : aucune erreur ;
  3. mise à jour (« remplacer ») : même nombre d'éléments, pas de doublons ;
  4. erreur volontaire : la compilation la signale ET la rattache à la bonne ligne du classeur ;
  5. import du questionnaire depuis le Designer : le classeur obtenu est valide et contient les mêmes
     questions (variable et type) que l'original ; renvoi de ce classeur puis compilation sans erreur.
Code de sortie 0 si tout passe, 1 sinon.
"""

import datetime
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from excel2suso.moteur.classeur import Classeur  # noqa: E402
from excel2suso.moteur.compilation import compiler  # noqa: E402
from excel2suso.moteur.designer import ClientDesigner  # noqa: E402
from excel2suso.moteur.designer_import import importer_designer  # noqa: E402
from excel2suso.moteur.envoi import Envoi  # noqa: E402
from excel2suso.moteur.validation import Validateur  # noqa: E402

ECHECS = []


def etape(titre):
    print(f"\n== {titre}")


def verifier(condition, message):
    print(("  ok   " if condition else "  ÉCHEC ") + message)
    if not condition:
        ECHECS.append(message)
    return condition


def envoyer(client, projet, qid, mode):
    Envoi(client, projet, qid, mode,
          progression=lambda k, n: print(f"\r  {k}/{n} commandes", end="", flush=True),
          journal=lambda m: print("\n  " + m)).executer()
    print()


def questions(projet):
    return sorted((r["variable"].lower(), r["type"]) for r in projet.items
                  if r.get("variable") and r["type"] not in ("section", "sous_section", "roster", "fin",
                                                           "texte_statique", "couverture"))


def main():
    url = os.environ.get("SUSO_TEST_URL", "https://designer.mysurvey.solutions")
    login, mdp = os.environ.get("SUSO_TEST_LOGIN"), os.environ.get("SUSO_PASSWORD")
    if not (login and mdp):
        sys.exit("Définissez SUSO_TEST_LOGIN et SUSO_PASSWORD (compte de test), et SUSO_TEST_URL si besoin.")
    dossier = Path(tempfile.mkdtemp(prefix="excel2suso_integration_"))
    print(f"Dossier de travail : {dossier}")
    client = ClientDesigner(url, login, mdp, journal=lambda m: print("  " + m))

    etape("1. Création et envoi de l'exemple")
    classeur = dossier / "exemple.xlsx"
    Classeur.ecrire_modele(str(classeur), exemple=True)
    projet = Validateur(Classeur.lire(str(classeur))).valider()
    horodatage = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    qid = client.creer_questionnaire(f"excel2suso – test d'intégration {horodatage}", "excel2suso_test")
    print(f"  questionnaire : {url}/q/details/{qid}")
    envoyer(client, projet, qid, "nouveau")
    infos = client.infos(qid)
    verifier(len(infos.get("chapters", [])) >= 3, f"{len(infos.get('chapters', []))} sections créées")

    etape("2. Compilation")
    r = compiler(client, qid, projet)
    verifier(r.ok, r.texte() if not r.ok else "compilation réussie")

    etape("3. Mise à jour (remplacer)")
    envoyer(client, projet, qid, "remplacer")
    infos2 = client.infos(qid)
    verifier(len(infos2.get("chapters", [])) == len(infos.get("chapters", [])), "même nombre de sections")
    verifier(len(infos2.get("macros", [])) == len(infos.get("macros", [])), "macros sans doublons")
    r = compiler(client, qid, projet)
    verifier(r.ok, "compilation réussie après mise à jour" if r.ok else r.texte())

    etape("4. Erreur volontaire rattachée à sa ligne")
    lignes = Classeur.lire(str(classeur))
    cible = next(r for r in lignes.questions if r.get("type") == "entier" and r.get("variable"))
    cible["condition"] = "variable_qui_n_existe_pas > 0"
    projet_faux = Validateur(lignes, verifier_expressions=False).valider()   # l'outil l'aurait signalée
    ligne = next(r["_ligne"] for r in projet_faux.items if r.get("variable") == cible["variable"])
    envoyer(client, projet_faux, qid, "remplacer")
    r = compiler(client, qid, projet_faux)
    lignes_signalees = {e.ligne for m in r.erreurs for e in m.elements}
    verifier(not r.ok, f"erreur signalée ({len(r.erreurs)})")
    verifier(ligne in lignes_signalees,
             f"rattachée à la ligne {ligne} (lignes signalées : {sorted(x for x in lignes_signalees if x)})")

    etape("5. Import depuis le Designer et aller-retour")
    envoyer(client, projet, qid, "remplacer")
    retour = dossier / "importe" / "importe.xlsx"
    retour.parent.mkdir()
    projet_importe, rapport = importer_designer(client, qid, str(retour.parent))
    Classeur.ecrire(str(retour), projet_importe)
    print("  " + rapport.texte().replace("\n", "\n  "))
    try:
        projet_relu = Validateur(Classeur.lire(str(retour))).valider()
        verifier(True, "classeur importé valide")
    except Exception as e:  # noqa: BLE001
        verifier(False, f"classeur importé invalide : {e}")
        projet_relu = None
    if projet_relu:
        avant, apres = questions(projet), questions(projet_relu)
        manquantes, ajoutees = set(avant) - set(apres), set(apres) - set(avant)
        verifier(not manquantes and not ajoutees,
                 f"{len(apres)} questions identiques" if not (manquantes or ajoutees)
                 else f"différences : manquantes {sorted(manquantes)}, en plus {sorted(ajoutees)}")
        envoyer(client, projet_relu, qid, "remplacer")
        r = compiler(client, qid, projet_relu)
        verifier(r.ok, "le classeur importé se renvoie et compile" if r.ok else r.texte())

    print(f"\n{'Tout est passé.' if not ECHECS else f'{len(ECHECS)} échec(s).'}  Questionnaire de test : "
          f"{url}/q/details/{qid}")
    sys.exit(1 if ECHECS else 0)


if __name__ == "__main__":
    main()
