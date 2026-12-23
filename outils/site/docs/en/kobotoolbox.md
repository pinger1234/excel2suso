---
titre: To KoboToolbox and ODK
resume: Export a questionnaire to XLSForm, send and deploy it on KoboToolbox, or retrieve a form from your KoboToolbox account, from the desktop app, the web app or the command line.
---

excel2suso goes both ways between Survey Solutions and KoboToolbox (or ODK, SurveyCTO, Ona):

| Action | Where | Result |
|---|---|---|
| **Export to XLSForm** | **⋯** menu, or **Send** page → *Also:* | An XLSForm form (`.xlsx`), with its tables and images next to it. In the web app, a `.zip` if there are files to attach |
| **Send to KoboToolbox** | **⋯** menu, or **Send** page → *Also:* | The form created (or replaced) in your account, attached files included, then deployed |
| **Retrieve from KoboToolbox** | Home page, or **⋯** menu | A form of your account converted into a Survey Solutions questionnaire |

The starting questionnaire can be an excel2suso workbook, or a questionnaire taken from the Designer, Headquarters or a PDF: import it first, then export it.

## Connect to KoboToolbox

| Field | Value |
|---|---|
| **Server** | `https://kf.kobotoolbox.org` (global server), `https://eu.kobotoolbox.org` (European server), or your organisation's server address |
| **API key** | In KoboToolbox: profile icon → **Account settings → Security → API key → Display**. This is the recommended method |
| **or username and password** | Those of your KoboToolbox account: excel2suso then asks the server for the API key. With two-factor authentication (2FA), use the API key |

Click **List my forms**: the list is filtered as you type (title, ID, date; accents and case ignored).

The password is handled like the Designer's: if the **Remember the password** box is ticked, it is kept encrypted on this device, and forgotten after 2 days without use. The API key is never kept.

!!! note "Web app"
    Requests to KoboToolbox go through the excel2suso extension, as for the Designer. On the first connection, the extension asks you to allow the server address. It does not send your KoboToolbox cookies: only the API key (or username) you enter identifies you.

## Send and deploy

1. Check the questionnaire: sending starts from a questionnaire without errors.
2. **Send to KoboToolbox…**, connect, then choose:
   - **New form**, with its title;
   - or **Replace the form chosen below** in the list: its content is replaced, its collected data stay attached to the form.
3. Leave **Deploy the form** ticked so it is ready for data collection. A form already deployed is redeployed in its new version.

If your account already has a form with the same title, excel2suso offers to **replace** it rather than creating a second one.

Lookup tables are sent as CSV files and images as attached files (form media). A file with the same name already attached is replaced, not duplicated.

At the end, the list of remarks shows what has no exact equivalent (see below), and the **Open in KoboToolbox** button goes to the form's page.

## Mapping

| Survey Solutions (excel2suso) | XLSForm |
|---|---|
| Section, subsection | `begin_group` |
| Roster | `begin_repeat`, with `repeat_count`: the size question, the number of ticked choices (`count-selected`), or the number of fixed titles |
| “List” question | Repeat of a text question |
| Text (mask) | `text` (`regex` constraint equivalent to the mask) |
| Integer, decimal | `integer`, `decimal` |
| Single choice, multiple choice | `select_one`, `select_multiple`; combobox → `autocomplete` |
| Yes / no | `select_multiple` of the “yes” answers |
| Linked question | `select_one ${question}` |
| Date (timestamp) | `date` (`datetime`) |
| GPS, geography | `geopoint`, `geoshape` / `geotrace` |
| Barcode, photo (signature), audio | `barcode`, `image` (`signature`), `audio` |
| Static text (image) | `note` (`image`) |
| Calculated variable | `calculate` |
| Condition, validation and message | `relevant`, `constraint`, `constraint_message` |
| Critical question, instruction | `required`, `hint` |
| Cascade, answer filter | `choice_filter` |
| Translations | `label::Language (code)`, `hint::…`, `constraint_message::…` |

C# expressions are translated into XPath: `==`, `&&`, `||`, `!`, `? :`, `IsAnswered`, `Contains`, `Length`, `InRange`, `InList`, `ContainsAny` / `ContainsAll`, `Count`, `Sum`, `Any`, `All`, `Max`, `Min` over a roster, `@rowcode`, `@optioncode`, `DateTime.Now`, `Math.*`, `Year` / `Month` / `Day`, `AddDays`… Macros are expanded. `%x%` substitutions become `${x}`.

## What changes

ODK and KoboToolbox do not have everything Survey Solutions has. Each case is reported in the remarks, with the workbook row first:

- **Warnings**: ODK only has blocking constraints; the warning is not kept.
- **Special values** (−99 = Don't know…): add a question or a list.
- **Yes / no**: the explicit “no” answer does not exist; only the “yes” answers are ticked.
- **Supervisor and hidden questions**: exported as ordinary questions.
- **Critical rules**: to be redone by hand.
- **Lookup tables**: written as CSV, read in ODK with `pulldata('table', column, 'rowcode', code)`.
- **Fixed roster titles**: the repeat has the same number of rows, without their titles.
- **Expressions without an XPath equivalent**: reported, and kept in C# in the `excel2suso_csharp` column.

## Lossless round trip

The `excel2suso_csharp` column of the XLSForm keeps the original C# expression of each condition, validation or calculation, with the fingerprint of its XPath translation. When this form comes back to excel2suso (XLSForm conversion, or retrieval from KoboToolbox):

- if the XPath expression was not changed in KoboToolbox, the original C# is taken back as is;
- if it was changed, the new XPath expression is translated.

KoboToolbox and ODK ignore this column.

## Retrieve from KoboToolbox

1. **Retrieve from KoboToolbox…** (home page or **⋯** menu), connect, then **List my forms**.
2. Choose the form, then **Retrieve**.
3. In the desktop app, choose the folder: the XLSForm form, its attached files and the converted workbook are saved there. In the web app, the questionnaire opens as a draft, its images included.

The conversion is that of [ODK and KoboToolbox forms](odk-kobotoolbox.html), attached files included: tables read by `pulldata()`, `select_one_from_file` lists and note images. The import report lists what remains to complete.

## Command line

| Option | Effect |
|---|---|
| `--xlsform FORM.xlsx` | Checks the workbook, then exports it to XLSForm, tables and images next to it |
| `--vers-kobo` | Checks the workbook, sends it to KoboToolbox and deploys it (title: `--titre`, otherwise the workbook's name) |
| `--kobo-formulaire UID` | With `--vers-kobo`: form to replace |
| `--sans-deploiement` | With `--vers-kobo`: do not deploy |
| `--depuis-kobo UID` | Retrieves the form (ID or link) into the given workbook; `--depuis-kobo liste` lists your forms |
| `--kobo URL` | Server (default: `https://kf.kobotoolbox.org`) |

The API key is given in the `KOBO_TOKEN` environment variable. Without it, use `--login`: the password is read from `KOBO_PASSWORD`, otherwise asked.

```
set KOBO_TOKEN=your_api_key
excel2suso survey.xlsx --vers-kobo --kobo https://eu.kobotoolbox.org --titre "Household survey 2027"
excel2suso retrieved.xlsx --depuis-kobo liste
excel2suso retrieved.xlsx --depuis-kobo aBcDeFgHiJkLmNoPqRsTuV
```

If your account already has a form with the same title, `--vers-kobo` stops and shows the command to replace it with `--kobo-formulaire`.
