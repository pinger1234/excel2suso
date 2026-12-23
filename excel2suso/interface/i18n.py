"""Langue de l'interface : français (langue d'origine) ou anglais.

Les textes restent écrits en français dans le code ; en anglais, ils sont remplacés à l'affichage d'après le
catalogue moteur/ressources/en.json (partagé avec l'application web) : textes exacts, et motifs où {} est une
partie variable (« ⚠ {} problème(s) » → « ⚠ {} problem(s) »), les parties variables étant traduites à leur tour.

installer(langue) branche la traduction sur Qt avant la création des fenêtres : méthodes qui reçoivent un texte
(setText, setToolTip, addAction, QMessageBox, QFileDialog…) et, au premier affichage de chaque widget, les textes
donnés au constructeur. Les contenus saisis par l'utilisateur ne passent pas par là (modèles des tableaux,
valeurs des champs). Les widgets marqués setProperty("sans_traduction", True) ne sont pas touchés."""
import json
import os
import re
from pathlib import Path

LANGUES = {"fr": "Français", "en": "English"}
LANGUE = "fr"
CATALOGUE = Path(__file__).resolve().parents[1] / "moteur" / "ressources" / "en.json"
_exact, _motifs, _cache, _anglais = {}, [], {}, set()
MANQUANTS = set()                # textes affichés sans traduction (EXCEL2SUSO_TRADUCTION_DEBUG=1)
_DEBUG = bool(os.environ.get("EXCEL2SUSO_TRADUCTION_DEBUG"))


def langue_systeme():
    try:
        from PySide6.QtCore import QLocale
        return "fr" if QLocale.system().name().lower().startswith("fr") else "en"
    except ImportError:
        import locale
        return "fr" if (locale.getlocale()[0] or "fr").lower().startswith("fr") else "en"


