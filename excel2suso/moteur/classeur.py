"""Lecture et écriture du classeur Excel (format du modèle)."""

import os

import openpyxl

from .constantes import (COL_CATEGORIES, COL_IMAGES, COL_MACROS, COL_PARAMETRES, COL_REGLES, COLONNES, LARGEURS,
                         PARAMETRES,
                         ALIAS_COLONNES, LISTES_DEROULANTES, PREFIXE_TABLE, TRAD_FIXES, TYPES_CANONIQUES)
from .exemple import ecrire_images_exemple
from .outils import cellule, nombre_ou_texte, norm
from .projet import Projet

AIDE = [
    ("Colonne", "Rôle"),
    ("Feuille « questions »", ""),
    ("type", ", ".join(TYPES_CANONIQUES)),
    ("variable", "Nom de variable (obligatoire pour les questions, rosters et variables calculées ; "
                 "facultatif pour les sections et textes statiques, où il sert de clé pour les traductions)."),
    ("texte", "Libellé de la question, titre de la section/du roster, ou contenu du texte statique. "
              "%variable% insère une réponse."),
    ("modalites", "Choix : 1=Oui; 2=Non (séparées par ; ou retour à la ligne). En cascade : 11=Paris|1 "
                  "(1 = valeur de la question parente)."),
    ("condition", "Condition d'activation (syntaxe C# de Survey Solutions). Ex. age >= 15"),
    ("validation", "Condition(s) de validation, une par ligne. Ex. self > 0 && self < 100"),
    ("message_validation", "Message(s) d'erreur, un par ligne, dans le même ordre. Préfixe « avertissement: » "
                           "pour un simple avertissement au lieu d'une erreur."),
    ("instruction", "Instruction pour l'enquêteur."),
    ("portee", "enqueteur (défaut), superviseur, cachee ou identification."),
    ("critique", "« oui » : question critique (bloque l'envoi de l'entretien si elle est en erreur)."),
    ("taille_roster", "Roster : variable d'une question entier, choix multiple, oui/non ou liste définie plus haut."),
    ("liste_fixe", "Roster à liste fixe (à la place de taille_roster) : 1=Lundi; 2=Mardi…"),
    ("affichage", "Roster : sous_section (défaut), plat, tableau ou matrice."),
    ("titre_roster", "Roster dimensionné par une question entier : variable d'une question du roster dont la "
                     "réponse sert de titre aux lignes (ex. le prénom)."),
    ("categories", "Choix : nom d'une liste de la feuille « categories » (à la place de modalites)."),
    ("combobox", "Choix : « oui » pour afficher une liste déroulante avec recherche (longues listes)."),
    ("cascade_de", "Choix unique : variable de la question parente (choix unique placée plus haut)."),
    ("liee_a", "Choix : question liée. Variable d'un roster ou d'une question placée dans un roster ; les "
               "réponses proposées sont les lignes de ce roster (pas de modalités)."),
    ("filtre", "Choix : filtre des réponses proposées. Question liée : @current.age >= 15 ; question non "
               "liée : @optioncode < 10 (ou une condition sur d'autres réponses)."),
    ("ordonne", "Choix multiple / oui-non : « oui » pour enregistrer l'ordre dans lequel les réponses sont cochées."),
    ("valeurs_speciales", "Entier / décimal : codes particuliers, ex. -99=Ne sait pas; -98=Refus"),
    ("decimales", "Décimal : nombre maximum de chiffres après la virgule (1 à 15)."),
    ("separateur_milliers", "Entier / décimal : « oui » pour afficher le séparateur des milliers (1 000 000)."),
    ("non_negatif", "Entier / décimal : « oui » pour refuser les valeurs négatives."),
    ("heure_actuelle", "Date : « oui » pour enregistrer la date et l'heure de la tablette (bouton « heure actuelle »)."),
    ("date_defaut", "Date : date proposée par défaut dans le calendrier, au format AAAA-MM-JJ."),
    ("signature", "Photo : « oui » pour recueillir une signature au lieu d'une photo."),
    ("geometrie", "Géographie : polygone (défaut, ex. parcelle), ligne (trajet), point ou multipoint."),
    ("mode_saisie", "Géographie : manuel (défaut, on dessine sur la carte), automatique (points GPS à "
                    "intervalle régulier) ou semi_automatique (un point GPS à chaque appui)."),
    ("chevauchement", "Géographie : « oui » pour signaler les réponses qui se chevauchent entre lignes d'un roster."),
    ("masquer_si_desactive", "« oui » : l'élément (question, section, sous-section, roster, texte statique) est "
                             "masqué au lieu d'être grisé quand sa condition est fausse."),
    ("masquer_instructions", "Questions : « oui » pour masquer l'instruction derrière un bouton."),
    ("afficher_en_liste", "Choix unique en combobox : « oui » pour afficher les réponses en liste, ou un nombre "
                          "(seuil) : en liste tant qu'il reste au plus ce nombre de réponses."),
    ("etiquette", "Étiquette de variable (facultatif)."),
    ("max_reponses", "Choix multiple / oui-non : nombre maximum de réponses. Liste : nombre maximum d'éléments."),
    ("masque", "Question texte : masque de saisie, ex. ##-##-##."),
    ("image", "Texte statique : nom d'une image de la feuille « images » affichée avec le texte."),
    ("expression", "Variable calculée : formule, ex. age >= 18 ou membres.Count(x => x.adulte == true)"),
    ("type_variable", "Variable calculée : entier, decimal, booleen (par défaut), date ou texte."),
    ("exporter", "Variable calculée : « non » pour l'exclure de l'export des données."),
    ("", ""),
    ("Structure", "« couverture » range les lignes suivantes dans la page de couverture (questions "
                  "d'identification). Chaque « section » ouvre un chapitre. « sous_section » et « roster » "
                  "s'ouvrent dans le groupe courant et se ferment par une ligne « fin »."),
    ("", ""),
    ("Feuille « categories »", ""),
    ("categorie", "Nom de la liste (lettre puis lettres/chiffres/_), répété sur chaque ligne de la liste."),
    ("valeur / libelle", "Code entier et libellé de la catégorie."),
    ("parent", "Pour une liste en cascade : valeur de la catégorie parente (sur toutes les lignes de la liste)."),
    ("image", "Facultatif : nom d'une image de la feuille « images » affichée avec la catégorie."),
    ("", ""),
    ("Feuille « macros »", ""),
    ("nom / contenu", "Nom de la macro (utilisée comme $nom dans les expressions) et son contenu."),
    ("", ""),
    ("Feuille « regles_critiques »", ""),
    ("nom", "Clé facultative (pour les traductions)."),
    ("message / expression", "Règle vérifiée sur tout l'entretien : si l'expression est fausse, le message "
                             "s'affiche et l'entretien ne peut pas être envoyé."),
    ("", ""),
    ("Feuille « images »", ""),
    ("nom / fichier", "Nom de l'image et chemin du fichier (relatif au dossier du classeur, ou absolu). "
                      "Formats : jpg, png, gif, bmp, svg, mp3, wav, mp4, pdf."),
    ("", ""),
    ("Feuilles « table_<nom> »", ""),
    ("rowcode", "Une feuille par table de correspondance. Première colonne « rowcode » (entiers uniques), "
                "puis des colonnes numériques nommées comme des variables. Utilisée comme <nom>[code].colonne."),
    ("", ""),
    ("Feuille « parametres » (facultative)", ""),
    ("masquer_si_desactive", "« oui » : tout élément désactivé est masqué dans tout le questionnaire."),
    ("langue_par_defaut", "Nom de la langue d'origine (ex. Français), affiché à côté des traductions."),
    ("sous_titre, type_etude…", "Métadonnées du questionnaire (sous_titre, type_etude, version, notes_version, "
                                "nature_donnees, pays, annee, langue, couverture, univers, unite_analyse, "
                                "investigateur_principal, financement, consultant, mode_collecte, notes, mots_cles)."),
    ("", ""),
    ("Feuille « traductions »", ""),
    ("variable", "Variable de l'élément à traduire, nom d'une liste de catégories, nom d'une règle critique, "
                 "ou vide avec l'élément « titre » pour le titre du questionnaire."),
    ("element", "texte, instruction, validation (ou validation:2…), modalite:<valeur>, liste_fixe:<valeur>, "
                "valeur_speciale:<valeur>, message (règle critique) ou titre."),
    ("original", "Texte d'origine (pour information, rempli par l'éditeur)."),
    ("<langue>", "Une colonne par langue (ex. English, Wolof). Le nom de la colonne devient le nom de la traduction."),
]

