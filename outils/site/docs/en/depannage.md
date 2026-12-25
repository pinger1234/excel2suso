---
titre: Troubleshooting
resume: The most frequent messages, their cause and what to do, as well as the known limits.
---

## Frequent messages

The French message is given first, then its English form in the English interface.

| Message | Probable cause | What to do |
|---|---|---|
| `row N: …` or `X sheet, row N: …` | Error in the workbook | Fix the row shown and run again |
| `connection refused` | Wrong credentials, two-factor authentication or captcha | Check the credentials; an account with two-factor authentication cannot be used |
| `… refused (HTTP 406): …` | The Designer rejected a command (reserved variable, text too long, combination not allowed) | Fix the row shown, then run again in Update mode |
| `ce questionnaire n'a pas de page de couverture` | `couverture` row on an old questionnaire | Use `portee` = `identification` in an ordinary section |
| `HTTP 403` / `you do not have access` | No write permission on this questionnaire | Check that it belongs to you or is shared with you with write access |
| `Designer unreachable` | No connection, or wrong address | Check the address and the connection |
| `blocked by the Designer server's firewall` | The firewall in front of the Designer took a file upload for an attack; the request did not reach the Designer | A blocked image is skipped and the rest is sent. Add it by hand in the Designer (Images panel); save an SVG image as PNG. If the Designer refuses it too, report it to Survey Solutions support with the reference shown |
| `The temporary section … could not be deleted` | The Designer refuses to delete the last section | Delete the “excel2suso (temporaire)” section by hand |
| Compilation errors | Syntax of a condition, validation, expression or macro | Click the error, fix it, send again in Update mode |
| `Connection interrupted … new attempt` | Brief network outage | Nothing to do: the retry is automatic; after 4 failures, run again in Update mode |
| `Modèle de traduction manquant` | Missing language module | Install the module shown (language manager) |

## Good practice

- Wait for the **✓ Ready to send** badge, or run `--dry-run`, before each sending.
- Test a new workbook on a draft questionnaire before updating a questionnaire in production.
- Keep the workbook under version control: it is the source of the questionnaire.

## Known limits

- **Test scenarios**: they are recorded in the Web Tester and cannot be created by excel2suso. Existing scenarios are never deleted.
- **Category translation**: it relies on the Designer's translation template, which names the category sheets itself. If that naming changes, the sending log reports the texts not placed.
- **Images**: they attach to static texts and categories, as in the Designer. To illustrate an option, use a list of the `categories` sheet.
- **Linked questions**: the Designer checks the target at compilation (question type, roster level).
- **Designer interface**: excel2suso uses the Designer's internal interface, which may change.
- **English interface**: import reports (PDF, ODK) and command-line messages stay in French.