def charger(fichier=CATALOGUE):
    """Catalogue {"exact": {fr: en}, "motifs": [[fr, en], …]} -> tables de recherche."""
    global _exact, _motifs, _anglais
    try:
        c = json.loads(Path(fichier).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        c = {}
    _exact = dict(c.get("exact", {}))
    _anglais = set(_exact.values()) | {en for _, en in c.get("motifs", [])}
    _motifs = []
    for fr, en in c.get("motifs", []):
        morceaux = fr.split("{}")
        rx = re.compile("".join(re.escape(m) + ("(.+?)" if i < len(morceaux) - 1 else "")
                                for i, m in enumerate(morceaux)), re.S)
        indice = max(morceaux, key=len)            # préfiltre : le plus long morceau fixe doit figurer
        _motifs.append((len(fr) - 2 * fr.count("{}"), indice, rx, en))
    _motifs.sort(key=lambda m: -m[0])
    _cache.clear()


def _remplir(modele, valeurs):
    morceaux = modele.split("{}")
    if len(morceaux) - 1 != len(valeurs):
        return None
    sortie = [morceaux[0]]
    for v, m in zip(valeurs, morceaux[1:]):
        sortie += [v, m]
    return "".join(sortie)


def _traduire(texte, profondeur=0):
    t = _exact.get(texte)
    if t is not None:
        return t
    coeur = texte.strip()
    if coeur != texte and coeur in _exact:
        return texte.replace(coeur, _exact[coeur], 1)
    for _, indice, rx, en in _motifs:
        if indice and indice not in texte:
            continue
        m = rx.fullmatch(texte)
        if m:
            valeurs = [(_traduire(g, profondeur + 1) if profondeur < 3 else g) for g in m.groups()]
            r = _remplir(en, valeurs)
            if r is not None:
                return r
    m = re.fullmatch(r"(\W{1,3}\s+|\S{1,2}\s{2,})(\w.*)", texte, re.S)   # « $   Aucune macro » : symbole puis texte
    if m and profondeur < 3:
        suite = _traduire(m.group(2), profondeur + 1)
        if suite != m.group(2):
            return m.group(1) + suite
    m = re.fullmatch(r"(\w.*?)(\s+[^\w\s()]{1,3})", texte, re.S)   # « Nouveau questionnaire • » : marque finale
    if m and profondeur < 3:
        debut = _traduire(m.group(1), profondeur + 1)
        if debut != m.group(1):
            return debut + m.group(2)
    if profondeur and ", " in texte:                       # énumération (partie variable d'un motif)
        parties = texte.split(", ")
        trad = [_traduire(p, profondeur + 1) for p in parties]
        if trad != parties:
            return ", ".join(trad)
    if texte.isupper() and len(texte) > 2 and profondeur < 3:     # titres en capitales
        for forme in (texte.capitalize(), texte.lower()):
            t = _traduire(forme, profondeur + 1)
            if t != forme:
                return t.upper()
    if "\n" in texte and profondeur < 2:                 # message composé ligne par ligne
        lignes = texte.split("\n")
        trad = [_traduire(l, profondeur + 1) if l.strip() else l for l in lignes]
        if trad != lignes:
            return "\n".join(trad)
    return texte


def _deja_anglais(texte):
    """Texte déjà traduit (passé deux fois) : résultat d'un motif, ou formé de textes anglais connus."""
    for _, _, rx, en in _motifs:
        morceaux = en.split("{}")
        if len(morceaux) > 1 and all(m in texte for m in morceaux if m.strip()):
            return True
    m = re.fullmatch(r"\W{1,3}\s+(\w.*)", texte, re.S)
    return bool(m and m.group(1) in _anglais) or texte.capitalize() in _anglais


def tr(texte):
    """Texte dans la langue de l'interface."""
    if LANGUE == "fr" or not isinstance(texte, str) or not texte.strip():
        return texte
    r = _cache.get(texte)
    if r is None:
        r = _cache[texte] = _traduire(texte)
        if _DEBUG and r == texte and re.search(r"[a-zA-Zéèàù]{3}", texte) and texte not in _anglais \
                and not _deja_anglais(texte):
            MANQUANTS.add(texte)
    return r


def installer(langue):
    """À appeler après la création de QApplication, avant celle des fenêtres."""
    global LANGUE
    LANGUE = langue if langue in LANGUES else "fr"
    if LANGUE == "fr":
        return
    charger()
    _brancher_qt()


# ------------------------------------------------------------------ Qt
def _brancher_qt():
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QFileDialog, QGroupBox, QInputDialog,
                                   QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                                   QPlainTextEdit, QTabBar, QTabWidget, QTextEdit, QTreeWidget, QTreeWidgetItem,
                                   QWidget)

    def emballer(classe, nom, positions=(0,), listes=()):
        """Méthode dont les arguments texte (positions, ou listes de textes) passent par tr()."""
        orig = getattr(classe, nom)

        def methode(self, *args, **kw):
            try:
                if self.property("sans_traduction"):          # contenu de l'utilisateur : tel quel
                    return orig(self, *args, **kw)
            except (AttributeError, RuntimeError, TypeError):
                pass
            args = list(args)
            for p in positions:
                if p < len(args) and isinstance(args[p], str):
                    args[p] = tr(args[p])
            for p in listes:
                if p < len(args) and isinstance(args[p], (list, tuple)):
                    args[p] = [tr(a) if isinstance(a, str) else a for a in args[p]]
            for k in ("text", "title", "caption", "filter", "label"):
                if isinstance(kw.get(k), str):
                    kw[k] = tr(kw[k])
            return orig(self, *args, **kw)
        methode.__name__ = nom
        setattr(classe, nom, methode)

    for classe, nom in ((QLabel, "setText"), (QAbstractButton, "setText"), (QLineEdit, "setPlaceholderText"),
                        (QPlainTextEdit, "setPlaceholderText"), (QTextEdit, "setPlaceholderText"),
                        (QWidget, "setToolTip"), (QWidget, "setWindowTitle"), (QWidget, "setStatusTip"),
                        (QWidget, "setAccessibleName"), (QWidget, "setAccessibleDescription"),
                        (QGroupBox, "setTitle"), (QAction, "setText"), (QAction, "setToolTip"), (QMenu, "setTitle"),
                        (QMessageBox, "setText"), (QMessageBox, "setInformativeText"), (QListWidgetItem, "setText"),
                        (QListWidgetItem, "setToolTip")):
        emballer(classe, nom)
    for classe, nom, pos in ((QComboBox, "setItemText", (1,)), (QTabWidget, "setTabText", (1,)),
                             (QTabBar, "setTabText", (1,)), (QTreeWidgetItem, "setText", (1,)),
                             (QTreeWidgetItem, "setToolTip", (1,)), (QTabWidget, "addTab", (1, 2)),
                             (QMessageBox, "addButton", (0,))):
        emballer(classe, nom, pos)
    emballer(QComboBox, "addItem", (0, 1))
    emballer(QComboBox, "addItems", (), (0,))
    emballer(QTreeWidget, "setHeaderLabels", (), (0,))
    emballer(QMenu, "addMenu", (0, 1))

    orig_action = QMenu.addAction

    def ajouter_action(self, *args, **kw):
        args = [tr(a) if isinstance(a, str) else a for a in args]
        return orig_action(self, *args, **kw)
    QMenu.addAction = ajouter_action

    for nom in ("addItem", "insertItem"):
        orig = getattr(QListWidget, nom)

        def liste(self, *args, _orig=orig):
            if self.property("sans_traduction"):
                return _orig(self, *args)
            args = list(args)
            for i, a in enumerate(args):
                if isinstance(a, str):
                    args[i] = tr(a)
                elif isinstance(a, QListWidgetItem) and a.text():
                    a.setText(a.text())
            return _orig(self, *args)
        setattr(QListWidget, nom, liste)
    emballer(QListWidget, "addItems", (), (0,))

    # boîtes et dialogues statiques : titre, texte, filtre
    for nom in ("information", "warning", "critical", "question", "about"):
        orig = getattr(QMessageBox, nom)

        def boite(*args, _orig=orig, **kw):
            args = [tr(a) if isinstance(a, str) else a for a in args]
            return _orig(*args, **kw)
        setattr(QMessageBox, nom, staticmethod(boite))
    for nom in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        orig = getattr(QFileDialog, nom)

        def fichier(*args, _orig=orig, _nom=nom, **kw):
            args = list(args)
            for i in (1, 3):                               # (parent, titre, dossier, filtre)
                if i < len(args) and isinstance(args[i], str):
                    args[i] = tr(args[i])
            return _orig(*args, **kw)
        setattr(QFileDialog, nom, staticmethod(fichier))
    for nom in ("getText", "getItem", "getInt", "getDouble", "getMultiLineText"):
        orig = getattr(QInputDialog, nom)

        def saisie(*args, _orig=orig, **kw):
            args = list(args)
            for i in (1, 2):
                if i < len(args) and isinstance(args[i], str):
                    args[i] = tr(args[i])
            return _orig(*args, **kw)
        setattr(QInputDialog, nom, staticmethod(saisie))

    class Filtre(QObject):
        """Au premier affichage : textes donnés au constructeur."""
        def eventFilter(self, obj, ev):
            if ev.type() == QEvent.Polish and isinstance(obj, QWidget) and not obj.property("sans_traduction"):
                try:
                    _traduire_widget(obj)
                except RuntimeError:
                    pass
            return False

    app = QApplication.instance()
    app._filtre_traduction = Filtre(app)
    app.installEventFilter(app._filtre_traduction)


