---
titre: Ligne de commande
resume: Toutes les opérations d'excel2suso sont disponibles en ligne de commande, pour l'automatisation, l'intégration continue ou le travail sur serveur.
---

## Exemples

```bash
# Générer le modèle (avec l'exemple, ou vierge)
excel2suso questionnaire.xlsx --modele
excel2suso questionnaire.xlsx --modele --vierge

# Vérifier sans rien envoyer (les commandes sont écrites dans commandes.json)
excel2suso questionnaire.xlsx --dry-run

# Aperçu interactif, à ouvrir dans un navigateur (questionnaire_apercu.html)
excel2suso questionnaire.xlsx --apercu

# Créer un nouveau questionnaire
excel2suso questionnaire.xlsx --login MON_LOGIN \
    --titre "Enquête ménages 2027" --variable enquete_menages_2027

# Mettre à jour un questionnaire existant, sans doublon
excel2suso questionnaire.xlsx --login MON_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --remplacer

# Compiler seulement (erreurs rattachées aux lignes du classeur)
excel2suso questionnaire.xlsx --login MON_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --compiler

# Reprendre un questionnaire existant
excel2suso nouveau.xlsx --login MON_LOGIN --depuis-designer LIEN_OU_ID
excel2suso nouveau.xlsx --depuis-headquarters https://serveur --login COMPTE_API --questionnaire ID
excel2suso nouveau.xlsx --depuis-pdf export.pdf
excel2suso nouveau.xlsx --depuis-odk formulaire_kobo.xlsx
excel2suso nouveau.xlsx --depuis-kobo IDENTIFIANT_DU_FORMULAIRE

# KoboToolbox et ODK (clé d'API dans KOBO_TOKEN)
excel2suso questionnaire.xlsx --xlsform formulaire_xlsform.xlsx
excel2suso questionnaire.xlsx --vers-kobo --titre "Enquête ménages 2027"

# Traduire hors ligne
excel2suso questionnaire.xlsx --traduire English,Español
```

Sans installation, remplacez `excel2suso` par `python excel2suso.py` ; avec l'exécutable Windows, par `excel2suso_cli.exe`.

## Options

### Envoi au Designer

| Option | Rôle |
|---|---|
| `--designer URL` | Adresse du Designer (Designer installé par votre organisation) |
| `--login` | Identifiant ou adresse e-mail du compte Designer |
| `--titre`, `--variable` | Titre et variable du nouveau questionnaire |
| `--public` | Rendre le nouveau questionnaire public |
| `--questionnaire-id ID` | Travailler sur un questionnaire existant (lien ou identifiant), avec `--remplacer` ou `--ajouter` |
| `--remplacer` | Supprimer tout le contenu puis le recréer à partir du fichier |
| `--ajouter` | Ajouter le contenu à la fin |
| `--compiler` | Avec `--questionnaire-id` seul : compiler sans rien envoyer |
| `--sans-compilation` | Ne pas compiler après l'envoi |
| `--dry-run` | Vérifier sans envoyer |
| `--apercu [FICHIER.html]` | Vérifier, puis écrire l'[aperçu interactif](apercu.html) (défaut : `<classeur>_apercu.html`) |

### Modèle et import

| Option | Rôle |
|---|---|
| `--modele` | Écrire le modèle Excel dans le fichier indiqué |
| `--vierge` | Avec `--modele` : modèle sans l'exemple |
| `--depuis-designer LIEN` | Importer un questionnaire du Designer |
| `--depuis-headquarters URL` | Récupérer depuis Headquarters ; sans `--questionnaire`, liste les questionnaires |
| `--questionnaire ID[$VERSION]` | Questionnaire et version à récupérer (défaut : la plus récente) |
| `--espace NOM` | Espace de travail Headquarters (défaut : `primary`) |
| `--depuis-pdf PDF` | Convertir l'export PDF d'un questionnaire |
| `--depuis-odk FORMULAIRE` | Convertir un formulaire ODK / KoboToolbox (XLSForm `.xlsx`) |

### XLSForm et KoboToolbox

Voir [Vers KoboToolbox et ODK](kobotoolbox.html).

| Option | Rôle |
|---|---|
| `--xlsform FORMULAIRE.xlsx` | Exporter le classeur en XLSForm (tables et images écrites à côté) |
| `--vers-kobo` | Envoyer le classeur à KoboToolbox et le déployer |
| `--kobo-formulaire UID` | Avec `--vers-kobo` : formulaire à remplacer |
| `--sans-deploiement` | Avec `--vers-kobo` : ne pas déployer |
| `--depuis-kobo UID` | Récupérer un formulaire KoboToolbox (identifiant ou lien) ; `--depuis-kobo liste` affiche vos formulaires |
| `--kobo URL` | Serveur KoboToolbox (défaut : `https://kf.kobotoolbox.org`) |

### Traduction

| Option | Rôle |
|---|---|
| `--traduire LANGUES` | Préremplir puis traduire dans ces langues (ex. `English,Español`) et enregistrer |
| `--langue-source CODE` | Langue du questionnaire (`fr`, `en`…) ; défaut : `langue_par_defaut`, sinon `fr` |
| `--ecraser-traductions` | Remplacer aussi les traductions déjà saisies |
| `--installer-langues FICHIER…` | Installer des modules de langue, sans connexion |
| `--langues` | Lister les modules installés |

## Mots de passe et variables d'environnement

| Variable | Usage |
|---|---|
| `SUSO_PASSWORD` | Mot de passe du Designer ou de Headquarters, pour un usage automatisé (sinon demandé au clavier) |
| `SUSO_DESIGNER_LOGIN`, `SUSO_DESIGNER_PASSWORD`, `SUSO_DESIGNER_URL` | Identifiants du Designer pour compléter une récupération Headquarters |
| `KOBO_TOKEN` | Clé d'API KoboToolbox (sinon `--login` et le mot de passe) |
| `EXCEL2SUSO_STATISTIQUES` | `non` : ne jamais envoyer de statistiques anonymes d'utilisation (voir [Sécurité et confidentialité](securite.html#statistiques-anonymes-d-utilisation)) ; `--sans-statistiques` : pour une seule commande |
| `KOBO_PASSWORD` | Mot de passe KoboToolbox avec `--login`, pour un usage automatisé (sinon demandé au clavier) |
| `EXCEL2SUSO_LANGUES` | Dossier des modules de langue |
| `EXCEL2SUSO_SANS_DEMARRAGE` | `1` : lancer l'application sans écran de démarrage |

## Codes de sortie

| Code | Signification |
|---|---|
| `0` | Succès ; compilation réussie |
| `1` | Erreur (classeur invalide, connexion refusée, envoi interrompu) |
| `2` | Envoi réussi, mais la compilation signale des erreurs |

## Module Python

```python
from excel2suso import Classeur, Validateur

projet = Validateur(Classeur.lire("questionnaire.xlsx")).valider()
```
