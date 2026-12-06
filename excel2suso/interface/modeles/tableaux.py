"""Tableaux éditables des feuilles annexes : catégories, macros, images, règles, tables, traductions.

Tous suivent la même interface (TableauEditable), utilisée par la vue « tableau » de l'interface :
colonnes(), nb_lignes(), valeur(i, j), modifier(i, j, v), ajouter_ligne(apres), supprimer_lignes([i]),
deplacer(i, delta), coller(lignes, i, j), lecture_seule(j)."""

import os
import re
from pathlib import Path

from excel2suso.moteur.constantes import COL_CATEGORIES, COL_IMAGES, COL_MACROS, COL_REGLES, RE_NOM, RE_VARIABLE, TRAD_FIXES
from excel2suso.moteur.outils import norm
from excel2suso.moteur.traductions import Traductions


class ErreurSaisie(ValueError):
    """Saisie refusée (nom invalide ou déjà utilisé…) ; le message est destiné à l'utilisateur."""


class TableauEditable:
    """Interface commune ; les sous-classes définissent le stockage."""

    LIBELLES = {"categorie": "Liste", "libelle": "Libellé", "valeur": "Valeur", "parent": "Parent",
                "image": "Image", "nom": "Nom", "contenu": "Contenu", "description": "Description",
                "fichier": "Fichier", "message": "Message", "expression": "Expression", "variable": "Variable",
                "element": "Élément", "original": "Texte original"}

    def colonnes(self):
        raise NotImplementedError

    def libelle_colonne(self, j):
        c = self.colonnes()[j]
        return self.LIBELLES.get(c, c)

    def lecture_seule(self, j):
        return False

    def nb_lignes(self):
        raise NotImplementedError

    def valeur(self, i, j):
        raise NotImplementedError

    def modifier(self, i, j, valeur):
        raise NotImplementedError

    def ajouter_ligne(self, apres=None, valeurs=None):
        raise NotImplementedError

    def supprimer_lignes(self, indices):
        raise NotImplementedError

    def deplacer(self, i, delta):
        raise NotImplementedError

    def coller(self, lignes, i=None, j=0):
        """Collage façon Excel : les cellules remplacent celles à partir de (i, j) ; les lignes
        manquantes sont ajoutées. i=None : à la fin. Renvoie le nombre de lignes touchées."""
        i = self.nb_lignes() if i is None else i
        nb_col = len(self.colonnes())
        for k, valeurs in enumerate(lignes):
            if i + k >= self.nb_lignes():
                self.ajouter_ligne()
            for d, v in enumerate(valeurs):
                if j + d < nb_col and not self.lecture_seule(j + d):
                    self.modifier(i + k, j + d, v)
        return len(lignes)


class ModeleGrille(TableauEditable):
    """Lignes stockées en dicts (clé = nom de colonne)."""

    COLONNES = []

    def __init__(self):
        self.lignes = []

    def colonnes(self):
        return list(self.COLONNES)

    def charger(self, lignes):
        self.lignes = [{c: r.get(c, "") for c in self.colonnes()} for r in lignes]

    def donnees(self):
        return [dict(r) for r in self.lignes]

    def nb_lignes(self):
        return len(self.lignes)

    def valeur(self, i, j):
        return self.lignes[i].get(self.colonnes()[j], "")

    def modifier(self, i, j, valeur):
        c = self.colonnes()[j]
        if self.lecture_seule(j) or not 0 <= i < len(self.lignes) or self.lignes[i].get(c, "") == valeur:
            return False
        self.lignes[i][c] = valeur
        return True

    def ajouter_ligne(self, apres=None, valeurs=None):
        position = len(self.lignes) if apres is None else apres + 1
        ligne = {c: "" for c in self.colonnes()}
        ligne.update(valeurs or {})
        self.lignes.insert(position, ligne)
        return position

    def supprimer_lignes(self, indices):
        for i in sorted(set(indices), reverse=True):
            if 0 <= i < len(self.lignes):
                del self.lignes[i]

    def deplacer(self, i, delta):
        if not 0 <= i + delta < len(self.lignes):
            return None
        self.lignes[i], self.lignes[i + delta] = self.lignes[i + delta], self.lignes[i]
        return i + delta


class ModeleCategories(ModeleGrille):
    COLONNES = COL_CATEGORIES

    def noms(self):
        return sorted({r.get("categorie", "") for r in self.lignes if r.get("categorie")})

    @staticmethod
    def besoin_d_un_nom(lignes):
        """Vrai si les lignes collées commencent par la valeur (sans nom de liste)."""
        if lignes and norm(lignes[0][0]) in ("categorie", "valeur", "value", "liste"):
            lignes = lignes[1:]
        return bool(lignes) and len(lignes[0]) <= 3 and not re.fullmatch(r"[A-Za-z]\w*", lignes[0][0] or "")

    def coller_categories(self, lignes, nom=None):
        """Ajoute des lignes copiées depuis Excel : « valeur, libellé[, parent] » (avec nom) ou complètes."""
        if lignes and norm(lignes[0][0]) in ("categorie", "valeur", "value", "liste"):
            lignes = lignes[1:]
        if self.besoin_d_un_nom(lignes):
            if not nom:
                raise ErreurSaisie("Indiquez le nom de la liste pour ces catégories.")
            lignes = [[nom] + r for r in lignes]
        return self.coller(lignes)


