---
titre: ODK and KoboToolbox forms
resume: excel2suso converts an XLSForm form (ODK, KoboToolbox, SurveyCTO, Ona…) into a Survey Solutions questionnaire, with its groups, repeats, lists, conditions, checks and languages.
---

## Start the conversion

An ODK or KoboToolbox form is an **XLSForm** workbook, with the `survey`, `choices` and `settings` sheets. In KoboToolbox, download it from the form page: **⋯ → Download → XLS**.

- **Desktop app and web app**: **Convert an ODK / KoboToolbox form** card on the home page, or the **⋯** menu. You can also open the form (Ctrl+O) or drop it on the window: excel2suso recognises an XLSForm and converts it.
- **Directly from your KoboToolbox account**: **Retrieve from KoboToolbox** card on the home page. The form is downloaded with its attached files; see [To KoboToolbox and ODK](kobotoolbox.html), which also describes the export the other way.
- **Command line**: `excel2suso questionnaire.xlsx --depuis-odk form.xlsx`, or `--depuis-kobo` for a form of your account.

The conversion runs on your computer, and in the browser for the web app: the form is sent nowhere. The result is an ordinary excel2suso workbook, not saved yet. It is checked at once: save it (Ctrl+S), fix the reported points, then send it to the Designer. The questionnaire's title and variable come from the `settings` sheet (`form_title`, `form_id`).

!!! note ".xls format"
    A form in Excel 97 format (`.xls`) must first be saved as `.xlsx` from Excel.

## Type mapping

| XLSForm | Survey Solutions (excel2suso) |
|---|---|
| top-level `begin_group` | Section |
| nested `begin_group` | Subsection |
| `begin_repeat` | Roster |
| `text` | Text |
| `integer`, `decimal` | Integer, decimal number |
| `range` | Number, with a validation on the `start` and `end` bounds |
| `select_one`, `select_multiple` | Single choice, multiple choice |
| `select_one ${question}` | Linked question (to the rows of a roster or the items of a list) |
| `select_one_from_file list.csv` | Single choice, with the codes and labels of the CSV file (`name` and `label` columns) |
| `rank` | Ordered multiple choice |
| `date`, `datetime` | Date |
| `time` | Text with the `##:##` mask |
| `geopoint` | GPS |
| `geotrace`, `geoshape` | Geography (line, polygon) |
| `image` | Photo; with the `signature` appearance, signature |
| `audio`, `barcode` | Audio, barcode |
| `note` | Static text |
| `calculate` | Calculated variable, with a type inferred from the expression |
| `acknowledge` | Single choice “OK / Not yet” |
| `percentage` | Integer, with a validation between 0 and 100 |
| `hidden` | Constant variable, equal to the value of the `default` column |

Metadata (`start`, `end`, `today`, `deviceid`, `username`…) are not imported: Survey Solutions records the dates, the interviewer and the device by itself. Types without an equivalent in Survey Solutions (`video`, `file`, `background-audio`, `xml-external`) are reported.

## KoboToolbox-specific types

The KoboToolbox Formbuilder adds three types that do not exist in standard XLSForm. They appear in the form downloaded from KoboToolbox. excel2suso converts them as follows:

| KoboToolbox | Columns | Survey Solutions (excel2suso) |
|---|---|---|
| Question matrix: `begin_kobomatrix` … `end_kobomatrix` | `kobo--matrix_list` (list of rows) | Fixed roster: one row per item of the list, the matrix questions in the roster |
| Rating: `begin_score`, `score__row`, `end_score` | `kobo--score-choices` (scale) | Subsection; each row becomes a single-choice question on the scale |
| Ranking: `begin_rank`, `rank__level`, `end_rank` | `kobo--rank-items` (items to rank) | One ordered multiple-choice question, limited to the number of ranks |

The exported data change shape:

- **Matrix**: KoboToolbox exports one column per item and question (`M1_car/M1_car_Q1`…). Survey Solutions exports a file for the roster, with one row per item.
- **Ranking**: KoboToolbox exports one column per rank. Survey Solutions records the order in which items are ticked: the first ticked is rank 1.

A matrix built in the Formbuilder and downloaded as XLSForm is already a set of groups: each group becomes a subsection. The conversion report notes each of these transformations.

KoboToolbox **data** exports (XLS, CSV, GeoJSON, SPSS Labels, KML, ZIP attachments) contain the collected answers, not the form. excel2suso converts the form itself; those exports do not open in excel2suso.

