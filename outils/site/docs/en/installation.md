---
titre: Installation
resume: excel2suso runs on Windows, macOS and Linux. On Windows the executable needs no installation; elsewhere, the Python package is installed with pip.
---

## Choose a method

| Method | For whom | Requirements |
|---|---|---|
| **Windows executable** | Most Windows users | None |
| **pip package** | Windows, macOS, Linux; command line; Python users | Python 3.10 or later |

## Windows executable

1. Download `excel2suso-windows.zip` from the [releases page](https://github.com/pinger1234/excel2suso/releases/latest).
2. Unzip **the whole folder** wherever you like (for example `Documents\excel2suso`).
3. Run `excel2suso.exe`. The command line is available as `excel2suso_cli.exe` in the same folder.

The executable contains Python, the desktop app, PDF import, the secure keyring and the offline translation engine. It changes neither the registry nor system folders.

!!! note "SmartScreen warning"
    On first launch, Windows SmartScreen may report an unsigned executable. Click **More info**, then **Run anyway**.

## pip package

The package is served by this website. Installation with every option:

```bash
pip install "excel2suso[tout] @ https://pinger1234.github.io/excel2suso/telechargements/excel2suso-{{version}}-py3-none-any.whl"
```

Or first download [excel2suso-{{version}}-py3-none-any.whl](../../telechargements/excel2suso-{{version}}-py3-none-any.whl), then:

```bash
pip install "excel2suso-{{version}}-py3-none-any.whl[tout]"
```

Two commands are then available:

```bash
excel2suso --help     # command line (equivalent: python -m excel2suso)
excel2suso-gui        # desktop app
```

### Installation options

| Installation | Adds |
|---|---|
| `excel2suso` | The command line and the Python module (openpyxl, requests) |
| `excel2suso[gui]` | The desktop app (PySide6) |
| `excel2suso[pdf]` | Import of a Designer PDF export (pdfplumber, Pillow) |
| `excel2suso[trousseau]` | Remembering the password in the system keyring (keyring) |
| `excel2suso[traduction]` | Offline machine translation (ctranslate2, sentencepiece) |
| `excel2suso[tout]` | All the options above |

On Windows, if the `excel2suso` command is not found, use `python -m excel2suso` or add the `Scripts` folder reported by pip to the `PATH`.

## Interface language

The desktop app and the web app follow the system or browser language (French, otherwise English). To change it: **⋯ → Langue de l'interface / Interface language**. On the command line, `EXCEL2SUSO_LANGUE=en` gives the preview in English.

## Updating and uninstalling

| Method | Update | Uninstall |
|---|---|---|
| Executable | Replace the folder with the new version's | Delete the folder |
| pip | Run the installation command again with `--upgrade` | `pip uninstall excel2suso` |

The settings (`.excel2suso.json`) and the language modules (`.excel2suso/langues`) are in your home folder. Delete them to remove every trace of excel2suso.

## Language modules (optional)

Machine translation relies on modules downloaded once, then installed offline. See [Machine translation](traduction-automatique.html#install-the-language-modules).
