---
titre: Installation
resume: excel2suso fonctionne sous Windows, macOS et Linux. Sous Windows, l'exécutable ne demande aucune installation ; ailleurs, le paquet Python s'installe avec pip.
---

## Choisir une méthode

| Méthode | Pour qui | Prérequis |
|---|---|---|
| **Exécutable Windows** | La plupart des utilisateurs sous Windows | Aucun |
| **Paquet pip** | Windows, macOS, Linux ; utilisateurs de Python | Python 3.10 ou plus récent |
| **Dossier source** | Contributeurs, environnements contrôlés | Python 3.10 ou plus récent |

## Exécutable Windows

1. Téléchargez `excel2suso-windows.zip` depuis la [page des versions](https://github.com/pinger1234/excel2suso/releases/latest).
2. Décompressez **tout le dossier** à l'emplacement de votre choix (par exemple `Documents\excel2suso`).
3. Lancez `excel2suso.exe`. La ligne de commande est disponible avec `excel2suso_cli.exe` dans le même dossier.

L'exécutable contient Python, l'application de bureau, l'import PDF, le trousseau sécurisé et le moteur de traduction hors ligne. Il ne modifie ni le registre ni les dossiers système.

!!! note "Avertissement SmartScreen"
    Au premier lancement, Windows SmartScreen peut signaler un exécutable non signé. Cliquez sur **Informations complémentaires**, puis **Exécuter quand même**.

## Paquet pip

Installation depuis GitHub, avec toutes les options :

```bash
pip install "excel2suso[tout] @ git+https://github.com/pinger1234/excel2suso"
```

Ou depuis le fichier `.whl` joint à chaque version :

```bash
pip install "excel2suso-1.7.0-py3-none-any.whl[tout]"
```

Deux commandes sont alors disponibles :

```bash
excel2suso --help     # ligne de commande (équivalent : python -m excel2suso)
excel2suso-gui        # application de bureau
```

### Options d'installation

| Installation | Ajoute |
|---|---|
| `excel2suso` | La ligne de commande et le module Python (openpyxl, requests) |
| `excel2suso[gui]` | L'application de bureau (PySide6) |
| `excel2suso[pdf]` | L'import d'un export PDF du Designer (pdfplumber, Pillow) |
| `excel2suso[trousseau]` | La mémorisation du mot de passe dans le trousseau du système (keyring) |
| `excel2suso[traduction]` | La traduction automatique hors ligne (ctranslate2, sentencepiece) |
| `excel2suso[tout]` | Toutes les options ci-dessus |

Sous Windows, si la commande `excel2suso` est introuvable, utilisez `python -m excel2suso` ou ajoutez au `PATH` le dossier `Scripts` indiqué par pip.

## Dossier source

```bash
pip install -r requirements.txt
python excel2suso.py --help       # ligne de commande
python excel2suso_gui.py          # application de bureau
```

`requirements.txt` installe toutes les options. Il est généré à partir de `pyproject.toml` et vérifié automatiquement à chaque modification du dépôt.

## Mise à jour et désinstallation

| Méthode | Mettre à jour | Désinstaller |
|---|---|---|
| Exécutable | Remplacer le dossier par celui de la nouvelle version | Supprimer le dossier |
| pip | Relancer la commande d'installation avec `--upgrade` | `pip uninstall excel2suso` |

Les réglages (`.excel2suso.json`) et les modules de langue (`.excel2suso/langues`) se trouvent dans votre dossier personnel. Supprimez-les pour effacer toute trace d'excel2suso.

## Modules de langue (facultatif)

La traduction automatique s'appuie sur des modules téléchargés une seule fois, puis installés sans connexion. Voir [Traduction automatique](traduction-automatique.html#installer-les-modules-de-langue).
