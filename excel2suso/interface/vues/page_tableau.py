"""Pages en tableau (façon tableur) : catégories, macros, tables, images, règles critiques, traductions."""

from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QKeySequence, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMenu, QStackedWidget, QStyledItemDelegate, QTableView, QVBoxLayout, QWidget)

from ..modeles.completion import COLONNES as COLONNES_COMPLETION
from ..modeles.outils import lire_presse_papiers
from ..modeles.tableaux import ErreurSaisie, ModeleCategories
from .completion import Completion
from .composants import (EtatVide, bouton, bouton_plat, confirmer, demander_texte, etiquette, raccourci)


class ModeleQtTableau(QAbstractTableModel):
    """Adapte un TableauEditable (modèle sans Qt) à QTableView ; chaque saisie passe par l'historique."""

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.erreurs = {}

    @property
    def tableau(self):
        return self.page.tableau

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else self.tableau.nb_lignes()

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.tableau.colonnes())

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        i, j = index.row(), index.column()
        if role in (Qt.DisplayRole, Qt.EditRole):
            return self.tableau.valeur(i, j)
        c = self.page.fenetre.couleurs
        if role == Qt.BackgroundRole:
            if i in self.erreurs:
                return QBrush(QColor(c["err_doux"]))
            if self.tableau.lecture_seule(j):
                return QBrush(QColor(c["surface2"]))
        if role == Qt.ForegroundRole and self.tableau.lecture_seule(j):
            return QBrush(QColor(c["texte2"]))
        if role == Qt.ToolTipRole and i in self.erreurs:
            return "\n".join(p.message_court for p in self.erreurs[i])
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            from ..i18n import tr
            return tr(self.tableau.libelle_colonne(section))
        return ("⚠ " if section in self.erreurs else "") + str(section + 1)

    def flags(self, index):
        base = Qt.ItemIsSelectable | Qt.ItemIsEnabled
        if index.isValid() and not self.tableau.lecture_seule(index.column()):
            base |= Qt.ItemIsEditable
        return base

    def setData(self, index, valeur, role=Qt.EditRole):
        if role != Qt.EditRole or not index.isValid():
            return False
        i, j = index.row(), index.column()
        change = self.page.document.appliquer(lambda: self.tableau.modifier(i, j, str(valeur)),
                                              (self.page.page, i, j))
        if change:
            self.dataChanged.emit(index, index)
            self.page.modifie.emit()
        return True

    def recharger(self):
        self.beginResetModel()
        self.endResetModel()


class DelegueSaisie(QStyledItemDelegate):
    """Éditeur des cellules, avec la liste des noms existants dans les colonnes d'expressions et de messages."""

    def __init__(self, page):
        super().__init__(page.vue)
        self.page = page

    def createEditor(self, parent, option, index):
        editeur = super().createEditor(parent, option, index)
        mode = self.page.mode_completion(index.column())
        if mode and isinstance(editeur, QLineEdit):
            Completion(editeur, mode, self.page.document.elements_completion, installer=False)
        return editeur

    def setEditorData(self, editeur, index):
        super().setEditorData(editeur, index)
        completion = editeur.findChild(Completion)
        if completion is not None:
            completion.installer()      # après le filtre du délégué : ↑ ↓ Entrée Tab Échap vont d'abord à la liste


