"""KoboToolbox dans l'application de bureau : export XLSForm, envoi (création ou remplacement, déploiement) et
récupération d'un formulaire."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QRadioButton, QVBoxLayout)

from excel2suso.moteur.kobo import KOBO_URL, SERVEURS

from .choix_questionnaire import ListeRecherche
from .composants import CaseMemoire, bouton, erreur, etiquette


def libelle_kobo(f):
    return f"{f.get('titre', '')}\n    modifié le {f.get('date') or '?'}" + ("" if f.get("deploye") else " · non déployé")


class DialogueKobo(QDialog):
    """Connexion à KoboToolbox et choix d'un formulaire. mode : "envoi" ou "import"."""

    def __init__(self, parent, reglages, mode, titre_formulaire=""):
        super().__init__(parent)
        self.mode, self.formulaires = mode, []
        self.setWindowTitle("Envoyer vers KoboToolbox" if mode == "envoi" else "Récupérer depuis KoboToolbox")
        self.setMinimumSize(640, 600)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(etiquette(self.windowTitle(), "titreCarte"))
        lay.addWidget(etiquette(
            "Le questionnaire est converti en XLSForm (le format de KoboToolbox et d'ODK), envoyé avec ses tables et "
            "images, puis déployé. Ce qui n'a pas d'équivalent est listé à la fin." if mode == "envoi" else
            "Le formulaire est téléchargé en XLSForm avec ses fichiers joints, puis converti en questionnaire "
            "Survey Solutions. Le rapport d'import liste ce qui reste à compléter.", "aide", True))
        f = QFormLayout()
        self.url = QComboBox()
        self.url.setEditable(True)
        for nom, adresse in SERVEURS.items():
            self.url.addItem(nom, adresse)
        self.url.setEditText(reglages.get("kobo_url", KOBO_URL))
        self.jeton = QLineEdit()
        self.jeton.setEchoMode(QLineEdit.Password)
        self.jeton.setPlaceholderText("Paramètres du compte → Sécurité → Clé d’API (ou laissez vide)")
        self.login = QLineEdit(reglages.get("kobo_login", ""))
        self.mdp = QLineEdit()
        self.mdp.setEchoMode(QLineEdit.Password)
        self.url.setAccessibleName("Serveur KoboToolbox")
        f.addRow("Serveur", self.url)
        f.addRow("Clé d'API", self.jeton)
        f.addRow("ou identifiant", self.login)
        f.addRow("et mot de passe", self.mdp)
        self.memoire = CaseMemoire(reglages, self.url.lineEdit(), self.login, self.mdp, service="kobo")
        f.addRow("", self.memoire)
        self.b_lister = bouton("Afficher mes formulaires", rappel=self.lister)
        f.addRow("", self.b_lister)
        lay.addLayout(f)
        if mode == "envoi":
            ligne = QHBoxLayout()
            self.nouveau = QRadioButton("Nouveau formulaire")
            self.remplacer = QRadioButton("Remplacer le formulaire choisi ci-dessous")
            self.nouveau.setChecked(True)
            ligne.addWidget(self.nouveau)
            ligne.addWidget(self.remplacer)
            ligne.addStretch(1)
            lay.addLayout(ligne)
            self.titre = QLineEdit(titre_formulaire)
            fl = QFormLayout()
            fl.addRow("Titre du formulaire", self.titre)
            lay.addLayout(fl)
            self.deployer = QCheckBox("Déployer le formulaire (prêt pour la collecte)")
            self.deployer.setChecked(True)
            lay.addWidget(self.deployer)
        self.choix = ListeRecherche("Rechercher un formulaire (titre, identifiant, date)…", nom="formulaire")
        self.choix.active.connect(lambda _: self._valider())
        lay.addWidget(self.choix, 1)
        self.message = etiquette("", "aide", True)
        lay.addWidget(self.message)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        boutons.addWidget(bouton("Annuler", rappel=self.reject))
        boutons.addWidget(bouton("Envoyer" if mode == "envoi" else "Récupérer", principal=True, rappel=self._valider))
        lay.addLayout(boutons)

    def connexion(self):
        url = self.url.currentData() if self.url.currentText() in SERVEURS else self.url.currentText().strip()
        return {"url": url or KOBO_URL, "jeton": self.jeton.text().strip(), "login": self.login.text().strip(),
                "mdp": self.mdp.text()}

    def _choix_change(self):
        if self.mode == "envoi" and self.choix.selection() is not None:
            self.remplacer.setChecked(True)

    def lister(self):
        from ..modeles.envoi import lister_kobo
        c = self.connexion()
        if not (c["jeton"] or (c["login"] and c["mdp"])):
            self.message.setText("Indiquez la clé d'API, ou l'identifiant et le mot de passe.")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.formulaires = lister_kobo(c)
        except Exception as e:  # noqa: BLE001 - message lisible
            self.message.setText(f"✗ {e}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.memoire.apres_connexion()
        self.choix.remplir(self.formulaires, libelle_kobo, cles=("titre", "id", "date", "proprietaire"))
        if self.mode == "envoi":
            self.choix.liste.itemClicked.connect(self._choix_change, Qt.UniqueConnection)
        self.message.setText(f"✓ {len(self.formulaires)} formulaire(s)." if self.formulaires else "Aucun formulaire.")
        self.choix.recherche.setFocus()

    def selection(self):
        return self.choix.selection()

    def _valider(self):
        c = self.connexion()
        if not (c["jeton"] or (c["login"] and c["mdp"])):
            self.message.setText("Indiquez la clé d'API, ou l'identifiant et le mot de passe.")
        elif self.mode == "import" and not self.selection():
            self.message.setText("Affichez vos formulaires puis choisissez-en un.")
        elif self.mode == "envoi" and self.remplacer.isChecked() and not self.selection():
            self.message.setText("Choisissez le formulaire à remplacer, ou cochez « Nouveau formulaire ».")
        elif self.mode == "envoi" and self.nouveau.isChecked() and not self.titre.text().strip():
            self.message.setText("Indiquez le titre du nouveau formulaire.")
        else:
            self.accept()


def dialogue_remarques(parent, titre, remarques, lien=None):
    d = QDialog(parent)
    d.setWindowTitle(titre)
    d.setMinimumSize(640, 420)
    lay = QVBoxLayout(d)
    lay.addWidget(etiquette(titre, "titreCarte"))
    lay.addWidget(etiquette("À vérifier : ce qui n'a pas d'équivalent exact dans XLSForm." if remarques else
                            "Tout a été converti.", "aide", True))
    liste = QListWidget()
    for m in remarques:
        liste.addItem(QListWidgetItem("•  " + m))
    lay.addWidget(liste, 1)
    boutons = QHBoxLayout()
    boutons.addStretch(1)
    if lien:
        import webbrowser
        boutons.addWidget(bouton("↗  Ouvrir dans KoboToolbox", rappel=lambda: webbrowser.open(lien)))
    boutons.addWidget(bouton("Fermer", principal=True, rappel=d.accept))
    lay.addLayout(boutons)
    d.exec()


class ActionsKobo:
    """Actions de la fenêtre principale (mélangées à FenetrePrincipale)."""

    def _attente(self, titre, texte):
        from .import_pdf import DialogueProgression
        d = DialogueProgression(self, "KoboToolbox", ("", None))
        d.setWindowTitle(titre)
        d.titre.setText(titre)
        d.etat.setText(texte)
        d.barre.setRange(0, 0)          # durée inconnue : barre animée
        return d

    def _projet_pret(self):
        self.verifier()
        rapport = self.rapport
        if rapport is None or not rapport.ok:
            erreur(self, "Questionnaire à corriger", "Corrigez d'abord les problèmes signalés.")
            return None
        return rapport.projet_valide

    def _titre_variable(self):
        envoi = self.pages["envoi"]
        titre = envoi.titre_q.text().strip() or (Path(self.document.chemin).stem if self.document.chemin else "Questionnaire")
        return titre, envoi.variable_q.text().strip() or None

    def exporter_xlsform(self):
        valide = self._projet_pret()
        if valide is None:
            return
        from ..modeles.envoi import exporter_xlsform
        titre, variable = self._titre_variable()
        base = Path(self.document.chemin).with_name(Path(self.document.chemin).stem + "_xlsform.xlsx") \
            if self.document.chemin else Path.home() / "formulaire_xlsform.xlsx"
        chemin = QFileDialog.getSaveFileName(self, "Exporter en XLSForm (KoboToolbox, ODK)", str(base),
                                             "Formulaires XLSForm (*.xlsx)")[0]
        if not chemin:
            return
        if not chemin.lower().endswith(".xlsx"):
            chemin += ".xlsx"
        try:
            remarques, joints = exporter_xlsform(valide, chemin, titre, variable)
        except Exception as e:  # noqa: BLE001
            return erreur(self, "Export impossible", str(e))
        self.stat("export_xlsform")
        self.notifier("XLSForm enregistré" + (f", avec {len(joints)} fichier(s) à joindre" if joints else "") + ".")
        dialogue_remarques(self, "Export en XLSForm", remarques)

    def envoyer_kobo(self):
        valide = self._projet_pret()
        if valide is None:
            return
        titre, variable = self._titre_variable()
        d = DialogueKobo(self, self.reglages, "envoi", titre)
        if not d.exec():
            return
        c = d.connexion()
        self.reglages.update(kobo_url=c["url"], kobo_login=c["login"])
        self.reglages.enregistrer()
        uid = d.selection()["id"] if d.remplacer.isChecked() else None
        self._lancer_kobo(c, valide, uid, d.titre.text().strip(), variable, d.deployer.isChecked(),
                          d.memoire.figer())          # la fenêtre peut être détruite avant la fin de l'envoi

    def _lancer_kobo(self, c, valide, uid, titre, variable, deployer, memoire, forcer=False):
        from ..modeles.envoi import envoyer_vers_kobo
        from .import_pdf import FilImport
        self._progression = self._attente("Envoi vers KoboToolbox", "Conversion en XLSForm, envoi et déploiement…")
        self._fil_import = FilImport(lambda progression: (envoyer_vers_kobo(c, valide, uid, titre, variable, deployer,
                                                                             forcer=forcer), None))

        def fini(r, _):
            self._fin_fil_import()
            if r.get("homonymes"):
                h = r["homonymes"][0]
                choix = QMessageBox.question(
                    self, "Formulaire déjà présent",
                    f"Votre compte KoboToolbox a déjà un formulaire « {h['titre']} ». Le remplacer au lieu d'en créer "
                    "un second ?", QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
                if choix == QMessageBox.Yes:
                    self._lancer_kobo(c, valide, h["id"], titre, variable, deployer, memoire)
                elif choix == QMessageBox.No:
                    self._lancer_kobo(c, valide, None, titre, variable, deployer, memoire, forcer=True)
                return
            memoire.apres_connexion()
            self.stat("envoi_kobo")
            self.notifier("Formulaire envoyé à KoboToolbox" + (" et déployé" if deployer else "") + ".")
            dialogue_remarques(self, "Envoyé vers KoboToolbox", r.get("remarques", []), r.get("lien"))
        self._fil_import.termine.connect(fini)
        self._fil_import.echec.connect(self._import_echoue)
        self._fil_import.start()
        self._progression.show()

    def importer_kobo(self):
        if not self._peut_abandonner():
            return
        d = DialogueKobo(self, self.reglages, "import")
        if not d.exec():
            return
        c, f = d.connexion(), d.selection()
        memoire = d.memoire.figer()                   # la fenêtre peut être détruite avant la fin de l'import
        self.reglages.update(kobo_url=c["url"], kobo_login=c["login"])
        self.reglages.enregistrer()
        dossier = QFileDialog.getExistingDirectory(self, "Dossier où enregistrer le formulaire et ses fichiers",
                                                   self.document.dossier or str(Path.home()))
        if not dossier:
            return
        from ..modeles.envoi import importer_depuis_kobo
        from .import_pdf import DialogueRapportImport, FilImport
        self._progression = self._attente("Récupération depuis KoboToolbox", "Téléchargement et conversion…")
        self._fil_import = FilImport(lambda progression: importer_depuis_kobo(c, f["id"], dossier))

        def fini(projet, rapport):
            self._fin_fil_import()
            memoire.apres_connexion()
            self.stat("import_kobo")
            import re
            nom = re.sub(r'[\\/:*?"<>|]+', " ", f["titre"])[:60].strip() or "formulaire"
            chemin = Path(dossier) / f"{nom}.xlsx"
            k = 2
            while chemin.exists():
                chemin, k = Path(dossier) / f"{nom} ({k}).xlsx", k + 1
            self.document.charger_projet(projet)
            self.document.chemin = str(chemin)     # enregistré tout de suite : ses tables et images sont à côté
            self.document.rapport_import = rapport
            self._ecrire(str(chemin))
            self._apres_chargement()
            self.afficher("questions")
            self.notifier(f"Formulaire KoboToolbox récupéré et enregistré : {chemin.name}", duree=5000)
            DialogueRapportImport(self, rapport).exec()
        self._fil_import.termine.connect(fini)
        self._fil_import.echec.connect(self._import_echoue)
        self._fil_import.start()
        self._progression.show()
