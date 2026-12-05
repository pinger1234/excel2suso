# -*- mode: python -*-
# Construction de l'exécutable Windows : lancer windows\construire.bat (qui appelle PyInstaller avec ce fichier).
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

racine = os.path.abspath(os.path.join(SPECPATH, ".."))
sys.path.insert(0, racine)   # pour que collect_submodules trouve moteur/ et interface/
donnees = collect_data_files("pdfminer") + collect_data_files("openpyxl")
caches = (collect_submodules("moteur") + collect_submodules("interface")
          + ["keyring.backends.Windows", "keyring.backends.macOS", "keyring.backends.SecretService"])

def application(script, nom, console):
    a = Analysis([os.path.join(racine, script)], pathex=[racine], datas=donnees, hiddenimports=caches,
                 excludes=["tkinter", "matplotlib", "numpy.tests"])
    pyz = PYZ(a.pure)
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=nom, console=console, upx=False,
              icon=None)
    return a, exe

a_gui, exe_gui = application("excel2suso_gui.py", "excel2suso", console=False)
a_cli, exe_cli = application("excel2suso.py", "excel2suso_cli", console=True)

coll = COLLECT(exe_gui, a_gui.binaries, a_gui.datas, exe_cli, a_cli.binaries, a_cli.datas,
               name="excel2suso", upx=False)
