"""Libellés, aides, familles de types et champs du formulaire (indépendant de toute bibliothèque graphique)."""

import re

from excel2suso.moteur.constantes import COLONNES, TYPES, TYPES_CANONIQUES
from excel2suso.moteur.outils import norm

TITRE_APP = "excel2suso"

LIBELLES_TYPES = {
    "couverture": "Page de couverture", "section": "Section", "sous_section": "Sous-section",
    "roster": "Roster", "fin": "Fin de groupe",
    "texte": "Texte", "entier": "Entier", "decimal": "Décimal",
    "choix_unique": "Choix unique", "choix_multiple": "Choix multiple", "oui_non": "Oui / Non",
    "liste": "Liste (texte)", "date": "Date", "gps": "GPS",
    "geographie": "Géographie (carte)", "code_barres": "Code-barres / QR", "photo": "Photo / signature",
    "audio": "Audio", "texte_statique": "Texte statique",
    "variable": "Variable calculée",
}
TYPE_PAR_LIBELLE = {LIBELLES_TYPES.get(t, t): t for t in TYPES_CANONIQUES}

AIDES_TYPES = {
    "couverture": "Les lignes suivantes vont dans la page de couverture du questionnaire (questions "
                  "d'identification), jusqu'à la prochaine section.",
    "section": "Ouvre une nouvelle section (chapitre). Ferme les sous-sections et rosters ouverts.",
    "sous_section": "Groupe de questions dans le groupe courant. Se termine par une ligne « Fin de groupe ».",
    "roster": "Groupe répété : soit autant de fois que la réponse à la question « Taille du roster », soit une "
              "fois par élément de la « Liste fixe ». Se termine par une ligne « Fin de groupe ».",
    "fin": "Ferme la dernière sous-section ou le dernier roster ouvert.",
    "texte": "Question à réponse libre.",
    "entier": "Question numérique (nombre entier).",
    "decimal": "Question numérique (nombre décimal).",
    "choix_unique": "Une seule réponse. Modalités ici, ou liste de l'onglet Catégories. « Combobox » pour les "
                    "longues listes ; « Cascade de » pour filtrer selon une question parente (11=Paris|1).",
    "choix_multiple": "Plusieurs réponses possibles. Modalités ici, ou liste de l'onglet Catégories. "
                      "« Ordonné » enregistre l'ordre dans lequel les réponses sont cochées.",
    "oui_non": "Une réponse Oui/Non pour chaque item de la liste.",
    "liste": "L'enquêteur saisit une liste d'éléments (peut servir de taille à un roster).",
    "date": "Question date. « Heure actuelle » enregistre la date et l'heure de la tablette d'un simple appui.",
    "gps": "Coordonnées GPS.",
    "geographie": "Tracé sur une carte : polygone (parcelle), ligne (trajet), point ou plusieurs points. "
                  "Fonctionne seulement sur tablette (pas en entretien web) ; variable de 26 caractères au plus.",
    "code_barres": "Lecture d'un code-barres ou d'un QR code avec l'appareil photo.",
    "photo": "Prise d'une photo, ou d'une signature si « Signature » est cochée. Pas de validation possible.",
    "audio": "Enregistrement sonore réalisé par l'enquêteur. Pas de validation possible.",
    "texte_statique": "Texte affiché à l'enquêteur, sans réponse. La clé sert seulement aux traductions.",
    "variable": "Variable calculée à partir des réponses (non posée à l'enquêteur).",
}

