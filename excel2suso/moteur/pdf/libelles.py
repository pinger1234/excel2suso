"""Libellés imprimés par le Designer dans l'export PDF, en français et en anglais."""

import re

# marqueurs de la marge gauche : critique, instruction, condition, filtre, validation n, message n
MARQUEUR = re.compile(r"^(C|I|E|F|[VWM]\d+)$")

# « Et 1588 autres symboles [6] » : renvoi vers une annexe
LIEN_ANNEXE = re.compile(r"(?:Et|And) (\d+) (?:autres symboles|other symbols) \[(\d+)\]")

# types de questions (en majuscules, comme imprimés), du plus précis au plus général
TYPES_QUESTION = [
    (("CHOIX UNIQUE", "SINGLE-SELECT"), "choix_unique"),
    (("CHOIX MULTIPLE", "MULTI-SELECT"), "choix_multiple"),
    (("NUMÉRIQUE: ENTIER", "NUMERIC: INTEGER"), "entier"),
    (("NUMÉRIQUE: DÉCIMAL", "NUMERIC: DECIMAL"), "decimal"),
    (("DATE: HEURE ACTUELLE", "DATE: CURRENT TIME"), "date+heure"),
    (("DATE",), "date"),
    (("GPS",), "gps"),
    (("CODE BARRE", "BARCODE"), "code_barres"),
    (("IMAGE", "PICTURE"), "photo"),
    (("AUDIO",), "audio"),
    (("LISTE", "LIST"), "liste"),
    (("GÉOGRAPHIE", "GEOGRAPHY"), "geographie"),
    (("TEXTE", "TEXT"), "texte"),
]
OPTIONS_CHOIX = {
    "combobox": ("BOÎTE COMBO", "COMBO BOX"),
    "cascade": ("EN CASCADE", "CASCADING"),
    "oui_non": ("OUI / NON", "YES/NO"),
    "ordonne": ("ORDONNÉ", "ORDERED"),
}
GEOMETRIES = {"POLYGONE": "polygone", "POLYGON": "polygone", "POLYLIGNE": "ligne", "POLYLINE": "ligne",
              "POINT": "point", "MULTIPOINT": "multipoint"}
MODES_SAISIE = {"MANUAL": "manuel", "AUTOMATIC": "automatique", "SEMIAUTOMATIC": "semi_automatique"}
PORTEES = {"SUPERVISEUR": "superviseur", "SUPERVISOR": "superviseur", "CACHÉ": "cachee", "CACHEE": "cachee",
           "HIDDEN": "cachee", "IDENTIFYING": "identification", "PRÉREMPLI": "identification",
           "PREFILLED": "identification"}
TYPES_VARIABLE = {"LONG": "entier", "DOUBLE": "decimal", "BOOLEAN": "booleen", "STRING": "texte",
                  "DATETIME": "date", "DATE": "date"}

PORTEE = ("CHAMP D'APPLICATION:", "SCOPE:")
SOURCE_CATEGORIES = re.compile(r"(?:SOURCE DES CATÉGORIES|SOURCE OF CATEGORIES):\s*(?:TABLEAU|ROSTER|QUESTION)\s+(\w+)",
                               re.I)
ROSTER = ("Tableau:", "Roster:")
GENERE = ("généré", "generated")
STATIQUE = (("TEXTE", "STATIQUE"), ("STATIC", "TEXT"))
VARIABLE = "VARIABLE"
EXCLUE = ("exclue des données", "excluded from the exported")
SPECIALES = ("Valeurs spéciales", "Special values")
MODE_SAISIE = ("Mode de saisie", "Input mode")
CHEVAUCHEMENT = ("Détection de chevauchement", "Overlap detection")
COUVERTURE = ("COUVERTURE", "COVER")
ANNEXE = re.compile(r"^\s*(ANNEXE|APPENDIX)\s+([A-Z])\b", re.M)
ENTREE_CATEGORIES = re.compile(r"\[(\d+)\]\s+(\w+)\s*\n\s*[СC]at[ée]gor(?:ies|y)?\s*:\s*(.*?)(?=\n\[\d+\]\s|\Z)", re.S)
ENTREE_VARIABLE = re.compile(r"\[(\d+)\]\s+(\w+):\s*\n(.*?)(?=\n\[\d+\]\s|\Z)", re.S)

# comptes de la page de garde, pour contrôler l'import
STATS = {
    "sections": r"Sections:\s*(\d+)",
    "sous_sections": r"(?:Sous-sections|Sub-sections):\s*(\d+)",
    "questions": r"Questions:\s*(\d+)",
    "rosters": r"(?:Tableaux|Rosters):\s*(\d+)",
    "variables": r"Variables:\s*(\d+)",
}
