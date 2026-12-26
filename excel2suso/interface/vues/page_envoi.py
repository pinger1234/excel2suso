"""Page « Envoyer » : connexion, destination (trois modes), aperçu, envoi en arrière-plan avec progression."""

import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QHBoxLayout, QLineEdit, QPlainTextEdit, QProgressBar,
                               QScrollArea, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from excel2suso.moteur.constantes import DESIGNER_URL

from ..modeles.champs import SYMBOLES_TYPES
from ..modeles.envoi import ProcessusEnvoi, compiler_seul, tester_connexion
from ..modeles.outils import extraire_id_questionnaire, suggerer_variable
from .composants import Carte, CarteCliquable, CaseMemoire, Puce, bouton, bouton_plat, confirmer, etiquette

MODES = [
    ("nouveau", "✚", "Nouveau questionnaire", "Crée un questionnaire dans votre compte."),
    ("remplacer", "⟳", "Mettre à jour", "Remplace tout le contenu d'un questionnaire existant. Les scénarios "
                                         "de test sont conservés ; les identifiants restent les mêmes."),
    ("ajouter", "⤓", "Ajouter à la fin", "Ajoute les sections à un questionnaire existant ; les annexes de même "
                                          "nom sont mises à jour."),
]


class FilEnvoi(QThread):
    """Exécute ProcessusEnvoi hors du fil de l'interface ; les messages arrivent par le signal message."""
    message = Signal(tuple)

    def __init__(self, url, login, mdp, cible, projet_valide):
        super().__init__()
        self.arret = threading.Event()
        self.processus = ProcessusEnvoi(url, login, mdp, cible, projet_valide,
                                        lambda *m: self.message.emit(tuple(m)), self.arret.is_set)

    def run(self):
        self.processus.executer()


class FilTest(QThread):
    resultat = Signal(bool, str)

    def __init__(self, url, login, mdp):
        super().__init__()
        self.args = (url, login, mdp)

    def run(self):
        self.resultat.emit(*tester_connexion(*self.args))


class FilCompilation(QThread):
    resultat = Signal(object)
    echec = Signal(str)

    def __init__(self, url, login, mdp, qid, projet_valide):
        super().__init__()
        self.args = (url, login, mdp, qid, projet_valide)

    def run(self):
        try:
            self.resultat.emit(compiler_seul(*self.args))
        except Exception as e:  # noqa: BLE001
            self.echec.emit(str(e))


