#!/usr/bin/env python3
"""Ligne de commande d'excel2suso (le code est dans le dossier moteur/).

    python excel2suso.py mon_questionnaire.xlsx --modele [--vierge]
    python excel2suso.py mon_questionnaire.xlsx --dry-run
    python excel2suso.py mon_questionnaire.xlsx --login LOGIN --titre "…" --variable …
    python excel2suso.py mon_questionnaire.xlsx --login LOGIN --questionnaire-id ID --remplacer|--ajouter
    python excel2suso.py mon_questionnaire.xlsx --login LOGIN --questionnaire-id ID --compiler
    python excel2suso.py nouveau.xlsx --login LOGIN --depuis-designer LIEN
    python excel2suso.py nouveau.xlsx --depuis-pdf export.pdf

Dépendances : pip install openpyxl requests
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from excel2suso.moteur.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
