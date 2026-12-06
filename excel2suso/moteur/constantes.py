"""Vocabulaire du classeur Excel et constantes du Designer."""

import re
import uuid

DESIGNER_URL = "https://designer.mysurvey.solutions"
GUID_VIDE = "00000000-0000-0000-0000-000000000000"  # le serveur remplace par l'utilisateur connecté
ESPACE_IDS = uuid.UUID("6f1d6c84-3f0c-4f5b-9a55-6c2a1a8e2b10")  # base des identifiants stables

# --- types de lignes de la feuille « questions » -----------------------------

TYPES = {
    "section": "section", "chapitre": "section",
    "couverture": "couverture", "page_de_couverture": "couverture", "cover": "couverture",
    "sous_section": "sous_section", "sous-section": "sous_section", "groupe": "sous_section",
    "roster": "roster",
    "fin": "fin", "fin_groupe": "fin", "fin_roster": "fin",
    "texte": "texte", "text": "texte",
    "entier": "entier", "integer": "entier",
    "decimal": "decimal", "nombre": "decimal",
    "choix_unique": "choix_unique", "single": "choix_unique",
    "choix_multiple": "choix_multiple", "multiple": "choix_multiple",
    "oui_non": "oui_non",
    "liste": "liste", "texte_liste": "liste", "list": "liste",
    "date": "date",
    "gps": "gps",
    "code_barres": "code_barres", "codebarres": "code_barres", "barcode": "code_barres", "qr": "code_barres",
    "qr_code": "code_barres",
    "photo": "photo", "image_photo": "photo", "picture": "photo", "multimedia": "photo",
    "audio": "audio", "enregistrement_audio": "audio",
    "geographie": "geographie", "geography": "geographie", "carte": "geographie", "surface_carte": "geographie",
    "area": "geographie",
    "texte_statique": "texte_statique", "statique": "texte_statique", "static": "texte_statique",
    "variable": "variable", "variable_calculee": "variable", "calcul": "variable",
}
TYPES_CANONIQUES = ["couverture", "section", "sous_section", "roster", "fin", "texte", "entier", "decimal",
                    "choix_unique", "choix_multiple", "oui_non", "liste", "date", "gps", "geographie",
                    "code_barres", "photo", "audio", "texte_statique", "variable"]
TYPES_QUESTION = {"texte", "entier", "decimal", "choix_unique", "choix_multiple", "oui_non", "liste",
                  "date", "gps", "geographie", "code_barres", "photo", "audio"}
TYPES_NUMERIQUES = {"entier", "decimal"}
TYPES_SANS_VALIDATION = {"photo", "audio"}       # le Designer n'accepte pas de validation sur ces questions
TYPES_CHOIX = {"choix_unique", "choix_multiple", "oui_non"}
TYPES_TAILLE_ROSTER = {"entier", "choix_multiple", "oui_non", "liste"}
TYPES_IDENTIFIANTS = {"texte", "entier", "decimal", "choix_unique", "date", "gps"}
TYPES_LIABLES = {"choix_unique", "choix_multiple"}
TYPES_GROUPE = ("couverture", "section", "sous_section", "roster")

# --- valeurs admises dans certaines colonnes ----------------------------------

TYPES_VARIABLE = {
    "entier": "LongInteger", "integer": "LongInteger", "longinteger": "LongInteger",
    "decimal": "Double", "double": "Double", "nombre": "Double",
    "booleen": "Boolean", "boolean": "Boolean", "logique": "Boolean", "": "Boolean",
    "date": "DateTime", "datetime": "DateTime",
    "texte": "String", "string": "String", "chaine": "String",
}
PORTEES = {
    "": "enqueteur", "enqueteur": "enqueteur", "interviewer": "enqueteur",
    "superviseur": "superviseur", "supervisor": "superviseur",
    "cachee": "cachee", "cache": "cachee", "hidden": "cachee",
    "identification": "identification", "identifiant": "identification", "identifying": "identification",
}
PORTEE_VERS_SCOPE = {"enqueteur": "Interviewer", "superviseur": "Supervisor", "cachee": "Hidden",
                     "identification": "Interviewer"}
GEOMETRIES = {"": "Polygon", "polygone": "Polygon", "polygon": "Polygon", "surface": "Polygon",
              "ligne": "Polyline", "polyligne": "Polyline", "polyline": "Polyline", "trajet": "Polyline",
              "point": "Point", "multipoint": "Multipoint", "points": "Multipoint"}
MODES_SAISIE = {"": "Manual", "manuel": "Manual", "manual": "Manual",
                "automatique": "Automatic", "automatic": "Automatic", "auto": "Automatic",
                "semi_automatique": "Semiautomatic", "semiautomatique": "Semiautomatic",
                "semiautomatic": "Semiautomatic", "semi": "Semiautomatic"}
AFFICHAGES = {"": "SubSection", "sous_section": "SubSection", "plat": "Flat", "flat": "Flat",
              "tableau": "Table", "table": "Table", "matrice": "Matrix", "matrix": "Matrix"}
OUI = {"oui", "o", "yes", "y", "1", "true", "vrai", "x"}
NON = {"non", "n", "no", "0", "false", "faux"}
EXTENSIONS_IMAGES = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".mp3", ".wav", ".mp4", ".pdf"}
PREFIXE_AVERTISSEMENT = re.compile(r"^\s*(avertissement|warning)\s*:\s*", re.I)

RE_VARIABLE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,31}$")
RE_NOM = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,24}$")   # catégories, macros, tables, images (≤ 25 car.)

# --- colonnes des feuilles ------------------------------------------------------

