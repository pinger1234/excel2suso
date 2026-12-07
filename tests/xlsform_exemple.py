"""Construit un formulaire XLSForm de test (ODK / KoboToolbox) couvrant les cas courants.

    python tests/xlsform_exemple.py [sortie.xlsx]"""
import sys

import openpyxl

SURVEY = [
    ["type", "name", "label::Français (fr)", "label::English (en)", "hint::Français (fr)", "hint::English (en)",
     "required", "relevant", "constraint", "constraint_message::Français (fr)", "constraint_message::English (en)",
     "calculation", "appearance", "choice_filter", "repeat_count", "parameters"],
    ["start", "start"] + [""] * 14,
    ["end", "end"] + [""] * 14,
    ["deviceid", "deviceid"] + [""] * 14,
    ["begin_group", "identification", "Identification", "Identification"] + [""] * 12,
    ["select_one region", "region", "Région", "Region", "", "", "yes"] + [""] * 9,
    ["select_one commune", "commune", "Commune", "Municipality", "", "", "yes", "", "", "", "", "", "minimal",
     "region=${region}", "", ""],
    ["text", "nom_chef", "Nom du chef de ménage", "Name of household head", "Nom complet", "Full name", "yes",
     "", "string-length(.) >= 2", "Nom trop court", "Name too short", "", "", "", "", ""],
    ["date", "date_visite", "Date de la visite", "Date of visit", "", "", "", "", ". <= today()",
     "Pas de date future", "No future date", "", "", "", "", ""],
    ["time", "heure", "Heure de début", "Start time"] + [""] * 12,
    ["geopoint", "gps", "Coordonnées GPS", "GPS coordinates"] + [""] * 12,
    ["end_group", ""] + [""] * 14,
    ["begin_group", "menage", "Ménage", "Household"] + [""] * 12,
    ["integer", "taille", "Combien de personnes vivent dans le ménage ?", "How many people live in the household?",
     "", "", "yes", "", ". > 0 and . <= 30", "Entre 1 et 30", "Between 1 and 30", "", "", "", "", ""],
    ["begin_repeat", "membres", "Membres du ménage", "Household members", "", "", "", "", "", "", "", "", "",
     "", "${taille}", ""],
    ["text", "prenom", "Prénom", "First name", "", "", "yes"] + [""] * 9,
    ["integer", "age", "Âge de ${prenom}", "Age of ${prenom}", "", "", "yes", "", ". >= 0 and . < 120",
     "Âge impossible", "Impossible age", "", "", "", "", ""],
    ["select_one oui_non", "ecole", "${prenom} va-t-il à l'école ?", "Does ${prenom} attend school?", "", "", "",
     "${age} >= 6 and ${age} <= 18"] + [""] * 8,
    ["select_multiple langues", "langues", "Langues parlées", "Languages spoken", "", "", "", "",
     "count-selected(.) <= 3", "Trois au plus", "At most three", "", "", "", "", ""],
    ["end_repeat", ""] + [""] * 14,
    ["calculate", "nb_enfants", "", "", "", "", "", "", "", "", "", "sum(${age})"] + [""] * 4,
    ["select_multiple equipements", "equipements", "Équipements du ménage", "Household assets"] + [""] * 12,
    ["note", "note_voiture", "Le ménage possède une voiture.", "The household owns a car.", "", "", "",
     "selected(${equipements}, 'voiture')"] + [""] * 8,
    ["decimal", "depenses", "Dépenses du mois", "Monthly expenses", "", "", "", "not(selected(${equipements}, 'aucun'))",
     ". >= 0", "Montant positif", "Positive amount", "", "", "", "", ""],
    ["range", "satisfaction", "Satisfaction (1 à 5)", "Satisfaction (1 to 5)"] + [""] * 11 + ["start=1 end=5 step=1"],
    ["calculate", "riche", "", "", "", "", "", "", "", "", "", "if(${depenses} > 100000, 'oui', 'non')"] + [""] * 4,
    ["select_one oui_non", "eau", "Accès à l'eau potable ?", "Access to drinking water?", "", "", "yes"] + [""] * 9,
    ["text", "source_eau", "Source d'eau", "Water source", "", "", "", "${eau} = 'oui'"] + [""] * 8,
    ["image", "photo_maison", "Photo du logement", "Photo of the dwelling"] + [""] * 12,
    ["image", "signature", "Signature", "Signature"] + [""] * 8 + ["signature"] + [""] * 3,
    ["barcode", "code", "Code-barres", "Barcode"] + [""] * 12,
    ["video", "video", "Vidéo", "Video"] + [""] * 12,
    ["acknowledge", "fin_ok", "Fin de l'entretien", "End of interview"] + [""] * 12,
    ["end_group", ""] + [""] * 14,
]
CHOICES = [
    ["list_name", "name", "label::Français (fr)", "label::English (en)", "region"],
    ["region", "1", "Nord", "North", ""], ["region", "2", "Sud", "South", ""],
    ["commune", "11", "Commune A", "Municipality A", "1"], ["commune", "12", "Commune B", "Municipality B", "1"],
    ["commune", "21", "Commune C", "Municipality C", "2"],
    ["oui_non", "oui", "Oui", "Yes", ""], ["oui_non", "non", "Non", "No", ""],
    ["langues", "fr", "Français", "French", ""], ["langues", "en", "Anglais", "English", ""],
    ["langues", "autre", "Autre", "Other", ""],
    ["equipements", "radio", "Radio", "Radio", ""], ["equipements", "voiture", "Voiture", "Car", ""],
    ["equipements", "aucun", "Aucun", "None", ""],
]
SETTINGS = [["form_title", "form_id", "version", "default_language"],
            ["Enquête ménages ODK", "enquete_menages", "2027010101", "Français (fr)"]]


def ecrire(chemin):
    wb = openpyxl.Workbook()
    for nom, lignes in (("survey", SURVEY), ("choices", CHOICES), ("settings", SETTINGS)):
        ws = wb.active if nom == "survey" else wb.create_sheet(nom)
        ws.title = nom
        for l in lignes:
            ws.append(l)
    wb.save(chemin)
    return chemin


if __name__ == "__main__":
    print(ecrire(sys.argv[1] if len(sys.argv) > 1 else "formulaire_odk.xlsx"))