def _traduire_widget(w):
    from PySide6.QtWidgets import (QAbstractButton, QComboBox, QGroupBox, QLabel, QLineEdit, QListWidget, QMenu,
                                   QPlainTextEdit, QTabWidget, QTextEdit, QTreeWidget)
    if isinstance(w, (QLabel, QAbstractButton)) and w.text():
        w.setText(w.text())
    if isinstance(w, (QLineEdit, QPlainTextEdit, QTextEdit)) and w.placeholderText():
        w.setPlaceholderText(w.placeholderText())
    if w.toolTip():
        w.setToolTip(w.toolTip())
    if w.isWindow() and w.windowTitle():
        w.setWindowTitle(w.windowTitle())
    if w.accessibleName():
        w.setAccessibleName(w.accessibleName())
    if isinstance(w, QGroupBox) and w.title():
        w.setTitle(w.title())
    if isinstance(w, QComboBox):
        for i in range(w.count()):
            w.setItemText(i, w.itemText(i))
    if isinstance(w, QTabWidget):
        for i in range(w.count()):
            w.setTabText(i, w.tabText(i))
    if isinstance(w, QMenu):
        w.setTitle(w.title())
        for a in w.actions():
            if a.text():
                a.setText(a.text())
    if isinstance(w, QListWidget):
        for i in range(w.count()):
            it = w.item(i)
            it.setText(it.text())
    if isinstance(w, QTreeWidget):
        h = w.headerItem()
        for c in range(h.columnCount()):
            h.setText(c, h.text(c))