# (champ, libellé, genre de widget)
CHAMPS = [
    ("type", "Type", "liste_type"),
    ("variable", "Variable", "saisie"),
    ("texte", "Texte", "texte3"),
    ("modalites", "Modalités\n(une par ligne : 1=Oui)", "texte5"),
    ("categories", "Liste de catégories", "liste_categories"),
    ("combobox", "Combobox", "case_combobox"),
    ("cascade_de", "Cascade de", "liste_cascade"),
    ("liee_a", "Liée à", "liste_liee"),
    ("filtre", "Filtre des réponses\n(@optioncode, ou @current si liée)", "saisie"),
    ("ordonne", "Ordre des réponses", "case_ordonne"),
    ("decimales", "Décimales (max.)", "saisie"),
    ("separateur_milliers", "Séparateur", "case_milliers"),
    ("non_negatif", "Valeurs", "case_non_negatif"),
    ("heure_actuelle", "Heure actuelle", "case_heure"),
    ("date_defaut", "Date par défaut\n(AAAA-MM-JJ)", "saisie"),
    ("signature", "Signature", "case_signature"),
    ("geometrie", "Géométrie", "liste_geometrie"),
    ("mode_saisie", "Mode de saisie", "liste_mode_saisie"),
    ("chevauchement", "Chevauchement", "case_chevauchement"),
    ("taille_roster", "Taille du roster", "liste_taille"),
    ("liste_fixe", "Liste fixe\n(une par ligne : 1=Lundi)", "texte4"),
    ("affichage", "Affichage", "liste_affichage"),
    ("titre_roster", "Titre des lignes", "liste_titre"),
    ("image", "Image", "liste_image"),
    ("expression", "Expression", "saisie"),
    ("type_variable", "Type de la variable", "liste_type_variable"),
    ("condition", "Condition d'activation", "saisie"),
    ("validation", "Validation(s)\n(une par ligne)", "texte2"),
    ("message_validation", "Message(s)\n(« avertissement: »\npour un avertissement)", "texte2"),
    ("valeurs_speciales", "Valeurs spéciales\n(-99=Ne sait pas)", "texte2"),
    ("instruction", "Instruction", "saisie"),
    ("portee", "Portée", "liste_portee"),
    ("critique", "Critique", "case_critique"),
    ("etiquette", "Étiquette", "saisie"),
    ("max_reponses", "Réponses max.", "saisie"),
    ("masque", "Masque de saisie", "saisie"),
    ("exporter", "Export", "case_export"),
    ("masquer_si_desactive", "Si désactivé", "case_masquer"),
    ("masquer_instructions", "Instruction masquée", "case_masquer_instr"),
    ("afficher_en_liste", "Afficher en liste\n(oui, ou seuil)", "saisie"),
]
# valeurs fixes des listes déroulantes (les autres sont calculées selon le questionnaire)
VALEURS_FIXES = {
    "liste_type": [LIBELLES_TYPES.get(t, t) for t in TYPES_CANONIQUES],
    "liste_type_variable": ["booleen", "entier", "decimal", "date", "texte"],
    "liste_portee": ["enqueteur", "superviseur", "cachee", "identification"],
    "liste_affichage": ["sous_section", "plat", "tableau", "matrice"],
    "liste_geometrie": ["polygone", "ligne", "point", "multipoint"],
    "liste_mode_saisie": ["manuel", "automatique", "semi_automatique"],
}
CASES = {"case_export": "Inclure dans l'export des données",
         "case_combobox": "Liste déroulante avec recherche (longues listes)",
         "case_critique": "Question critique (bloque l'envoi si elle est en erreur)",
         "case_ordonne": "Enregistrer l'ordre dans lequel les réponses sont cochées",
         "case_milliers": "Afficher le séparateur des milliers (1 000 000)",
         "case_non_negatif": "Refuser les valeurs négatives",
         "case_heure": "Enregistrer la date et l'heure de la tablette (un appui suffit)",
         "case_signature": "Recueillir une signature au lieu d'une photo",
         "case_chevauchement": "Signaler les tracés qui se chevauchent entre lignes du roster",
         "case_masquer": "Masquer (au lieu de griser) quand la condition est fausse",
         "case_masquer_instr": "Masquer l'instruction derrière un bouton"}

_Q = {"type", "variable", "texte", "condition", "validation", "message_validation", "instruction", "etiquette",
      "portee", "critique", "masquer_si_desactive", "masquer_instructions"}
_G = {"type", "texte", "variable", "condition", "masquer_si_desactive"}
_LIAISON = {"liee_a", "filtre"}
_NUM = {"separateur_milliers", "non_negatif", "valeurs_speciales"}
CHAMPS_VISIBLES = {
    "couverture": {"type"},
    "section": _G, "sous_section": _G,
    "roster": _G | {"taille_roster", "liste_fixe", "affichage", "titre_roster"},
    "fin": {"type"},
    "texte": _Q | {"masque"}, "entier": _Q | _NUM, "decimal": _Q | _NUM | {"decimales"},
    "date": _Q | {"heure_actuelle", "date_defaut"}, "gps": _Q,
    "geographie": _Q | {"geometrie", "mode_saisie", "chevauchement"},
    "code_barres": _Q,
    "photo": (_Q - {"validation", "message_validation"}) | {"signature"},
    "audio": _Q - {"validation", "message_validation"},
    "liste": _Q | {"max_reponses"},
    "choix_unique": _Q | {"modalites", "categories", "combobox", "afficher_en_liste", "cascade_de"} | _LIAISON,
    "choix_multiple": _Q | {"modalites", "categories", "combobox", "max_reponses", "ordonne"} | _LIAISON,
    "oui_non": _Q | {"modalites", "categories", "max_reponses", "ordonne", "filtre"},
    "texte_statique": {"type", "variable", "texte", "condition", "validation", "message_validation", "image",
                       "masquer_si_desactive"},
    "variable": {"type", "variable", "expression", "type_variable", "etiquette", "exporter"},
}


