"""excel2suso : questionnaires Survey Solutions rédigés dans Excel.

    excel2suso.moteur      lecture, vérification, envoi, compilation, import (sans interface)
    excel2suso.interface   application de bureau (PySide6)

Exemple :
    from excel2suso import Classeur, Validateur, ClientDesigner, Envoi
"""

__version__ = "2.0.0"

from .moteur import *  # noqa: E402,F401,F403
from .moteur import __all__  # noqa: E402,F401
