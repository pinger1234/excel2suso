"""Questionnaire d'exemple : un ménage avec membres, logement, catégories, traduction…"""

import base64
import copy
import os

from .images import png

from .projet import Projet


def _ex(type_, variable="", texte="", **autres):
    ligne = {"type": type_, "variable": variable, "texte": texte}
    ligne.update(autres)
    return ligne


QUESTIONS = [
    _ex("couverture"),
    _ex("texte", "id_menage", "Numéro du ménage", portee="identification"),
    _ex("choix_unique", "region", "Région", modalites="1=Nord; 2=Centre; 3=Sud", portee="identification"),
    _ex("choix_unique", "commune", "Commune", modalites="11=Commune A|1; 12=Commune B|1; 21=Commune C|2; "
                                                        "22=Commune D|2; 31=Commune E|3",
        cascade_de="region", portee="identification"),
    _ex("section", "s_menage", "Identification du ménage"),
    _ex("texte_statique", "consigne", "Présentez-vous et expliquez le but de l'enquête.", image="logo"),
    _ex("texte", "nom_chef", "Nom du chef de ménage", instruction="Nom et prénom", etiquette="Nom du chef",
        critique="oui", validation="self.Length >= 2", message_validation="Nom trop court"),
    _ex("date", "date_visite", "Date de la visite", date_defaut="2027-01-15"),
    _ex("date", "heure_debut", "Heure de début de l'entretien", heure_actuelle="oui"),
    _ex("code_barres", "code_menage", "Scannez le code-barres de l'étiquette du ménage"),
    _ex("gps", "position", "Coordonnées GPS du logement"),
    _ex("entier", "taille_menage", "Combien de personnes vivent dans ce ménage ?",
        validation="self > 0 && self <= 30\nself <= 15",
        message_validation="Entre 1 et 30 personnes\navertissement: ménage très grand, vérifiez",
        etiquette="Taille du ménage", valeurs_speciales="-99=Ne sait pas"),
    _ex("roster", "membres", "Membres du ménage", taille_roster="taille_menage", affichage="sous_section",
        titre_roster="nom_membre"),
    _ex("texte", "nom_membre", "Prénom du membre"),
    _ex("entier", "age", "Quel âge a %nom_membre% ?", validation="self >= 0 && self <= 120",
        message_validation="Âge entre 0 et 120 ans", etiquette="Âge"),
    _ex("choix_unique", "sexe", "Sexe de %nom_membre%", modalites="1=Masculin; 2=Féminin", etiquette="Sexe"),
    _ex("choix_unique", "scolarise", "%nom_membre% va-t-il/elle à l'école ?", modalites="1=Oui; 2=Non",
        condition="age >= 6 && age <= 18"),
    _ex("choix_unique", "profession", "Profession principale de %nom_membre%", categories="professions",
        combobox="oui", condition="$adulte_age"),
    _ex("variable", "adulte", etiquette="Membre adulte", expression="$adulte_age", type_variable="booleen"),
    _ex("fin"),
    _ex("variable", "nb_adultes", etiquette="Nombre d'adultes",
        expression="membres.Count(x => x.adulte == true)", type_variable="entier"),
    _ex("choix_unique", "repondant", "Qui répond au questionnaire ?", liee_a="nom_membre",
        filtre="@current.age >= 15"),
    _ex("photo", "signature_rep", "Signature du répondant", signature="oui"),
    _ex("section", "s_logement", "Logement"),
    _ex("texte_statique", "intro_logement", "Les questions suivantes portent sur le logement."),
    _ex("choix_unique", "type_toit", "Matériau principal du toit", categories="toits"),
    _ex("texte", "toit_autre", "Précisez l'autre matériau", condition="type_toit == 99"),
    _ex("liste", "pieces", "Citez les pièces du logement", max_reponses="15"),
    _ex("roster", "r_pieces", "Pièces", taille_roster="pieces", affichage="tableau"),
    _ex("decimal", "surface", "Surface de la pièce (m²)", decimales="2", non_negatif="oui",
        validation="self > 0", message_validation="Surface positive"),
    _ex("fin"),
    _ex("roster", "r_repas", "Repas de la veille", liste_fixe="1=Petit déjeuner; 2=Déjeuner; 3=Dîner"),
    _ex("oui_non", "aliments", "Aliments consommés", modalites="1=Céréales; 2=Légumes; 3=Viande; 4=Poisson"),
    _ex("fin"),
    _ex("choix_multiple", "equipements", "Quels équipements le ménage possède-t-il ?",
        modalites="1=Radio; 2=Télévision; 3=Réfrigérateur; 4=Moto; 5=Voiture",
        instruction="Cochez toutes les réponses"),
    _ex("choix_multiple", "sources_eau", "Sources d'eau utilisées, de la plus à la moins fréquente",
        modalites="1=Robinet; 2=Forage; 3=Puits; 4=Rivière; 5=Achat", ordonne="oui", max_reponses="3",
        filtre="@optioncode != 1 || equipements.Contains(3)"),
    _ex("photo", "photo_logement", "Photo de la façade du logement"),
    _ex("geographie", "parcelle", "Tracez le contour de la parcelle du logement", geometrie="polygone",
        mode_saisie="manuel"),
    _ex("decimal", "depense", "Dépense mensuelle en eau (en milliers)", separateur_milliers="oui",
        validation="self >= 0 && (!prix.ContainsKey(region.Value) || self <= prix[region.Value].max)",
        message_validation="Montant hors limites"),
    _ex("section", "s_controle", "Contrôle"),
    _ex("choix_unique", "verif_sup", "Le superviseur a-t-il vérifié ce questionnaire ?",
        modalites="1=Oui; 2=Non", portee="superviseur"),
    _ex("texte", "code_cache", "Code interne", portee="cachee"),
    _ex("audio", "audio_entretien", "Enregistrez la dernière question de l'entretien"),
]
CATEGORIES = [
    {"categorie": "professions", "valeur": str(v), "libelle": t}
    for v, t in [(1, "Agriculteur"), (2, "Éleveur"), (3, "Pêcheur"), (4, "Commerçant"), (5, "Artisan"),
                 (6, "Enseignant"), (7, "Agent de santé"), (8, "Fonctionnaire"), (9, "Élève / étudiant"),
                 (10, "Sans emploi"), (99, "Autre")]
] + [
    {"categorie": "toits", "valeur": str(v), "libelle": t, "image": img}
    for v, t, img in [(1, "Tôle", "toit_tole"), (2, "Tuile", ""), (3, "Paille", ""), (4, "Béton", ""),
                      (99, "Autre", "")]
]
MACROS = [{"nom": "adulte_age", "contenu": "age >= 18", "description": "Membre de 18 ans ou plus"}]
REGLES = [{"nom": "chef_present", "message": "Le ménage doit compter au moins un adulte",
           "expression": "nb_adultes >= 1", "description": "Vérifie la composition du ménage"}]
