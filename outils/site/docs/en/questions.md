---
titre: Questions sheet
resume: The questions sheet describes the structure and content of the questionnaire, top to bottom, one row per item. This page is the complete reference of row types and columns.
---

## Row types

### Structure

| Type | Effect |
|---|---|
| `couverture` | The following rows go to the **cover page** (identification questions), up to the next section |
| `section` | New section; closes every open group |
| `sous_section` | Subgroup within the current group; closed by `fin` |
| `roster` | Roster within the current group; closed by `fin` (see [Rosters](rosters.html)) |
| `fin` | Closes the last open subsection or roster |
| `texte_statique` | Text shown without an answer, with an optional image |
| `variable` | Calculated variable, placed in the current group |

### Questions

| Type | Question created |
|---|---|
| `texte` | Free text, with an optional input mask |
| `entier`, `decimal` | Numeric |
| `choix_unique` | Single choice (buttons, drop-down list, cascade, link) |
| `choix_multiple` | Multiple choice |
| `oui_non` | Multiple choice shown as Yes / No for each item |
| `liste` | List: the interviewer enters several items |
| `date` | Date, or timestamp with `heure_actuelle` |
| `gps` | Geographic coordinates |
| `geographie` | Drawing on a map (polygon, line, point, multipoint); tablet only, variable of 26 characters at most |
| `code_barres` | Barcode or QR code scan |
| `photo` | Photo, or signature with `signature` = `oui`; no validation |
| `audio` | Sound recording; no validation |

## Common columns

| Column | Applies to | Role |
|---|---|---|
| `type` | all | Row type |
| `variable` | questions, rosters, variables (required); sections, subsections, static texts (optional) | Unique name; for a group or a static text, it is the key of the translations |
| `texte` | all but `fin`, `variable`, `couverture` | Question label, group title or text content; `%variable%` inserts an answer |
| `condition` | all | Enabling condition, for example `age >= 15` |
| `validation`, `message_validation` | questions, static texts | Validation conditions and messages, one per line; prefix a message with `avertissement:` for a mere warning |
| `instruction` | questions | Instruction for the interviewer |
| `portee` | questions | `enqueteur` (default), `superviseur`, `cachee` or `identification` |
| `critique` | questions | `oui`: the interview cannot be submitted if the question has an error |
| `etiquette` | questions, variables | Variable label for the export |
| `masquer_si_desactive` | questions, groups, rosters, static texts | `oui`: the item is hidden, not greyed out, when its condition is false |
| `masquer_instructions` | questions | `oui`: the instruction is folded behind a button |

## Columns by type

| Column | Applies to | Role |
|---|---|---|
| `modalites` | choices | `1=Yes; 2=No`, or one option per line; in a cascade: `11=Commune A\|1` |
| `categories` | choices | Name of a list of the `categories` sheet, instead of `modalites` |
| `combobox` | single or multiple choice | `oui`: drop-down list with search |
| `afficher_en_liste` | single choice with `combobox` | `oui`, or a threshold: the list is shown in full while there are fewer answers than the threshold |
| `cascade_de` | single choice | Variable of the parent question |
| `liee_a` | single or multiple choice | Roster or roster question whose rows are used as answers |
| `filtre` | choices | Answer filter: `@optioncode < 10`, or `@current.age >= 15` for a linked question |
| `ordonne` | multiple choice, yes/no | `oui`: records the selection order |
| `max_reponses` | multiple choice, yes/no, list | Maximum number of answers or items |
| `valeurs_speciales` | integer, decimal | Special codes: `-99=Don't know; -98=Refused` |
| `decimales` | decimal | Digits after the decimal point, from 1 to 15 |
| `separateur_milliers` | integer, decimal | `oui`: shows the thousands separator |
| `non_negatif` | integer, decimal | `oui`: refuses negative values |
| `masque` | text | Input mask, for example `##-##-##` |
| `heure_actuelle` | date | `oui`: records the tablet's date and time with one tap |
| `date_defaut` | date | Default suggested date, `YYYY-MM-DD` |
| `signature` | photo | `oui`: collects a signature |
| `geometrie` | geography | `polygone` (default), `ligne`, `point` or `multipoint` |
| `mode_saisie` | geography | `manuel` (default), `automatique` or `semi_automatique` |
| `chevauchement` | geography | `oui`: flags drawings that overlap between roster rows |
| `image` | static text | Name of an image of the `images` sheet |
| `expression` | variable | Formula, for example `membres.Count(x => x.age >= 18)` |
| `type_variable` | variable | `entier`, `decimal`, `booleen` (default), `date` or `texte` |
| `exporter` | variable | `non`: excludes the variable from the export |
| `taille_roster`, `liste_fixe`, `affichage`, `titre_roster` | roster | See [Rosters](rosters.html) |

## Question scope

| `portee` | Effect |
|---|---|
| `enqueteur` | Asked by the interviewer (default) |
| `superviseur` | Filled in by the supervisor |
| `cachee` | Not shown, filled in by preloading |
| `identification` | Identification question, preloaded on the assignment; possible for text, integer, decimal, single choice, date and GPS |

!!! tip "Cover page"
    The questions placed below a `couverture` row automatically become identification questions. This is the recommended method with recent Designer versions.

## Example

| type | variable | texte | modalites | condition |
|---|---|---|---|---|
| couverture | | | | |
| texte | nom_village | Village name | | |
| section | s_menage | Household composition | | |
| entier | taille_menage | How many people live in this household? | | |
| roster | membres | Household members | | |
| texte | nom_membre | Member's name | | |
| choix_unique | sexe | Sex of %nom_membre% | 1=Male; 2=Female | |
| entier | age | Age of %nom_membre% | | |
| fin | | | | |
