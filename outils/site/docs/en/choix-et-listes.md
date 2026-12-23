---
titre: Answers and lists
resume: Choice questions, reusable category lists, drop-down lists, cascades and linked questions.
---

## Options in the row

For a short list, write the options in the `modalites` column: `1=Yes; 2=No`. Values are integers; labels must not repeat within one list. For a label containing a `;`, write one option per line in the cell.

## categories sheet

A long list, or one used by several questions, is declared once in the `categories` sheet, then called by its name in the question's `categories` column.

| categorie | valeur | libelle | parent | image |
|---|---|---|---|---|
| professions | 1 | Farmer | | |
| professions | 2 | Herder | | |
| communes | 11 | Commune A | 1 | |
| toits | 1 | Metal sheet | | toit_tole |

- The `parent` column is filled for every row of a cascading list, or for none.
- The `image` column (optional) illustrates the answer with an image of the `images` sheet.
- In the app, pasting two “value, label” columns from Excel creates the rows; the list name is asked.

## Drop-down lists

`combobox` = `oui` shows a drop-down list with search, suited to long lists. For a single choice, `afficher_en_liste` = `oui` expands the whole list, and a threshold (for example `20`) only expands it while the number of possible answers stays below that threshold.

## Cascades

A cascade restricts the answers of a question according to the answer of a parent question (for example the commune according to the region):

1. Enter the variable of the parent question in `cascade_de`.
2. Give each option its parent value: `11=Commune A|1; 12=Commune B|1; 21=Commune C|2`, or use the `parent` column of the `categories` sheet.

For a cascade written in `modalites`, excel2suso creates a category list named `cat_<variable>` by itself.

## Linked questions

A linked question offers the rows of a roster as answers: `liee_a` takes the roster's variable, or that of a question placed in the roster (its answers are then used as labels). A linked question has no options. The filter `@current.age >= 15` restricts the rows offered.

## Filters

The `filtre` column restricts the answers shown:

| Case | Example |
|---|---|
| Non-linked question, by code | `@optioncode < 10` |
| Non-linked question, by other answers | `@optioncode != 3 \|\| age >= 18` |
| Linked question, by roster row | `@current.age >= 15` |
