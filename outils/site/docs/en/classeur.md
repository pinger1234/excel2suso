---
titre: Workbook structure
resume: An excel2suso questionnaire is an .xlsx workbook with a few sheets. Only the questions sheet is required; the others are added as needed.
---

## The sheets

| Sheet | Content | Required |
|---|---|---|
| `questions` | Structure and questions, one row per item | Yes |
| `categories` | Reusable answer lists, with optional parent and image | No |
| `macros` | Reusable expression fragments (`$name`) | No |
| `regles_critiques` | Rules checked on the whole interview | No |
| `images` | Images, sounds, videos and PDFs attached to the questionnaire | No |
| `table_<name>` | One sheet per lookup table | No |
| `traductions` | Translated texts, one column per language | No |
| `parametres` | Questionnaire settings and metadata | No |
| `aide` | Reminder of the columns, logo and template version; ignored when reading | No |

!!! note "Sheet and column names"
    Sheet names, column names and fixed values (`choix_unique`, `oui`, `enqueteur`…) are in French, whatever the interface language: the same workbook works everywhere. The English interface shows their meaning.

## General rules

- The **first row** of each sheet holds the headers. Their order does not matter; case and accents are ignored.
- **Empty rows** are ignored.
- **Lists** (options, special values, validations) are separated by `;`, or one per line in the cell — which allows a `;` in a label.
- **Variable names** start with a letter, contain only letters, digits and `_`, are at most 32 characters long and are unique in the questionnaire.

## Get the template

| From | How |
|---|---|
| The app | **Download the Excel template** card on the home page, or the **⋯** menu; with the example or blank |
| The command line | `excel2suso my_file.xlsx --modele` (add `--vierge` for an empty template) |

The template with the example also creates, next to the workbook, the `images/` folder used by the example. It has drop-down lists for the fixed-value columns (`type`, `portee`, `affichage`, `combobox`, `type_variable`, `exporter`, yes/no boxes).

## Edit the workbook

Three ways of working, freely combined:

- **In the excel2suso editor**, which only shows the useful fields and checks continuously.
- **In Excel, LibreOffice or Google Sheets** (then download the file as `.xlsx`).
- **Both at once**: **⋯ → Open in Excel**. When you come back to excel2suso, the file is reloaded automatically; if both sides were changed, excel2suso asks which version to keep.

## Reference pages

<div class="cartes-doc">
<a href="questions.html"><b>Questions sheet</b><span>Row types and columns.</span></a>
<a href="choix-et-listes.html"><b>Answers and lists</b><span>Options, categories, cascades, links.</span></a>
<a href="rosters.html"><b>Rosters</b><span>Size, display, row title.</span></a>
<a href="expressions.html"><b>Expressions</b><span>Conditions, validations, macros, critical rules.</span></a>
<a href="medias-et-tables.html"><b>Images and tables</b><span>Attached files and lookup tables.</span></a>
<a href="parametres.html"><b>Settings and metadata</b><span>parametres sheet.</span></a>
</div>
