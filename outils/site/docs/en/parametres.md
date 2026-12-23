---
titre: Settings and metadata
resume: The optional parametres sheet holds the questionnaire's general settings and the metadata shown in the Designer.
---

## Format

Two columns, `parametre` and `valeur`, one row per setting. Missing settings are not changed in the Designer. Imports from the Designer and Headquarters fill this sheet.

## Settings

| parametre | valeur | Effect |
|---|---|---|
| `masquer_si_desactive` | `oui` | Every disabled item is hidden, not greyed out, in the whole questionnaire |
| `langue_par_defaut` | e.g. `English` | Name of the original language, shown next to the translations |

## Metadata

They match the Designer's **Settings → Metadata** window.

| parametre | Content |
|---|---|
| `sous_titre` | Questionnaire subtitle |
| `type_etude` | Study type, for example `HouseholdSurvey`, `LaborForceSurvey`, `AgriculturalSurvey`, `PopulationAndHousingCensus` |
| `version`, `notes_version` | Version and version notes |
| `nature_donnees` | Kind of data |
| `pays`, `annee`, `langue` | Country, year (4 digits), survey language |
| `couverture`, `univers`, `unite_analyse` | Geographic coverage, universe, unit of analysis |
| `investigateur_principal`, `financement`, `consultant` | People responsible for the survey |
| `mode_collecte` | `Capi`, `Cati`, `FaceToFace`, `Mail`, `FocusGroup`, `Internet` or `Other` |
| `notes`, `mots_cles` | Free notes and keywords |

An unknown key, or an invalid study type, collection mode or year is reported before sending.
