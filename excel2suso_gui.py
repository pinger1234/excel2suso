#!/usr/bin/env python3
"""Lance l'application de bureau (nécessite PySide6 : pip install PySide6)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from excel2suso.interface import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