def libelle_type(t):
    from ..i18n import tr
    return tr(LIBELLES_TYPES.get(t, t))


class ConversionLigne:
    """Passage d'une ligne du classeur à une ligne de l'éditeur, et retour.

    Dans l'éditeur, les listes (modalités, liste fixe, valeurs spéciales) s'écrivent une par ligne ;
    dans le classeur, elles sont séparées par « ; »."""

    MULTILIGNES = ("modalites", "liste_fixe", "valeurs_speciales")

    @classmethod
    def depuis_classeur(cls, rec):
        ligne = {c: str(rec.get(c, "") or "") for c in COLONNES}
        ligne["type"] = TYPES.get(norm(ligne["type"]), ligne["type"])
        for champ in cls.MULTILIGNES:
            if ligne[champ]:
                separateur = "\n" if "\n" in ligne[champ].strip() else ";"
                ligne[champ] = "\n".join(p.strip() for p in ligne[champ].split(separateur) if p.strip())
        return ligne

    @classmethod
    def vers_classeur(cls, ligne):
        rec = {c: (ligne.get(c) or "").strip() for c in COLONNES}
        for champ in cls.MULTILIGNES:
            if rec[champ]:
                morceaux = [p.strip() for p in rec[champ].splitlines() if p.strip()]
                # « ; » dans un libellé : on garde une valeur par ligne dans la cellule
                rec[champ] = ("\n" if any(";" in p for p in morceaux) else "; ").join(morceaux)
        return rec


# --- présentation -------------------------------------------------------------

# sections du formulaire, dans l'ordre d'affichage (un champ masqué pour le type n'apparaît pas)
SECTIONS_FORMULAIRE = [
    ("Essentiel", ["type", "variable", "texte", "expression", "type_variable"]),
    ("Réponses", ["modalites", "categories", "combobox", "afficher_en_liste", "cascade_de", "liee_a", "filtre", "ordonne",
                  "max_reponses", "valeurs_speciales", "decimales", "separateur_milliers", "non_negatif",
                  "heure_actuelle", "date_defaut", "signature", "masque", "image"]),
    ("Carte", ["geometrie", "mode_saisie", "chevauchement"]),
    ("Roster", ["taille_roster", "liste_fixe", "affichage", "titre_roster"]),
    ("Logique", ["condition", "masquer_si_desactive", "validation", "message_validation", "critique"]),
    ("Présentation et export", ["instruction", "masquer_instructions", "portee", "etiquette", "exporter"]),
]

# familles de types (menu « Ajouter »), avec une couleur et un symbole par famille
FAMILLES_TYPES = [
    ("Structure", "#6366f1", ["couverture", "section", "sous_section", "roster", "fin"]),
    ("Questions", "#0ea5e9", ["texte", "entier", "decimal", "choix_unique", "choix_multiple", "oui_non",
                              "liste", "date", "gps", "geographie", "code_barres", "photo", "audio"]),
    ("Autres", "#10b981", ["texte_statique", "variable"]),
]
SYMBOLES_TYPES = {
    "couverture": "◆", "section": "§", "sous_section": "▸", "roster": "↻", "fin": "└",
    "texte": "T", "entier": "#", "decimal": ",", "choix_unique": "◉", "choix_multiple": "☑", "oui_non": "±",
    "liste": "≡", "date": "▦", "gps": "⌖",
    "geographie": "⬠", "code_barres": "▥", "photo": "◫", "audio": "♪", "texte_statique": "ℹ", "variable": "ƒ",
}
DESCRIPTIONS_COURTES = {
    "couverture": "Questions d'identification", "section": "Nouveau chapitre", "sous_section": "Groupe de questions",
    "roster": "Groupe répété", "fin": "Ferme le groupe ouvert", "texte": "Réponse libre", "entier": "Nombre entier",
    "decimal": "Nombre décimal", "choix_unique": "Une réponse", "choix_multiple": "Plusieurs réponses",
    "oui_non": "Oui/Non par item", "liste": "Liste d'éléments saisis", "date": "Date ou heure actuelle", "gps": "Coordonnées",
    "geographie": "Tracé sur une carte", "code_barres": "Scan de code", "photo": "Photo ou signature",
    "audio": "Enregistrement sonore",
    "texte_statique": "Texte affiché", "variable": "Calculée à partir des réponses",
}


def couleur_type(t):
    for _, couleur, types in FAMILLES_TYPES:
        if t in types:
            return couleur
    return "#9ca3af"
