"""Liste de questionnaires avec recherche (Designer, Headquarters) et choix d'un questionnaire."""
import unicodedata

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from .composants import bouton, etiquette


def sans_accents(texte):
    """Texte en minuscules sans accents, pour une recherche tolérante."""
    t = unicodedata.normalize("NFKD", str(texte or "")).lower()
    return "".join(c for c in t if not unicodedata.combining(c))


class ListeRecherche(QWidget):
    """Champ « Rechercher » au-dessus d'une liste : chaque mot tapé doit apparaître (accents et casse ignorés)
    dans le titre, la variable, l'identifiant ou la date. active(élément) : double-clic ou Entrée."""

    active = Signal(object)
    change = Signal()

    def __init__(self, invite="Rechercher un questionnaire (titre, variable, identifiant…)", parent=None,
                 nom="questionnaire"):
        super().__init__(parent)
        self.nom = nom
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText(invite)
        self.recherche.setClearButtonEnabled(True)
        self.recherche.setAccessibleName("Rechercher dans la liste")
        self.recherche.textChanged.connect(self.filtrer)
        self.recherche.returnPressed.connect(self._entree)
        self.liste = QListWidget()
        self.liste.setProperty("sans_traduction", True)          # titres des questionnaires : tels quels
        self.liste.setAccessibleName(nom.capitalize() + "s")
        self.liste.setMinimumHeight(220)
        self.liste.itemDoubleClicked.connect(lambda it: self.active.emit(it.data(Qt.UserRole)))
        self.liste.currentItemChanged.connect(lambda *_: self.change.emit())
        self.compteur = etiquette("", "aide")
        lay.addWidget(self.recherche)
        lay.addWidget(self.liste, 1)
        lay.addWidget(self.compteur)
        self._elements = []

    def remplir(self, elements, libelle, cles=("titre", "variable", "id", "date", "version", "proprietaire")):
        """elements : dictionnaires ; libelle(élément) -> texte affiché."""
        self._elements = list(elements)
        self.liste.clear()
        for e in self._elements:
            it = QListWidgetItem(libelle(e))
            it.setData(Qt.UserRole, e)
            it.setData(Qt.UserRole + 1, sans_accents(" ".join(str(e.get(k, "")) for k in cles)))
            self.liste.addItem(it)
        self.filtrer()
        if self.liste.count():
            self.liste.setCurrentRow(0)

    def filtrer(self, *_):
        mots = sans_accents(self.recherche.text()).split()
        visibles = 0
        premier = None
        for i in range(self.liste.count()):
            it = self.liste.item(i)
            ok = all(m in it.data(Qt.UserRole + 1) for m in mots)
            it.setHidden(not ok)
            if ok:
                visibles += 1
                premier = premier or it
        total = self.liste.count()
        self.compteur.setText("" if not total else f"{visibles} {self.nom}(s) sur {total}" if mots
                              else f"{total} {self.nom}(s)")
        courant = self.liste.currentItem()
        if premier and (courant is None or courant.isHidden()):
            self.liste.setCurrentItem(premier)
        self.change.emit()

    def selection(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it is not None and not it.isHidden() else None

    def _entree(self):
        e = self.selection()
        if e is not None:
            self.active.emit(e)


class DialogueChoixQuestionnaire(QDialog):
    """Choix d'un questionnaire dans une liste déjà chargée (avec recherche)."""

    def __init__(self, parent, titre, aide, elements, libelle):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setMinimumSize(620, 460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(etiquette(titre, "titreCarte"))
        if aide:
            lay.addWidget(etiquette(aide, "aide", True))
        self.liste = ListeRecherche()
        self.liste.remplir(elements, libelle)
        self.liste.active.connect(lambda _: self.accept())
        self.liste.change.connect(lambda: self.b_ok.setEnabled(self.liste.selection() is not None))
        lay.addWidget(self.liste, 1)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        boutons.addWidget(bouton("Annuler", rappel=self.reject))
        self.b_ok = bouton("Choisir", principal=True, rappel=self.accept)
        self.b_ok.setEnabled(self.liste.selection() is not None)
        boutons.addWidget(self.b_ok)
        lay.addLayout(boutons)
        self.liste.recherche.setFocus()

    def selection(self):
        return self.liste.selection()


def libelle_designer(q):
    return (f"{q.get('titre', '')}\n    modifié le {q.get('date') or '?'}"
            + (f" · {q['proprietaire']}" if q.get("proprietaire") else ""))


def libelle_headquarters(q):
    return f"{q.get('titre', '')} — version {q.get('version', '?')}\n    {q.get('variable', '')} · {q.get('date', '')}"
