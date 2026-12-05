"""Réglages mémorisés entre deux lancements (~/.excel2suso.json). Le mot de passe n'est jamais enregistré."""

import json
from pathlib import Path


class Reglages(dict):
    """Clés : designer, login, last_file, last_questionnaire, recents (liste), theme ("clair"/"sombre")."""

    NB_RECENTS = 8

    @staticmethod
    def chemin():
        return Path.home() / ".excel2suso.json"

    @classmethod
    def charger(cls):
        try:
            return cls(json.loads(cls.chemin().read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    def enregistrer(self):
        try:
            self.chemin().write_text(json.dumps(self, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def fichiers_recents(self):
        """Fichiers récents qui existent encore."""
        return [f for f in self.get("recents", []) if Path(f).exists()]

    def ajouter_recent(self, chemin):
        chemin = str(Path(chemin).resolve())
        recents = [f for f in self.get("recents", []) if f != chemin]
        self["recents"] = [chemin] + recents[:self.NB_RECENTS - 1]
        self["last_file"] = chemin
        self.enregistrer()
