"""Page « Questions » : liste structurée à gauche (glisser-déposer, recherche), formulaire à droite."""

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QListWidgetItem, QMenu, QPlainTextEdit, QScrollArea,
                               QSplitter, QStyle, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget)

from excel2suso.moteur.constantes import NON
from excel2suso.moteur.outils import est_oui, norm

from ..modeles.champs import (AIDES_TYPES, CASES, CHAMPS, CHAMPS_VISIBLES, DESCRIPTIONS_COURTES, FAMILLES_TYPES,
                              SECTIONS_FORMULAIRE, SYMBOLES_TYPES, VALEURS_FIXES, couleur_type, libelle_type)
from ..i18n import tr
from ..modeles.completion import CHAMPS as CHAMPS_COMPLETION
from .completion import Completion
from .composants import Carte, EtatVide, bouton_plat, etiquette, raccourci

ROLE_INFO = Qt.UserRole + 1


# =========================================================== liste à gauche
class DelegueQuestion(QStyledItemDelegate):
    """Dessine une ligne : retrait selon l'imbrication, pastille du type, texte, variable, erreur."""

    def __init__(self, page):
        super().__init__(page)
        self.page = page

    def sizeHint(self, option, index):
        info = index.data(ROLE_INFO) or {}
        return QSize(200, 26 if info.get("type") == "fin" else 38)

    def paint(self, painter, option, index):
        info = index.data(ROLE_INFO) or {}
        c = self.page.couleurs
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        r = option.rect.adjusted(6, 1, -6, -1)
        if option.state & QStyle.State_Selected:
            painter.setBrush(QColor(c["selection"]))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(r, 8, 8)
        elif option.state & QStyle.State_MouseOver:
            painter.setBrush(QColor(c["surface2"]))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(r, 8, 8)
        t = info.get("type", "")
        x = r.left() + 8 + info.get("profondeur", 0) * 20
        # traits d'imbrication
        painter.setPen(QPen(QColor(c["bord"]), 1))
        for niveau in range(info.get("profondeur", 0)):
            xl = r.left() + 8 + niveau * 20 + 10
            painter.drawLine(xl, r.top(), xl, r.bottom())
        if t == "fin":
            painter.setPen(QColor(c["texte3"]))
            f = QFont(option.font)
            f.setItalic(True)
            f.setPointSizeF(f.pointSizeF() * 0.9)
            painter.setFont(f)
            painter.drawText(QRect(x + 4, r.top(), r.width(), r.height()), Qt.AlignVCenter, tr("└  fin du groupe"))
            painter.restore()
            return
        # pastille du type
        couleur = QColor(couleur_type(t))
        pastille = QRect(x, r.center().y() - 11, 22, 22)
        fond = QColor(couleur)
        fond.setAlpha(38)
        painter.setPen(Qt.NoPen)
        painter.setBrush(fond)
        painter.drawRoundedRect(pastille, 6, 6)
        painter.setPen(couleur)
        f = QFont(option.font)
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(pastille, Qt.AlignCenter, SYMBOLES_TYPES.get(t, "?"))
        # erreur
        droite = r.right() - 8
        if info.get("erreurs"):
            painter.setBrush(QColor(c["err"]))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRect(droite - 8, r.center().y() - 4, 8, 8))
            droite -= 16
        # variable (à droite)
        variable = info.get("variable", "")
        if variable:
            fv = QFont("Consolas")
            fv.setStyleHint(QFont.Monospace)
            fv.setPointSizeF(option.font.pointSizeF() * 0.85)
            painter.setFont(fv)
            painter.setPen(QColor(c["texte3"]))
            largeur = min(painter.fontMetrics().horizontalAdvance(variable) + 4, 150)
            texte_v = painter.fontMetrics().elidedText(variable, Qt.ElideRight, largeur)
            painter.drawText(QRect(droite - largeur, r.top(), largeur, r.height()),
                             Qt.AlignVCenter | Qt.AlignRight, texte_v)
            droite -= largeur + 10
        # texte
        ft = QFont(option.font)
        ft.setBold(t in ("section", "couverture"))
        ft.setWeight(QFont.DemiBold if t in ("sous_section", "roster") else ft.weight())
        painter.setFont(ft)
        painter.setPen(QColor(c["err"] if info.get("erreurs") else c["texte"]))
        zone = QRect(pastille.right() + 10, r.top(), max(droite - pastille.right() - 10, 10), r.height())
        painter.drawText(zone, Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(info.get("texte", ""), Qt.ElideRight, zone.width()))
        painter.restore()


