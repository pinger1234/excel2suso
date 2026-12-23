---
titre: Images and lookup tables
resume: Attach images, sounds, videos or PDFs to the questionnaire, and declare lookup tables usable in expressions.
---

## images sheet

| nom | fichier |
|---|---|
| logo | images/logo.png |
| toit_tole | images/toit_tole.jpg |

- **Accepted formats**: jpg, png, gif, bmp, svg, mp3, wav, mp4 and pdf.
- A relative path starts from the workbook's folder: keep the `images/` folder next to the Excel file.
- An image is used in the `image` column of a **static text**, or of a **category** (illustrated answer).

In the app, the **Images** page adds several files at once, changes a file and shows a preview. Paths are saved relative to the workbook when possible.

## Lookup tables

A lookup table associates numeric values with a code, usable in expressions. Each table has its own sheet named `table_<name>`:

| rowcode | min | max |
|---|---|---|
| 1 | 150 | 400 |
| 2 | 200 | 550 |

- The first column is called `rowcode` and holds unique integers.
- The other columns are numeric and have valid variable names.
- Use in an expression: `prix[region.Value].max`.

In the app, the **Tables** page manages several tables (**Manage ▾** menu: create, rename, delete, add or remove a column). A paste from Excel that starts with the `rowcode…` header row replaces the whole table, after confirmation.
