"""Analyse des blocs du PDF : en-têtes de groupes, questions, textes statiques, variables calculées."""

import re

from . import libelles as L
from .lecture import COLONNE, MARGE, lignes_de, texte

BORD_TITRE = 252.0       # bord droit des titres de questions (colonne gauche, corps 12)
BORD_GAUCHE = 268.0      # bord droit des instructions et messages (corps 9)
BORD_CODE = 262.0        # bord droit des expressions (police à chasse fixe)
BORD_OPTION = 456.0      # bord droit des libellés de réponses
BORD_PLEIN = 552.0       # texte sur toute la largeur


def _commence(t, prefixes):
    return any(t.startswith(p) for p in prefixes)


def _contient(t, morceaux):
    return any(m in t for m in morceaux)


class AnalyseurBlocs:
    def __init__(self, recolleur, rapport):
        self.r = recolleur
        self.rapport = rapport

    # ------------------------------------------------------------ nature du bloc
    @staticmethod
    def nature(bloc):
        mots = bloc["mots"]
        if any(w["s"] in (18.0, 13.5) for w in mots):
            return "entete"
        gauche = [w for w in mots if MARGE <= w["x"] < COLONNE]
        if len(gauche) > 1 and any((gauche[0]["t"], gauche[1]["t"]) == p for p in L.STATIQUE) \
                and gauche[0]["s"] == 7.5:
            return "statique"
        if gauche and gauche[0]["t"] == L.VARIABLE and gauche[0]["s"] == 7.5:
            return "variable"
        return "question"

    # ------------------------------------------------------------ en-têtes
    def entete(self, bloc):
        ls = lignes_de(bloc["mots"])
        tous = [w for l in ls for w in l]
        taille_titre = 18.0 if any(w["s"] == 18.0 for w in tous) else 13.5
        fil, titre, genere, cond, fixes = [], [], [], [], []
        var = taille = None
        mode = "fil"
        for l in ls:
            marq = [w for w in l if w["x"] < MARGE and L.MARQUEUR.match(w["t"])]
            contenu = [w for w in l if w not in marq]
            if marq and marq[0]["t"] == "E":
                mode = "cond"
            tailles = {w["s"] for w in contenu}
            if mode == "cond" and not marq and contenu and not contenu[0]["mono"] and contenu[0]["s"] == 12.0:
                mode = "fixes"
            if taille_titre in tailles:
                mode = "titre"
                titre.append([w for w in contenu if w["s"] == taille_titre])
                for w in contenu:
                    if w["s"] != taille_titre and w["mono"] and w["x"] > 380:
                        var = w["t"]
                continue
            if mode == "fil" and contenu and all(w["s"] == 9.0 and not w["mono"] for w in contenu):
                fil.append(contenu)
                continue
            if mode in ("titre", "genere") and any(_commence(w["t"], L.GENERE) for w in contenu):
                mode = "genere"
            if mode == "genere" and not marq:
                for w in contenu:
                    if w["mono"] and w["x"] > 380 and var is None:
                        var = w["t"]
                    elif w["mono"]:
                        taille = w["t"]
                mots_texte = [w for w in contenu if not w["mono"] and w["s"] == 9.0]
                if mots_texte:
                    genere.append(texte(mots_texte))
                fx = [w for w in contenu if w["s"] == 12.0 or (re.fullmatch(r"-?\d+", w["t"]) and w["x"] < 45)]
                if [w for w in fx if w["s"] == 12.0]:
                    fixes.append(fx)
                    mode = "fixes"
                continue
            if mode == "titre" and contenu and all(w["mono"] for w in contenu) and contenu[0]["x"] > 380:
                var = contenu[-1]["t"]
                continue
            if mode == "cond":
                cond.append(contenu)
                continue
            if mode == "fixes":
                fixes.append(contenu)
                continue
            if mode == "titre":
                mono = [w for w in contenu if w["mono"] and w["x"] > 380]
                if mono:
                    var = mono[-1]["t"]
        titre_txt = " ".join(texte(t) for t in titre)
        fil_txt = " ".join(texte(l) for l in fil)
        condition = self.r.recoller([(texte(l), l[-1]["x1"]) for l in cond if l], 560, code=True) if cond else ""
        est_roster = _commence(titre_txt, L.ROSTER)
        if est_roster:
            titre_txt = titre_txt.split(":", 1)[1].strip()
        return {"genre": "section" if taille_titre == 18.0 else ("roster" if est_roster else "sous_section"),
                "titre": titre_txt, "fil": [p.strip() for p in fil_txt.split(" / ")] if fil_txt else [],
                "variable": var, "condition": condition, "genere": " ".join(genere), "taille": taille,
                "fixes": self._liste_fixe(fixes)}

    def _liste_fixe(self, lignes):
        """« 01  1.1.1 Libellé… » : la valeur est à gauche (x≈27), le libellé commence en retrait (x≈48)."""
        items = []
        for l in lignes:
            val = [w for w in l if re.fullmatch(r"-?\d+", w["t"]) and w["x"] < 45]
            reste = [w for w in l if w not in val]
            if val and not (reste and reste[0]["x"] >= 44):
                val, reste = [], l
            if val:
                items.append([int(val[0]["t"]), [(texte(reste), reste[-1]["x1"] if reste else 0)]])
            elif items and reste:
                items[-1][1].append((texte(reste), reste[-1]["x1"]))
        return [(v, self.r.recoller(t, BORD_PLEIN)) for v, t in items]

    # ------------------------------------------------------------ questions
    @staticmethod
    def _colonne_gauche(mots):
        """-> (critique, [[clé, [(texte, x1, mono)]]]) : titre puis entrées I/F/E/V/M dans l'ordre.
        Chaque marqueur est rattaché à la ligne de texte la plus proche (il est souvent décalé d'un point)."""
        marqueurs = [w for w in mots if w["x"] < MARGE and L.MARQUEUR.match(w["t"])]
        lignes = lignes_de([w for w in mots if MARGE <= w["x"] < COLONNE])
        rattache = {}
        for m in marqueurs:
            if lignes:
                k = min(range(len(lignes)), key=lambda i: abs(lignes[i][0]["y"] - m["y"]))
                rattache.setdefault(k, []).append(m["t"])
        entrees, critique = [["titre", []]], False
        for k, l in enumerate(lignes):
            for t in rattache.get(k, []):
                if t == "C":
                    critique = True
                else:
                    entrees.append([t, []])
            entrees[-1][1].append((texte(l), l[-1]["x1"], l[0]["mono"]))
        return critique, entrees

    def _entree(self, entrees, cle, prose=True):
        for k, lignes in entrees:
            if k == cle:
                if prose:
                    return self.r.recoller([(t, x1) for t, x1, _ in lignes],
                                           BORD_TITRE if cle == "titre" else BORD_GAUCHE,
                                           taille=12.0 if cle == "titre" else 9.0)
                return self.r.recoller([(t, x1) for t, x1, _ in lignes],
                                       BORD_CODE if any(m for _, _, m in lignes) else BORD_GAUCHE, code=True)
        return ""

    def question(self, bloc):
        critique, entrees = self._colonne_gauche(bloc["mots"])
        droite = lignes_de([w for w in bloc["mots"] if w["x"] >= COLONNE])
        meta, var, options, liens, speciales, area = [], None, [], [], False, []
        for l in droite:
            t = texte(l)
            m = L.LIEN_ANNEXE.search(t)
            if m:
                liens.append(int(m.group(2)))
                continue
            if _commence(t, L.SPECIALES):
                speciales = True
                continue
            if _commence(t, L.MODE_SAISIE) or _commence(t, L.CHEVAUCHEMENT):
                area.append(t)
                continue
            mono = [w for w in l if w["mono"]]
            petits = [w for w in l if w["s"] == 7.5]
            if petits and not options:
                meta.append(texte(petits))
                if mono and var is None:
                    var = mono[-1]["t"]
                continue
            if mono and var is None:
                var = mono[-1]["t"]
                continue
            nums = [w for w in l if re.fullmatch(r"-?\d+", w["t"]) and w["s"] == 9.0 and w["x"] < 330]
            lib = [w for w in l if w not in nums and w["s"] == 12.0]
            if nums:
                options.append([int(nums[0]["t"]), [(texte(lib), lib[-1]["x1"] if lib else 0)], speciales])
            elif lib and options:
                options[-1][1].append((texte(lib), lib[-1]["x1"]))
        return {"critique": critique, "entrees": entrees, "meta": " ".join(meta), "variable": var,
                "options": options, "liens": liens, "area": area}

    def ligne_question(self, q, categories_annexe):
        """Question analysée -> ligne de la feuille « questions » (+ listes de catégories utilisées)."""
        meta = q["meta"].upper()
        t = next((v for prefixes, v in L.TYPES_QUESTION if _commence(meta, prefixes)), None)
        if t is None:
            self.rapport.revoir(f"{q['variable']} : type « {q['meta']} » non reconnu, mis en texte")
            t = "texte"
        e = q["entrees"]
        ligne = {"type": t.split("+")[0], "variable": q["variable"], "texte": self._entree(e, "titre"),
                 "instruction": self._entree(e, "I"), "condition": self._entree(e, "E", prose=False)}
        if t == "date+heure":
            ligne["heure_actuelle"] = "oui"
        if q["critique"]:
            ligne["critique"] = "oui"
        vals, msgs = [], []
        for k, lignes in e:
            if re.fullmatch(r"[VW]\d+", k):
                vals.append(self.r.recoller([(x, x1) for x, x1, _ in lignes], BORD_CODE, code=True))
                msgs.append("avertissement: " if k[0] == "W" else "")
            elif re.fullmatch(r"M\d+", k):
                i = int(k[1:]) - 1
                while len(msgs) <= i:
                    msgs.append("")
                msgs[i] += self.r.recoller([(x, x1) for x, x1, _ in lignes], BORD_GAUCHE, taille=9.0)
        if vals:
            ligne["validation"] = "\n".join(vals)
            ligne["message_validation"] = "\n".join(
                m if m.strip() not in ("", "avertissement:") else m + "Valeur invalide" for m in msgs[:len(vals)])
        filtre = self._entree(e, "F", prose=False)
        if filtre:
            ligne["filtre"] = filtre
        for p in L.PORTEE:
            if p in meta:
                mot = meta.split(p)[1].strip().split()[0] if meta.split(p)[1].strip() else ""
                ligne["portee"] = L.PORTEES.get(mot, "")
                if not ligne["portee"]:
                    self.rapport.revoir(f"{q['variable']} : portée « {mot} » non reconnue")
        src = L.SOURCE_CATEGORIES.search(q["meta"])
        if src:
            ligne["liee_a"] = src.group(1)
        utilisees = {}
        if t in ("choix_unique", "choix_multiple"):
            for cle, morceaux in L.OPTIONS_CHOIX.items():
                if _contient(meta, morceaux):
                    if cle == "oui_non":
                        ligne["type"] = "oui_non"
                    elif cle == "cascade":
                        ligne["_cascade"] = True
                    else:
                        ligne[cle] = "oui"
            options = [(v, self.r.recoller(l, BORD_OPTION)) for v, l, sp in q["options"] if not sp]
            if q["liens"] and q["liens"][0] in categories_annexe:
                nom, items = categories_annexe[q["liens"][0]]
                ligne["categories"] = nom
                utilisees[nom] = items
            elif options and not ligne.get("liee_a"):
                meme = next((nom for nom, items in categories_annexe.values() if items == options), None)
                if meme:
                    ligne["categories"] = meme
                    utilisees[meme] = options
                else:
                    ligne["modalites"] = "\n".join(f"{v}={l}" for v, l in options)
            elif q["liens"]:
                self.rapport.revoir(f"{q['variable']} : liste de réponses introuvable en annexe")
        if t in ("entier", "decimal"):
            sp = [(v, self.r.recoller(l, BORD_OPTION)) for v, l, s in q["options"] if s]
            if sp:
                ligne["valeurs_speciales"] = "\n".join(f"{v}={l}" for v, l in sp)
        if t == "photo" and ligne["texte"].lower().startswith("signature"):
            ligne["signature"] = "oui"
            self.rapport.hypothese(f"{q['variable']} : mode « signature » déduit du titre (le PDF ne l'indique pas)")
        if t == "geographie":
            g = re.search(r"(?:GÉOGRAPHIE|GEOGRAPHY):\s*(\w+)", meta)
            ligne["geometrie"] = L.GEOMETRIES.get(g.group(1) if g else "", "")
            for a in q["area"]:
                if _commence(a, L.MODE_SAISIE):
                    ligne["mode_saisie"] = L.MODES_SAISIE.get(a.split(":")[-1].strip().upper(), "")
                elif _commence(a, L.CHEVAUCHEMENT) and a.strip().endswith("ON"):
                    ligne["chevauchement"] = "oui"
        return {k: v for k, v in ligne.items() if v not in ("", None)}, utilisees

    # ------------------------------------------------------------ textes statiques et variables
    def statique(self, bloc):
        ls = lignes_de(bloc["mots"])
        cond, vals, msgs, corps = [], [], [], []
        courant = None
        etiquettes = {m for p in L.STATIQUE for m in p}
        for l in ls:
            marq = [w for w in l if w["x"] < MARGE and L.MARQUEUR.match(w["t"])]
            contenu = [w for w in l if w not in marq and not (w["t"] in etiquettes and w["s"] == 7.5)]
            if marq:
                courant = marq[0]["t"]
                (cond if courant == "E" else vals if courant[0] in "VW" else msgs).append([])
            if not contenu:
                continue
            if courant and (contenu[0]["mono"] or contenu[0]["s"] == 9.0):
                cible = cond if courant == "E" else vals if courant[0] in "VW" else msgs
                cible[-1].append((texte(contenu), contenu[-1]["x1"]))
            else:
                courant = None
                corps.append(contenu)
        ligne = {"type": "texte_statique", "texte": self.r.recoller_statique(corps)}
        if cond:
            ligne["condition"] = self.r.recoller(cond[0], BORD_PLEIN, code=True)
        if vals:
            ligne["validation"] = "\n".join(self.r.recoller(v, BORD_PLEIN, code=True) for v in vals)
            ligne["message_validation"] = "\n".join(self.r.recoller(m, BORD_PLEIN) for m in msgs)
        return ligne

    def variable(self, bloc, variables_annexe):
        expr, var, typ, exclue, lien = [], None, None, False, False
        for l in lignes_de(bloc["mots"]):
            g = [w for w in l if MARGE <= w["x"] < COLONNE and not (w["t"] == L.VARIABLE and w["s"] == 7.5)]
            d = [w for w in l if w["x"] >= COLONNE]
            if g:
                if L.LIEN_ANNEXE.search(texte(g)):
                    lien = True
                else:
                    expr.append((texte(g), g[-1]["x1"]))
            for w in d:
                if w["s"] == 7.5 and w["t"] in L.TYPES_VARIABLE:
                    typ = w["t"]
                elif w["mono"] and var is None and w["x"] > 380:
                    var = w["t"]
            if _contient(texte(d), L.EXCLUE):
                exclue = True
        expression = self.r.recoller(expr, BORD_CODE, code=True)
        if var in variables_annexe:
            expression = variables_annexe[var]
        elif lien:
            self.rapport.revoir(f"variable {var} : expression tronquée dans le PDF et absente des annexes")
        ligne = {"type": "variable", "variable": var, "expression": expression,
                 "type_variable": L.TYPES_VARIABLE.get(typ, "")}
        if exclue:
            ligne["exporter"] = "non"
        return {k: v for k, v in ligne.items() if v not in ("", None)}
