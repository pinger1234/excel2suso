"""Mise à jour d'un questionnaire déjà envoyé au Designer (faux Designer) : aucune copie, aucun reste.

  1. création puis mise à jour à l'identique : même contenu, aucun doublon ;
  2. classeur modifié (section, catégories, macro, traduction, règle retirées) : plus rien de l'ancienne version ;
  3. lecture incomplète du Designer et section ajoutée à la main : le balayage final les supprime ;
  4. liste des questionnaires du compte avec recherche, et questionnaires de même titre.

    python tests/mise_a_jour_test.py
"""
import copy
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import apercu_banc  # noqa: E402
import faux_designer  # noqa: E402
from excel2suso.moteur.designer import ClientDesigner  # noqa: E402
from excel2suso.moteur.envoi import Envoi  # noqa: E402
from excel2suso.moteur.validation import Validateur  # noqa: E402

ECHECS = []


def verifier(libelle, obtenu, attendu):
    if obtenu != attendu:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, "— obtenu", obtenu, "attendu", attendu)


def etat(qid):
    """Contenu du questionnaire dans le faux Designer, sans les identifiants des annexes."""
    q = faux_designer.S["qs"][qid]
    sections = [q["titres"].get(c) for c in q["chapters"] if c != q["cover"]]
    return {"sections": sections, "elements": len(q["ent"]), "macros": sorted(q["macros"].values()),
            "tables": sorted(q["tables"].values()), "traductions": sorted(q["trans"].values()),
            "categories": sorted(q["cats"].values()), "images": sorted(q["att"].values()),
            "regles": sorted(q["rules"].values()),
            # lignes de chaque liste telles que le Designer les montre (il ajoute, n'efface jamais : doublons)
            "lignes_categories": {nom: [l for l in q["catdata"][cid].splitlines()[1:] if l.strip()]
                                  for cid, nom in sorted(q["cats"].items(), key=lambda x: x[1])},
            "envois_par_traduction": sorted(q.get("transenvois", {}).get(t, 0) for t in q["trans"])}


def main():
    faux_designer.start(8793)
    client = ClientDesigner("http://127.0.0.1:8793", "moi", "secret")
    dossier = tempfile.mkdtemp(prefix="excel2suso-maj-")
    projet = apercu_banc.projet(dossier)
    valide = Validateur(projet).valider()
    qid = client.creer_questionnaire("Banc de mise à jour", "banc_maj")
    assert Envoi(client, valide, qid, "nouveau").executer()
    premier = etat(qid)
    verifier("création : sections du classeur", premier["sections"],
             ["Types de questions", "Conditions et groupes", "Rosters", "Expressions"])
    verifier("création : aucune annexe en double", len(premier["categories"]), len(set(premier["categories"])))
    verifier("création : aucune ligne en double dans les listes",
             {n: len(l) - len(set(l)) for n, l in premier["lignes_categories"].items() if len(l) != len(set(l))}, {})

    # 1. mise à jour à l'identique, deux fois
    for k in (1, 2):
        envoi = Envoi(client, valide, qid, "remplacer")
        assert envoi.executer()
        maj = etat(qid)
        verifier(f"mise à jour {k} : aucune ligne en double dans les listes (comme la capture : groupe1 ×2)",
                 {n: len(l) for n, l in maj["lignes_categories"].items() if len(l) != len(premier["lignes_categories"].get(n, []))}, {})
        verifier(f"mise à jour {k} : chaque traduction envoyée une fois", set(maj["envois_par_traduction"]) <= {1}, True)
        verifier(f"mise à jour {k} : contenu identique", maj, premier)
        verifier(f"mise à jour {k} : aucun reste à balayer", envoi.restes_supprimes, 0)

    # 1 bis. questionnaire déjà abîmé par une ancienne version (chaque liste en double, comme la capture) :
    # une mise à jour remet chaque liste à ses seules lignes
    q = faux_designer.S["qs"][qid]
    for cid in q["cats"]:
        lignes = q["catdata"][cid].splitlines()
        q["catdata"][cid] = "\n".join(lignes + lignes[1:]) + "\n"
    assert Envoi(client, valide, qid, "remplacer").executer()
    verifier("listes déjà en double : réparées par la mise à jour", etat(qid)["lignes_categories"],
             premier["lignes_categories"])

    # 2. classeur modifié : ce qui a disparu du classeur disparaît du questionnaire
    p2 = copy.deepcopy(projet)
    debut = next(i for i, q in enumerate(p2.questions) if q.get("variable") == "s_expr")
    p2.questions = p2.questions[:debut]
    p2.categories = [c for c in p2.categories if c["categorie"] != "toits"]
    for q in p2.questions:
        if q.get("categories") == "toits":
            q["categories"], q["modalites"] = "", "1=Tôle; 2=Paille"
    p2.macros, p2.regles, p2.traductions = [], [], {"langues": [], "lignes": []}
    p2.tables = {}
    p2.questions = [q for q in p2.questions if "$majeur" not in (q.get("expression") or "")]
    v2 = Validateur(p2.numeroter()).valider()
    assert Envoi(client, v2, qid, "remplacer").executer()
    deux = etat(qid)
    verifier("classeur modifié : section retirée", deux["sections"], ["Types de questions", "Conditions et groupes", "Rosters"])
    verifier("classeur modifié : annexes retirées", [deux["macros"], deux["tables"], deux["traductions"], deux["regles"]],
             [[], [], [], []])
    verifier("classeur modifié : catégories retirées", "toits" in deux["categories"], False)

    # 3. reste qui échappe au premier nettoyage : lecture incomplète + section ajoutée à la main
    q = faux_designer.S["qs"][qid]
    import uuid
    main_ajoutee = str(uuid.uuid4())
    q["ent"][main_ajoutee] = ("group", None)
    q["chapters"].append(main_ajoutee)
    q["titres"][main_ajoutee] = "Section ajoutée à la main"
    faux_designer.S["infos_incompletes"] = 1
    journal = []
    envoi = Envoi(client, valide, qid, "remplacer", journal=journal.append)
    assert envoi.executer()
    verifier("balayage : section restante supprimée", envoi.restes_supprimes, 1)
    verifier("balayage : contenu identique à la création", etat(qid), premier)
    verifier("balayage : annoncé dans le journal", any("reste(s) de l'ancienne version" in m for m in journal), True)

    # 4. liste du compte, recherche et homonymes
    client.creer_questionnaire("Autre enquête", "autre")
    liste = client.questionnaires()
    verifier("liste du compte", sorted(x["titre"] for x in liste), ["Autre enquête", "Banc de mise à jour"])
    verifier("recherche dans la liste", [x["titre"] for x in client.questionnaires("banc")], ["Banc de mise à jour"])
    verifier("homonyme trouvé", [x["id"] for x in client.homonymes("  banc DE mise à jour ")], [qid])
    verifier("pas d'homonyme", client.homonymes("Nouvelle enquête"), [])

    if ECHECS:
        sys.exit(f"{len(ECHECS)} échec(s)")
    print("OK : mise à jour sans doublon ni reste")


if __name__ == "__main__":
    main()
