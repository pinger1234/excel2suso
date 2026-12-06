# -*- mode: python -*-
# Construction de l'exécutable Windows : lancer windows\construire.bat (qui appelle PyInstaller avec ce fichier).
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

racine = os.path.abspath(os.path.join(SPECPATH, ".."))
sys.path.insert(0, racine)   # pour que collect_submodules trouve le paquet excel2suso/
donnees = (collect_data_files("pdfminer") + collect_data_files("openpyxl")
           + [(os.path.join(racine, "excel2suso", "interface", "ressources"), "excel2suso/interface/ressources"),
              (os.path.join(racine, "excel2suso", "moteur", "ressources"), "excel2suso/moteur/ressources")])
try:                          # moteur de traduction hors ligne (facultatif)
    import ctranslate2, sentencepiece  # noqa: F401,E401
    binaires = collect_dynamic_libs("ctranslate2") + collect_dynamic_libs("sentencepiece")
    traduction = collect_submodules("ctranslate2") + ["sentencepiece"]
except ImportError:
    binaires, traduction = [], []
caches = (collect_submodules("excel2suso") + traduction
          + ["keyring.backends.Windows", "keyring.backends.macOS", "keyring.backends.SecretService"])

def application(script, nom, console):
    a = Analysis([os.path.join(racine, "windows", script)], pathex=[racine], datas=donnees, hiddenimports=caches,
                 binaries=binaires,
                 excludes=["tkinter", "matplotlib", "numpy.tests"])
    pyz = PYZ(a.pure)
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=nom, console=console, upx=False,
              icon=os.path.join(racine, "windows", "excel2suso.ico"))
    return a, exe

a_gui, exe_gui = application("lanceur_gui.py", "excel2suso", console=False)
a_cli, exe_cli = application("lanceur_cli.py", "excel2suso_cli", console=True)

coll = COLLECT(exe_gui, a_gui.binaries, a_gui.datas, exe_cli, a_cli.binaries, a_cli.datas,
               name="excel2suso", upx=False)