class ListeQuestions(QListWidget):
    """Liste réordonnable par glisser-déposer ; le déplacement réel est fait par le modèle."""
    deplace = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("listeQuestions")
        self.setProperty("sans_traduction", True)            # textes des questions : tels quels
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDropIndicatorShown(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setMouseTracking(True)
        self.setUniformItemSizes(False)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)

    def dropEvent(self, event):
        source = self.currentRow()
        index = self.indexAt(event.position().toPoint())
        if not index.isValid():
            destination = self.count()
        elif self.dropIndicatorPosition() == QAbstractItemView.BelowItem:
            destination = index.row() + 1
        else:
            destination = index.row()
        # la vue ne doit rien déplacer elle-même : le modèle s'en charge, puis la liste est reconstruite
        event.setDropAction(Qt.CopyAction)
        event.accept()
        if source >= 0 and destination not in (source, source + 1):
            self.deplace.emit(source, destination)


# =========================================================== formulaire
class ChampFormulaire:
    """Un champ du formulaire : libellé, aide éventuelle, widget selon son genre."""

    def __init__(self, nom, libelle, genre, a_modifie):
        self.nom, self.genre, self._a_modifie = nom, genre, a_modifie
        self._silence = False
        self.completion = None          # liste des noms existants (expressions et textes)
        premiere, *reste = libelle.split("\n")
        self.libelle = etiquette(premiere)
        self.libelle.setStyleSheet("font-weight: 600;")
        self.aide = etiquette(" ".join(reste), "aideChamp", True) if reste else None
        self.widget = self._creer()
        self.widget.setAccessibleName(premiere)              # lecteurs d'écran : le libellé du champ

    def _creer(self):
        g = self.genre
        if g == "liste_type":
            w = QComboBox()
            w.setMaxVisibleItems(20)
            for _, _, types in FAMILLES_TYPES:
                for t in types:
                    w.addItem(f"{SYMBOLES_TYPES.get(t, '')}   {libelle_type(t)}", t)
            w.currentIndexChanged.connect(lambda _: self._signaler())
        elif g in VALEURS_FIXES and g != "liste_type":
            w = QComboBox()
            w.addItem("(par défaut)", "")
            for v in VALEURS_FIXES[g]:
                w.addItem(v.replace("_", " "), v)
            w.currentIndexChanged.connect(lambda _: self._signaler())
        elif g.startswith("liste_"):
            w = QComboBox()
            w.setProperty("sans_traduction", True)              # noms de listes, de questions : tels quels
            w.setEditable(True)
            w.setInsertPolicy(QComboBox.NoInsert)
            w.lineEdit().setProperty("sans_traduction", False)
            w.lineEdit().setPlaceholderText("Choisir ou saisir…")
            w.currentTextChanged.connect(lambda _: self._signaler())
        elif g.startswith("case"):
            w = QCheckBox(CASES.get(g, ""))
            w.toggled.connect(lambda _: self._signaler())
        elif g.startswith("texte"):
            w = QPlainTextEdit()
            w.setTabChangesFocus(True)
            hauteur = int(g[5:] or 3)
            w.setFixedHeight(18 * hauteur + 18)
            w.textChanged.connect(self._signaler)
        else:
            w = QLineEdit()
            if self.nom in ("variable", "expression", "condition", "validation", "filtre", "masque", "date_defaut"):
                # sélecteur : la police ne passe pas à la liste d'autocomplétion, fenêtre enfant du champ
                w.setStyleSheet('QLineEdit { font-family: "Consolas","Menlo","DejaVu Sans Mono",monospace; }')
            w.textEdited.connect(lambda _: self._signaler())
        return w

    def _signaler(self):
        if not self._silence:
            self._a_modifie(self.nom, self.lire())

    def lire(self):
        w, g = self.widget, self.genre
        if g == "liste_type" or g in VALEURS_FIXES:
            return w.currentData() or ""
        if g.startswith("liste_"):
            return w.currentText().strip()
        if g == "case_export":
            return "" if w.isChecked() else "non"
        if g.startswith("case"):
            return "oui" if w.isChecked() else ""
        if isinstance(w, QPlainTextEdit):
            return w.toPlainText()
        return w.text()

    def ecrire(self, valeur, propositions=None):
        # la vérification réécrit le formulaire après chaque saisie : la liste ne se ferme que si le texte change
        if self.completion is not None and self.lire() != (valeur or ""):
            self.completion.fermer()
        self._silence = True
        try:
            w, g = self.widget, self.genre
            valeur = valeur or ""
            if g == "liste_type" or g in VALEURS_FIXES:
                i = w.findData(norm(valeur) if g != "liste_type" else valeur)
                if i < 0 and valeur:
                    w.addItem(valeur, valeur)
                    i = w.count() - 1
                w.setCurrentIndex(max(i, 0))
            elif g.startswith("liste_"):
                w.clear()
                w.addItems([""] + [p for p in (propositions or []) if p])
                w.setCurrentText(valeur)
            elif g == "case_export":
                w.setChecked(norm(valeur) not in NON)
            elif g.startswith("case"):
                w.setChecked(est_oui(valeur))
            elif isinstance(w, QPlainTextEdit):
                if w.toPlainText() != valeur:
                    w.setPlainText(valeur)
            elif w.text() != valeur:
                w.setText(valeur)
        finally:
            self._silence = False

    def definir_visible(self, visible):
        for w in (self.libelle, self.widget, self.aide):
            if w is not None:
                w.setVisible(visible)