class PageTableau(QWidget):
    """Base : barre d'outils, tableau, collage depuis Excel, mise en évidence des erreurs."""
    modifie = Signal()
    AIDE = ""
    VIDE = ("▦", "Aucune ligne", "Ajoutez une ligne ou collez des cellules copiées depuis Excel (Ctrl+V).")
    VIDE_BOUTON, VIDE_ACTION = "＋  Ajouter une ligne", "ajouter_ligne"

    def __init__(self, fenetre, page):
        super().__init__()
        self.fenetre, self.page = fenetre, page
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 16, 22, 16)
        lay.setSpacing(10)
        if self.AIDE:
            lay.addWidget(etiquette(self.AIDE, "aide", True))

        self.barre = QHBoxLayout()
        self.barre.setSpacing(6)
        self.barre.addWidget(bouton("＋  Ligne", rappel=self.ajouter_ligne, info="Ajouter une ligne après la sélection"))
        self.barre.addWidget(bouton("📋\ufe0e  Coller depuis Excel", rappel=self.coller,
                                    info="Colle les cellules copiées dans Excel à partir de la cellule sélectionnée (Ctrl+V)"))
        self._outils_specifiques(self.barre)
        self.barre.addStretch(1)
        self.b_monter = bouton_plat("↑", "Monter la ligne", lambda: self.deplacer(-1))
        self.b_descendre = bouton_plat("↓", "Descendre la ligne", lambda: self.deplacer(1))
        self.b_supprimer = bouton_plat("🗑\ufe0e", "Supprimer les lignes sélectionnées", self.supprimer_lignes)
        for b in (self.b_monter, self.b_descendre, self.b_supprimer):
            self.barre.addWidget(b)
        lay.addLayout(self.barre)

        self.bandeau = etiquette("", None, True)
        self.bandeau.setTextFormat(Qt.RichText)
        self.bandeau.hide()
        lay.addWidget(self.bandeau)

        self.pile = QStackedWidget()
        self.vue = QTableView()
        self.modele_qt = ModeleQtTableau(self)
        self.vue.setModel(self.modele_qt)
        self.vue.setAlternatingRowColors(True)
        self.vue.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.vue.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                                 QAbstractItemView.AnyKeyPressed)
        self.vue.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.vue.horizontalHeader().setStretchLastSection(True)
        self.vue.verticalHeader().setDefaultSectionSize(30)
        self.vue.selectionModel().currentChanged.connect(lambda *_: self._selection_changee())
        if COLONNES_COMPLETION.get(page):
            self.vue.setItemDelegate(DelegueSaisie(self))
        raccourci(self.vue, QKeySequence.Paste, self.coller, Qt.WidgetShortcut)
        raccourci(self.vue, QKeySequence.Copy, self.copier, Qt.WidgetShortcut)
        raccourci(self.vue, QKeySequence.Delete, self.effacer_cellules, Qt.WidgetShortcut)
        raccourci(self.vue, "Ctrl+Return", self.ajouter_ligne, Qt.WidgetShortcut)
        self.vide = EtatVide(*self.VIDE, bouton_texte=self.VIDE_BOUTON, rappel=getattr(self, self.VIDE_ACTION))
        self.pile.addWidget(self.vue)
        self.pile.addWidget(self.vide)
        self._construire_corps(lay)

    # --- points d'extension ---
    def _outils_specifiques(self, barre):
        pass

    def mode_completion(self, j):
        """« expression », « texte » ou None : autocomplétion des noms dans la colonne j."""
        colonnes = self.tableau.colonnes()
        return COLONNES_COMPLETION.get(self.page, {}).get(colonnes[j]) if 0 <= j < len(colonnes) else None

    def _construire_corps(self, lay):
        lay.addWidget(self.pile, 1)

    def _selection_changee(self):
        pass

    # --- accès ---
    @property
    def document(self):
        return self.fenetre.document

    @property
    def tableau(self):
        return self.document.modele(self.page)

    def ligne_courante(self):
        index = self.vue.currentIndex()
        return index.row() if index.isValid() else None

    # --- affichage ---
    def rafraichir(self, ligne=None, colonne=None):
        ancien = self.vue.currentIndex()
        self.modele_qt.recharger()
        avec_contenu = self.tableau.nb_lignes() > 0 or self._toujours_tableau()
        self.pile.setCurrentWidget(self.vue if avec_contenu else self.vide)
        ligne = ancien.row() if ligne is None and ancien.isValid() else ligne
        colonne = ancien.column() if colonne is None and ancien.isValid() else (colonne or 0)
        if ligne is not None and self.tableau.nb_lignes():
            ligne = max(0, min(ligne, self.tableau.nb_lignes() - 1))
            self.vue.setCurrentIndex(self.modele_qt.index(ligne, min(colonne, max(len(self.tableau.colonnes()) - 1, 0))))
        self._ajuster_colonnes()
        self._selection_changee()

    def _toujours_tableau(self):
        return False

    def _ajuster_colonnes(self):
        n = len(self.tableau.colonnes())
        for j in range(max(n - 1, 0)):
            self.vue.setColumnWidth(j, 120 if n > 4 else 180)

    def marquer_erreurs(self, rapport):
        erreurs = rapport.par_page(self.page) if rapport else {}
        generales = [p for p in (rapport.problemes if rapport else [])
                     if p.page == self.page and p.index is None and self._concerne(p)]
        self.modele_qt.erreurs = erreurs
        self.modele_qt.recharger()
        tous = generales + [p for liste in erreurs.values() for p in liste]
        if tous:
            c = self.fenetre.couleurs
            self.bandeau.setStyleSheet(f"background: {c['err_doux']}; color: {c['err']}; border-radius: 8px; padding: 8px 12px;")
            self.bandeau.setText("<br>".join("• " + p.message.replace("<", "&lt;") for p in tous[:6]) +
                                 (f"<br>… et {len(tous) - 6} autre(s)" if len(tous) > 6 else ""))
            self.bandeau.show()
        else:
            self.bandeau.hide()

    def _concerne(self, probleme):
        return True

    def aller_a(self, i):
        if i is not None and 0 <= i < self.tableau.nb_lignes():
            self.vue.setCurrentIndex(self.modele_qt.index(i, 0))
            self.vue.scrollTo(self.modele_qt.index(i, 0), QAbstractItemView.PositionAtCenter)
            self.vue.setFocus()

    # --- actions ---
    def _appliquer(self, fonction, ligne=None, colonne=None, message=None):
        try:
            resultat = self.document.appliquer(fonction)
        except ErreurSaisie as e:
            self.fenetre.notifier(str(e), erreur=True)
            return None
        self.rafraichir(ligne if ligne is not None else (resultat if isinstance(resultat, int) else None), colonne)
        self.modifie.emit()
        if message:
            self.fenetre.notifier(message)
        return resultat

    def ajouter_ligne(self):
        apres = self.ligne_courante()
        i = self._appliquer(lambda: self.tableau.ajouter_ligne(apres))
        if i is not None:
            self.pile.setCurrentWidget(self.vue)
            self.vue.setCurrentIndex(self.modele_qt.index(i, 0))
            self.vue.edit(self.vue.currentIndex())

    def lignes_selectionnees(self):
        return sorted({index.row() for index in self.vue.selectionModel().selectedIndexes()} or
                      ({self.ligne_courante()} - {None}))

    def supprimer_lignes(self):
        lignes = self.lignes_selectionnees()
        if not lignes:
            return
        self._appliquer(lambda: self.tableau.supprimer_lignes(lignes), ligne=lignes[0],
                        message=f"{len(lignes)} ligne(s) supprimée(s).  (Ctrl+Z pour annuler)")

    def deplacer(self, delta):
        i = self.ligne_courante()
        if i is not None:
            self._appliquer(lambda: self.tableau.deplacer(i, delta))

    def effacer_cellules(self):
        indices = [ix for ix in self.vue.selectionModel().selectedIndexes() if not self.tableau.lecture_seule(ix.column())]
        if indices:
            self._appliquer(lambda: [self.tableau.modifier(ix.row(), ix.column(), "") for ix in indices] and None)

    def copier(self):
        indices = self.vue.selectionModel().selectedIndexes()
        if not indices:
            return
        lignes = sorted({ix.row() for ix in indices})
        colonnes = sorted({ix.column() for ix in indices})
        texte = "\n".join("\t".join(self.tableau.valeur(i, j) for j in colonnes) for i in lignes)
        QGuiApplication.clipboard().setText(texte)
        self.fenetre.notifier(f"{len(lignes)} ligne(s) copiée(s).")

    def coller(self):
        lignes = lire_presse_papiers(QGuiApplication.clipboard().text())
        if not lignes:
            self.fenetre.notifier("Le presse-papiers est vide : copiez d'abord des cellules dans Excel.", erreur=True)
            return
        index = self.vue.currentIndex()
        i, j = (index.row(), index.column()) if index.isValid() else (None, 0)
        n = self._appliquer(lambda: self._coller(lignes, i, j), ligne=i, colonne=j)
        if n:
            self.fenetre.notifier(f"{n} ligne(s) collée(s).")

    def _coller(self, lignes, i, j):
        return self.tableau.coller(lignes, i, j)


