"""Modèle de la feuille « questions » dans l'éditeur : lignes, imbrication, opérations."""

import re

from excel2suso.moteur.constantes import (TYPES_CHOIX, TYPES_GROUPE, TYPES_LIABLES, TYPES_QUESTION, TYPES_TAILLE_ROSTER)
from excel2suso.moteur.outils import norm

from .champs import ConversionLigne


class ModeleQuestions:
    """Les lignes de la feuille « questions » (dicts au format de l'éditeur : listes une par ligne)."""

    def __init__(self):
        self.lignes = []

    # --------------------------------------------------------------- données
    def charger(self, lignes_classeur):
        self.lignes = [ConversionLigne.depuis_classeur(r) for r in lignes_classeur]

    def lignes_classeur(self):
        """Lignes au format du classeur, numérotées comme dans le fichier enregistré."""
        sortie = []
        for i, ligne in enumerate(self.lignes):
            rec = ConversionLigne.vers_classeur(ligne)
            rec["_ligne"] = i + 2
            sortie.append(rec)
        return sortie

    def __len__(self):
        return len(self.lignes)

    # -------------------------------------------------------------- lecture
    def profondeurs(self):
        """Niveau d'imbrication de chaque ligne (0 = section ou couverture)."""
        profondeurs, pile = [], []
        for ligne in self.lignes:
            t = ligne.get("type")
            if t in ("section", "couverture"):
                pile = [True]
                profondeurs.append(0)
            elif t == "fin":
                profondeurs.append(max(len(pile) - 1, 0))
                if len(pile) > 1:
                    pile.pop()
            else:
                profondeurs.append(len(pile))
                if t in ("sous_section", "roster"):
                    pile.append(True)
        return profondeurs

    def texte_affiche(self, i):
        """Texte court d'une ligne dans la liste."""
        ligne = self.lignes[i]
        t = ligne.get("type", "")
        if t == "fin":
            return "fin du groupe"
        if t == "couverture":
            return "Page de couverture"
        if t == "variable":
            return f"= {ligne.get('expression', '')}"
        texte = (ligne.get("texte") or "").strip()
        return texte.splitlines()[0] if texte else "(sans texte)"

    def est_groupe(self, i):
        return self.lignes[i].get("type") in TYPES_GROUPE

    def correspond(self, i, recherche):
        """Vrai si la ligne contient le texte cherché (texte, variable ou type, sans accents)."""
        if not recherche:
            return True
        r = norm(recherche)
        ligne = self.lignes[i]
        return any(r in norm(ligne.get(c, "")) for c in ("texte", "variable", "type", "expression", "modalites"))

    def questions_dans(self, i):
        """Variables des questions placées dans le groupe de la ligne i."""
        profondeurs, sortie = self.profondeurs(), []
        for j in range(i + 1, len(self.lignes)):
            if profondeurs[j] <= profondeurs[i]:
                break
            if self.lignes[j].get("type") in TYPES_QUESTION and self.lignes[j].get("variable"):
                sortie.append(self.lignes[j]["variable"])
        return sortie

    def cibles_de_liaison(self, i):
        """Rosters et questions placées dans un roster (cibles possibles d'une question liée)."""
        sortie = []
        for j, r in enumerate(self.lignes):
            if j != i and r.get("variable") and r.get("type") == "roster":
                sortie.append(r["variable"])
                sortie += [v for v in self.questions_dans(j) if v not in sortie]
        return sortie

    def variables_avant(self, jusqua, types):
        return [r.get("variable") for r in self.lignes[:jusqua] if r.get("type") in types and r.get("variable")]

    def propositions(self, i, annexes):
        """Valeurs proposées dans les listes déroulantes du formulaire pour la ligne i.
        annexes : {"categories": [noms], "images": [noms]}."""
        if i is None or not 0 <= i < len(self.lignes):
            return {}
        t = self.lignes[i].get("type")
        sortie = {}
        if t == "roster":
            sortie["taille_roster"] = self.variables_avant(i, TYPES_TAILLE_ROSTER)
            sortie["titre_roster"] = self.questions_dans(i)
        if t == "choix_unique":
            sortie["cascade_de"] = self.variables_avant(i, {"choix_unique"})
        if t in TYPES_CHOIX:
            sortie["categories"] = annexes.get("categories", [])
        if t in TYPES_LIABLES:
            sortie["liee_a"] = self.cibles_de_liaison(i)
        if t == "texte_statique":
            sortie["image"] = annexes.get("images", [])
        return sortie

    # ------------------------------------------------------------ opérations
    def modifier(self, i, champ, valeur):
        """Renvoie True si la valeur a changé."""
        if not 0 <= i < len(self.lignes) or self.lignes[i].get(champ, "") == valeur:
            return False
        self.lignes[i][champ] = valeur
        return True

    def ajouter(self, t, apres=None):
        """Insère une ligne après « apres » (ou à la fin). Un roster ou une sous-section vient avec sa
        ligne de fin. Renvoie l'index de la nouvelle ligne."""
        position = len(self.lignes) if apres is None else apres + 1
        nouvelles = [{"type": t}]
        if t in ("sous_section", "roster"):
            nouvelles.append({"type": "fin"})
        if t == "variable":
            nouvelles[0]["type_variable"] = "booleen"
        self.lignes[position:position] = nouvelles
        return position

    def dupliquer(self, i):
        ligne = dict(self.lignes[i])
        if ligne.get("variable"):
            utilisees = {r.get("variable", "").lower() for r in self.lignes}
            base, n = re.sub(r"_\d+$", "", ligne["variable"]), 2
            while f"{base}_{n}".lower() in utilisees:
                n += 1
            ligne["variable"] = f"{base}_{n}"[:32]
        self.lignes.insert(i + 1, ligne)
        return i + 1

    def deplacer(self, i, delta):
        """Échange avec la ligne voisine ; renvoie le nouvel index (ou None si impossible)."""
        if not 0 <= i + delta < len(self.lignes):
            return None
        self.lignes[i], self.lignes[i + delta] = self.lignes[i + delta], self.lignes[i]
        return i + delta

    def deplacer_vers(self, source, destination):
        """Glisser-déposer : place la ligne source à la position destination (avant déplacement)."""
        if not 0 <= source < len(self.lignes) or source == destination:
            return source
        ligne = self.lignes.pop(source)
        if destination > source:
            destination -= 1
        destination = max(0, min(destination, len(self.lignes)))
        self.lignes.insert(destination, ligne)
        return destination

    def supprimer(self, i):
        """Supprime la ligne ; renvoie l'index à sélectionner ensuite (ou None)."""
        del self.lignes[i]
        return min(i, len(self.lignes) - 1) if self.lignes else None
