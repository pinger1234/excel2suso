---
titre: Interactive preview
resume: Test the questionnaire as on the tablet, without sending it to the Designer: conditions, validations, substitutions, rosters and variables react to each answer.
---

The preview plays the role of the Designer's Web Tester, directly from the workbook. It opens in the browser, offline and without an account: nothing is sent.

## Open the preview

| Where | How |
| --- | --- |
| Desktop app | **▶ Preview** button of the header, or **F5** |
| Web app | **▶ Preview** button of the header: the preview opens in a new tab |
| Command line | `excel2suso questionnaire.xlsx --apercu` writes `questionnaire_apercu.html` next to the workbook (`EXCEL2SUSO_LANGUE=en` for an English preview) |

The preview starts from a valid questionnaire: if problems remain, the status badge shows them first. After a change to the workbook, open the preview again.

The preview's interface follows the app's language; the questionnaire itself is shown in its own languages.

The page produced is **self-contained**: a single HTML file, with the questionnaire's images. You can send it to a colleague or the field team for review: they just open it in a browser.

## What the preview does

- **Tester navigation**: sections are on the left, with a status badge (green completed, blue started, red with errors, empty not started). As in the Designer's Tester, each subsection and each roster row opens on its own page, from a **group button** that shows its status. The breadcrumb, **↑ Back** and **Next row** let you move around, and the left bar expands the current path. A disabled section is greyed out, or hidden if it is “hidden if disabled”.
- **Every question type**: text (with mask), numbers (decimals, thousands separator, special values), single and multiple choice (selection order, maximum, drop-down list with search), yes/no, list, date and timestamp, GPS, geography, barcode, photo, signature and audio.
- **GPS points taken from the device**, as on the tablet: no manual entry. **Record the device's position** asks the browser for the position, which asks your permission the first time. Latitude, longitude, accuracy, altitude and time are recorded, and **See on the map** opens the point in OpenStreetMap. If access is denied or the position unavailable, a message explains how to allow location.
- **Conditions and validations**, with the tablet's error and warning messages. `$name` macros are replaced by their content.
- **Substitutions** `%variable%` and `%rostertitle%` in texts, instructions and messages, written as on the tablet: `YYYY-MM-DD` dates, numbers without separator, special value by its label, `yes|no` for a yes/no question, `True`/`False` for a boolean variable, `[...]` when the value is missing.
- **Survey Solutions functions**, with the same results as on the tablet, edge cases included: `IsAnswered`, `InRange`, `InList`, `IsNoneOf`, `ContainsAny`, `ContainsAll`, `ContainsOnly`, `ContainsAnyOtherThan`, `CountValue`, `CountValues`, `FullYearsBetween` and `FullYearsSince` (−9999 if a date is missing, −9998 if they are reversed), `DaysBetweenDates`, `DaysInMonth`, `CenturyMonthCode`, `YearOfCmc`, `MonthOfCmc`, `IsDate`, `IsMilitaryTime`, `BracketIndexLeft`, `BracketIndexRight`, `Bmi`, `SelectKish1949`, `SelectKishIlo`, `GpsDistance`, `InRectangle`, `IsValidEmail`, `IsNumber`, `IsAlphaLatin`, `ConsistsOf`, `IsLike`, `Left`, `Right`, `IsSectionAnswered`, `EnabledQuestionsCount`, as well as `.Yes`, `.No`, `.Missing` and `[code]` of a yes/no question and `.Value`, `.Text` of a list.
- **Runtime errors handled as on the tablet** (for example `.Value` on an unanswered question): the condition becomes false, the validation fails, the filtered option disappears and the variable stays empty.
- **Rosters**: by number, multiple choice, yes/no, list or fixed list, nested or not, with their four displays (subsection, flat, table, matrix).
- **Calculated variables**, recalculated with each answer. The **Display** menu shows them in the questionnaire.
- **Cascades, filters** (`@optioncode`), **questions linked** to a roster, to a roster question or to a list (`@current`), and **lookup tables**.
- **Answers that became impossible are removed**, as on the tablet: a commune that no longer matches the region, the rows of a roster whose size decreases, a choice excluded by a filter.
- **Translations**: the language list, top right, switches the questionnaire to another language.
- **Complete**: counters (answered and unanswered questions, errors, blocking points), then the list of unanswered critical questions, unmet critical rules, errors, warnings and unanswered questions. A click goes to the question. A note for the supervisor and the **Complete the interview** button finish the page, which refuses to complete while a blocking point remains.
- **HTML formatting** of texts, limited to the tags the Designer keeps (`<b>`, `<i>`, `<u>`, `<font color>`, `<big>`, `<small>`, `<br>`…).

Supervisor questions and hidden questions do not appear, as for the interviewer; the **Display** menu shows them. Answers and the open page stay in the browser from one opening to the next; **Start over** clears the answers.

## Limits

The preview evaluates C# expressions itself, without the Designer's compiler. It covers the common Survey Solutions and C# functions. An expression it cannot read is reported by **⚠ Preview** under the item, and the full list is in **Complete**.

- It is not a compilation: a questionnaire can display correctly in the preview and be refused by the Designer. Send it as a draft and compile it before the field.
- On a computer without GPS, the position comes from the network (Wi-Fi): it is only accurate to a few dozen metres, and accuracy or distance checks may show warnings.
- Geography is entered as measurements (area, length, number of points), without a map.
- Photo, signature and audio are simulated: nothing is recorded anywhere but in the browser.
- Read-only questions and preloading are not reproduced: every question is filled in by hand.