# ------------------------------------------------------------------ pages
class PageCategories(PageTableau):
    AIDE = ("Listes de réponses réutilisables. Chaque ligne : nom de la liste, valeur, libellé, et pour une cascade "
            "la valeur parente. Indiquez le nom de la liste dans la colonne « Liste de catégories » des questions.")
    VIDE = ("≡", "Aucune liste de catégories", "Collez « valeur, libellé » depuis Excel : le nom de la liste "
            "vous sera demandé.")

    def _coller(self, lignes, i, j):
        if j == 0 and ModeleCategories.besoin_d_un_nom(lignes):
            nom = demander_texte(self, "Nom de la liste", "Ces lignes n'ont pas de nom de liste.\n"
                                 "Nom de la liste de catégories :")
            if not nom:
                return 0
            return self.tableau.coller_categories(lignes, nom)
        return self.tableau.coller(lignes, i, j)


class PageMacros(PageTableau):
    AIDE = ("Macros : un nom et une expression C#. Utilisez-les dans les conditions et validations avec $nom.")
    VIDE = ("$", "Aucune macro", "Une macro évite de répéter une même expression dans plusieurs conditions.")


class PageRegles(PageTableau):
    AIDE = ("Règles critiques : vérifiées sur l'entretien entier. Si l'expression est vraie, le message s'affiche "
            "et l'envoi peut être bloqué selon le réglage de l'enquête.")
    VIDE = ("⛔\ufe0e", "Aucune règle critique", "Ajoutez une règle : nom, message et expression C#.")