IMAGES = [{"nom": "logo", "fichier": "images/logo.png"},
          {"nom": "toit_tole", "fichier": "images/toit_tole.png"}]
TABLES = {"prix": {"colonnes": ["rowcode", "min", "max"],
                   "lignes": [["1", "0", "50"], ["2", "0", "80"], ["3", "0", "60"]]}}
TRADUCTIONS = {
    "langues": ["English"],
    "lignes": [
        {"variable": "", "element": "titre", "original": "", "English": "Household survey"},
        {"variable": "s_menage", "element": "texte", "original": "Identification du ménage",
         "English": "Household identification"},
        {"variable": "taille_menage", "element": "texte", "original": "Combien de personnes vivent dans ce ménage ?",
         "English": "How many people live in this household?"},
        {"variable": "taille_menage", "element": "validation:1", "original": "Entre 1 et 30 personnes",
         "English": "Between 1 and 30 people"},
        {"variable": "taille_menage", "element": "valeur_speciale:-99", "original": "Ne sait pas",
         "English": "Don't know"},
        {"variable": "sexe", "element": "texte", "original": "Sexe de %nom_membre%", "English": "Sex of %nom_membre%"},
        {"variable": "sexe", "element": "modalite:1", "original": "Masculin", "English": "Male"},
        {"variable": "sexe", "element": "modalite:2", "original": "Féminin", "English": "Female"},
        {"variable": "commune", "element": "modalite:11", "original": "Commune A", "English": "Municipality A"},
        {"variable": "professions", "element": "modalite:1", "original": "Agriculteur", "English": "Farmer"},
        {"variable": "r_repas", "element": "liste_fixe:1", "original": "Petit déjeuner", "English": "Breakfast"},
        {"variable": "chef_present", "element": "message", "original": "Le ménage doit compter au moins un adulte",
         "English": "The household must include at least one adult"},
    ],
}

# ancienne image d'exemple (PNG endommagé, refusé par le Designer) : remplacée si on la retrouve sur le disque
PNG_ENDOMMAGE = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkqP9fDwAEuAH/ZZ5sCQAAAABJRU5ErkJggg==")


def _logo(x, y):
    """Logo 96×96 : disque indigo sur fond clair, avec une maison blanche."""
    cx = cy = 47.5
    if (x - cx) ** 2 + (y - cy) ** 2 > 44 ** 2:
        return (246, 247, 251)
    toit = 22 <= y <= 46 and abs(x - cx) <= (y - 22) * 1.1
    murs = 46 < y <= 72 and abs(x - cx) <= 22
    porte = 56 <= y <= 72 and abs(x - cx) <= 5
    if (toit or murs) and not porte:
        return (255, 255, 255)
    return (79, 70, 229)


def _toit_tole(x, y):
    """Tôle ondulée 96×96 : bandes grises dégradées."""
    onde = (x % 12) / 11
    gris = int(120 + 100 * (1 - abs(onde - 0.5) * 2))
    return (gris, gris + 4 if gris < 251 else 255, gris + 10 if gris < 245 else 255)


DESSINS = {"logo": _logo, "toit_tole": _toit_tole}


def projet_exemple():
    return Projet(questions=copy.deepcopy(QUESTIONS), categories=copy.deepcopy(CATEGORIES),
                  macros=copy.deepcopy(MACROS), regles=copy.deepcopy(REGLES), images=copy.deepcopy(IMAGES),
                  traductions=copy.deepcopy(TRADUCTIONS), tables=copy.deepcopy(TABLES))


def ecrire_images_exemple(dossier):
    """Crée les images de l'exemple dans le dossier indiqué (si elles n'existent pas, ou si c'est encore
    l'ancienne image endommagée des versions précédentes)."""
    for image in IMAGES:
        chemin = os.path.join(dossier, image["fichier"])
        if os.path.exists(chemin):
            with open(chemin, "rb") as f:
                if f.read() != PNG_ENDOMMAGE:
                    continue
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "wb") as f:
            f.write(png(96, 96, DESSINS[image["nom"]]))
