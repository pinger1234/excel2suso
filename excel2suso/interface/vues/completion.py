"""Liste des noms existants proposée sous le curseur pendant la saisie (logique : modeles/completion.py).

Le champ garde le clavier, comme dans l'application web : ↑ ↓ pour choisir, Entrée ou Tab pour insérer,
Échap pour fermer, Ctrl+Espace pour ouvrir la liste à tout moment ; un clic sur un nom l'insère aussi."""

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPalette, QTextCursor, QWindow
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QStyle, QStyledItemDelegate, QStyleOptionViewItem, QWidget)

from ..modeles import completion as logique

ROLE_NOM, ROLE_DETAIL = Qt.UserRole, Qt.UserRole + 1
LIGNES_VISIBLES = 8
POLICES_NOM = ["Consolas", "Menlo", "DejaVu Sans Mono", "monospace"]
PAS = {Qt.Key_Down: 1, Qt.Key_Up: -1, Qt.Key_PageDown: 7, Qt.Key_PageUp: -7}
TOUCHES_LISTE = set(PAS) | {Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab, Qt.Key_Escape}


def _vers_index(texte, position_qt):
    """Position Qt (unités UTF-16) -> indice de caractère Python."""
    return len(texte.encode("utf-16-le")[:2 * position_qt].decode("utf-16-le", "ignore"))


def _vers_qt(texte, index):
    return len(texte[:index].encode("utf-16-le")) // 2


def _police_nom(base):
    police = QFont(base)
    police.setFamilies(POLICES_NOM)
    police.setBold(True)
    return police


class _DelegueNom(QStyledItemDelegate):
    """Nom en gras à chasse fixe, puis son détail (type et texte de la question, contenu de la macro) en gris."""

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)       # fond et sélection (thème)
        zone = opt.rect.adjusted(10, 0, -8, 0)
        nom, detail = index.data(ROLE_NOM) or "", index.data(ROLE_DETAIL) or ""
        painter.save()
        police = _police_nom(opt.font)
        painter.setFont(police)
        painter.setPen(opt.palette.color(QPalette.Text))
        painter.drawText(zone, Qt.AlignVCenter | Qt.AlignLeft, nom)
        if detail:
            reste = zone.adjusted(QFontMetrics(police).horizontalAdvance(nom) + 14, 0, 0, 0)
            painter.setFont(opt.font)
            painter.setPen(opt.palette.color(QPalette.PlaceholderText))
            painter.drawText(reste, Qt.AlignVCenter | Qt.AlignLeft,
                             QFontMetrics(opt.font).elidedText(detail, Qt.ElideRight, max(reste.width(), 0)))
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(0, QFontMetrics(option.font).height() + 10)


class _FiltreGlobal(QObject):
    """Actif seulement liste ouverte : un clic ailleurs, ou la fenêtre quittée ou déplacée, la referment."""

    def __init__(self, completion):
        super().__init__(completion)
        self.completion = completion

    def eventFilter(self, objet, ev):
        c, t = self.completion, ev.type()
        if t == QEvent.MouseButtonPress:
            if isinstance(objet, QWidget) and not (objet is c.liste or c.liste.isAncestorOf(objet)):
                c.fermer()
        elif t in (QEvent.WindowDeactivate, QEvent.ApplicationStateChange):
            c.fermer()
        elif t == QEvent.Move and not isinstance(objet, QWindow) and objet is c.editeur.window():
            c.fermer()
        return False