class PageImages(PageTableau):
    AIDE = ("Images utilisables dans les textes statiques et les catégories. Le chemin peut être relatif au "
            "dossier du classeur.")
    VIDE = ("🖼\ufe0e", "Aucune image", "Ajoutez des images depuis votre ordinateur (PNG, JPG, GIF…).")
    VIDE_BOUTON, VIDE_ACTION = "🖼\ufe0e  Ajouter des images…", "ajouter_images"

    def _outils_specifiques(self, barre):
        barre.addWidget(bouton("🖼\ufe0e  Ajouter des images…", rappel=self.ajouter_images))
        self.b_changer = bouton("Changer le fichier…", rappel=self.changer_fichier)
        barre.addWidget(self.b_changer)

    def _construire_corps(self, lay):
        rangee = QHBoxLayout()
        rangee.addWidget(self.pile, 1)
        self.apercu = QLabel("Aperçu")
        self.apercu.setObjectName("carte")
        self.apercu.setAlignment(Qt.AlignCenter)
        self.apercu.setFixedWidth(240)
        self.apercu.setMinimumHeight(200)
        rangee.addWidget(self.apercu)
        lay.addLayout(rangee, 1)

    def _selection_changee(self):
        i = self.ligne_courante()
        self.b_changer.setEnabled(i is not None)
        chemin = self.tableau.chemin_absolu(i, self.document.dossier) if i is not None else ""
        image = QPixmap(chemin) if chemin and Path(chemin).exists() else QPixmap()
        if image.isNull():
            self.apercu.setPixmap(QPixmap())
            self.apercu.setText("Fichier introuvable" if chemin else "Aperçu")
        else:
            self.apercu.setPixmap(image.scaled(220, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _choisir(self, plusieurs):
        filtre = "Images (*.png *.jpg *.jpeg *.gif *.bmp *.svg)"
        dossier = self.document.dossier or str(Path.home())
        if plusieurs:
            return QFileDialog.getOpenFileNames(self, "Ajouter des images", dossier, filtre)[0]
        chemin = QFileDialog.getOpenFileName(self, "Choisir l'image", dossier, filtre)[0]
        return [chemin] if chemin else []

    def ajouter_images(self):
        fichiers = self._choisir(True)
        if fichiers:
            self._appliquer(lambda: [self.tableau.ajouter_fichier(f, self.document.chemin) for f in fichiers][-1],
                            message=f"{len(fichiers)} image(s) ajoutée(s).")

    def changer_fichier(self):
        i = self.ligne_courante()
        fichiers = self._choisir(False) if i is not None else []
        if fichiers:
            self._appliquer(lambda: self.tableau.ajouter_fichier(fichiers[0], self.document.chemin, ligne=i))


class PageTables(PageTableau):
    AIDE = ("Tables de correspondance (lookup tables), utilisables dans les expressions. La première colonne "
            "« rowcode » contient l'identifiant numérique de chaque ligne.")
    VIDE = ("⊞", "Aucune table", "Créez une table, ou collez un tableau copié depuis Excel avec sa ligne "
            "d'en-têtes (rowcode…).")
    VIDE_BOUTON, VIDE_ACTION = "＋  Nouvelle table…", "nouvelle"

    def _outils_specifiques(self, barre):
        self.choix = QComboBox()
        self.choix.setAccessibleName("Table affichée")
        self.choix.setMinimumWidth(160)
        self.choix.currentTextChanged.connect(self._table_choisie)
        barre.insertWidget(0, etiquette("Table :"))
        barre.insertWidget(1, self.choix)
        menu_bouton = bouton("Gérer ▾")
        menu = QMenu(menu_bouton)
        menu.addAction("Nouvelle table…", self.nouvelle)
        menu.addAction("Renommer…", self.renommer)
        menu.addSeparator()
        menu.addAction("Ajouter une colonne…", self.ajouter_colonne)
        menu.addAction("Supprimer une colonne…", self.supprimer_colonne)
        menu.addSeparator()
        menu.addAction("Supprimer la table", self.supprimer_table)
        menu_bouton.setMenu(menu)
        barre.insertWidget(2, menu_bouton)

    def rafraichir(self, ligne=None, colonne=None):
        self.choix.blockSignals(True)
        self.choix.clear()
        self.choix.addItems(self.tableau.noms())
        if self.tableau.courante:
            self.choix.setCurrentText(self.tableau.courante)
        self.choix.blockSignals(False)
        super().rafraichir(ligne, colonne)

    def _toujours_tableau(self):
        return bool(self.tableau.courante)

    def _table_choisie(self, nom):
        if nom and nom in self.tableau.tables:
            self.tableau.courante = nom
            self.rafraichir(0, 0)
            self.marquer_erreurs(self.fenetre.rapport)

    def _concerne(self, probleme):
        return probleme.table in (None, self.tableau.courante)

    def ajouter_ligne(self):
        if not self.tableau.courante:
            self.nouvelle()
            if not self.tableau.courante:
                return
        super().ajouter_ligne()

    def nouvelle(self):
        nom = demander_texte(self, "Nouvelle table", "Nom de la table (lettres, chiffres, _) :")
        if nom:
            self._appliquer(lambda: self.tableau.nouvelle(nom), ligne=0, message=f"Table « {nom} » créée.")

    def renommer(self):
        if not self.tableau.courante:
            return
        nom = demander_texte(self, "Renommer la table", "Nouveau nom :", self.tableau.courante)
        if nom:
            self._appliquer(lambda: self.tableau.renommer(nom))

    def supprimer_table(self):
        nom = self.tableau.courante
        if nom and confirmer(self, "Supprimer la table", f"Supprimer la table « {nom} » et son contenu ?",
                             "Supprimer", danger=True):
            self._appliquer(self.tableau.supprimer, message=f"Table « {nom} » supprimée.  (Ctrl+Z pour annuler)")

    def ajouter_colonne(self):
        nom = demander_texte(self, "Nouvelle colonne", "Nom de la colonne :")
        if nom:
            self._appliquer(lambda: self.tableau.ajouter_colonne(nom))

    def supprimer_colonne(self):
        index = self.vue.currentIndex()
        colonnes = self.tableau.colonnes()
        proposee = colonnes[index.column()] if index.isValid() and index.column() > 0 else ""
        nom = demander_texte(self, "Supprimer une colonne", "Nom de la colonne à supprimer :", proposee)
        if nom:
            self._appliquer(lambda: self.tableau.supprimer_colonne(nom))

    def _coller(self, lignes, i, j):
        nom = None
        if lignes and lignes[0] and lignes[0][0].strip().lower() == "rowcode":
            if not self.tableau.courante:
                nom = demander_texte(self, "Nouvelle table", "Nom de la table collée :")
                if not nom:
                    return 0
            elif not confirmer(self, "Remplacer la table", f"Remplacer tout le contenu de « {self.tableau.courante} » "
                               "par le tableau collé ?", "Remplacer"):
                return 0
            return self.tableau.coller_table(lignes, nom)
        if not self.tableau.courante:
            raise ErreurSaisie("Créez d'abord une table, ou copiez aussi la ligne d'en-têtes (rowcode…).")
        return self.tableau.coller(lignes, i, j)


class PageTraductions(PageTableau):
    AIDE = ("Une colonne par langue. « Préremplir » ajoute une ligne pour chaque texte traduisible du "
            "questionnaire (questions, modalités, catégories, messages…) ; « Traduire » remplit chaque ligne par "
            "traduction automatique, sans connexion. Laissez vide ce qui ne change pas.")
    VIDE = ("🌐\ufe0e", "Aucune traduction", "Ajoutez une langue, puis cliquez sur « Préremplir ».")
    VIDE_BOUTON, VIDE_ACTION = "🌐\ufe0e  Ajouter une langue…", "ajouter_langue"

    def _outils_specifiques(self, barre):
        barre.addWidget(bouton("🌐\ufe0e  Ajouter une langue…", rappel=self.ajouter_langue))
        barre.addWidget(bouton("⚙  Langues…", rappel=self.gestionnaire,
                               info="Gestionnaire de langues : langues du questionnaire et modules de traduction"))
        barre.addWidget(bouton("✨\ufe0e  Préremplir", rappel=self.preremplir,
                               info="Ajoute les textes traduisibles du questionnaire"))
        barre.addWidget(bouton("🌍\ufe0e  Traduire", principal=True, rappel=self.traduire,
                               info="Traduction automatique de chaque ligne, sans connexion"))

    def _toujours_tableau(self):
        return bool(self.tableau.langues)

    def gestionnaire(self):
        from .traduction import GestionnaireLangues
        GestionnaireLangues(self).exec()
        self.rafraichir()

    def _langue_source(self):
        from excel2suso.moteur.traduction import code_langue
        return code_langue((self.document.parametres or {}).get("langue_par_defaut", "")) or "fr"

    def ajouter_langue(self):
        from .traduction import DialogueLangue
        dialogue = DialogueLangue(self, self._langue_source(), self.tableau.langues)
        nom = dialogue.langue() if dialogue.exec() else None
        if nom:
            self._appliquer(lambda: self.tableau.ajouter_langue(nom), message=f"Langue « {nom} » ajoutée.")

    def supprimer_langue(self):
        if not self.tableau.langues:
            return
        nom = demander_texte(self, "Supprimer une langue", "Langue à supprimer :", self.tableau.langues[-1])
        if nom and confirmer(self, "Supprimer une langue", f"Supprimer la langue « {nom} » et ses traductions ?",
                             "Supprimer", danger=True):
            self._appliquer(lambda: self.tableau.supprimer_langue(nom))

    def preremplir(self):
        if not self.tableau.langues:
            self.ajouter_langue()
            if not self.tableau.langues:
                return
        from excel2suso.moteur.traductions import Traductions

        def preremplir():
            # sections, sous-sections et textes statiques sans variable : on leur en donne une (clé de traduction)
            self._cles_ajoutees = Traductions.nommer_pour_traduction(self.document.questions.lignes)
            return self.tableau.preremplir(self.document.projet())
        try:
            n = self.document.appliquer(preremplir)
        except Exception as e:  # noqa: BLE001 - le questionnaire doit d'abord être valide
            self.fenetre.notifier("Corrigez d'abord les erreurs du questionnaire : " + str(e).split("\n")[0], erreur=True)
            return False
        self.rafraichir(0, 3)
        self.modifie.emit()
        if self._cles_ajoutees:
            self.fenetre.pages["questions"].rafraichir() if hasattr(self.fenetre.pages["questions"], "rafraichir") else None
        cles = (f" {self._cles_ajoutees} section(s), sous-section(s) ou texte(s) statique(s) ont reçu une variable "
                "pour être traduits." if self._cles_ajoutees else "")
        self.fenetre.notifier((f"{n} texte(s) ajouté(s) à traduire." if n else "Tous les textes sont déjà présents.")
                              + cles, duree=7000 if cles else 4000)
        return True

    # --- traduction automatique hors ligne ---
    def traduire(self):
        from .traduction import DialogueAvancement, DialogueTraduction, FilTraduction
        if not self.tableau.langues:
            self.ajouter_langue()
            if not self.tableau.langues:
                return
        if len(self.tableau.lignes) <= 1 and not self.preremplir():     # rien à traduire : préremplir d'abord
            return
        dialogue = DialogueTraduction(self, list(self.tableau.langues), self._langue_source())
        if not dialogue.exec():
            return
        source, cibles, ecraser = dialogue.choix()
        if not cibles:
            self.fenetre.notifier("Aucune langue prête : installez le pack de langues correspondant.", erreur=True)
            return
        self.fenetre.stat("traduction_auto")
        self._fil_trad = FilTraduction(self.tableau.lignes, source, cibles, ecraser)
        self._avancement = DialogueAvancement(self, self._fil_trad)
        self._fil_trad.fini.connect(self._traduction_finie)
        self._fil_trad.echec.connect(self._traduction_echouee)
        self.fenetre.activite_debut("Traduction en cours…")
        self._fil_trad.start()
        self._avancement.show()

    def _fin_fil_trad(self):
        self._fil_trad.wait()
        self._avancement.hide()
        self._avancement.deleteLater()

    def _traduction_echouee(self, message):
        self._fin_fil_trad()
        self.fenetre.activite_fin(False, "Traduction impossible", message)
        from .composants import erreur
        erreur(self, "Traduction impossible", message)

    def _traduction_finie(self, lignes, bilans):
        self._fin_fil_trad()
        def appliquer():
            self.tableau.lignes = lignes
        self.document.appliquer(appliquer)                     # une seule étape : Ctrl+Z annule tout
        self.rafraichir(0, 3)
        self.modifie.emit()
        total = sum(b.traduites for b in bilans.values())
        a_verifier = sorted({i for b in bilans.values() for i, _ in b.a_verifier})
        resume = ", ".join(f"{c} : {b.traduites}" for c, b in bilans.items())
        message = (f"{total} ligne(s) traduite(s) ({resume}). Relisez-les avant l'envoi."
                   + (f" À vérifier en priorité : ligne(s) {', '.join(str(i + 1) for i in a_verifier[:12])}"
                      + ("…" if len(a_verifier) > 12 else "") + " (variables ou balises replacées)."
                      if a_verifier else ""))
        self.fenetre.activite_fin(True, "Traduction terminée", message)
        self.fenetre.notifier(message, duree=9000)
        if a_verifier:
            self.aller_a(a_verifier[0])


PAGES_TABLEAU = {"categories": PageCategories, "macros": PageMacros, "tables": PageTables,
                 "images": PageImages, "regles": PageRegles, "traductions": PageTraductions}
