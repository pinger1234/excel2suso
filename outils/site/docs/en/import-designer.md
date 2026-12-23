---
titre: Import from the Designer
resume: The reference method to reuse a questionnaire from your Designer account, or shared with you. Nothing is guessed: everything is read directly in the Designer.
---

## Start the import

- **App**: **Import from the Designer…** card on the home page, or the **⋯** menu. Enter your credentials and the questionnaire link — or **Choose from my questionnaires…** — then the location of the workbook.
- **Command line**:

```bash
excel2suso new_workbook.xlsx --login MY_LOGIN \
    --depuis-designer https://designer.mysurvey.solutions/q/details/0f1e2d3c4b5a69788796a5b4c3d2e1f0
```

::capture import_designer.png | The import from the Designer window. | etroite

## What is imported

| Item | Imported |
|---|---|
| Sections, subsections, cover page | Yes, with conditions and hiding |
| Rosters | Yes: size, display, row title |
| Questions of every type | Yes, with their options (masks, decimals, special values, scope…) |
| Answer lists | Yes, **complete**, beyond what the Designer editor shows |
| Cascades and links | Yes, with the parent question |
| Calculated variables | Yes, with expression, type and label |
| Static texts | Yes, with their images |
| Category lists | Yes, illustrated answers included |
| Macros | Yes, **with their content** |
| Lookup tables | Yes |
| Images | Yes, saved in `images/` next to the workbook |
| Translations | Yes, including group titles |
| Critical rules | Yes, named `regle_1`, `regle_2`… |
| Settings and metadata | Yes, in the `parametres` sheet |

The workbook obtained can be sent back as is in **Update** mode: excel2suso targets that questionnaire by itself. Only the Web Tester's test scenarios, which are not part of the questionnaire, are not imported.

## The import report

At the end, a report shows what was read and the rare points to check.

::capture rapport.png | The import report: counts, points to complete, assumptions and points to review. | etroite