class ModeleMacros(ModeleGrille):
    COLONNES = COL_MACROS


class ModeleRegles(ModeleGrille):
    COLONNES = COL_REGLES


class ModeleImages(ModeleGrille):
    COLONNES = COL_IMAGES

    def noms(self):
        return [r.get("nom") for r in self.lignes if r.get("nom")]

    def chemin_absolu(self, i, dossier):
        f = self.lignes[i].get("fichier", "") if 0 <= i < len(self.lignes) else ""
        if not f:
            return ""
        return f if os.path.isabs(f) else os.path.join(dossier or "", f)

    def ajouter_fichier(self, chemin, chemin_classeur=None, ligne=None):
        """Ajoute une image (ligne=None) ou change le fichier d'une ligne. Renvoie l'index de la ligne."""
        relatif = self._relatif(chemin, chemin_classeur)
        if ligne is None:
            nom = re.sub(r"[^A-Za-z0-9_]", "_", Path(chemin).stem)
            if not nom[:1].isalpha():
                nom = "img_" + nom
            base, n = nom[:25], 2
            while nom[:25] in self.noms():
                nom = f"{base[:22]}_{n}"
                n += 1
            return self.ajouter_ligne(valeurs={"nom": nom[:25], "fichier": relatif})
        self.modifier(ligne, 1, relatif)
        return ligne

    @staticmethod
    def _relatif(chemin, chemin_classeur):
        if chemin_classeur:
            try:
                r = os.path.relpath(chemin, os.path.dirname(os.path.abspath(chemin_classeur)))
                if not r.startswith(".."):
                    return r.replace(os.sep, "/")
            except ValueError:
                pass
        return chemin


class ModeleTraductions(ModeleGrille):
    """Colonnes : variable, élément, texte original (lecture seule), puis une par langue."""

    def __init__(self):
        super().__init__()
        self.langues = []

    def colonnes(self):
        return TRAD_FIXES + self.langues

    def lecture_seule(self, j):
        return self.colonnes()[j] == "original"

    def charger(self, traductions):
        self.langues = list(traductions.get("langues", []))
        self.lignes = [{k: v for k, v in r.items() if k != "_ligne"} for r in traductions.get("lignes", [])]

    def donnees(self):
        return {"langues": list(self.langues), "lignes": [dict(r) for r in self.lignes]}

    def ajouter_langue(self, nom):
        nom = (nom or "").strip()
        if not nom:
            raise ErreurSaisie("Indiquez le nom de la langue.")
        if nom in self.langues or norm(nom) in TRAD_FIXES:
            raise ErreurSaisie(f"La langue « {nom} » existe déjà.")
        self.langues.append(nom)

    def renommer_langue(self, ancien, nouveau):
        nouveau = (nouveau or "").strip()
        if ancien not in self.langues:
            raise ErreurSaisie(f"Langue inconnue : « {ancien} ».")
        if not nouveau:
            raise ErreurSaisie("Indiquez le nouveau nom de la langue.")
        if nouveau != ancien and (nouveau in self.langues or norm(nouveau) in TRAD_FIXES):
            raise ErreurSaisie(f"La langue « {nouveau} » existe déjà.")
        self.langues[self.langues.index(ancien)] = nouveau
        for r in self.lignes:
            if ancien in r:
                r[nouveau] = r.pop(ancien)

    def remplies(self, nom):
        """(lignes traduites, lignes à traduire) pour une langue."""
        a_traduire = [r for r in self.lignes if str(r.get("original") or "").strip()]
        return sum(1 for r in a_traduire if str(r.get(nom) or "").strip()), len(a_traduire)

    def supprimer_langue(self, nom):
        if nom not in self.langues:
            raise ErreurSaisie(f"Langue inconnue : « {nom} ».")
        self.langues.remove(nom)
        for r in self.lignes:
            r.pop(nom, None)

    def preremplir(self, projet):
        """Ajoute une ligne par texte traduisible absent et met à jour les originaux. Renvoie le nombre ajouté."""
        from excel2suso.moteur.validation import Validateur
        validateur = Validateur(projet)
        categories, _ = validateur.valider_categories()
        regles = validateur.valider_regles()
        items = validateur.valider_questions(categories)
        traduisibles = Traductions.traduisibles(items, categories, regles)
        presentes = {(r.get("variable", ""), norm(r.get("element", ""))) for r in self.lignes}
        ajoutees = 0
        if ("", "titre") not in presentes:
            self.lignes.append({"variable": "", "element": "titre", "original": "(titre du questionnaire)"})
            ajoutees += 1
        for (v, el), texte in traduisibles.items():
            if (v, el) not in presentes:
                self.lignes.append({"variable": v, "element": el, "original": texte})
                ajoutees += 1
            else:
                for r in self.lignes:
                    if (r.get("variable", ""), norm(r.get("element", ""))) == (v, el):
                        r["original"] = texte
        return ajoutees


