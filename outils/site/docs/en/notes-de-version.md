---
titre: Release notes
resume: What changes from one version of excel2suso to the next. The detailed notes of earlier versions are in French.
---

## Latest version

The highlights of the latest version are listed on the French [release notes](../../docs/notes-de-version.html) page, which is the reference for every version.

- **Survey Solutions ⇄ KoboToolbox**: export to XLSForm, send and deploy on KoboToolbox, retrieve a form with its attached files; lossless round trip of the C# expressions.
- **ODK / XLSForm import** improved: linked questions, `count-selected`, `indexed-repeat`, `pulldata`, `select_one_from_file`, note images, default dates.
- **Updating without duplicates or leftovers**: each workbook remembers its questionnaire; same-title detection; leftover sweep after an update.
- **Questionnaire search** in the Designer and Headquarters lists.
- **Password kept 2 days** (encrypted, forgotten after 2 days without use), desktop and web.
- **English interface** (desktop, web, extension, preview) and English documentation.
- **Accessibility**: screen-reader names, keyboard access, WCAG AA contrast.
- **Security**: Pyodide served by the website and verified by SHA-256, Content Security Policy, extension pairing, SHA256SUMS files.
- **Extension** ready for the Chrome Web Store and addons.mozilla.org.
- **Usage figures** and anonymous usage statistics that can be declined.