class PageEnvoi(QScrollArea):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.fil = None
        self.fil_test = None
        self.fil_compilation = None
        self.lien = None
        self.mode = "nouveau"
        self._dernier_etat = None
        self._variable_auto = True
        self.setWidgetResizable(True)
        contenu = QWidget()
        self.setWidget(contenu)
        externe = QHBoxLayout(contenu)
        col = QVBoxLayout()
        col.setSpacing(14)
        externe.addStretch(1)
        externe.addLayout(col, 10)
        externe.addStretch(1)
        col.addSpacing(10)
        reglages = fenetre.reglages

        # ---------------------------------------------------- 1. connexion
        carte = Carte()
        carte.corps.addLayout(self._titre_etape(1, "Connexion au Designer"))
        formulaire = QFormLayout()
        formulaire.setHorizontalSpacing(14)
        self.url = QLineEdit(reglages.get("designer", DESIGNER_URL))
        self.login = QLineEdit(reglages.get("login", ""))
        self.login.setPlaceholderText("Nom d'utilisateur ou e-mail")
        self.mdp = QLineEdit()
        self.mdp.setEchoMode(QLineEdit.Password)
        self.mdp.setPlaceholderText("Jamais enregistré")
        formulaire.addRow("Adresse", self.url)
        formulaire.addRow("Identifiant", self.login)
        formulaire.addRow("Mot de passe", self.mdp)
        carte.corps.addLayout(formulaire)
        self.memoriser = CaseMemoire(reglages, self.url, self.login, self.mdp)
        carte.corps.addWidget(self.memoriser)
        ligne = QHBoxLayout()
        self.b_tester = bouton("Tester la connexion", rappel=self.tester)
        ligne.addWidget(self.b_tester)
        self.puce_connexion = Puce()
        self.puce_connexion.hide()
        ligne.addWidget(self.puce_connexion)
        ligne.addStretch(1)
        carte.corps.addLayout(ligne)
        col.addWidget(carte)

        # ---------------------------------------------------- 2. destination
        carte = Carte()
        carte.corps.addLayout(self._titre_etape(2, "Destination"))
        modes = QHBoxLayout()
        modes.setSpacing(10)
        self.cartes_modes = {}
        for cle, symbole, titre, texte in MODES:
            c = CarteCliquable(symbole, titre, texte, "carteMode")
            c.clique.connect(lambda cle=cle: self.choisir_mode(cle))
            self.cartes_modes[cle] = c
            modes.addWidget(c, 1)
        carte.corps.addLayout(modes)

        self.zone_nouveau = QWidget()
        fn = QFormLayout(self.zone_nouveau)
        fn.setContentsMargins(0, 8, 0, 0)
        self.titre_q = QLineEdit()
        self.titre_q.setPlaceholderText("Ex. : Enquête ménages 2027")
        self.titre_q.textEdited.connect(self._titre_modifie)
        self.variable_q = QLineEdit()
        self.variable_q.setPlaceholderText("proposée à partir du titre")
        self.variable_q.textEdited.connect(lambda _: setattr(self, "_variable_auto", False))
        self.public = QCheckBox("Rendre le questionnaire public")
        fn.addRow("Titre", self.titre_q)
        fn.addRow("Variable", self.variable_q)
        fn.addRow("", self.public)
        carte.corps.addWidget(self.zone_nouveau)

        self.zone_existant = QWidget()
        fe = QFormLayout(self.zone_existant)
        fe.setContentsMargins(0, 8, 0, 0)
        self.qid = QLineEdit()
        self.qid.setPlaceholderText("Collez le lien du questionnaire (…/q/details/…) ou son identifiant")
        self.qid.textChanged.connect(self._maj_etat)
        self.puce_qid = Puce()
        ligne_qid = QHBoxLayout()
        ligne_qid.addWidget(self.qid, 1)
        ligne_qid.addWidget(bouton("Choisir…", rappel=self.choisir_questionnaire,
                                   info="Liste de vos questionnaires du Designer, avec recherche"))
        ligne_qid.addWidget(self.puce_qid)
        fe.addRow("Questionnaire", ligne_qid)
        carte.corps.addWidget(self.zone_existant)
        col.addWidget(carte)

        # ---------------------------------------------------- 3. contenu
        carte = Carte()
        carte.corps.addLayout(self._titre_etape(3, "Contenu envoyé"))
        ligne = QHBoxLayout()
        self.puce_contenu = Puce()
        ligne.addWidget(self.puce_contenu)
        ligne.addStretch(1)
        self.b_problemes = bouton("Voir les problèmes", rappel=fenetre.montrer_problemes)
        ligne.addWidget(self.b_problemes)
        carte.corps.addLayout(ligne)
        self.resume = etiquette("", "aide", True)
        carte.corps.addWidget(self.resume)
        self.arbre = QTreeWidget()
        self.arbre.setHeaderLabels(["Élément", "Variable"])
        self.arbre.setColumnWidth(0, 420)
        self.arbre.setMinimumHeight(180)
        self.arbre.setAlternatingRowColors(True)
        carte.corps.addWidget(self.arbre)
        col.addWidget(carte)

        # ---------------------------------------------------- 4. envoi
        carte = Carte()
        carte.corps.addLayout(self._titre_etape(4, "Envoi"))
        ligne = QHBoxLayout()
        self.b_envoyer = bouton("🚀\ufe0e  Envoyer vers le Designer", principal=True, rappel=self.envoyer)
        self.b_envoyer.setMinimumHeight(40)
        self.b_annuler = bouton("Arrêter", nom="danger", rappel=self.annuler)
        self.b_annuler.hide()
        self.b_ouvrir = bouton("↗  Ouvrir dans le Designer", rappel=self.ouvrir_lien)
        self.b_ouvrir.hide()
        self.b_compiler = bouton("⚙  Compiler", rappel=self.compiler,
                                 info="Demande au Designer de compiler le questionnaire (comme le bouton COMPILE) "
                                      "et affiche les erreurs sur les lignes du classeur")
        ligne.addWidget(self.b_envoyer)
        ligne.addWidget(self.b_annuler)
        ligne.addWidget(self.b_compiler)
        ligne.addWidget(self.b_ouvrir)
        ligne.addStretch(1)
        carte.corps.addLayout(ligne)
        self.progression = QProgressBar()
        self.progression.setTextVisible(False)
        self.progression.setFixedHeight(10)
        self.progression.hide()
        carte.corps.addWidget(self.progression)
        self.etat_envoi = etiquette("", "aide", True)
        carte.corps.addWidget(self.etat_envoi)
        self.puce_compilation = Puce()
        self.puce_compilation.hide()
        self.puce_compilation.clique.connect(fenetre.montrer_problemes)
        carte.corps.addWidget(self.puce_compilation)
        self.journal = QPlainTextEdit()
        self.journal.setObjectName("journal")
        self.journal.setReadOnly(True)
        self.journal.setMinimumHeight(150)
        self.journal.hide()
        carte.corps.addWidget(self.journal)
        autres = QHBoxLayout()
        autres.addWidget(etiquette("Aussi :", "aide"))
        autres.addWidget(bouton_plat("Envoyer vers KoboToolbox…", rappel=fenetre.envoyer_kobo,
                                     info="Convertit le questionnaire en XLSForm, l'envoie sur votre compte "
                                          "KoboToolbox et le déploie"))
        autres.addWidget(bouton_plat("Exporter en XLSForm…", rappel=fenetre.exporter_xlsform,
                                     info="Enregistre un formulaire XLSForm (KoboToolbox, ODK, SurveyCTO…)"))
        autres.addStretch(1)
        carte.corps.addLayout(autres)
        col.addWidget(carte)
        col.addStretch(1)

        for champ in (self.url, self.login, self.mdp, self.titre_q, self.variable_q):
            champ.textChanged.connect(self._maj_etat)
        self.mdp.returnPressed.connect(self.envoyer)
        self._classeur = None
        self._homonymes = None
        self.choisir_mode("nouveau")

    @staticmethod
    def _titre_etape(numero, titre):
        lay = QHBoxLayout()
        lay.setSpacing(10)
        num = etiquette(str(numero), "etapeNum")
        num.setFixedSize(26, 26)
        num.setAlignment(Qt.AlignCenter)
        lay.addWidget(num)
        lay.addWidget(etiquette(titre, "titreCarte"))
        lay.addStretch(1)
        return lay

    # ------------------------------------------------------------ état
    def choisir_mode(self, mode):
        self.mode = mode
        for cle, carte in self.cartes_modes.items():
            carte.definir_actif(cle == mode)
        self.zone_nouveau.setVisible(mode == "nouveau")
        self.zone_existant.setVisible(mode != "nouveau")
        self._maj_etat()

    def _titre_modifie(self, texte):
        if self._variable_auto:
            self.variable_q.setText(suggerer_variable(texte) if texte.strip() else "")

    def _qid(self):
        return extraire_id_questionnaire(self.qid.text())

    def _manque(self):
        """Ce qui empêche l'envoi, ou None."""
        rapport = self.fenetre.rapport
        if rapport is None or not rapport.ok:
            return "Le questionnaire contient des problèmes à corriger."
        if not self.url.text().strip() or not self.login.text().strip() or not self.mdp.text():
            return "Renseignez l'adresse, l'identifiant et le mot de passe."
        if self.mode == "nouveau" and (not self.titre_q.text().strip() or not self.variable_q.text().strip()):
            return "Indiquez le titre et la variable du nouveau questionnaire."
        if self.mode != "nouveau" and not self._qid():
            return "Indiquez le questionnaire à mettre à jour."
        return None

    def _maj_etat(self, *_):
        if self.mode != "nouveau":
            if not self.qid.text().strip():
                self.puce_qid.hide()
            else:
                self.puce_qid.show()
                self.puce_qid.definir("✓ identifiant reconnu" if self._qid() else "✗ lien non reconnu",
                                      "ok" if self._qid() else "err")
        en_cours = self.fil is not None
        manque = self._manque()
        self.b_envoyer.setEnabled(not en_cours and manque is None)
        identifiants = bool(self.url.text().strip() and self.login.text().strip() and self.mdp.text())
        self.b_compiler.setEnabled(not en_cours and self.fil_compilation is None and identifiants
                                   and (self.mode != "nouveau" and bool(self._qid())))
        self.b_envoyer.setToolTip(manque or "")
        if not en_cours:
            self.etat_envoi.setText(manque or self._dernier_etat or "Tout est prêt.")

    def actualiser(self, rapport):
        """Appelé après chaque vérification du document."""
        if rapport.ok:
            self.puce_contenu.definir("✓ Prêt", "ok")
            self.b_problemes.hide()
        elif rapport.vide:
            self.puce_contenu.definir("Vide", "neutre")
            self.b_problemes.hide()
        else:
            self.puce_contenu.definir(f"✗ {len(rapport.problemes)} problème(s)", "err")
            self.b_problemes.show()
        self.resume.setText(rapport.resume())
        if not self.titre_q.text() and self.fenetre.document.chemin:
            self.titre_q.setText(Path(self.fenetre.document.chemin).stem.replace("_", " "))
            self._titre_modifie(self.titre_q.text())
        cle = self._cle_classeur()
        if cle != self._classeur:          # autre classeur : son propre questionnaire du Designer
            self._classeur = cle
            lie = (self.fenetre.reglages.get("questionnaires_lies") or {}).get(cle or "")
            self.qid.setText(lie or "")
            self.choisir_mode("remplacer" if lie else "nouveau")
        self._remplir_arbre(rapport)
        self._maj_etat()

    # ------------------------------------------------------------ questionnaire lié au classeur
    def _cle_classeur(self):
        chemin = getattr(self.fenetre.document, "chemin", None)
        return str(Path(chemin).resolve()) if chemin else None

    def _lier(self, qid):
        """Retient le questionnaire du Designer de ce classeur : les envois suivants le mettent à jour."""
        cle = self._cle_classeur()
        if not (cle and qid):
            return
        lies = dict(self.fenetre.reglages.get("questionnaires_lies") or {})
        lies[cle] = qid
        if len(lies) > 200:
            lies = dict(list(lies.items())[-200:])
        self.fenetre.reglages["questionnaires_lies"] = lies
        self.fenetre.reglages["last_questionnaire"] = qid
        self.fenetre.reglages.enregistrer()

    def choisir_questionnaire(self):
        from .import_pdf import choisir_dans_designer
        q = choisir_dans_designer(self, self.url.text().strip(), self.login.text().strip(), self.mdp.text(),
                                  self.etat_envoi)
        if q:
            self.qid.setText(q["id"])

    def _proposer_homonyme(self, memes):
        """Un questionnaire du compte porte déjà ce titre : le mettre à jour, en créer un second, ou rien."""
        from PySide6.QtWidgets import QMessageBox
        q = memes[0]
        boite = QMessageBox(self)
        boite.setWindowTitle("Questionnaire déjà présent")
        boite.setIcon(QMessageBox.Question)
        boite.setText(f"Votre compte Designer a déjà un questionnaire « {q['titre']} »"
                      + (f" (modifié le {q['date']})" if q.get("date") else "") + ".")
        boite.setInformativeText("Le mettre à jour avec ce classeur évite d'avoir deux copies. "
                                 "Son contenu sera remplacé ; ses scénarios de test sont conservés.")
        b_maj = boite.addButton("Mettre à jour ce questionnaire", QMessageBox.AcceptRole)
        b_creer = boite.addButton("Créer un second questionnaire", QMessageBox.DestructiveRole)
        boite.addButton("Annuler", QMessageBox.RejectRole)
        boite.setDefaultButton(b_maj)
        boite.exec()
        if boite.clickedButton() is b_maj:
            self.qid.setText(q["id"])
            self.choisir_mode("remplacer")
            self._lancer({"mode": "remplacer", "qid": q["id"]})
        elif boite.clickedButton() is b_creer:
            self._lancer({"mode": "nouveau", "title": self.titre_q.text().strip(),
                          "variable": self.variable_q.text().strip(), "public": self.public.isChecked(),
                          "forcer": True})

    def _remplir_arbre(self, rapport):
        self.arbre.clear()
        if not rapport.ok:
            return
        modele = self.fenetre.document.questions
        pile = []
        for i, ligne in enumerate(modele.lignes):
            t = ligne.get("type", "")
            if t == "fin":
                if len(pile) > 1:
                    pile.pop()
                continue
            item = QTreeWidgetItem([f"{SYMBOLES_TYPES.get(t, '')}  {modele.texte_affiche(i)}", ligne.get("variable", "")])
            if t in ("section", "couverture"):
                self.arbre.addTopLevelItem(item)
                pile = [item]
            else:
                (pile[-1].addChild(item) if pile else self.arbre.addTopLevelItem(item))
                if t in ("sous_section", "roster"):
                    pile.append(item)
        for k in range(self.arbre.topLevelItemCount()):
            self.arbre.topLevelItem(k).setExpanded(True)

    # ------------------------------------------------------------ actions
    def tester(self):
        if self.fil_test is not None:
            return
        if not self.url.text().strip() or not self.login.text().strip() or not self.mdp.text():
            self.fenetre.notifier("Renseignez l'adresse, l'identifiant et le mot de passe.", erreur=True)
            return
        self.b_tester.setEnabled(False)
        self.puce_connexion.show()
        self.puce_connexion.definir("Connexion…", "neutre")
        self.fil_test = FilTest(self.url.text().strip(), self.login.text().strip(), self.mdp.text())
        self.fil_test.resultat.connect(self._resultat_test)
        self.fil_test.start()

    def _resultat_test(self, ok, message):
        if ok:
            self.memoriser.apres_connexion()
        self.puce_connexion.definir(("✓ " if ok else "✗ ") + ("Connecté" if ok else "Échec"), "ok" if ok else "err")
        self.puce_connexion.setToolTip(message)
        if not ok:
            self.fenetre.notifier(message, erreur=True, duree=6000)
        self.b_tester.setEnabled(True)
        self.fil_test.wait()
        self.fil_test = None

    def envoyer(self):
        manque = self._manque()
        if manque or self.fil is not None:
            if manque:
                self.fenetre.notifier(manque, erreur=True)
            return
        if self.mode == "remplacer" and not confirmer(
                self, "Mettre à jour le questionnaire",
                "Tout le contenu actuel du questionnaire sera supprimé puis recréé à partir de ce classeur.\n"
                "Les scénarios de test sont conservés.", "Mettre à jour", danger=True):
            return
        reglages = self.fenetre.reglages
        reglages["designer"] = self.url.text().strip()
        reglages["login"] = self.login.text().strip()
        reglages.enregistrer()
        cible = {"mode": self.mode}
        if self.mode == "nouveau":
            cible.update(title=self.titre_q.text().strip(), variable=self.variable_q.text().strip(),
                         public=self.public.isChecked())
        else:
            cible["qid"] = self._qid()
        self._lancer(cible)

    def _lancer(self, cible):
        self._homonymes = None
        self.journal.clear()
        self.journal.show()
        self.progression.setRange(0, 0)       # indéterminée jusqu'au nombre de commandes
        self.progression.show()
        self.b_ouvrir.hide()
        self.b_annuler.show()
        self.etat_envoi.setText("Envoi en cours…")
        self._dernier_etat = None
        self.fil = FilEnvoi(self.url.text().strip(), self.login.text().strip(), self.mdp.text(), cible,
                            self.fenetre.rapport.projet_valide)
        self.fil.message.connect(self.traiter)
        self.fil.start()
        self._compilation_envoi = None
        self.fenetre.activite_debut("Envoi en cours…")
        self._maj_etat()

    def annuler(self):
        if self.fil is not None:
            self.fil.arret.set()
            self.etat_envoi.setText("Arrêt demandé : la commande en cours se termine…")

    def ouvrir_lien(self):
        if self.lien:
            webbrowser.open(self.lien)

    def traiter(self, message):
        genre = message[0]
        c = self.fenetre.couleurs
        if genre == "log":
            texte, style = message[1], message[2]
            couleur = {"ok": c["ok"], "err": c["err"]}.get(style, c["texte2"])
            texte_html = texte.replace("&", "&amp;").replace("<", "&lt;")
            self.journal.appendHtml(f'<span style="color:{couleur}">{texte_html}</span>')
            if style == "err":
                self.etat_envoi.setText(texte)
        elif genre == "max":
            self.progression.setRange(0, message[1])
        elif genre == "progress":
            self.progression.setValue(message[1])
            self.etat_envoi.setText(f"Envoi en cours… {message[1]}/{self.progression.maximum()}")
        elif genre == "link":
            self.lien = message[1]
        elif genre == "qid":
            self.qid.setText(message[1])
            self._lier(message[1])
        elif genre == "homonymes":
            self._homonymes = message[1]
        elif genre == "compilation":
            self._compilation_envoi = message[1]
            self._afficher_compilation(message[1])
        elif genre == "done":
            self._fin(message[1])

    def _fin(self, ok):
        annule = self.fil is not None and self.fil.arret.is_set()
        if self.fil is not None:
            self.fil.wait()
        self.fil = None
        self.b_annuler.hide()
        self.progression.hide()
        self.b_ouvrir.setVisible(bool(self.lien))
        if ok is None and self._homonymes:
            self.fenetre.activite_fin(True, "Envoi suspendu", "Un questionnaire de même titre existe déjà.")
            self._dernier_etat = "Un questionnaire de même titre existe déjà dans votre compte."
            self._maj_etat()
            self._proposer_homonyme(self._homonymes)
            return
        if ok:
            self.memoriser.apres_connexion()
            self.fenetre.stat("envoi_designer" if self.mode == "nouveau" else "mise_a_jour_designer")
            self._dernier_etat = "✓ Envoi terminé."
            self.fenetre.notifier("Questionnaire envoyé au Designer 🎉\ufe0e")
            if self.mode == "nouveau":
                self.choisir_mode("remplacer")   # les envois suivants mettent à jour ce questionnaire
            elif self.mode == "remplacer":
                self._lier(self._qid())
        elif annule:
            self._dernier_etat = "Envoi arrêté. Le questionnaire est incomplet : relancez en mode « Mettre à jour »."
        else:
            self._dernier_etat = "✗ L'envoi a échoué : voir le journal ci-dessous."
            self.fenetre.notifier("L'envoi a échoué : voir le journal.", erreur=True)
        comp = getattr(self, "_compilation_envoi", None)
        if ok:
            suite = ("" if comp is None else " Compilation réussie." if comp.ok
                     else f" {len(comp.erreurs)} erreur(s) de compilation à corriger.")
            self.fenetre.activite_fin(comp is None or comp.ok, "Questionnaire envoyé",
                                      f"Le questionnaire est dans le Designer.{suite}")
        else:
            self.fenetre.activite_fin(False, "Envoi arrêté" if annule else "Envoi échoué",
                                      self._dernier_etat.lstrip("✗ "))
        self._maj_etat()

    # ------------------------------------------------------------ compilation
    def compiler(self):
        if self.fil_compilation is not None or not self._qid():
            return
        self.puce_compilation.show()
        self.puce_compilation.definir("Compilation…", "neutre")
        rapport = self.fenetre.rapport
        self.fil_compilation = FilCompilation(self.url.text().strip(), self.login.text().strip(), self.mdp.text(),
                                              self._qid(), rapport.projet_valide if rapport and rapport.ok else None)
        self.fil_compilation.resultat.connect(self._fin_compilation)
        self.fil_compilation.echec.connect(self._echec_compilation)
        self.fil_compilation.start()
        self.fenetre.activite_debut("Compilation en cours…")
        self._maj_etat()

    def _liberer_compilation(self):
        if self.fil_compilation is not None:
            self.fil_compilation.wait()
            self.fil_compilation = None
        self._maj_etat()

    def _fin_compilation(self, resultat):
        self._liberer_compilation()
        self.fenetre.stat("compilation")
        self._afficher_compilation(resultat)
        self.fenetre.activite_fin(resultat.ok, "Compilation terminée",
                                  "Compilation réussie." if resultat.ok
                                  else f"{len(resultat.erreurs)} erreur(s) de compilation à corriger.")

    def _echec_compilation(self, message):
        self._liberer_compilation()
        self.puce_compilation.definir("✗ Compilation impossible", "err")
        self.fenetre.activite_fin(False, "Compilation impossible", message)
        self.fenetre.notifier(message, erreur=True, duree=6000)

    def _afficher_compilation(self, resultat):
        self.puce_compilation.show()
        if resultat.ok:
            texte = "✓ Compilation réussie" + (f" — {len(resultat.avertissements)} avertissement(s)"
                                               if resultat.avertissements else "")
            self.puce_compilation.definir(texte, "ok")
        else:
            self.puce_compilation.definir(f"✗ {len(resultat.erreurs)} erreur(s) de compilation — voir les problèmes",
                                          "err")
        self.fenetre.afficher_compilation(resultat)

    def en_cours(self):
        return self.fil is not None