class FormulaireLigne(QScrollArea):
    """Formulaire de la ligne sélectionnée, en cartes thématiques ; seuls les champs utiles au type sont visibles."""
    champ_modifie = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        contenu = QWidget()
        self.setWidget(contenu)
        lay = QVBoxLayout(contenu)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)

        # en-tête : type, aide
        self.titre = etiquette("", "titrePage")
        self.aide_type = etiquette("", "aide", True)
        lay.addWidget(self.titre)
        lay.addWidget(self.aide_type)
        # problèmes de la ligne
        self.bandeau = QFrame()
        self.bandeau.setObjectName("carte")
        bl = QVBoxLayout(self.bandeau)
        bl.setContentsMargins(14, 10, 14, 10)
        self.texte_bandeau = etiquette("", None, True)
        self.texte_bandeau.setTextFormat(Qt.RichText)
        bl.addWidget(self.texte_bandeau)
        lay.addWidget(self.bandeau)

        champs_def = {nom: (libelle, genre) for nom, libelle, genre in CHAMPS}
        self.champs, self.cartes = {}, []
        for titre, noms in SECTIONS_FORMULAIRE:
            carte = Carte()
            carte.corps.addWidget(etiquette(titre.upper(), "titreSection"))
            grille = QGridLayout()
            grille.setHorizontalSpacing(14)
            grille.setVerticalSpacing(4)
            grille.setColumnMinimumWidth(0, 150)
            grille.setColumnStretch(1, 1)
            ligne = 0
            for nom in noms:
                libelle, genre = champs_def[nom]
                champ = ChampFormulaire(nom, libelle, genre, self.champ_modifie.emit)
                self.champs[nom] = champ
                grille.addWidget(champ.libelle, ligne, 0, Qt.AlignTop | Qt.AlignLeft)
                grille.addWidget(champ.widget, ligne, 1)
                ligne += 1
                if champ.aide:
                    grille.addWidget(champ.aide, ligne, 1)
                    ligne += 1
                grille.setRowMinimumHeight(ligne, 6)
                ligne += 1
            carte.corps.addLayout(grille)
            lay.addWidget(carte)
            self.cartes.append((carte, noms))
        lay.addStretch(1)

        # autocomplétion : variables et $macros dans les expressions, %substitutions% dans les textes
        self.fournisseur_completion = None
        for nom, mode in CHAMPS_COMPLETION.items():
            champ = self.champs.get(nom)
            if champ is not None:
                champ.completion = Completion(champ.widget, mode, self._elements_completion)
                champ.completion.insere.connect(champ._signaler)

    def _elements_completion(self):
        return self.fournisseur_completion() if self.fournisseur_completion else []

    def afficher(self, ligne, propositions, problemes, couleurs):
        if ligne is not getattr(self, "_ligne", None):          # autre ligne : listes d'autocomplétion fermées
            for champ in self.champs.values():
                if champ.completion is not None:
                    champ.completion.fermer()
        self._ligne = ligne
        t = ligne.get("type", "")
        self.titre.setText(f"{SYMBOLES_TYPES.get(t, '')}  {libelle_type(t)}")
        self.titre.setStyleSheet(f"color: {couleur_type(t)};")
        self.aide_type.setText(AIDES_TYPES.get(t, ""))
        visibles = CHAMPS_VISIBLES.get(t, {c for c, _, _ in CHAMPS})
        for nom, champ in self.champs.items():
            champ.definir_visible(nom in visibles)
            champ.ecrire(ligne.get(nom, ""), propositions.get(nom))
        for carte, noms in self.cartes:
            carte.setVisible(any(n in visibles for n in noms))
        if problemes:
            self.bandeau.setStyleSheet(f"#carte {{ background: {couleurs['err_doux']}; border-color: {couleurs['err']}; }}")
            self.texte_bandeau.setText("<b>À corriger</b><br>" + "<br>".join(
                "• " + p.message_court.replace("<", "&lt;") for p in problemes))
            self.bandeau.show()
        else:
            self.bandeau.hide()
        # le bandeau décale le formulaire : le champ en cours de saisie reste visible
        focus = QApplication.focusWidget()
        if focus is not None and self.isVisible() and self.widget().isAncestorOf(focus):
            self.widget().layout().activate()
            self.ensureWidgetVisible(focus, 20, 30)

    def focaliser(self, nom="texte"):
        champ = self.champs.get(nom)
        if champ and champ.widget.isVisible():
            champ.widget.setFocus()
            if isinstance(champ.widget, QLineEdit):
                champ.widget.selectAll()


