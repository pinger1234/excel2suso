"""Survey Solutions ↔ ODK / KoboToolbox (XLSForm), sans réseau sinon pour le corpus :

  1. export du banc d'essai en XLSForm : pyxform (le convertisseur officiel d'ODK) l'accepte ;
  2. retour : le XLSForm exporté se réimporte en classeur valide, expressions C# d'origine comprises, avec ses
     tables (CSV joints) et images ;
  3. corpus : les formulaires de test de pyxform (≈ 950) s'importent sans plantage ni lenteur, et au moins
     75 % donnent directement un classeur valide (les autres sont signalés dans le rapport d'import).

    python tests/odk_corpus.py [--sans-corpus] [DOSSIER_PYXFORM]
"""
import collections
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import traceback
import warnings

warnings.filterwarnings("ignore")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import openpyxl  # noqa: E402

from excel2suso.moteur.validation import ErreursValidation, Validateur  # noqa: E402
from excel2suso.moteur.xlsform import ErreurXlsform, importer_xlsform  # noqa: E402
from excel2suso.moteur.xlsform_export import TraducteurXPath, exporter_xlsform  # noqa: E402

ECHECS = []


def verifier(libelle, condition, detail=""):
    if not condition:
        ECHECS.append(libelle)
        print("ÉCHEC", libelle, detail)


def aller_retour():
    import apercu_banc
    from pyxform.xls2xform import convert
    d = tempfile.mkdtemp(prefix="excel2suso-odk-")
    valide = Validateur(apercu_banc.projet(d)).valider()
    sortie = os.path.join(d, "export", "banc.xlsx")
    os.makedirs(os.path.dirname(sortie))
    remarques = exporter_xlsform(valide, sortie, "Banc d'essai", "banc")
    r = convert(xlsform=sortie, validate=False)
    verifier("pyxform accepte le XLSForm exporté", "<h:html" in r.xform)
    verifier("rapport d'export : avertissement signalé", any("avertissement" in m for m in remarques))
    verifier("table écrite en CSV à côté", os.path.isfile(os.path.join(d, "export", "prix.csv")))
    verifier("image copiée à côté", os.path.isfile(os.path.join(d, "export", "logo.png")))
    ws = openpyxl.load_workbook(sortie)["survey"]
    cols = [c.value for c in ws[1]]
    lignes = {r[cols.index("name")]: dict(zip(cols, r)) for r in ws.iter_rows(min_row=2, values_only=True)}
    attendus = {
        "cu_ville": ("choice_filter", "cu_combo = ${cu_combo}"),
        "ts_html": ("relevant", "not(${d_poids} = '')"),
        "v_bool": ("calculation", "selected(${cm_ordre}, '2')"),
        "r_somme": ("calculation", "sum(${r_age})"),
        "r_adultes": ("calculation", "count(${r_pers}[r_age >= (18)])"),
        "r_r_biens": ("repeat_count", "count-selected(${r_biens})"),
        "k_critique": ("required", "yes"),
    }
    for nom, (col, val) in attendus.items():
        verifier(f"export : {nom}.{col}", (lignes.get(nom) or {}).get(col) == val, (lignes.get(nom) or {}).get(col))
    verifier("export : choix liés à une répétition", (lignes.get("r_lie") or {}).get("type") == "select_one ${r_nom}")
    verifier("export : liste en répétition d'une question texte", "l_items_texte" in lignes)
    p, rapport = importer_xlsform(sortie)
    try:
        v2 = Validateur(p).valider()
    except ErreursValidation as e:
        verifier("retour : classeur valide", False, str(e)[:500])
        return
    q = {it.get("variable"): it for it in v2.items}
    verifier("retour : même nombre de questions", sum(1 for it in v2.items if it["type"] not in
                                                    ("section", "sous_section", "fin", "couverture", "roster"))
             >= sum(1 for it in valide.items if it["type"] not in ("section", "sous_section", "fin", "couverture", "roster")) - 2)
    verifier("retour : expression C# exacte", q["r_adultes"].get("expression") == "r_pers.Count(x => x.r_age >= (18))",
             q["r_adultes"].get("expression"))
    verifier("retour : filtre @optioncode", q["cm_filtre"].get("filtre") == "@optioncode != 4 || cu_simple == 1")
    verifier("retour : question liée et son filtre", (q["r_lie"].get("liee_a"), q["r_lie"].get("filtre")) ==
             ("r_nom", "@current.r_age >= 18"), (q["r_lie"].get("liee_a"), q["r_lie"].get("filtre")))
    verifier("retour : liste et roster de liste", (q["l_items"]["type"], q["r_r_lst"].get("taille_roster")) == ("liste", "r_lst"))
    verifier("retour : roster d'un choix multiple", q["r_r_biens"].get("taille_roster") == "r_biens")
    verifier("retour : table reprise du CSV", "prix" in v2.tables)
    verifier("retour : image reprise", "logo" in v2.images)
    # traducteur C# -> XPath, cas isolés
    infos = {"a": {"type": "entier"}, "m": {"type": "choix_multiple"}, "t": {"type": "texte"}, "d": {"type": "date"}}
    tr = TraducteurXPath(lambda n: infos.get(n))
    for cs, xp in [("a > 3 && !(a == 5)", "${a} > 3 and not((${a} = 5))"), ("m.Contains(2) || m.Length > 1",
                   "selected(${m}, '2') or count-selected(${m}) > 1"), ("a == 1 ? \"x\" : t + \"!\"",
                   "if(${a} = 1, 'x', concat(${t}, '!'))"), ("InRange(a, 1, 5)", "(${a} >= 1 and ${a} <= 5)"),
                   ("t.Length > 2", "string-length(${t}) > 2"), ("d.Value.Year > 2000", "int(format-date(${d}, '%Y')) > 2000"),
                   ("t == null", "${t} = ''")]:
        try:
            obtenu = tr.traduire(cs)
        except Exception as e:  # noqa: BLE001
            obtenu = f"ERREUR {e}"
        verifier(f"C# → XPath : {cs}", obtenu == xp, obtenu)


