---
titre: PDF import
resume: For a questionnaire you cannot access in the Designer — received from a partner, for example — excel2suso converts its PDF export into a workbook.
---

## Start the import

The Designer exports a questionnaire as PDF (**PDF** button of the questionnaire list). excel2suso converts that export, in French or English:

- **Desktop app and web app**: **Import a Designer PDF** card on the home page, the **⋯** menu, or drop the PDF on the window. In the web app, the PDF is read by the browser itself, without server or extension. On first use, the browser downloads the PDF reading modules (about 6 MB, connection needed), then keeps them for next times, even offline;
- **Command line**: `excel2suso new_workbook.xlsx --depuis-pdf export.pdf`.

## What is imported

Sections, subsections, rosters (size or fixed list), every kind of question, calculated variables, static texts, titles, instructions, conditions, validations and messages (with warnings), filters, critical questions, scope, complete category lists (PDF appendix) and special values.

**Missing from the PDF, so not imported**: variable labels, input masks, number of decimals, roster row title and display, static text formatting, images, translations, critical rules, lookup tables, and the content of macros.

## The report

| Section | Content |
|---|---|
| **Counts** | Sections, subsections, rosters, questions and variables, compared with the PDF's cover page |
| **To complete** | The content of macros, which the PDF does not print; the `macros` sheet is created with their names |
| **Assumptions** | Cascades attached from common codes; duplicate labels numbered; “Signature…” photo questions in signature mode |
| **To review** | The PDF's word breaks where excel2suso hesitated |

The report itself is written in French.

!!! tip "Prefer a more complete source"
    When the questionnaire is accessible in a Designer or on a Headquarters server, prefer those imports: they bring back more items and make no assumptions.
