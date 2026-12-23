---
titre: Overview
resume: excel2suso turns an Excel workbook into a Survey Solutions questionnaire. This documentation covers installation, workbook design, the desktop app, sending to the Designer, reusing existing questionnaires and translation.
---

## What is excel2suso?

excel2suso is a questionnaire design tool for **Survey Solutions**, the World Bank's computer-assisted data collection platform. You describe the questionnaire in a workbook — one row per question, one column per property — or directly in the excel2suso editor. excel2suso checks the content, creates the questionnaire in your **Designer** account, runs the compilation and links each error to the workbook row that caused it.

The workbook covers a whole questionnaire: cover page, sections, subsections, rosters, every kind of question, calculated variables, static texts, category lists, macros, lookup tables, images, critical rules, settings, metadata and translations.

::capture verification.png | The excel2suso main window: questionnaire tree, row form and problem panel.

## Who is it for?

- **Questionnaire designers** who prefer writing and reviewing in a spreadsheet, working together on one file, or comparing two versions row by row.
- **Statistical institutes and project teams** who reuse modules from one survey to the next and want a questionnaire reproducible from a source file.
- **Multilingual teams** who must produce and maintain several translations.
- **Technical teams** who automate the production or checking of questionnaires, with the command line and the Python module.

## Principles

**The workbook is the reference.** The Excel file is the single source of the questionnaire. In *Update* mode, the Designer content is entirely recreated from the file: what you see in the workbook is exactly what is in the Designer.

**Check before sending.** The workbook is checked before any connection: types, variable names, options, rosters, cascades, categories, tables, translations, and expression syntax. Each problem gives the sheet and the row.

**Nothing goes through a third party.** excel2suso runs on your computer and talks directly to the Designer or Headquarters server you specify. Machine translation runs entirely offline.

**Stable identifiers.** The internal identifiers of questions derive from the questionnaire and the variable name. A new version sent from the same workbook keeps the same identifiers, which preserves the continuity of data and test scenarios.

## Where to start

<div class="cartes-doc">
<a href="installation.html"><b>Install excel2suso</b><span>Windows executable, pip package or source folder.</span></a>
<a href="prise-en-main.html"><b>Getting started</b><span>A first questionnaire sent to the Designer in a few minutes.</span></a>
<a href="classeur.html"><b>The workbook</b><span>Sheets, columns and their rules.</span></a>
<a href="import-designer.html"><b>Start from an existing questionnaire</b><span>Import from the Designer, Headquarters, a PDF or an ODK / KoboToolbox form.</span></a>
</div>

!!! note "Workbook language"
    The interface is available in English and French. The workbook format itself (sheet names, column names, values such as `choix_unique` or `oui`) stays in French, so that the same workbook works everywhere.

!!! warning "Unofficial tool"
    The Designer does not offer questionnaire import to users. excel2suso therefore uses the internal programming interface used by the Designer web application. This interface is not publicly documented and may change with a Designer update. excel2suso is not affiliated with the World Bank.