def corpus(dossier_pyxform):
    from pyxform.xls2json_backends import md_to_dict
    sortie = tempfile.mkdtemp(prefix="excel2suso-corpus-")
    n = 0
    for f in sorted(glob.glob(os.path.join(dossier_pyxform, "tests", "**", "*.py"), recursive=True)):
        texte = open(f, encoding="utf-8").read()
        for k, m in enumerate(re.finditer(r'md\s*=\s*"""(.*?)"""', texte, re.S)):
            md = m.group(1)
            if "{" in md and "%" in md:
                continue
            try:
                d = md_to_dict(md)
            except Exception:  # noqa: BLE001
                continue
            if "survey" not in d:
                continue
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            for feuille, lignes in d.items():
                if feuille.endswith("_header") or feuille == "sheet_names" or not isinstance(lignes, list) \
                        or not all(isinstance(r, dict) for r in lignes):
                    continue
                ws = wb.create_sheet(feuille[:31])
                cols = []
                for r in lignes:
                    cols += [c for c in r if c not in cols]
                ws.append(cols)
                for r in lignes:
                    ws.append([r.get(c) for c in cols])
            wb.save(os.path.join(sortie, f"{os.path.basename(f)[:-3]}_{k}.xlsx"))
            n += 1
    for f in glob.glob(os.path.join(dossier_pyxform, "tests", "**", "*.xlsx"), recursive=True):
        shutil.copy(f, sortie)
    plantages, valides, refus = collections.Counter(), 0, 0
    fichiers = sorted(glob.glob(os.path.join(sortie, "*.xlsx")))

    class Delai(Exception):
        pass

    def alarme(*_):
        raise Delai()
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, alarme)
    for f in fichiers:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(10)
        try:
            p, _ = importer_xlsform(f)
            try:
                Validateur(p).valider()
                valides += 1
            except ErreursValidation:
                pass
        except ErreurXlsform:
            refus += 1
        except Delai:
            plantages[f"plus de 10 s : {os.path.basename(f)}"] += 1
        except Exception as e:  # noqa: BLE001
            tb = traceback.extract_tb(e.__traceback__)[-1]
            plantages[f"{type(e).__name__}: {e} ({tb.name}:{tb.lineno}) — {os.path.basename(f)}"] += 1
        finally:
            if hasattr(signal, "SIGALRM"):
                signal.alarm(0)
    taux = valides / max(1, len(fichiers))
    print(f"corpus pyxform : {len(fichiers)} formulaires, {valides} classeurs valides ({taux:.0%}), "
          f"{refus} refusés avec un message, {sum(plantages.values())} plantage(s)")
    for k in list(plantages)[:20]:
        print("   ", k)
    verifier("corpus : aucun plantage ni lenteur", not plantages)
    verifier("corpus : au moins 75 % de classeurs valides", taux >= 0.75, f"{taux:.0%}")


def main():
    aller_retour()
    if "--sans-corpus" not in sys.argv:
        dossier = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
        if not dossier:
            dossier = tempfile.mkdtemp(prefix="pyxform-")
            subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/XLSForm/pyxform.git", dossier],
                           check=True)
        corpus(dossier)
    if ECHECS:
        sys.exit(f"{len(ECHECS)} échec(s)")
    print("OK : XLSForm aller et retour, corpus pyxform")


if __name__ == "__main__":
    main()
