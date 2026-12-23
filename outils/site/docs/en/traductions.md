---
titre: Translating the questionnaire
resume: Translations are kept in a dedicated sheet, one column per language. excel2suso prepares it, checks it and sends it in the Designer's translation template.
---

## The traductions sheet

| variable | element | original | English | Español |
|---|---|---|---|---|
| | titre | | Household survey | Encuesta de hogares |
| sec_composition_du_menage | texte | Composition du ménage | Household composition | Composición del hogar |
| taille_menage | texte | Combien de personnes… | How many people… | ¿Cuántas personas…? |
| taille_menage | validation | Entre 1 et 30 personnes | Between 1 and 30 people | Entre 1 y 30 personas |
| sexe | modalite:1 | Masculin | Male | Masculino |
| professions | modalite:1 | Agriculteur | Farmer | Agricultor |
| chef_present | message | Le ménage doit… | The household must… | El hogar debe… |

- **One column per language.** The column name becomes the translation's name in the Designer, as interviewers will see it.
- **`variable`**: a questionnaire variable, the name of a category list, the name of a critical rule, or nothing for the title.
- **`original`** is informative; an **empty cell** shows the original text.

### Values of the element column

| element | Translated text |
|---|---|
| `texte` | Question label, group title or static text |
| `instruction` | Instruction for the interviewer |
| `validation`, `validation:2` | Message of the 1st, 2nd… validation |
| `modalite:<value>` | Option, including from a category list or a cascade; `modalite:11$1` if the same value exists under two parents |
| `liste_fixe:<value>` | Item of a roster's fixed list |
| `valeur_speciale:<value>` | Special value of a numeric question |
| `message` | Message of a critical rule |
| `titre` | Questionnaire title |

## Prefill

On the **Translations** page, **✨ Prefill** adds a row for each translatable text of the questionnaire — questions, instructions, validations, options, categories, fixed lists, special values, group titles, static texts and critical rule messages — with its original text. Existing rows are kept.

::capture traductions.png | The Translations page: one row per text, one column per language.

### Section and subsection titles

A translation is attached to the item's variable. Sections, subsections and static texts without a variable get one when prefilling, taken from their title (`sec_composition_du_menage`, `ss_caracteristiques_du_logement`, `txt_…`). Their title then appears in the sheet like that of the questions. Imports from the Designer and Headquarters apply the same rule.

## Manage languages

The **language manager** (**⚙ Languages…** on the Translations page, or **⋯ → Language manager…**) brings together:

- the questionnaire's **original language** (`langue_par_defaut` setting);
- for each language, its code, the number of translated rows and the state of machine translation;
- the **Add**, **Rename** (the column and its translations follow), **Remove** and **Translate** actions;
- the installed offline translation modules (*Modules* tab).

::capture langues_questionnaire.png | The language manager: questionnaire languages and progress. | etroite

## Sending translations

Translations are sent last, in the translation template downloaded from the Designer, which also covers the category sheets. A translation that targets a missing item is reported before sending.