COLONNES = ["type", "variable", "texte", "modalites", "condition", "validation", "message_validation",
            "instruction", "portee", "critique", "taille_roster", "liste_fixe", "affichage", "titre_roster",
            "categories", "combobox", "cascade_de", "liee_a", "filtre", "ordonne", "valeurs_speciales",
            "decimales", "separateur_milliers", "non_negatif", "heure_actuelle", "date_defaut", "signature",
            "geometrie", "mode_saisie", "chevauchement",
            "etiquette", "max_reponses", "masque", "image", "expression", "type_variable", "exporter",
            "masquer_si_desactive", "masquer_instructions", "afficher_en_liste"]
ALIAS_COLONNES = {"filtre_liaison": "filtre"}     # anciens noms de colonnes encore acceptés
_LARGEURS = {"texte": 45, "modalites": 34, "condition": 26, "validation": 28, "message_validation": 32,
             "instruction": 30, "liste_fixe": 30, "expression": 34, "valeurs_speciales": 26, "etiquette": 22,
             "filtre": 24}
LARGEURS = [_LARGEURS.get(c, 16 if c in ("type", "variable") else 13) for c in COLONNES]
LISTES_DEROULANTES = {
    "type": TYPES_CANONIQUES,
    "portee": ["enqueteur", "superviseur", "cachee", "identification"],
    "critique": ["oui", "non"],
    "affichage": ["sous_section", "plat", "tableau", "matrice"],
    "combobox": ["oui", "non"],
    "type_variable": ["booleen", "entier", "decimal", "date", "texte"],
    "exporter": ["oui", "non"],
    "ordonne": ["oui", "non"],
    "separateur_milliers": ["oui", "non"],
    "non_negatif": ["oui", "non"],
    "heure_actuelle": ["oui", "non"],
    "signature": ["oui", "non"],
    "geometrie": ["polygone", "ligne", "point", "multipoint"],
    "mode_saisie": ["manuel", "automatique", "semi_automatique"],
    "chevauchement": ["oui", "non"],
    "masquer_si_desactive": ["oui", "non"],
    "masquer_instructions": ["oui", "non"],
}
COL_PARAMETRES = ["parametre", "valeur"]
PARAMETRES = {"masquer_si_desactive": "« oui » : tout élément désactivé est masqué (et non grisé) dans tout le "
                                      "questionnaire",
              "langue_par_defaut": "Nom de la langue d'origine du questionnaire, affiché à côté des traductions "
                                   "(ex. Français)"}
# métadonnées du questionnaire (Designer : Paramètres → Métadonnées) : clé de la feuille -> champ du Designer
METADONNEES = {"sous_titre": "subTitle", "type_etude": "studyType", "version": "version",
               "notes_version": "versionNotes", "nature_donnees": "kindOfData", "pays": "country", "annee": "year",
               "langue": "language", "couverture": "coverage", "univers": "universe", "unite_analyse": "unitOfAnalysis",
               "investigateur_principal": "primaryInvestigator", "financement": "funding", "consultant": "consultant",
               "mode_collecte": "modeOfDataCollection", "notes": "notes", "mots_cles": "keywords"}
TYPES_ETUDE = ["AdministrativeRecords", "AgriculturalCensus", "AgriculturalSurvey", "ChildLaborSurvey",
               "CoreWelfareIndicatorsQuestionnaire", "DemographicAndHealthSurvey", "EnterpriseSurvey",
               "EnterpriseCensus", "InformalSectorSurvey", "IntegratedSurvey", "MultipleIndicatorClusterSurvey",
               "LaborForceSurvey", "LivingStandardsMeasurementStudy", "HouseholdHealthSurvey", "HouseholdSurvey",
               "PriceSurvey", "PrioritySurvey", "PopulationAndHousingCensus", "SampleFrame",
               "ServiceProvisionAssessments", "SocioEconomicMonitoringSurvey", "StatisticalInfoAndMonitoringProg",
               "WorldFertilitySurvey", "WorldHealthSurvey"]                  # valeurs 1, 2, 3… du Designer
MODES_COLLECTE = ["Capi", "Cati", "FaceToFace", "Mail", "FocusGroup", "Internet", "Other"]
PARAMETRES.update({k: f"Métadonnées : {v}" + (f" ({', '.join(TYPES_ETUDE)})" if k == "type_etude" else
                                              f" ({', '.join(MODES_COLLECTE)})" if k == "mode_collecte" else
                                              " (année sur 4 chiffres)" if k == "annee" else "")
                   for k, v in METADONNEES.items()})
COL_CATEGORIES = ["categorie", "valeur", "libelle", "parent", "image"]
COL_MACROS = ["nom", "contenu", "description"]
COL_IMAGES = ["nom", "fichier"]
COL_REGLES = ["nom", "message", "expression", "description"]
TRAD_FIXES = ["variable", "element", "original"]   # puis une colonne par langue
PREFIXE_TABLE = "table_"

# --- fichiers de traduction du Designer -----------------------------------------

TRAD_ENTETES = ["Entity Id", "Variable", "Type", "Index", "Original text", "Translation"]
TRAD_TYPES = {"texte": "Title", "titre": "Title", "instruction": "Instruction", "message": "CriticalRuleMessage"}
TRAD_NOMS_TYPES = {"title": "Title", "instruction": "Instruction", "validationmessage": "ValidationMessage",
                   "optiontitle": "OptionTitle", "fixedrostertitle": "FixedRosterTitle",
                   "specialvalue": "SpecialValue", "criticalrulemessage": "CriticalRuleMessage"}

# --- modes d'envoi --------------------------------------------------------------

MODES = {"nouveau": "Nouveau questionnaire",
         "remplacer": "Mettre à jour un questionnaire existant (son contenu est remplacé)",
         "ajouter": "Ajouter à la fin d'un questionnaire existant"}
