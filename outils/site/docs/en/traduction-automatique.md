---
titre: Offline machine translation
resume: excel2suso translates each row of the translations sheet on your computer, offline and without any online service, from free models installed once and for all.
---

## Principle

Machine translation uses the free models of the Argos Translate project, run locally by CTranslate2 and SentencePiece. No text leaves the computer. Each module translates from one language to another; French and the other languages go through English (French → English → Spanish, for example).

## Translate

1. On the **Translations** page, add the languages you want (**🌐 Add a language…**).
2. Click **🌍 Translate**. If the sheet is empty, it is prefilled first.
3. Check the questionnaire language and tick the columns to fill. Each language shows “ready, offline” or the missing module.
4. Start the translation. It runs in the background; **Stop** interrupts it after the current batch.

::capture traduire.png | Choosing languages: Spanish is translated through English. | etroite

Cells already filled are kept, unless you tick **Also replace translations already entered**. The whole translation forms a single undo step (Ctrl+Z).

::capture traductions_auto.png | English and Spanish translations filled automatically, offline.

### What is preserved

| Item | Example |
|---|---|
| Substitutions | `%nom_membre%` |
| Formatting tags | `<b>Important:</b>` |
| Macros | `$adulte` |
| Answer codes | `@optioncode` |
| Lines and sentences | Line breaks and sentence splitting are respected |

If a protected item could not be placed automatically, the row is translated piece by piece and flagged “to check”; at the end of the translation, the selection goes to the first of those rows.

!!! warning "Review is essential"
    A machine translation is a first draft. Have each language reviewed by a speaker, in particular technical terms, place names and short labels, before any deployment.

## Languages offered

| Language | Name shown | Module from English |
|---|---|---|
| English | English | `fr_en` (from French) |
| Spanish | Español | `en_es` |
| Portuguese | Português | `en_pt` (Brazil: `en_pb`) |
| Arabic | العربية | `en_ar` |
| Swahili | Kiswahili | `en_sw` |
| Russian | Русский | `en_ru` |
| Persian | فارسی | `en_fa` |
| Urdu | اردو | `en_ur` |
| Hindi | हिन्दी | `en_hi` |
| Bengali | বাংলা | `en_bn` |
| Turkish | Türkçe | `en_tr` |
| Ukrainian | Українська | `en_uk` |
| Vietnamese | Tiếng Việt | `en_vi` |
| Chinese | 中文 | `en_zh` |
| German, Italian, Dutch | Deutsch, Italiano, Nederlands | `en_de`, `en_it`, `en_nl` |
| Thai, Japanese, Korean | ไทย, 日本語, 한국어 | `en_th`, `en_ja`, `en_ko` |

A language missing from this list (national or local language, for example) is added by typing its name; it is then translated by hand.

## Install the language modules

Modules are downloaded **once**, from any connected computer, then installed offline (a USB stick is enough).

| Package | Content | Size |
|---|---|---|
| `excel2suso-langues-essentielles.zip` | French ↔ English, then Spanish, Portuguese, Arabic and Swahili | ≈ 450 MB |
| `excel2suso-langues-toutes` | The 22 modules | ≈ 2.1 GB |
| `translate-xx_yy-*.argosmodel` | A single module | 65 to 200 MB |

For a questionnaire in French, the **French → English** module is always needed, plus one **English → language** module per language wanted.

**Installation**, as you prefer:

- **Language manager → Modules → Install modules…**, then select the `.argosmodel` files or the zip;
- **Windows version**: copy the files into a `langues` folder next to `excel2suso.exe` (available to every account of the computer);
- **Command line**: `excel2suso --installer-langues FOLDER_OR_FILES`.

::capture langues_modules.png | Installed modules, their version, size and origin. | etroite

The **Copy the missing links** button copies the download address of the modules missing for the questionnaire's languages.

## On the command line

```bash
excel2suso --installer-langues excel2suso-langues-essentielles.zip
excel2suso --langues                                  # installed modules
excel2suso survey.xlsx --traduire English,Español      # prefills, translates, saves
excel2suso survey.xlsx --traduire English --ecraser-traductions --langue-source fr
```

Modules installed from excel2suso are stored in `.excel2suso/langues`, in your home folder; the `EXCEL2SUSO_LANGUES` environment variable chooses another one.
