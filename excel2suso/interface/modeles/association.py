"""« Ouvrir avec excel2suso » dans le menu contextuel des fichiers .xlsx (Windows, compte de l'utilisateur seul).

Excel reste l'application par défaut : la commande s'ajoute à côté, avec l'icône d'excel2suso.
Écrit sous HKEY_CURRENT_USER (aucun droit administrateur) et se retire aussi simplement."""

import sys
from pathlib import Path

CLE = r"Software\Classes\SystemFileAssociations\.xlsx\shell\excel2suso"
LIBELLE = "Ouvrir avec excel2suso"


def disponible():
    return sys.platform.startswith("win")


def commande():
    """(programme, arguments) qui ouvre un classeur dans excel2suso, selon la façon dont il est installé."""
    if getattr(sys, "frozen", False):                      # exécutable Windows (PyInstaller)
        return sys.executable, '"%1"'
    exe = Path(sys.executable)
    fenetre = exe.with_name("pythonw.exe")                 # sans console
    programme = fenetre if fenetre.exists() else exe
    return str(programme), '-c "from excel2suso.interface import main; main()" "%1"'


def icone():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}",0'
    ico = Path(__file__).resolve().parent.parent / "ressources" / "icone.ico"
    return str(ico)


def _winreg():
    import winreg
    return winreg


def est_active():
    if not disponible():
        return False
    winreg = _winreg()
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLE))
        return True
    except OSError:
        return False


def activer():
    winreg = _winreg()
    programme, arguments = commande()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE) as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, LIBELLE)
        winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, icone())
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE + r"\command") as k:
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, f'"{programme}" {arguments}')
    _prevenir_explorateur()


def desactiver():
    winreg = _winreg()
    for cle in (CLE + r"\command", CLE):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, cle)
        except OSError:
            pass
    _prevenir_explorateur()


def _prevenir_explorateur():
    """Demande à l'Explorateur de relire les associations (sinon visible après redémarrage de session)."""
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:  # noqa: BLE001 - simple confort
        pass
