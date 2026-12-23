---
titre: Expressions and logic
resume: Enabling conditions, validations, calculated variables, filters, macros and critical rules are written in the Designer's C# syntax. excel2suso reviews them before sending and links compilation errors to their row.
---

## Where expressions are written

| Column or sheet | Role | Example |
|---|---|---|
| `condition` | Enables the item when the expression is true | `age >= 15` |
| `validation` | Reports an error when the expression is false | `self >= 0 && self <= 120` |
| `expression` (`variable` type) | Calculates a value | `membres.Count(x => x.age >= 18)` |
| `filtre` | Restricts the answers offered | `@optioncode < 10` |
| `macros` sheet | Reusable fragment | `age >= 18` |
| `regles_critiques` sheet | Blocks the submission of the interview | `nb_adultes >= 1` |

## Autocompletion of names

While you type, excel2suso offers the names that already exist in the questionnaire, in the desktop app as in the web app:

| Where | What is offered | Trigger |
|---|---|---|
| Condition, validation, calculated variable expression, filter; macro content; critical rule expression | Questions, rosters, calculated variables and lookup tables | From the first letter of a name |
| The same fields | Macros | After `$` |
| Text, instruction and validation message of a question; critical rule message | Questions and calculated variables, and `rostertitle` | After `%`: the substitution is closed automatically (`%nom_membre%`) |

Each name is followed by its type and the text of its question, or the content of the macro. Names that start with what you typed come first, then those that contain it (`mois` offers `age_mois`).

| Key | Effect |
|---|---|
| ↑ / ↓ | Choose a name |
| Enter or Tab | Insert the chosen name (a click inserts it too) |
| Esc | Close the list |
| Ctrl+Space | Open the list anywhere; in a text, inserts the full `%name%` substitution |

The list does not open inside a `"…"` string, after a dot (`membres.Count`), after `@` (`@optioncode`) or after a percentage (`50 %`). Sections, subsections and static texts are not offered: an expression cannot reference them.

::capture completion.png | The enabling condition offers the names that start with “ag”, with their type and question text.

## Validations and messages

A question can carry several validations: write **one condition per line** in the `validation` cell, and the matching message at the same position in `message_validation`. A message prefixed with `avertissement:` produces a warning, which the interviewer can ignore, instead of an error.

| validation | message_validation |
|---|---|
| `self >= 1`<br>`self <= 30` | At least one person<br>avertissement: More than 30 people, please confirm |

## Substitutions

In a text, `%variable%` inserts the answer to a question or the value of a calculated variable: `How old is %nom_membre%?`. Substitutions are kept as is by machine translation.

## Macros

| nom | contenu | description |
|---|---|---|
| adulte_age | age >= 18 | Member aged 18 or over |

A macro is used in any expression as `$adulte_age`. It is replaced by its content at compilation.

## Critical rules

| nom | message | expression |
|---|---|---|
| chef_present | The household must have at least one adult | nb_adultes >= 1 |

If the expression is false, the message is shown and the interview cannot be submitted. The name is optional; it is the key in the translations sheet.

## Checks made by excel2suso

Before sending, each expression is reviewed:

- balanced quotes and brackets;
- unknown question and variable names, with a suggestion of the closest name (“did you mean `age_chef`?”);
- case errors in a name;
- missing `$name` macro;
- roster question used outside its roster.

!!! note "Full check"
    excel2suso is not a C# compiler. The Designer compilation, run automatically after each sending, remains the reference check; its errors are linked to the workbook rows.