# feuille Excel -> attribut du Projet (feuilles « liste de dicts »)
FEUILLES_SIMPLES = {"categories": "categories", "macros": "macros", "images": "images",
                    "regles_critiques": "regles"}


class Classeur:
    """Passe d'un fichier .xlsx à un Projet et inversement."""

    # ------------------------------------------------------------------ lecture
    @staticmethod
    def _lignes_feuille(ws):
        """-> ((en-têtes normalisés, en-têtes bruts), [dicts avec « _ligne »]) ; lignes vides ignorées."""
        lignes = list(ws.iter_rows(values_only=True))
        if not lignes:
            return ([], []), []
        entetes = [norm(h) if h is not None and str(h).strip() else "" for h in lignes[0]]
        bruts = [cellule(h) for h in lignes[0]]
        sortie = []
        for i, r in enumerate(lignes[1:], start=2):
            rec = {entetes[j]: cellule(v) for j, v in enumerate(r) if j < len(entetes) and entetes[j]}
            if any(rec.values()):
                rec["_ligne"] = i
                sortie.append(rec)
        return (entetes, bruts), sortie

    @classmethod
    def lire(cls, chemin):
        """Lit toutes les feuilles utiles, sans valider."""
        wb = openpyxl.load_workbook(chemin, data_only=True)
        projet = Projet(dossier=os.path.dirname(os.path.abspath(chemin)))
        noms = {norm(n): n for n in wb.sheetnames}

        feuille_q = wb[noms["questions"]] if "questions" in noms else wb.worksheets[0]
        (entetes, _), lignes = cls._lignes_feuille(feuille_q)
        if not entetes or "type" not in entetes:
            raise ValueError("la feuille « questions » doit commencer par une ligne d'en-têtes (au moins « type »)")
        projet.questions = [{ALIAS_COLONNES.get(k, k): v for k, v in r.items()} for r in lignes]

        for feuille, attribut in FEUILLES_SIMPLES.items():
            if feuille in noms:
                setattr(projet, attribut, cls._lignes_feuille(wb[noms[feuille]])[1])
        if "traductions" in noms:
            projet.traductions = cls._lire_traductions(wb[noms["traductions"]])
        if "parametres" in noms:
            for r in cls._lignes_feuille(wb[noms["parametres"]])[1]:
                cle = norm(r.get("parametre", ""))
                if cle:
                    projet.parametres[cle] = str(r.get("valeur", "") or "").strip()
        for cle, reel in noms.items():
            if cle.startswith(PREFIXE_TABLE) and len(cle) > len(PREFIXE_TABLE):
                table = cls._lire_table(wb[reel])
                if table:
                    projet.tables[reel[len(PREFIXE_TABLE):]] = table
        return projet

    @classmethod
    def _lire_traductions(cls, ws):
        (entetes, bruts), lignes = cls._lignes_feuille(ws)
        langues = [bruts[j] for j, k in enumerate(entetes) if k and k not in TRAD_FIXES]
        sortie = []
        for rec in lignes:
            ligne = {"variable": rec.get("variable", ""), "element": rec.get("element", ""),
                     "original": rec.get("original", ""), "_ligne": rec["_ligne"]}
            for langue in langues:
                ligne[langue] = rec.get(norm(langue), "")
            sortie.append(ligne)
        return {"langues": langues, "lignes": sortie}

    @staticmethod
    def _lire_table(ws):
        lignes = list(ws.iter_rows(values_only=True))
        if not lignes:
            return None
        colonnes = [cellule(c) for c in lignes[0]]
        while colonnes and not colonnes[-1]:
            colonnes.pop()
        valeurs = [[cellule(v) for v in r[:len(colonnes)]] + [""] * max(0, len(colonnes) - len(r))
                   for r in lignes[1:] if any(cellule(v) for v in r)]
        return {"colonnes": colonnes, "lignes": valeurs}

    # ------------------------------------------------------------------ écriture
    @classmethod
    def ecrire(cls, chemin, projet):
        """Écrit le projet au format du modèle (mise en forme, listes déroulantes, feuille d'aide)."""
        EcritureClasseur(projet).enregistrer(chemin)

    @classmethod
    def ecrire_modele(cls, chemin, exemple=True):
        """Modèle avec l'exemple (et ses images, à côté du classeur), ou vierge."""
        cls.ecrire(chemin, Projet.exemple() if exemple else Projet.vide())
        if exemple:
            ecrire_images_exemple(os.path.dirname(os.path.abspath(chemin)))


