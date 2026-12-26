---
titre: Release notes
resume: What changes from one version of excel2suso to the next. The detailed notes of earlier versions are in French.
---

## 2.2.0

The French [release notes](../../docs/notes-de-version.html) page is the reference for every version, with more detail.

- **Survey Solutions ⇄ KoboToolbox**: export to XLSForm, send and deploy on KoboToolbox, retrieve a form with its attached files; lossless round trip of the C# expressions.
- **ODK / XLSForm import** improved: linked questions, `count-selected`, `indexed-repeat`, `pulldata`, `select_one_from_file`, note images, default dates.
- **Updating without duplicates or leftovers**: no need to delete the old version first; each workbook remembers its questionnaire; same-title detection; leftover sweep after an update. Category lists and translations are updated in place, as the Designer's editor does: no more duplicated rows in a list, and a list already doubled by an earlier version is repaired by the next update.
- **Images and the Designer's firewall**: images are sent the way the Designer's editor sends them, with a file name without accents or apostrophes and without their text metadata (XMP, comments; pixels unchanged). If the server's firewall blocks an image, it is skipped and the rest of the questionnaire is sent; the message names the image and the block reference instead of showing the firewall's HTML page.
- **Fix**: importing from the Designer, and sending to or retrieving from KoboToolbox, no longer stop on the error “Internal C++ object already deleted” when the connection window is closed before the end. “Test the connection” asks for the username and password before contacting the Designer.
- **Questionnaire search** in the Designer and Headquarters lists.
- **Password kept 2 days** (encrypted, forgotten after 2 days without use), desktop and web.
- **English interface** (desktop, web, extension, preview) and English documentation.
- **Accessibility**: screen-reader names, keyboard access, WCAG AA contrast.
- **Security**: Pyodide served by the website and verified by SHA-256, Content Security Policy, extension pairing, SHA256SUMS files.
- **Extension** ready for the Chrome Web Store and addons.mozilla.org.
- **Usage figures** and anonymous usage statistics that can be declined.
