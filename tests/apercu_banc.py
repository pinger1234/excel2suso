"""Banc d'essai de l'aperçu interactif : un questionnaire qui utilise toutes les fonctions de Survey Solutions
que l'aperçu doit reproduire (13 types de questions et leurs options, textes statiques, variables, groupes,
rosters des 4 sources et des 4 affichages, questions liées, filtres, cascades, tables, macros, traductions,
portées, questions et règles critiques), puis :

  1. la logique de l'entretien sous Node (tests/apercu_banc.mjs) ;
  2. la page dans Chromium (Playwright), si installé : chaque widget, la navigation façon Testeur, le bilan.

    python tests/apercu_banc.py [--garder DOSSIER] [--captures DOSSIER] [--sans-navigateur]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from excel2suso.moteur.apercu import Apercu  # noqa: E402
from excel2suso.moteur.images import png  # noqa: E402
from excel2suso.moteur.projet import Projet  # noqa: E402


def _q(type_, variable="", texte="", **autres):
    ligne = {"type": type_, "variable": variable, "texte": texte}
    ligne.update(autres)
    return ligne


QUESTIONS = [
    _q("couverture"),
    _q("texte", "b_id", "Identifiant du banc", portee="identification"),
    _q("choix_unique", "b_zone", "Zone", modalites="1=Urbaine; 2=Rurale", portee="identification"),

    # ---- 1. les 13 types de questions et leurs options
    _q("section", "s_types", "Types de questions"),
    _q("texte", "t_masque", "Code avec masque", masque="##-~~"),
    _q("texte", "t_courriel", "Adresse électronique", validation="IsValidEmail(self)",
       message_validation="Adresse invalide"),
    _q("entier", "e_nombre", "Nombre avec séparateur de milliers", separateur_milliers="oui", non_negatif="oui"),
    _q("entier", "e_special", "Âge déclaré", valeurs_speciales="-98=Refus; -99=Ne sait pas",
       validation="self < 0 || self <= 120", message_validation="Âge entre 0 et 120 ans"),
    _q("decimal", "d_poids", "Poids (kg)", decimales="1", validation="self < 300\nself < 150",
       message_validation="Poids impossible\navertissement: poids élevé, vérifiez"),
    _q("choix_unique", "cu_simple", "Choix simple", modalites="1=Un; 2=Deux; 3=Trois"),
    _q("choix_unique", "cu_combo", "Pays (liste déroulante)", categories="pays", combobox="oui"),
    _q("choix_unique", "cu_liste", "Couleur (liste déroulante affichée en liste)", categories="couleurs",
       combobox="oui", afficher_en_liste="oui"),
    _q("choix_unique", "cu_image", "Toit (réponses illustrées)", categories="toits"),
    _q("choix_unique", "cu_ville", "Ville (cascade sur le pays)", categories="villes", cascade_de="cu_combo"),
    _q("choix_multiple", "cm_ordre", "Choix multiple ordonné, deux au plus", modalites="1=A; 2=B; 3=C; 4=D",
       ordonne="oui", max_reponses="2"),
    _q("choix_multiple", "cm_filtre", "Choix multiple filtré (D seulement si « Un »)", modalites="1=A; 2=B; 3=C; 4=D",
       filtre="@optioncode != 4 || cu_simple == 1"),
    _q("oui_non", "yn", "Équipements du logement", modalites="1=Eau; 2=Électricité; 3=Internet", ordonne="oui",
       max_reponses="2"),
    _q("liste", "l_items", "Trois noms au plus", max_reponses="3"),
    _q("date", "dt_simple", "Date de l'enquête", date_defaut="2027-01-15"),
    _q("date", "dt_heure", "Heure de début", heure_actuelle="oui"),
    _q("gps", "g_point", "Position du logement"),
    _q("geographie", "geo_surface", "Contour de la parcelle", geometrie="polygone"),
    _q("code_barres", "cb_code", "Code-barres de l'étiquette"),
    _q("photo", "ph_photo", "Photo du logement"),
    _q("photo", "ph_signature", "Signature du répondant", signature="oui"),
    _q("audio", "au_son", "Enregistrement de la dernière question"),
    _q("texte_statique", "ts_html",
       '<b>Gras</b> <i>italique</i> <font color="red">rouge</font> <script>alert(1)</script> : %d_poids% kg',
       condition="IsAnswered(d_poids)", validation="d_poids < 100", message_validation="Texte statique : poids ≥ 100",
       image="logo"),
    _q("variable", "v_long", expression="e_nombre * 2", type_variable="entier", etiquette="Double du nombre"),
    _q("variable", "v_double", expression="d_poids / 4", type_variable="decimal"),
    _q("variable", "v_bool", expression="cm_ordre.Contains(2)", type_variable="booleen"),
    _q("variable", "v_date", expression="dt_simple.Value.AddDays(7)", type_variable="date"),
    _q("variable", "v_texte", expression='t_masque + "/" + cu_simple', type_variable="texte"),

    # ---- 2. conditions, groupes, portées, questions critiques
    _q("section", "s_cond", "Conditions et groupes"),
    _q("choix_unique", "k_mode", "Afficher le groupe ?", modalites="1=Oui; 2=Non"),
    _q("sous_section", "k_groupe", "Groupe conditionnel", condition="k_mode == 1"),
    _q("texte", "k_dans", "Question du groupe"),
    _q("fin"),
    _q("texte", "k_grise", "Grisée si désactivée", condition="k_mode == 1"),
    _q("texte", "k_masquee", "Masquée si désactivée", condition="k_mode == 1", masquer_si_desactive="oui"),
    _q("texte", "k_instr", "Instruction repliée", instruction="Instruction pour l'enquêteur",
       masquer_instructions="oui"),
    _q("entier", "k_critique", "Question critique", critique="oui", validation="self > 0",
       message_validation="Doit être positif"),
    _q("texte", "k_sup", "Question du superviseur", portee="superviseur"),
    _q("texte", "k_cache", "Question cachée", portee="cachee"),
    _q("variable", "k_sec_ok", expression="IsSectionAnswered(k_groupe)", type_variable="booleen"),
    _q("variable", "k_sec_nb", expression="EnabledQuestionsCount(s_cond)", type_variable="entier"),

    # ---- 3. rosters : 4 sources, 4 affichages, imbrication, questions liées
    _q("section", "s_rosters", "Rosters"),
    _q("entier", "r_nb", "Nombre de personnes", validation="self <= 10", message_validation="10 au plus"),
    _q("roster", "r_pers", "Personnes", taille_roster="r_nb", titre_roster="r_nom"),
    _q("texte", "r_nom", "Prénom de la personne"),
    _q("entier", "r_age", "Âge de %r_nom%"),
    _q("variable", "r_code", expression="@rowcode", type_variable="entier"),
    _q("variable", "r_index", expression="@rowindex", type_variable="entier"),
    _q("roster", "r_enf", "Enfants de %r_nom%", liste_fixe="1=Filles; 2=Garçons", affichage="plat"),
    _q("entier", "r_enf_nb", "Nombre de %rostertitle%"),
    _q("fin"),
    _q("fin"),
    _q("choix_multiple", "r_biens", "Biens possédés", modalites="1=Vélo; 2=Moto; 3=Voiture"),
    _q("roster", "r_r_biens", "Valeur des biens", taille_roster="r_biens", affichage="tableau"),
    _q("entier", "r_valeur", "Valeur : %rostertitle%"),
    _q("choix_unique", "r_etat", "État", modalites="1=Bon; 2=Mauvais"),
    _q("fin"),
    _q("oui_non", "r_yn", "Cultures pratiquées", modalites="1=Maïs; 2=Riz; 3=Manioc"),
    _q("roster", "r_r_yn", "Cultures", taille_roster="r_yn", affichage="matrice"),
    _q("choix_unique", "r_irrig", "Irriguée ?", modalites="1=Oui; 2=Non"),
    _q("fin"),
    _q("liste", "r_lst", "Noms des parcelles"),
    _q("roster", "r_r_lst", "Parcelles", taille_roster="r_lst", condition="r_nb > 0"),
    _q("decimal", "r_surf", "Surface de %rostertitle%"),
    _q("fin"),
    _q("choix_unique", "r_lie", "Personne de référence (adulte)", liee_a="r_nom", filtre="@current.r_age >= 18"),
    _q("choix_multiple", "r_lie_roster", "Personnes présentes", liee_a="r_pers"),
    _q("choix_unique", "r_lie_liste", "Parcelle principale", liee_a="r_lst"),
    _q("variable", "r_somme", expression="r_pers.Sum(x => x.r_age)", type_variable="entier"),
    _q("variable", "r_adultes", expression="r_pers.Count(x => x.r_age >= $majeur)", type_variable="entier"),

    # ---- 4. expressions, tables, macros, substitutions
    _q("section", "s_expr", "Expressions"),
    _q("entier", "x_annee", "Année de naissance"),
    _q("variable", "x_age", expression="FullYearsBetween(new DateTime((int)x_annee, 7, 1), new DateTime(2027, 6, 30))",
       type_variable="entier", condition="IsAnswered(x_annee)"),
    _q("variable", "x_table", expression="prix.ContainsKey(2) ? prix[2].max : 0", type_variable="entier"),
    _q("texte_statique", "x_err", "Contrôle d'une erreur d'exécution", validation="x_annee.Value > 1900",
       message_validation="Année manquante ou trop ancienne"),
    _q("choix_unique", "x_filtre", "Filtre en erreur tant que l'année manque", modalites="1=Un; 2=Deux; 3=Trois",
       filtre="@optioncode <= x_annee.Value - 1998"),
    _q("texte_statique", "x_resume", "Âge : %x_age% ; table : %x_table% ; double : %v_long% ; date + 7 : %v_date% ; "
                                     "booléen : %v_bool% ; texte : %v_texte% ; équipements : %yn%"),
]

CATEGORIES = (
    [{"categorie": "pays", "valeur": str(i), "libelle": nom} for i, nom in enumerate(
        ["Bénin", "Burkina Faso", "Cameroun", "Côte d'Ivoire", "Gabon", "Ghana", "Guinée", "Mali", "Niger",
         "Nigeria", "Sénégal", "Tchad", "Togo", "Maroc", "Tunisie"], start=1)]
    + [{"categorie": "couleurs", "valeur": str(i), "libelle": nom}
       for i, nom in enumerate(["Rouge", "Vert", "Bleu", "Jaune"], start=1)]
    + [{"categorie": "toits", "valeur": "1", "libelle": "Tôle", "image": "toit"},
       {"categorie": "toits", "valeur": "2", "libelle": "Paille"}]
    + [{"categorie": "villes", "valeur": v, "libelle": nom, "parent": p}
       for v, nom, p in [("11", "Cotonou", "1"), ("12", "Parakou", "1"), ("41", "Abidjan", "4"),
                         ("42", "Bouaké", "4"), ("43", "Yamoussoukro", "4")]]
)
MACROS = [{"nom": "majeur", "contenu": "18", "description": "Âge de la majorité"}]
REGLES = [{"nom": "regle_poids", "message": "Le poids doit être renseigné", "expression": "IsAnswered(d_poids)",
           "description": "Règle critique du banc"}]
IMAGES = [{"nom": "logo", "fichier": "images/logo.png"}, {"nom": "toit", "fichier": "images/toit.png"}]
TABLES = {"prix": {"colonnes": ["rowcode", "min", "max"], "lignes": [["1", "0", "50"], ["2", "5", "80"]]}}
TRADUCTIONS = {
    "langues": ["English"],
    "lignes": [
        {"variable": "", "element": "titre", "original": "", "English": "Test bench"},
        {"variable": "s_types", "element": "texte", "original": "Types de questions", "English": "Question types"},
        {"variable": "k_groupe", "element": "texte", "original": "Groupe conditionnel", "English": "Conditional group"},
        {"variable": "cu_simple", "element": "texte", "original": "Choix simple", "English": "Single choice"},
        {"variable": "cu_simple", "element": "modalite:1", "original": "Un", "English": "One"},
        {"variable": "pays", "element": "modalite:4", "original": "Côte d'Ivoire", "English": "Ivory Coast"},
        {"variable": "e_special", "element": "valeur_speciale:-98", "original": "Refus", "English": "Refused"},
        {"variable": "d_poids", "element": "validation:1", "original": "Poids impossible", "English": "Impossible weight"},
        {"variable": "k_instr", "element": "instruction", "original": "Instruction pour l'enquêteur",
         "English": "Interviewer instruction"},
        {"variable": "r_enf", "element": "liste_fixe:1", "original": "Filles", "English": "Girls"},
        {"variable": "regle_poids", "element": "message", "original": "Le poids doit être renseigné",
         "English": "Weight is required"},
    ],
}


def projet(dossier, parametres=None):
    os.makedirs(os.path.join(dossier, "images"), exist_ok=True)
    with open(os.path.join(dossier, "images", "logo.png"), "wb") as f:
        f.write(png(24, 24, lambda x, y: (79, 70, 229)))
    with open(os.path.join(dossier, "images", "toit.png"), "wb") as f:
        f.write(png(24, 24, lambda x, y: (150, 150, 160) if x % 6 < 3 else (200, 200, 210)))
    return Projet(questions=[dict(q) for q in QUESTIONS], categories=[dict(c) for c in CATEGORIES],
                  macros=[dict(m) for m in MACROS], regles=[dict(r) for r in REGLES],
                  images=[dict(i) for i in IMAGES], tables=json.loads(json.dumps(TABLES)),
                  traductions=json.loads(json.dumps(TRADUCTIONS)), dossier=dossier,
                  parametres=dict(parametres or {"langue_par_defaut": "Français"})).numeroter()


def main():
    garder = sys.argv[sys.argv.index("--garder") + 1] if "--garder" in sys.argv else None
    dossier = garder or tempfile.mkdtemp(prefix="excel2suso-banc-")
    os.makedirs(dossier, exist_ok=True)
    try:
        apercu = Apercu.depuis_projet(projet(dossier), "Banc d'essai de l'aperçu")
        chemin_modele = os.path.join(dossier, "modele.json")
        with open(chemin_modele, "w", encoding="utf-8") as f:
            json.dump(apercu.modele(), f, ensure_ascii=False)
        chemin_html = os.path.join(dossier, "banc.html")
        apercu.ecrire(chemin_html)
        node = shutil.which("node")
        if node:
            r = subprocess.run([node, os.path.join(RACINE, "tests", "apercu_banc.mjs"), chemin_modele])
            if r.returncode:
                sys.exit("banc d'essai : échecs dans la logique de l'entretien")
        else:
            print("node absent : logique de l'entretien non vérifiée")
        if "--sans-navigateur" not in sys.argv:
            chemin_masque = os.path.join(dossier, "banc_masque.html")
            Apercu.depuis_projet(projet(dossier, {"masquer_si_desactive": "oui"}), "Banc masqué").ecrire(chemin_masque)
            from apercu_banc_navigateur import navigateur
            captures = sys.argv[sys.argv.index("--captures") + 1] if "--captures" in sys.argv else None
            navigateur(chemin_html, chemin_masque, captures)
        print("OK")
    finally:
        if not garder:
            shutil.rmtree(dossier, ignore_errors=True)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