class EcritureClasseur:
    """Construit le classeur Excel d'un projet, feuille par feuille."""

    def __init__(self, projet):
        from openpyxl.styles import Alignment, Font, PatternFill
        self.projet = projet
        self.wb = openpyxl.Workbook()
        self.Alignment, self.Font = Alignment, Font
        self.fond_entete = PatternFill("solid", fgColor="1F4E78")
        self.police_entete = Font(bold=True, color="FFFFFF")
        self.fond_groupe = PatternFill("solid", fgColor="DDEBF7")

    def enregistrer(self, chemin):
        self._questions()
        self._simple("categories", COL_CATEGORIES, self.projet.categories, [20, 10, 45, 10, 16])
        self._simple("macros", COL_MACROS, self.projet.macros, [20, 60, 40])
        self._simple("regles_critiques", COL_REGLES, self.projet.regles, [18, 45, 45, 40])
        self._simple("images", COL_IMAGES, self.projet.images, [20, 60])
        self._traductions()
        self._parametres()
        self._tables()
        self._aide()
        self.wb.save(chemin)

    # --- mise en forme commune ---
    def _entete(self, ws, colonnes, largeurs=None):
        ws.append(colonnes)
        for j, c in enumerate(ws[1]):
            c.font, c.fill = self.police_entete, self.fond_entete
            ws.column_dimensions[c.column_letter].width = (largeurs[j] if largeurs and j < len(largeurs) else 18)
        ws.freeze_panes = "A2"

    def _retour_ligne(self, ws):
        for ligne in ws.iter_rows(min_row=2):
            for c in ligne:
                c.alignment = self.Alignment(vertical="top", wrap_text=True)

    def _simple(self, titre, colonnes, lignes, largeurs):
        ws = self.wb.create_sheet(titre)
        self._entete(ws, colonnes, largeurs)
        for rec in lignes:
            ws.append([rec.get(c, "") or None for c in colonnes])
        self._retour_ligne(ws)
        return ws

    # --- feuilles ---
    def _questions(self):
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet.datavalidation import DataValidation
        ws = self.wb.active
        ws.title = "questions"
        self._entete(ws, COLONNES, LARGEURS)
        for rec in self.projet.questions:
            ws.append([rec.get(c, "") or None for c in COLONNES])
        for ligne in ws.iter_rows(min_row=2):
            if norm(ligne[0].value or "") in ("section", "couverture", "roster", "sous_section", "fin"):
                for c in ligne:
                    c.fill = self.fond_groupe
                ligne[0].font = self.Font(bold=True)
        self._retour_ligne(ws)
        for colonne, valeurs in LISTES_DEROULANTES.items():
            lettre = get_column_letter(COLONNES.index(colonne) + 1)
            dv = DataValidation(type="list", formula1='"' + ",".join(valeurs) + '"', allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{lettre}2:{lettre}3000")

    def _parametres(self):
        valeurs = {k: v for k, v in (self.projet.parametres or {}).items() if str(v or "").strip()}
        if not valeurs:
            return
        ws = self.wb.create_sheet("parametres")
        self._entete(ws, COL_PARAMETRES, [26, 40, 70])
        ws.cell(row=1, column=3, value="aide")
        for cle in list(PARAMETRES) + [k for k in valeurs if k not in PARAMETRES]:
            if cle in valeurs:
                ws.append([cle, valeurs[cle], PARAMETRES.get(cle, "")])

    def _traductions(self):
        tr = self.projet.traductions or {"langues": [], "lignes": []}
        colonnes = TRAD_FIXES + list(tr["langues"])
        ws = self.wb.create_sheet("traductions")
        self._entete(ws, colonnes, [18, 16, 45] + [45] * len(tr["langues"]))
        for rec in tr["lignes"]:
            ws.append([rec.get(c, "") or None for c in colonnes])
        self._retour_ligne(ws)

    def _tables(self):
        for nom, table in (self.projet.tables or {}).items():
            ws = self.wb.create_sheet((PREFIXE_TABLE + nom)[:31])
            self._entete(ws, table["colonnes"], [12] * len(table["colonnes"]))
            for r in table["lignes"]:
                ws.append([nombre_ou_texte(v) for v in r])

    def _logo_aide(self, ws):
        """Logo et nom d'excel2suso en tête de la feuille « aide » ; renvoie la ligne des en-têtes."""
        from pathlib import Path
        logo = Path(__file__).resolve().parent / "ressources" / "logo.png"
        try:
            from openpyxl.drawing.image import Image
            image = Image(str(logo))                  # demande Pillow : sans lui, pas de logo
        except Exception:  # noqa: BLE001
            return 1
        from excel2suso import __version__
        image.width = image.height = 56
        ws.add_image(image, "A1")
        ws.append([])
        ws.append(["", "excel2suso"])
        ws.append(["", f"Modèle de questionnaire Survey Solutions — version {__version__}. "
                       "Cette feuille est ignorée à la lecture."])
        ws.append([])
        for n in (1, 2, 3, 4):
            ws.row_dimensions[n].height = 18
        return 5

    def _aide(self):
        ws = self.wb.create_sheet("aide")
        debut = self._logo_aide(ws)
        for r in AIDE:
            ws.append(r)
        ws.column_dimensions["A"].width = 22
        ws.column_dimensions["B"].width = 115
        for ligne in ws.iter_rows():
            for c in ligne:
                c.alignment = self.Alignment(wrap_text=True, vertical="top")
            if ligne[0].value and not ligne[1].value:
                ligne[0].font = self.Font(bold=True, size=12)
        ws.cell(debut, 1).font = ws.cell(debut, 2).font = self.Font(bold=True)
        if debut > 1:
            ws["B2"].font = self.Font(bold=True, size=16, color="1E1B4B")
            ws["B3"].font = self.Font(size=10, color="5B5E78")