## Columns imported

| XLSForm | excel2suso |
|---|---|
| `name` | `variable`, adapted to Survey Solutions rules (letters, digits and `_`, 32 characters at most) |
| `label` | `texte`; `${question}` references become `%question%` substitutions |
| `hint` | `instruction` |
| `relevant` | `condition` |
| `constraint`, `constraint_message` | `validation`, `message_validation` |
| `required` | `critique`: the question must be answered to complete the interview |
| `calculation` | `expression` |
| `choice_filter` of the form `column = ${question}` | Cascade (`cascade_de`) |
| `repeat_count` | `taille_roster` (question, or `count-selected(${q})`: one row per ticked choice), or a fixed list for a constant number |
| `media::image`, `image` of a note | Image of the static text, if the file is next to the form |
| `default` of a date | `date_defaut` (date suggested in the calendar) |
| `appearance` `minimal`, `autocomplete`, `search` | `combobox` |
| `label::Language`, `hint::Language`… | `traductions` sheet, one column per language |

**Choice lists.** Survey Solutions codes answers with numbers. Lists with numeric codes keep their codes. ODK text codes (`yes`, `no`…) become 1, 2, 3… in list order, and expressions are converted accordingly: `${water} = 'yes'` becomes `water == 1`. A list used by several questions, or very long, goes to the `categories` sheet.

**Repeats without a fixed number.** A repeat without `repeat_count` gets a “list” question placed just before it: the interviewer lists the items, which form the roster rows. A repeat that contains a single text question becomes a “list” question directly.

**Attached files.** Put the form's files (media) next to the XLSForm, or in a `media` folder: CSVs read by `pulldata()` become lookup tables (numeric first column), those of `select_one_from_file` become choice lists, and note images become questionnaire images. Retrieval from KoboToolbox downloads these files by itself.

**Forms exported by excel2suso.** The `excel2suso_csharp` column keeps the original C# expressions: as long as the XPath expression has not been changed, the C# is taken back as is (see [lossless round trip](kobotoolbox.html#lossless-round-trip)).

**Languages.** The default language (`default_language` of `settings`, otherwise the columns without a language, otherwise the first) gives the questionnaire's texts. The other languages fill the `traductions` sheet.

## Expressions

ODK XPath expressions are translated into C#, the Survey Solutions expression language:

| ODK (XPath) | Survey Solutions (C#) |
|---|---|
| `${age} >= 15 and ${sex} = 'f'` | `age >= 15 && sex == 2` |
| `selected(${assets}, 'tv')` | `assets.Contains(2)` |
| `count-selected(${assets})` | `assets.Length` |
| `not(...)`, `or` | `!(...)`, `\|\|` |
| `${name} != ''` | `IsAnswered(name)` |
| `.` (the question itself) | `self` |
| `string-length(.)` | `(self ?? "").Length` |
| `if(c, a, b)` | `(c ? a : b)` |
| `div`, `mod` | `/`, `%` |
| `today()`, `now()` | `DateTime.Today`, `DateTime.Now` |
| `sum(${x})` over a repeat | `roster.Sum(x => x.x ?? 0)` |
| `selected-at(${q}, position(..) - 1)`, in a repeat of a multiple choice | `@rowcode` (code of the row's option) |
| `indexed-repeat(${q}, ${repeat}, n)` | `repeat.Skip((int)(n) - 1).FirstOrDefault()?.q` |
| `pulldata('table', 'column', 'key', ${code})` | `(table.ContainsKey((long)(code)) ? table[(long)(code)].column : null)`, with the lookup table |
| `concat()`, `coalesce()`, `round()`, `regex()`… | C# equivalents |

An expression without an automatic equivalent (for example `jr:choice-name()`) is converted as closely as possible. It is then reported, with the original and the result. excel2suso's check, then the Designer's compilation, confirm that each expression is valid.

## The report

| Section | Content |
|---|---|
| **To complete** | What the conversion could not write: unreadable expression, repeat with a calculated count, choices read from an external file |
| **Assumptions** | Text codes replaced by numbers, required questions made critical, adapted names, original language, metadata not imported |
| **To review** | Expressions converted as closely as possible, choice filters to rewrite, types without an equivalent |

The report itself is written in French.

## Not imported

Default values other than those of dates and `hidden` questions, question images (other than notes), attached video and audio files, and layout appearances (`field-list`, `likert`…) have no direct equivalent and are not imported: the report lists them.
