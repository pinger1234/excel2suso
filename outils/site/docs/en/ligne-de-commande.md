---
titre: Command line
resume: Every excel2suso operation is available on the command line, for automation, continuous integration or server work.
---

## Examples

```bash
# Generate the template (with the example, or blank)
excel2suso questionnaire.xlsx --modele
excel2suso questionnaire.xlsx --modele --vierge

# Check without sending anything (commands are written to commandes.json)
excel2suso questionnaire.xlsx --dry-run

# Interactive preview, to open in a browser (questionnaire_apercu.html)
excel2suso questionnaire.xlsx --apercu

# Create a new questionnaire
excel2suso questionnaire.xlsx --login MY_LOGIN \
    --titre "Household survey 2027" --variable household_survey_2027

# Update an existing questionnaire, without duplicates
excel2suso questionnaire.xlsx --login MY_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --remplacer

# Compile only (errors linked to the workbook rows)
excel2suso questionnaire.xlsx --login MY_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --compiler

# Reuse an existing questionnaire
excel2suso new.xlsx --login MY_LOGIN --depuis-designer LINK_OR_ID
excel2suso new.xlsx --depuis-headquarters https://server --login API_ACCOUNT --questionnaire ID
excel2suso new.xlsx --depuis-pdf export.pdf
excel2suso new.xlsx --depuis-odk kobo_form.xlsx
excel2suso new.xlsx --depuis-kobo FORM_ID

# KoboToolbox and ODK (API key in KOBO_TOKEN)
excel2suso questionnaire.xlsx --xlsform xlsform_form.xlsx
excel2suso questionnaire.xlsx --vers-kobo --titre "Household survey 2027"

# Translate offline
excel2suso questionnaire.xlsx --traduire English,Español
```

Without installation, replace `excel2suso` with `python excel2suso.py`; with the Windows executable, with `excel2suso_cli.exe`. Command-line messages are in French.

## Options

### Sending to the Designer

| Option | Role |
|---|---|
| `--designer URL` | Designer address (Designer installed by your organisation) |
| `--login` | Username or e-mail of the Designer account |
| `--titre`, `--variable` | Title and variable of the new questionnaire |
| `--public` | Make the new questionnaire public |
| `--questionnaire-id ID` | Work on an existing questionnaire (link or ID), with `--remplacer` or `--ajouter` |
| `--remplacer` | Delete the whole content, then recreate it from the file |
| `--ajouter` | Add the content at the end |
| `--compiler` | With `--questionnaire-id` only: compile without sending anything |
| `--sans-compilation` | Do not compile after sending |
| `--dry-run` | Check without sending |
| `--apercu [FILE.html]` | Check, then write the [interactive preview](apercu.html) (default: `<workbook>_apercu.html`) |

### Template and import

| Option | Role |
|---|---|
| `--modele` | Write the Excel template to the given file |
| `--vierge` | With `--modele`: template without the example |
| `--depuis-designer LINK` | Import a questionnaire from the Designer |
| `--depuis-headquarters URL` | Retrieve from Headquarters; without `--questionnaire`, lists the questionnaires |
| `--questionnaire ID[$VERSION]` | Questionnaire and version to retrieve (default: the latest) |
| `--espace NAME` | Headquarters workspace (default: `primary`) |
| `--depuis-pdf PDF` | Convert a questionnaire's PDF export |
| `--depuis-odk FORM` | Convert an ODK / KoboToolbox form (XLSForm `.xlsx`) |

### XLSForm and KoboToolbox

See [To KoboToolbox and ODK](kobotoolbox.html).

| Option | Role |
|---|---|
| `--xlsform FORM.xlsx` | Export the workbook to XLSForm (tables and images written next to it) |
| `--vers-kobo` | Send the workbook to KoboToolbox and deploy it |
| `--kobo-formulaire UID` | With `--vers-kobo`: form to replace |
| `--sans-deploiement` | With `--vers-kobo`: do not deploy |
| `--depuis-kobo UID` | Retrieve a KoboToolbox form (ID or link); `--depuis-kobo liste` lists your forms |
| `--kobo URL` | KoboToolbox server (default: `https://kf.kobotoolbox.org`) |

### Translation

| Option | Role |
|---|---|
| `--traduire LANGUAGES` | Prefill, then translate into these languages (e.g. `English,Español`) and save |
| `--langue-source CODE` | Questionnaire language (`fr`, `en`…); default: `langue_par_defaut`, otherwise `fr` |
| `--ecraser-traductions` | Also replace translations already entered |
| `--installer-langues FILE…` | Install language modules, offline |
| `--langues` | List the installed modules |

### Statistics

| Option | Role |
|---|---|
| `--sans-statistiques` | Send no anonymous usage statistics for this command |

## Passwords and environment variables

| Variable | Use |
|---|---|
| `SUSO_PASSWORD` | Password of the Designer or Headquarters, for automated use (otherwise asked at the keyboard) |
| `SUSO_DESIGNER_LOGIN`, `SUSO_DESIGNER_PASSWORD`, `SUSO_DESIGNER_URL` | Designer credentials to complete a Headquarters retrieval |
| `KOBO_TOKEN` | KoboToolbox API key (otherwise `--login` and the password) |
| `KOBO_PASSWORD` | KoboToolbox password with `--login`, for automated use (otherwise asked at the keyboard) |
| `EXCEL2SUSO_STATISTIQUES` | `non`: never send anonymous usage statistics (see [Security and privacy](securite.html#anonymous-usage-statistics)) |
| `EXCEL2SUSO_LANGUE` | `en`: interactive preview (and desktop app) in English |
| `EXCEL2SUSO_LANGUES` | Folder of the language modules |
| `EXCEL2SUSO_SANS_DEMARRAGE` | `1`: start the app without the startup screen |

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Success; compilation succeeded |
| `1` | Error (invalid workbook, connection refused, sending interrupted) |
| `2` | Sending succeeded, but the compilation reports errors |

## Python module

```python
from excel2suso import Classeur, Validateur

projet = Validateur(Classeur.lire("questionnaire.xlsx")).valider()
```