class ModeleTables(TableauEditable):
    """Tables de correspondance ; le tableau affiche la table « courante »."""

    def __init__(self):
        self.tables = {}           # {nom: {"colonnes": [...], "lignes": [[...]]}}
        self.courante = None

    def charger(self, tables):
        self.tables = {k: {"colonnes": list(v["colonnes"]), "lignes": [list(r) for r in v["lignes"]]}
                       for k, v in tables.items()}
        self.courante = next(iter(self.tables), None)

    def donnees(self):
        return {k: {"colonnes": list(v["colonnes"]), "lignes": [list(r) for r in v["lignes"]]}
                for k, v in self.tables.items()}

    def noms(self):
        return list(self.tables)

    def _table(self):
        return self.tables.get(self.courante, {"colonnes": [], "lignes": []})

    # --- tableau de la table courante ---
    def colonnes(self):
        return list(self._table()["colonnes"])

    def nb_lignes(self):
        return len(self._table()["lignes"])

    def valeur(self, i, j):
        ligne = self._table()["lignes"][i]
        return ligne[j] if j < len(ligne) else ""

    def modifier(self, i, j, valeur):
        lignes = self._table()["lignes"]
        if not 0 <= i < len(lignes):
            return False
        ligne = lignes[i]
        while len(ligne) <= j:
            ligne.append("")
        if ligne[j] == valeur:
            return False
        ligne[j] = valeur
        return True

    def ajouter_ligne(self, apres=None, valeurs=None):
        if not self.courante:
            raise ErreurSaisie("Créez d'abord une table.")
        lignes = self._table()["lignes"]
        position = len(lignes) if apres is None else apres + 1
        lignes.insert(position, [""] * len(self.colonnes()))
        return position

    def supprimer_lignes(self, indices):
        lignes = self._table()["lignes"]
        for i in sorted(set(indices), reverse=True):
            if 0 <= i < len(lignes):
                del lignes[i]

    def deplacer(self, i, delta):
        lignes = self._table()["lignes"]
        if not 0 <= i + delta < len(lignes):
            return None
        lignes[i], lignes[i + delta] = lignes[i + delta], lignes[i]
        return i + delta

    # --- tables ---
    def _verifier_nom(self, nom):
        if not RE_NOM.match(nom or ""):
            raise ErreurSaisie("Nom invalide : une lettre puis des lettres, chiffres ou _ (25 caractères max).")
        if nom in self.tables:
            raise ErreurSaisie(f"La table « {nom} » existe déjà.")

    def nouvelle(self, nom):
        self._verifier_nom(nom)
        self.tables[nom] = {"colonnes": ["rowcode", "valeur"], "lignes": []}
        self.courante = nom

    def renommer(self, nouveau):
        if not self.courante or nouveau == self.courante:
            return
        self._verifier_nom(nouveau)
        self.tables = {(nouveau if k == self.courante else k): v for k, v in self.tables.items()}
        self.courante = nouveau

    def supprimer(self):
        if self.courante:
            del self.tables[self.courante]
            self.courante = next(iter(self.tables), None)

    def ajouter_colonne(self, nom):
        if not self.courante:
            raise ErreurSaisie("Créez d'abord une table.")
        table = self.tables[self.courante]
        if not RE_VARIABLE.match(nom or "") or nom in table["colonnes"]:
            raise ErreurSaisie("Nom de colonne invalide ou déjà utilisé.")
        table["colonnes"].append(nom)
        for r in table["lignes"]:
            r.append("")

    def supprimer_colonne(self, nom):
        table = self.tables.get(self.courante)
        if not table or nom not in table["colonnes"][1:]:
            raise ErreurSaisie("Colonne inconnue (la colonne rowcode ne peut pas être supprimée).")
        j = table["colonnes"].index(nom)
        table["colonnes"].pop(j)
        table["lignes"] = [r[:j] + r[j + 1:] for r in table["lignes"]]

    def coller_table(self, lignes, nom_si_nouvelle=None):
        """Collage depuis Excel. Avec la ligne d'en-têtes « rowcode… », remplace toute la table courante
        (ou crée nom_si_nouvelle) ; sinon, ajoute les lignes à la fin."""
        if not lignes:
            return 0
        if norm(lignes[0][0]) == "rowcode":
            if not self.courante:
                if not nom_si_nouvelle:
                    raise ErreurSaisie("Indiquez le nom de la nouvelle table.")
                self.nouvelle(nom_si_nouvelle)
            largeur = len(lignes[0])
            self.tables[self.courante] = {"colonnes": list(lignes[0]),
                                          "lignes": [(list(r) + [""] * largeur)[:largeur] for r in lignes[1:]]}
            return len(lignes) - 1
        if not self.courante:
            raise ErreurSaisie("Créez d'abord une table, ou copiez aussi la ligne d'en-têtes (rowcode…).")
        return self.coller(lignes)
