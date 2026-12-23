"""Aperçu interactif du questionnaire, comme le Testeur web du Designer : une page HTML autonome, sans
réseau, qui se remplit comme sur la tablette (conditions, validations, substitutions, rosters, variables,
filtres, questions liées, cascades, tables de correspondance, traductions, règles critiques).

Ce module produit le modèle JSON du questionnaire validé et l'assemble avec l'exécution JavaScript
(ressources/apercu.js) et sa feuille de style (ressources/apercu.css) en une seule page."""

import base64
import json
import mimetypes
import os
import re
from pathlib import Path

from .choix import Modalites
from .outils import est_oui
from .validation import Validateur

RESSOURCES = Path(__file__).resolve().parent / "ressources"
TYPES_MEDIAS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                ".svg": "image/svg+xml", ".webp": "image/webp", ".bmp": "image/bmp"}


def _version():
    try:
        from .. import __version__
        return __version__
    except ImportError:                    # pragma: no cover
        return ""


class Apercu:
    """Page d'aperçu d'un questionnaire validé (ProjetValide)."""

    def __init__(self, valide, titre="", langue="fr"):
        self.valide = valide
        self.titre = titre or "Questionnaire"
        self.langue = langue if langue in ("fr", "en") else "fr"
        self._macros = {m["nom"].lower(): m["contenu"] for m in valide.macros}
        self._compteur = 0

    @classmethod
    def depuis_projet(cls, projet, titre=""):
        """Valide le projet (lève ErreursValidation s'il contient des erreurs) puis prépare l'aperçu."""
        return cls(Validateur(projet).valider(), titre)

    @classmethod
    def depuis_classeur(cls, chemin, titre=""):
        from .classeur import Classeur
        return cls.depuis_projet(Classeur.lire(chemin), titre or Path(chemin).stem)

    # ------------------------------------------------------------------ expressions
    def _macro(self, expr, profondeur=0):
        """Remplace $macro par son contenu (entre parenthèses), comme le Designer."""
        if not expr or "$" not in expr or profondeur > 10:
            return expr or ""

        def remplacer(m):
            contenu = self._macros.get(m.group(1).lower())
            return f"({self._macro(contenu, profondeur + 1)})" if contenu is not None else m.group(0)
        return re.sub(r"\$([A-Za-z_]\w*)", remplacer, expr)

    # ------------------------------------------------------------------ images
    def _image(self, nom):
        chemin = self.valide.images.get(nom)
        if not chemin or not os.path.isfile(chemin) or os.path.getsize(chemin) > 8 * 1024 * 1024:
            return None
        type_ = TYPES_MEDIAS.get(Path(chemin).suffix.lower()) or mimetypes.guess_type(chemin)[0] or "image/png"
        return f"data:{type_};base64," + base64.b64encode(Path(chemin).read_bytes()).decode()

    # ------------------------------------------------------------------ modèle
    def _noeud(self, r):
        t = r["type"]
        n = {"id": self._compteur, "t": t, "v": r.get("variable") or None}
        self._compteur += 1
        for cle, src in (("texte", "texte"), ("instruction", "instruction")):
            if r.get(src):
                n[cle] = str(r[src])
        if r.get("condition"):
            n["cond"] = self._macro(str(r["condition"]))
        vals = [[self._macro(e), m, s] for e, m, s in r.get("_validations", [])]
        if vals:
            n["vals"] = vals
        portee = r.get("_portee")
        if portee and portee != "enqueteur":
            n["portee"] = portee
        for cle, src in (("critique", "critique"), ("masquer", "masquer_si_desactive"),
                         ("masquerInstr", "masquer_instructions"), ("ordonne", "ordonne"),
                         ("milliers", "separateur_milliers"), ("nonNegatif", "non_negatif"),
                         ("heureActuelle", "heure_actuelle"), ("signature", "signature")):
            if est_oui(r.get(src)):
                n[cle] = True
        if t == "texte_statique" and r.get("image"):
            n["image"] = r["image"]
        if t == "roster":
            n["taille"] = r.get("taille_roster") or None
            n["titreRoster"] = r.get("titre_roster") or None
            n["fixes"] = [[v, lib] for v, lib, _ in (r.get("_fixes") or [])]
            n["affichage"] = r.get("_affichage") or "SubSection"
        if t in ("choix_unique", "choix_multiple", "oui_non"):
            options = r.get("_options") or []
            images = self.valide.cat_images.get(r.get("_categorie") or "", {})
            n["options"] = [[v, lib, p, Modalites.element(options, v, p), images.get((v, p))] for v, lib, p in options]
            for cle, src in (("categorie", "_categorie"), ("cascade", "_cascade"), ("liee", "_liee")):
                if r.get(src):
                    n[cle] = str(r[src])
            if str(r.get("_combobox")) == "True" or r.get("_combobox") is True:
                n["combobox"] = True
            if r.get("filtre"):
                n["filtre"] = self._macro(str(r["filtre"]))
            if r.get("_liste"):
                n["enListe"] = r["_liste"][1] or True
        if t in ("choix_multiple", "oui_non", "liste") and str(r.get("max_reponses") or "").strip().isdigit():
            n["max"] = int(r["max_reponses"])
        if t in ("entier", "decimal"):
            if r.get("_speciales"):
                n["speciales"] = [[v, lib] for v, lib, _ in r["_speciales"]]
            if r.get("_decimales"):
                n["decimales"] = r["_decimales"]
        if t == "date" and r.get("_date_defaut"):
            n["dateDefaut"] = r["_date_defaut"][:10]
        if t == "texte" and r.get("masque"):
            n["masque"] = str(r["masque"])
        if t == "geographie":
            n["geometrie"] = r.get("_geometrie") or "Polygon"
        if t == "variable":
            n["expression"] = self._macro(str(r.get("expression") or ""))
            n["vtype"] = r.get("_vtype") or "Long"
            if r.get("etiquette"):
                n["etiquette"] = str(r["etiquette"])
        return n

    def _arbre(self):
        """Lignes à plat (section, sous_section, roster, fin…) -> arbre de sections."""
        sections, pile = [], []
        for r in self.valide.items:
            t = r["type"]
            if t == "couverture":
                n = {"id": self._compteur, "t": "section", "v": None, "couverture": True,
                     "texte": "Cover page" if self.langue == "en" else "Couverture", "enfants": []}
                self._compteur += 1
                sections.append(n)
                pile = [n]
            elif t == "section":
                n = self._noeud(r)
                n["enfants"] = []
                sections.append(n)
                pile = [n]
            elif t in ("sous_section", "roster"):
                n = self._noeud(r)
                n["enfants"] = []
                pile[-1]["enfants"].append(n)
                pile.append(n)
            elif t == "fin":
                if len(pile) > 1:
                    pile.pop()
            elif pile:
                pile[-1]["enfants"].append(self._noeud(r))
        return sections

    def modele(self):
        valide = self.valide
        self._compteur = 0
        sections = self._arbre()
        utilisees = set()

        def images_de(noeuds):
            for n in noeuds:
                if n.get("image"):
                    utilisees.add(n["image"])
                for o in n.get("options", []):
                    if o[4]:
                        utilisees.add(o[4])
                images_de(n.get("enfants", []))
        images_de(sections)
        images = {nom: self._image(nom) for nom in sorted(utilisees)}
        traductions = {}
        for langue, paires in (valide.traductions or {}).items():
            if paires:
                traductions[langue] = {f"{v}|{el}": texte for (v, el), texte in paires}
        tables = {}
        for nom, table in (valide.tables or {}).items():
            colonnes = [str(c) for c in table["colonnes"]]
            lignes = {}
            for ligne in table["lignes"]:
                if not ligne or str(ligne[0]).strip() == "":
                    continue
                valeurs = {}
                for c, v in zip(colonnes[1:], ligne[1:]):
                    try:
                        valeurs[c] = float(v) if v not in (None, "") else None
                    except (TypeError, ValueError):
                        valeurs[c] = v
                cle = str(ligne[0]).strip()
                cle = str(int(float(cle))) if re.fullmatch(r"-?\d+(\.0+)?", cle) else cle
                lignes[cle] = valeurs
            tables[nom] = {"lignes": lignes}
        parametres = valide.parametres or {}
        return {
            "version": _version(),
            "titre": self.titre,
            "langueOriginale": parametres.get("defaultLanguageName") or "Original",
            "langues": [l for l, p in (valide.traductions or {}).items() if p],
            "traductions": traductions,
            "masquerSiDesactive": bool(parametres.get("hideIfDisabled")),
            "sections": sections,
            "tables": tables,
            "regles": [{"nom": r["nom"], "message": r["message"], "expression": self._macro(r["expression"])}
                       for r in valide.regles],
            "images": {k: v for k, v in images.items() if v},
            "logo": "data:image/png;base64," + base64.b64encode((RESSOURCES / "logo.png").read_bytes()).decode(),
        }

    # ------------------------------------------------------------------ page
    @staticmethod
    def script(langue="fr"):
        """apercu.js ; en anglais, ses textes d'interface remplacés d'après ressources/apercu_en.json (le contenu du
        questionnaire, lui, reste dans sa langue)."""
        source = (RESSOURCES / "apercu.js").read_text(encoding="utf-8")
        if langue != "en":
            return source
        chaines = json.loads((RESSOURCES / "apercu_en.json").read_text(encoding="utf-8"))["chaines"]
        for fr, en in sorted(chaines.items(), key=lambda x: -len(x[0])):
            source = source.replace(json.dumps(fr, ensure_ascii=False), json.dumps(en, ensure_ascii=False))
        return source

    def html(self):
        modele = json.dumps(self.modele(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        script = self.script(self.langue)
        style = (RESSOURCES / "apercu.css").read_text(encoding="utf-8")
        titre = self.titre.replace("&", "&amp;").replace("<", "&lt;")
        return (f"<!DOCTYPE html>\n<html lang=\"{self.langue}\">\n<head>\n<meta charset=\"utf-8\">\n"
                "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
                f"<title>{'Preview' if self.langue == 'en' else 'Aperçu'} — {titre}</title>\n"
                "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src data: blob:; "
                "style-src 'unsafe-inline'; script-src 'unsafe-inline'\">\n"
                f"<style>\n{style}\n</style>\n</head>\n<body>\n"
                + ("<noscript>The preview needs JavaScript.</noscript>\n" if self.langue == "en"
                   else "<noscript>L'aperçu a besoin de JavaScript.</noscript>\n") +
                f"<script type=\"application/json\" id=\"modele-apercu\">{modele}</script>\n"
                f"<script>\n{script}\n</script>\n</body>\n</html>\n")

    @classmethod
    def empreinte_script(cls, langue="fr"):
        """Empreinte CSP (« sha256-… ») du script de la page d'aperçu : l'application web l'autorise ainsi."""
        import base64
        import hashlib
        texte = "\n" + cls.script(langue) + "\n"
        return "sha256-" + base64.b64encode(hashlib.sha256(texte.encode("utf-8")).digest()).decode()

    @classmethod
    def empreintes_csp(cls):
        """« 'sha256-fr' 'sha256-en' » : les deux langues de l'aperçu, pour la politique de l'application web."""
        return " ".join(f"'{cls.empreinte_script(l)}'" for l in ("fr", "en"))

    def ecrire(self, chemin):
        Path(chemin).write_text(self.html(), encoding="utf-8")
        return chemin
