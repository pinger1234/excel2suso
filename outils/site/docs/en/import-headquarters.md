---
titre: Retrieval from Headquarters
resume: Retrieve a questionnaire deployed on your Headquarters server, even if it is not, or no longer, in your Designer account. Headquarters keeps the complete questionnaire of each imported version.
---

## Start the retrieval

**App**: **Retrieve from Headquarters…** card on the home page, or the **⋯** menu.

1. Enter the server address, the workspace (`primary` by default) and an account.
2. Click **List questionnaires**.
3. Choose the questionnaire and its version, then **Retrieve**.

::capture import_headquarters.png | Retrieval from Headquarters. | etroite

**Command line**:

```bash
# list the questionnaires and their versions
excel2suso x.xlsx --depuis-headquarters https://myserver.mysurvey.solutions --login MY_API_ACCOUNT

# retrieve a version (without $version: the latest)
excel2suso survey.xlsx --depuis-headquarters https://myserver.mysurvey.solutions \
    --login MY_API_ACCOUNT --questionnaire 1f2e3d4c5b6a79881726354a5b6c7d8e$3
```

`--espace NAME` chooses another workspace.

## Account to use

Preferably an **administrator** account of the server; otherwise an **API user** account of the workspace (Headquarters → Teams and roles → API users). Supervisor, interviewer and observer accounts have no access to the interfaces needed. The password is kept encrypted for 2 days at most after its last use if the **Remember the password** box is ticked, never otherwise. The **Search** field filters the questionnaire list (title, variable, version, ID; accents and case ignored).

!!! note "No tablet connection"
    excel2suso only uses Headquarters' public interfaces and website. It never impersonates an interviewer or supervisor tablet.

## What is imported

**In every case**: sections, rosters, questions of every type and their options, conditions, validations with their severity, instructions, labels, masks, cascades, links, complete answer lists, category lists, calculated variables with their expression, static texts, macros with their content, critical rules, settings, metadata, and the translation of questions and answers.

**Automatic additions**:

| Item | With an administrator account | If the questionnaire is also in your Designer |
|---|---|---|
| Complete translations (sections, instructions, messages, static texts) | Yes, read in the translated PDFs kept by Headquarters | Yes |
| Static text images | Yes, at reduced quality | Yes, at full quality |
| Answer images | No | Yes |
| Lookup tables | No | Yes |

The questionnaire has the same ID on Headquarters and in the Designer. If your Designer credentials are known to excel2suso (keyring, or entered on the Send page during the session) and the questionnaire is accessible to you, the tables, images and translations are taken from it. On the command line, provide them with the `SUSO_DESIGNER_LOGIN` and `SUSO_DESIGNER_PASSWORD` variables (and `SUSO_DESIGNER_URL` for another Designer).

The retrieved workbook is sent back to the Designer in **New questionnaire** mode, with the title and variable prefilled.