class Completion(QObject):
    """Propose les noms existants sous le curseur d'un QLineEdit ou d'un QPlainTextEdit.

    mode : « expression » (variables, rosters, tables, $macros) ou « texte » (%substitutions%) ;
    fournisseur() rend les éléments de modeles/completion.elements(). Le signal « insere » suit chaque insertion
    (à brancher sur l'enregistrement du champ)."""
    insere = Signal()

    def __init__(self, editeur, mode, fournisseur, installer=True):
        super().__init__(editeur)
        self.editeur, self.mode, self.fournisseur = editeur, mode, fournisseur
        self.ctx = None
        self.liste = QListWidget(editeur)
        self.liste.setProperty("sans_traduction", True)           # noms de variables, macros, fonctions
        self.liste.setObjectName("completion")
        self.liste.setWindowFlags(Qt.ToolTip)                    # fenêtre flottante qui ne prend pas le clavier
        self.liste.setAttribute(Qt.WA_ShowWithoutActivating)
        self.liste.setFocusPolicy(Qt.NoFocus)
        self.liste.setUniformItemSizes(True)
        self.liste.setSelectionMode(QAbstractItemView.SingleSelection)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setItemDelegate(_DelegueNom(self.liste))
        self.liste.setAccessibleName("Noms existants")
        self.liste.itemPressed.connect(lambda item: self.inserer(item.data(ROLE_NOM)))
        self._global = _FiltreGlobal(self)
        # la liste suit son champ : si la page se décale (bandeau d'erreur, défilement), elle est replacée,
        # et fermée si le champ n'est plus visible
        self._suivi = QTimer(self)
        self._suivi.setInterval(80)
        self._suivi.timeout.connect(self._suivre)
        self._position = None
        if installer:
            self.installer()

    def installer(self):
        """(Ré)installe le filtre du champ : le dernier filtre installé passe en premier (utile dans un tableau,
        où le délégué installe le sien après la création de l'éditeur)."""
        self.editeur.removeEventFilter(self)
        self.editeur.installEventFilter(self)

    # ----------------------------------------------------------------- état
    def ouverte(self):
        return self.liste.isVisible()

    def noms(self):
        return [self.liste.item(i).data(ROLE_NOM) for i in range(self.liste.count())]

    def nom_choisi(self):
        item = self.liste.currentItem()
        return item.data(ROLE_NOM) if item else None

    def _lire(self):
        e = self.editeur
        if isinstance(e, QPlainTextEdit):
            texte, position = e.toPlainText(), e.textCursor().position()
        else:
            texte, position = e.text(), e.cursorPosition()
        return texte, _vers_index(texte, position)

    def _selection(self):
        e = self.editeur
        return e.textCursor().hasSelection() if isinstance(e, QPlainTextEdit) else e.hasSelectedText()

    # ----------------------------------------------------------------- clavier et souris du champ
    def _ctrl_espace(self, ev):
        mods = ev.modifiers()
        return (ev.key() == Qt.Key_Space and bool(mods & (Qt.ControlModifier | Qt.MetaModifier))
                and not mods & Qt.AltModifier)

    def eventFilter(self, objet, ev):
        if objet is not self.editeur:
            return False
        t = ev.type()
        if t == QEvent.ShortcutOverride:
            if self._ctrl_espace(ev) or (self.ouverte() and ev.key() in TOUCHES_LISTE):
                ev.accept()                         # la touche revient au champ, pas à un raccourci de la fenêtre
                return True
        elif t == QEvent.KeyPress:
            return self._touche(ev)
        elif t in (QEvent.FocusOut, QEvent.Hide):
            if not self.liste.underMouse():
                self.fermer()
        elif t == QEvent.MouseButtonPress:
            self.fermer()
        return False

    def _touche(self, ev):
        k = ev.key()
        if self._ctrl_espace(ev):
            self.ouvrir(force=True)
            return True
        if self.ouverte():
            if k in PAS:
                self._deplacer(PAS[k])
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
                self.inserer()
                return True
            if k == Qt.Key_Escape:
                self.fermer()
                return True
            if k == Qt.Key_Backtab:
                self.fermer()
                return False
            if k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End):
                QTimer.singleShot(0, self.ouvrir)          # le curseur bouge : liste mise à jour ou fermée
                return False
        texte = ev.text()
        if (texte and texte.isprintable()) or k in (Qt.Key_Backspace, Qt.Key_Delete):
            QTimer.singleShot(0, self.ouvrir)              # après la saisie du caractère par le champ
        return False

    # ----------------------------------------------------------------- liste
    def ouvrir(self, force=False):
        """Met à jour la liste d'après le texte autour du curseur ; la ferme s'il n'y a rien à proposer."""
        if not self.editeur.isVisible() or self._selection():
            return self.fermer()
        texte, curseur = self._lire()
        elements = self.fournisseur() if self.fournisseur else []
        p = logique.propositions(texte, curseur, self.mode, elements, force)
        if p is None:
            return self.fermer()
        self.ctx = p
        self.liste.clear()
        for e in p["liste"]:
            item = QListWidgetItem(e["nom"])
            item.setData(ROLE_NOM, e["nom"])
            item.setData(ROLE_DETAIL, e["detail"])
            item.setData(Qt.AccessibleTextRole, f"{e['nom']}, {e['detail']}" if e["detail"] else e["nom"])
            self.liste.addItem(item)
        self.liste.setCurrentRow(0)
        self._placer(p["liste"])
        if not self.ouverte():
            self.liste.show()
            QApplication.instance().installEventFilter(self._global)
            self._suivi.start()

    def _suivre(self):
        e = self.editeur
        if not self.ouverte() or self.ctx is None:
            return self._suivi.stop()
        if not e.isVisible() or e.visibleRegion().isEmpty():
            return self.fermer()
        if e.mapToGlobal(e.rect().topLeft()) != self._position:
            self._placer(self.ctx["liste"])

    def fermer(self):
        if self.liste.isVisible():
            self.liste.hide()
        self.ctx = None
        self._suivi.stop()
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self._global)

    def _deplacer(self, pas):
        n = self.liste.count()
        if not n:
            return
        i = self.liste.currentRow()
        i = (i + pas) % n if pas in (1, -1) else max(0, min(n - 1, i + pas))
        self.liste.setCurrentRow(i)
        self.liste.scrollToItem(self.liste.currentItem())

    def _placer(self, elements):
        e, liste = self.editeur, self.liste
        police = liste.font()
        fm, fm_nom = QFontMetrics(police), QFontMetrics(_police_nom(police))
        largeur = max((fm_nom.horizontalAdvance(x["nom"]) + (fm.horizontalAdvance(x["detail"]) + 14 if x["detail"]
                                                              else 0) for x in elements), default=200)
        barre = liste.verticalScrollBar().sizeHint().width() if len(elements) > LIGNES_VISIBLES else 0
        largeur = max(300, min(560, largeur + 30 + barre))
        hauteur_ligne = max(liste.sizeHintForRow(0), fm.height() + 10)
        hauteur = min(LIGNES_VISIBLES, len(elements)) * hauteur_ligne + 2 * liste.frameWidth() + 4
        liste.resize(largeur, hauteur)
        r = e.inputMethodQuery(Qt.ImCursorRectangle)
        r = r.toRect() if hasattr(r, "toRect") else r
        bas, haut = e.mapToGlobal(r.bottomLeft()), e.mapToGlobal(r.topLeft())
        ecran = (e.screen() or QApplication.primaryScreen()).availableGeometry()
        ecran = ecran.united(e.window().frameGeometry())   # fenêtre plus grande que l'écran (captures)
        x = max(ecran.left(), min(bas.x() - 8, ecran.right() - largeur))
        y = bas.y() + 3
        if y + hauteur > ecran.bottom() and haut.y() - hauteur - 3 > ecran.top():
            y = haut.y() - hauteur - 3                       # au-dessus du curseur, faute de place en dessous
        liste.move(x, y)
        self._position = e.mapToGlobal(e.rect().topLeft())

    def inserer(self, nom=None):
        """Insère le nom choisi (ou celui surligné) à la place du nom commencé."""
        if self.ctx is None:
            return
        nom = nom or self.nom_choisi()
        if not nom:
            return self.fermer()
        ctx = self.ctx
        texte, _ = self._lire()
        r = logique.completer(texte, ctx, nom)
        self.fermer()
        e = self.editeur
        debut, fin = _vers_qt(texte, r["debut"]), _vers_qt(texte, r["fin"])
        position = _vers_qt(r["texte"], r["curseur"])
        if isinstance(e, QPlainTextEdit):
            curseur = e.textCursor()
            curseur.setPosition(debut)
            curseur.setPosition(fin, QTextCursor.KeepAnchor)
            curseur.insertText(r["remplacement"])            # garde l'annulation du champ (Ctrl+Z)
            curseur.setPosition(position)
            e.setTextCursor(curseur)
        else:
            e.setCursorPosition(debut)
            if fin > debut:
                e.setSelection(debut, fin - debut)
            e.insert(r["remplacement"])
            e.setCursorPosition(position)
        e.setFocus()
        self.insere.emit()
