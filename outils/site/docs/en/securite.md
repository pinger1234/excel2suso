---
titre: Security and privacy
resume: excel2suso runs on your computer and only communicates with the Survey Solutions and KoboToolbox servers you specify. This page details the data handled and the network exchanges.
---

## Network exchanges

| Destination | When | Content |
|---|---|---|
| The Designer you specify | Connection, sending, compilation, import | Credentials, questionnaire content |
| The Headquarters server you specify | Retrieving a questionnaire | Credentials, reading the questionnaire |
| The KoboToolbox server you specify | Sending, deploying or retrieving a form | API key or credentials, XLSForm form and its attached files |
| The statistics counter (GoatCounter), unless declined | First use of each feature, at most once per launch | Feature name, interface, version, system |
| No other | — | — |

Machine translation runs entirely on your computer. excel2suso sends no error report, no questionnaire content and no personal data to its author or to a third party.

## Anonymous usage statistics

To know which features to improve, excel2suso counts their use, unless you decline. A notice is shown at first launch, and nothing is sent before.

- **Sent**: the feature name, taken from a fixed list (see [Usage figures](../../chiffres.html)), the interface (desktop, web, command line), the version and the system family or browser type.
- **Never sent**: content, title or name of a questionnaire, server address, username, password, API key, file name, person or device identifier. A feature outside the list is refused by the code before anything is sent.
- **Frequency**: each feature at most once per launch.
- **Decline**: **Decline** button of the notice, or the **Anonymous usage statistics** box of the **⋯** menu. On the command line: `--sans-statistiques`, or `EXCEL2SUSO_STATISTIQUES=non` for good. `DO_NOT_TRACK=1`, the browser's “Do Not Track” and the `CI` variable count as declining.
- **Counter**: address given in `excel2suso/moteur/ressources/statistiques.json`. An organisation can use its own counter with the `EXCEL2SUSO_STATISTIQUES_CONFIG` variable (path of a file of the same form). Without a counter, nothing is sent.

## Passwords

- The password is **never** written to an excel2suso file. If it is kept (“Remember the password” box), it is encrypted, by the system keyring or by the browser, and **forgotten after 2 days without use**.
- Desktop app: it is handed to the **system's secure keyring** (Windows Credential Manager, macOS Keychain or Secret Service). Web app: it is encrypted (AES-GCM) with a key the browser creates and cannot export. Unticking the box deletes it immediately.
- On the command line, it is asked at the keyboard, or read from the `SUSO_PASSWORD` environment variable (`KOBO_PASSWORD` for KoboToolbox).
- The **KoboToolbox API key** is never kept: enter it each time, or give it on the command line in `KOBO_TOKEN`. The KoboToolbox password follows the same rule as the Designer's (2 days).
- Towards KoboToolbox, the extension does **not** send browser cookies: a KoboToolbox session open in another tab is not used, only the API key or username entered identifies you.

## Web app and extension

- **Verified Python in the browser**: Pyodide and the wheels (openpyxl, pdfminer.six, pdfplumber) are served by the app's own website, never by a CDN at the time of use. Each file is compared with its SHA-256 fingerprint at deployment, by the `excel2suso-web` server and by the browser (`integrite.json` file); an altered file is refused.
- **Content Security Policy (CSP)**: the app only runs its own scripts, only connects to its own address (and the statistics counter, if configured), and only allows the interactive preview's script, in French and English, identified by its fingerprint.
- **Extension**: it only reaches the addresses you allow one by one. A local app (`excel2suso-web` on `localhost`) must be **paired** once: the “Pair a local app” window shows its address and port; another local page cannot use the extension. The extension button lists the allowed servers and paired apps, and removes them.
- **Published files**: each release comes with `SHA256SUMS-windows.txt`, `SHA256SUMS-python.txt` and `SHA256SUMS-extension.txt`. Check, for example on Windows: `Get-FileHash excel2suso-windows.zip`; the value must be the one in the fingerprint file.
- **Report a vulnerability**: see [SECURITY.md](https://github.com/pinger1234/excel2suso/blob/main/SECURITY.md) (private report, no details in a public issue).

## Data kept on the computer

| File | Content |
|---|---|
| `.excel2suso.json` (home folder) | Designer, Headquarters and KoboToolbox address, username, recent files, last questionnaire, theme, interface language, statistics choice; never a password |
| `.excel2suso/langues/` (home folder) | Installed translation modules |
| Your workbooks and the `images/` folder | Where you choose |

## Survey data

excel2suso is for designing questionnaires. It neither collects nor processes survey answers, which Survey Solutions collects on the interviewers' tablets.

See also the [privacy policy](../../confidentialite.html) (in French).