# =========================================================== page
class PageQuestions(QWidget):
    modifie = Signal()          # le document a changé (vérification à relancer)

    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.rapport = None
        self._erreurs = {}

        separateur = QSplitter(Qt.Horizontal)
        separateur.setChildrenCollapsible(False)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(separateur)

        # --- gauche ---
        gauche = QFrame()
        gauche.setObjectName("carte")
        gauche.setStyleSheet("#carte { border-radius: 0; border: none; }")
        gl = QVBoxLayout(gauche)
        gl.setContentsMargins(10, 12, 10, 8)
        gl.setSpacing(8)
        haut = QHBoxLayout()
        self.recherche = QLineEdit()
        self.recherche.setObjectName("recherche")
        self.recherche.setPlaceholderText("🔍\ufe0e  Rechercher (texte, variable, type)…")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        haut.addWidget(self.recherche, 1)
        self.bouton_ajouter = QToolButton()
        self.bouton_ajouter.setText("＋  Ajouter")
        self.bouton_ajouter.setObjectName("principalOutil")
        self.bouton_ajouter.setStyleSheet("QToolButton { font-weight: 600; }")
        self.bouton_ajouter.setPopupMode(QToolButton.InstantPopup)
        self.bouton_ajouter.setCursor(Qt.PointingHandCursor)
        self.bouton_ajouter.setMenu(self._menu_ajout())
        self.bouton_ajouter.setToolTip("Ajouter une ligne après la sélection (Ctrl+N)")
        haut.addWidget(self.bouton_ajouter)
        gl.addLayout(haut)

        self.liste = ListeQuestions()
        self.delegue = DelegueQuestion(self)
        self.liste.setItemDelegate(self.delegue)
        self.liste.currentRowChanged.connect(self._selection_changee)
        self.liste.deplace.connect(self._glisse)
        self.liste.setContextMenuPolicy(Qt.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._menu_contextuel)
        gl.addWidget(self.liste, 1)

        outils = QHBoxLayout()
        outils.setSpacing(2)
        self.b_dupliquer = bouton_plat("⧉", "Dupliquer (Ctrl+D)", self.dupliquer)
        self.b_monter = bouton_plat("↑", "Monter (Alt+↑)", lambda: self.deplacer(-1))
        self.b_descendre = bouton_plat("↓", "Descendre (Alt+↓)", lambda: self.deplacer(1))
        self.b_supprimer = bouton_plat("🗑\ufe0e", "Supprimer (Suppr)", self.supprimer)
        for b in (self.b_dupliquer, self.b_monter, self.b_descendre, self.b_supprimer):
            outils.addWidget(b)
        outils.addStretch(1)
        self.compteur = etiquette("", "aideChamp")
        outils.addWidget(self.compteur)
        gl.addLayout(outils)
        separateur.addWidget(gauche)

        # --- droite ---
        self.formulaire = FormulaireLigne()
        self.formulaire.champ_modifie.connect(self._champ_modifie)
        self.formulaire.fournisseur_completion = lambda: self.document.elements_completion()
        self.vide = EtatVide("☰", "Aucune ligne sélectionnée",
                             "Choisissez une ligne dans la liste, ou ajoutez-en une avec « ＋ Ajouter ».")
        self.droite = QWidget()
        dl = QVBoxLayout(self.droite)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addWidget(self.formulaire)
        dl.addWidget(self.vide)
        separateur.addWidget(self.droite)
        separateur.setSizes([430, 640])
        separateur.setStretchFactor(1, 1)

        # raccourcis propres à la liste
        for touches, action in (("Ctrl+D", self.dupliquer), ("Alt+Up", lambda: self.deplacer(-1)),
                                ("Alt+Down", lambda: self.deplacer(1)), ("Ctrl+N", self.ouvrir_menu_ajout),
                                ("Ctrl+F", self.recherche.setFocus)):
            raccourci(self, touches, action, Qt.WidgetWithChildrenShortcut)
        raccourci(self.liste, QKeySequence.Delete, self.supprimer, Qt.WidgetShortcut)
        self._maj_boutons()

    # ------------------------------------------------------------ accès
    @property
    def document(self):
        return self.fenetre.document

    @property
    def modele(self):
        return self.document.questions

    @property
    def couleurs(self):
        return self.fenetre.couleurs

    def selection(self):
        i = self.liste.currentRow()
        return i if 0 <= i < len(self.modele) else None

    # ------------------------------------------------------------ menus
    def _menu_ajout(self):
        menu = QMenu(self)
        for famille, _, types in FAMILLES_TYPES:
            menu.addSection(famille)
            for t in types:
                if t == "fin":
                    continue
                action = menu.addAction(f"{SYMBOLES_TYPES[t]}   {libelle_type(t)}")
                action.setToolTip(DESCRIPTIONS_COURTES.get(t, ""))
                action.triggered.connect(lambda _=False, t=t: self.ajouter(t))
        menu.setToolTipsVisible(True)
        return menu

    def ouvrir_menu_ajout(self):
        self.bouton_ajouter.showMenu()

    def _menu_contextuel(self, position):
        if self.selection() is None:
            self.bouton_ajouter.menu().exec(self.liste.mapToGlobal(position))
            return
        menu = QMenu(self)
        sous = menu.addMenu("＋  Ajouter après")
        for action in self.bouton_ajouter.menu().actions():
            sous.addAction(action)
        menu.addAction("⧉  Dupliquer", self.dupliquer)
        menu.addAction("↑  Monter", lambda: self.deplacer(-1))
        menu.addAction("↓  Descendre", lambda: self.deplacer(1))
        menu.addSeparator()
        menu.addAction("🗑\ufe0e  Supprimer", self.supprimer)
        menu.exec(self.liste.mapToGlobal(position))

    # ------------------------------------------------------------ affichage
    def rafraichir(self, selection=None):
        """Reconstruit la liste (après chargement, annulation, déplacement…)."""
        if selection is None:
            selection = self.selection()
        self.liste.blockSignals(True)
        self.liste.clear()
        profondeurs = self.modele.profondeurs()
        for i in range(len(self.modele)):
            item = QListWidgetItem()
            item.setData(ROLE_INFO, self._info(i, profondeurs[i]))
            self.liste.addItem(item)
        self.liste.blockSignals(False)
        self._filtrer()
        if selection is not None and len(self.modele):
            self.liste.setCurrentRow(min(selection, len(self.modele) - 1))
        else:
            self._selection_changee(self.selection() if self.selection() is not None else -1)
        self._maj_compteur()

    def _info(self, i, profondeur):
        ligne = self.modele.lignes[i]
        return {"type": ligne.get("type", ""), "texte": self.modele.texte_affiche(i),
                "variable": ligne.get("variable", ""), "profondeur": profondeur,
                "erreurs": bool(self._erreurs.get(i))}

    def _maj_item(self, i):
        item = self.liste.item(i)
        if item is not None:
            item.setData(ROLE_INFO, self._info(i, self.modele.profondeurs()[i]))

    def _maj_compteur(self):
        n = sum(1 for r in self.modele.lignes if r.get("type") not in ("section", "couverture", "sous_section",
                                                                      "roster", "fin"))
        visibles = sum(1 for i in range(self.liste.count()) if not self.liste.isRowHidden(i))
        texte = f"{n} question(s)"
        if self.recherche.text():
            texte = f"{visibles} résultat(s) sur {self.liste.count()}"
        self.compteur.setText(texte)

    def _filtrer(self, *_):
        recherche = self.recherche.text().strip()
        for i in range(self.liste.count()):
            self.liste.setRowHidden(i, not self.modele.correspond(i, recherche))
        self._maj_compteur()

    def marquer_erreurs(self, rapport):
        self.rapport = rapport
        self._erreurs = rapport.par_page("questions") if rapport else {}
        for i in range(self.liste.count()):
            info = dict(self.liste.item(i).data(ROLE_INFO) or {})
            if info.get("erreurs") != bool(self._erreurs.get(i)):
                info["erreurs"] = bool(self._erreurs.get(i))
                self.liste.item(i).setData(ROLE_INFO, info)
        i = self.selection()
        if i is not None:
            self._afficher_formulaire(i)

    def aller_a(self, i):
        if i is not None and 0 <= i < self.liste.count():
            self.recherche.clear()
            self.liste.setCurrentRow(i)
            self.liste.scrollToItem(self.liste.item(i), QAbstractItemView.PositionAtCenter)

    def _selection_changee(self, i):
        self._maj_boutons()
        if i is None or i < 0 or i >= len(self.modele):
            self.formulaire.hide()
            self.vide.show()
            return
        self.vide.hide()
        self.formulaire.show()
        self._afficher_formulaire(i)

    def _afficher_formulaire(self, i):
        self.formulaire.afficher(self.modele.lignes[i], self.modele.propositions(i, self.document.noms_annexes()),
                                 self._erreurs.get(i, []), self.couleurs)

    def _maj_boutons(self):
        i = self.selection()
        for b in (self.b_dupliquer, self.b_supprimer):
            b.setEnabled(i is not None)
        self.b_monter.setEnabled(bool(i))
        self.b_descendre.setEnabled(i is not None and i < len(self.modele) - 1)

    # ------------------------------------------------------------ édition
    def _champ_modifie(self, champ, valeur):
        i = self.selection()
        if i is None:
            return
        change = self.document.appliquer(lambda: self.modele.modifier(i, champ, valeur), ("questions", i, champ))
        if not change:
            return
        if champ == "type":
            self.rafraichir(i)          # l'imbrication peut changer
            self._afficher_formulaire(i)
        else:
            self._maj_item(i)
        self.modifie.emit()

    def ajouter(self, t):
        apres = self.selection()
        i = self.document.appliquer(lambda: self.modele.ajouter(t, apres))
        self.recherche.clear()
        self.rafraichir(i)
        self.formulaire.focaliser("expression" if t == "variable" else "texte")
        self.modifie.emit()

    def dupliquer(self):
        i = self.selection()
        if i is None:
            return
        self.rafraichir(self.document.appliquer(lambda: self.modele.dupliquer(i)))
        self.modifie.emit()
        self.fenetre.notifier("Ligne dupliquée.")

    def deplacer(self, delta):
        i = self.selection()
        if i is None:
            return
        j = self.document.appliquer(lambda: self.modele.deplacer(i, delta))
        if j is not None:
            self.rafraichir(j)
            self.modifie.emit()

    def _glisse(self, source, destination):
        j = self.document.appliquer(lambda: self.modele.deplacer_vers(source, destination))
        self.rafraichir(j)
        self.modifie.emit()

    def supprimer(self):
        i = self.selection()
        if i is None:
            return
        t = self.modele.lignes[i].get("type")
        suivante = self.document.appliquer(lambda: self.modele.supprimer(i))
        self.rafraichir(suivante)
        self.modifie.emit()
        message = "Ligne supprimée."
        if t in ("sous_section", "roster"):
            message = "Groupe supprimé : pensez à supprimer aussi sa ligne « fin »."
        self.fenetre.notifier(message + "  (Ctrl+Z pour annuler)")
