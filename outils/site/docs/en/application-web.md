---
titre: The web app
resume: excel2suso can also be used in the browser, with the same interface as the desktop app. Once loaded, the app edits and checks offline; with the excel2suso extension, it sends to the Designer by itself.
---

## In short

The web app is the desktop app in the browser: same pages (Home, Questions, Categories, Macros, Tables, Images, Critical rules, Translations, Send), same buttons, same shortcuts, same problem panel. It runs the same engine and the same document model. Open [the app](../../app/): the startup screen prepares the engine, then the connection can be cut.

| Feature | Browser only | With the excel2suso extension | With the `excel2suso-web` server |
|---|---|---|---|
| Create, open, edit, undo/redo, drag and drop | ✓ offline | ✓ | ✓ |
| Continuous checking, problems linked to rows, **F8** | ✓ offline | ✓ | ✓ |
| [Interactive preview](apercu.html) (new tab) | ✓ offline | ✓ | ✓ |
| Autocompletion of existing names (variables, `$macros`, `%substitutions%`) | ✓ offline | ✓ | ✓ |
| Save the workbook, the full project (workbook and images), the templates | ✓ offline | ✓ | ✓ |
| Prefill translations, language manager | ✓ offline | ✓ | ✓ |
| Convert an ODK / KoboToolbox form, export to XLSForm | ✓ offline | ✓ | ✓ |
| Import a Designer PDF | ✓ (connection on first use) | ✓ | ✓ |
| Send to the Designer, compile, test the connection | — | ✓ | ✓ |
| Import from the Designer, retrieve from Headquarters | — | ✓ | ✓ |
| Send to KoboToolbox, retrieve from KoboToolbox | — | ✓ | ✓ |
| Machine translation | — | — | ✓ |

The latest questionnaires are kept in the browser: they appear in **Resume** on the home page and in **⋯ → Recent files**. The last one is reopened at startup, as in the desktop app.

The interface follows the browser language (French, otherwise English); **⋯ → Langue de l'interface / Interface language** changes it.

## How offline mode works

On the first visit, the browser downloads the app, the **Pyodide** Python environment (about 15 MB) and the excel2suso engine from this website, checks each file against its SHA-256 fingerprint, then keeps them thanks to a *service worker*. On later visits, everything is read from that cache: the app opens and checks the questionnaire even on a plane or in the field.

The engine run in the browser is exactly the desktop app's: the same checking rules, the same messages, the same output workbook.

Your work is saved continuously in the browser (draft). It is offered again when you reopen the app, but it does not replace saving: use **Save** (Ctrl+S) to get the `.xlsx` file, or **⋯ → Save the full project (.zip)** to keep the images too.

!!! note "Install the app"
    In Chrome or Edge, the **Install the app** button of the sidebar adds excel2suso to your apps, with its own window and icon. It stays usable offline.

## Sending from the browser: the excel2suso extension

The Designer, Headquarters and KoboToolbox do not let a third-party website call them: they do not return the cross-origin permission (CORS), and the Designer's anti-forgery token is reserved for its own site. A web page alone therefore cannot send a questionnaire.

The [excel2suso extension](../../extension.html) removes this limit. Once installed in Chrome or Edge, the app sends, compiles, tests the connection and imports from the Designer and Headquarters, and publishes to KoboToolbox, without a desktop app or server. The browser's Python engine does all the work; the extension relays its requests to the addresses you have allowed only. The first connection to a server opens a permission window. Direct sending needs Chrome or Edge version 137 or later.

## The excel2suso-web server (optional)

The `excel2suso-web` server is a small program that serves the app and relays requests to the Designer itself. It adds machine translation with the language modules. It runs on your computer, or on a server of your organisation.

```bash
pip install "excel2suso[tout] @ https://pinger1234.github.io/excel2suso/telechargements/excel2suso-{{version}}-py3-none-any.whl"
excel2suso-web
```

The app opens at `http://localhost:8765`, with every feature. Options:

| Option | Role |
|---|---|
| `--port 8765` | Listening port |
| `--hote 127.0.0.1` | Listening address; by default the server can only be reached from the computer |
| `--nom server.example.org` | Additional accepted host name, for a deployment in the organisation |
| `--sans-navigateur` | Do not open the browser at startup |

## Security

- The password of the Designer, Headquarters or KoboToolbox is sent with each request; neither the extension nor the server saves it. If the **Remember the password on this device** box is ticked (default), the browser keeps it **encrypted** (AES-GCM, non-exportable key created by the browser) and **forgets it after 2 days without use**; each successful connection extends the deadline. Unticking the box deletes it immediately.
- The extension only accepts requests from the excel2suso app pages, and only reaches the allowed addresses.
- The server keeps no request log, refuses unknown host names and only accepts JSON requests, which blocks calls from other sites.
- Offline, your workbooks do not leave the browser.

For a shared deployment, put the server behind an HTTPS proxy: the password must never travel in clear text.
