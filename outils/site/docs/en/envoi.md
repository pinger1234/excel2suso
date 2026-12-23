---
titre: Sending to the Designer
resume: Sending creates or updates the questionnaire in your Designer account, then runs its compilation. Errors come back linked to the workbook rows.
---

## Connection

Enter the Designer address (`https://designer.mysurvey.solutions`, or that of a Designer installed by your organisation), your username and your password. **Test the connection** checks the credentials without sending anything.

- The address and username are remembered.
- The password is **never** written to an excel2suso file. The **Remember the password on this computer** box (ticked by default) hands it to Windows Credential Manager, macOS Keychain or Secret Service; it is **forgotten after 2 days without use** and asked again afterwards. Each successful connection extends the deadline; unticking the box deletes it immediately. Same rule for Headquarters and KoboToolbox, in the desktop app as in the web app.

!!! warning "Two-factor authentication"
    A Designer account protected by two-factor authentication or a captcha cannot be used by excel2suso.

## The three modes

| Mode | Effect | Sending the same file again |
|---|---|---|
| **New questionnaire** | Creates a questionnaire and fills it | — |
| **Update** | Deletes the questionnaire's content, then recreates it from the file: sections, cover page, categories, macros, tables, translations | Gives exactly the same questionnaire, **without duplicates** |
| **Add at the end** | Adds the file's content; updates the categories, macros, tables, images and translations with the same name | Creates duplicate questions |

No need to delete the old version before sending the new one:

- **Each workbook remembers its questionnaire.** After the first sending, the workbook is linked to the questionnaire created: when you reopen it, the Send page switches by itself to **Update** on that questionnaire. Another workbook never takes that link by mistake.
- **Choose…** opens the list of your Designer questionnaires (yours and those shared with you), with a **search** by title; no more copying the link.
- **No copy by mistake.** In **New questionnaire** mode, if your account already has a questionnaire with the same title, excel2suso offers to **update** it rather than creating a second one.
- **No leftovers.** After an update, excel2suso rereads the questionnaire and deletes everything that does not come from this sending (section, cover page item, categories, macro, table, translation, image or rule of a previous version); the log shows what was removed.

**Update** mode recreates everything at each sending. It is the only way to guarantee that the questionnaire matches the file exactly, including after changes made by hand in the Designer. Question identifiers stay stable from one sending to the next: a questionnaire already deployed on Headquarters recognises the same questions in the new version.

!!! warning "Manual changes"
    Update mode erases what was changed by hand in the Designer. The Designer's history lets you go back to a previous version. Test scenarios are never deleted.

## How sending works

1. **Check** of the workbook; sending is impossible while an error remains.
2. **Sending the commands**, in this order: images, category lists, macros, tables, critical rules, cover page, sections and questions, roster row titles, translations.
3. **Automatic retry**: a command interrupted by a network outage is retried up to four times (after 2, 5 then 15 seconds).
4. **Compilation** by the Designer, as with the COMPILE button.

A progress bar and a log follow each step. **Stop** interrupts the sending between two commands; then run again in Update mode.

## Compilation and errors

The final badge shows **✓ Compilation succeeded** or **✗ N error(s)**. Each error is placed in the problem panel, linked to the workbook row: a click takes you there. Fix it, send again in Update mode, and the compilation is run again.

::capture compilation.png | A WB0017 compilation error linked to the question concerned.

**⚙ Compile** runs the compilation alone, without sending anything — useful after a change made in the Designer. **↗ Open in the Designer** opens the questionnaire in the browser.

The Send page also offers **Send to KoboToolbox…** and **Export to XLSForm…**: see [To KoboToolbox and ODK](kobotoolbox.html).
