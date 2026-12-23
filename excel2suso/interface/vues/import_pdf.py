"""Import d'un export PDF du Designer : lecture en arrière-plan, puis rapport des points à revoir."""

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QProgressBar,
                               QVBoxLayout)

from .composants import bouton, etiquette


class FilImport(QThread):
    """Import hors du fil de l'interface (PDF ou Designer : de quelques secondes à quelques minutes).
    fonction(progression) -> (projet, rapport)."""
    avancement = Signal(int, int)
    termine = Signal(object, object)     # (projet, rapport)
    echec = Signal(str)

    def __init__(self, fonction):
        super().__init__()
        self.fonction = fonction

    def run(self):
        try:
            projet, rapport = self.fonction(lambda k, n: self.avancement.emit(k, n))
        except Exception as e:  # noqa: BLE001 - message lisible pour l'utilisateur
            self.echec.emit(str(e) or e.__class__.__name__)
            return
        self.termine.emit(projet, rapport)


def import_pdf(chemin):
    from excel2suso.moteur.pdf import importer_pdf
    return lambda progression: importer_pdf(chemin, progression)


class DialogueProgression(QDialog):
    def __init__(self, parent, nom, etapes=("Lecture des pages…", "Analyse des questions…")):
        super().__init__(parent)
        self.setWindowTitle("Import du PDF")
        self.setModal(True)
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(12)
        self.titre = etiquette(f"Lecture de « {nom} »…", "titreCarte")
        lay.addWidget(self.titre)
        self.etapes = etapes
        self.etat = etiquette("Connexion…" if not etapes[1] else "Ouverture du PDF", "aide")
        lay.addWidget(self.etat)
        self.barre = QProgressBar()
        self.barre.setTextVisible(False)
        self.barre.setFixedHeight(10)
        lay.addWidget(self.barre)

    def avancer(self, k, n):
        self.barre.setRange(0, n)
        self.barre.setValue(k)
        if not self.etapes[1]:
            self.etat.setText(f"{self.etapes[0]} {k}/{n}")
            return
        moitie = n // 2
        self.etat.setText(f"{self.etapes[0]} {min(k, moitie)}/{moitie}" if k <= moitie
                          else f"{self.etapes[1]} {k - moitie}/{moitie}")

    def closeEvent(self, event):       # pas de fermeture pendant la lecture
        event.ignore()


class DialogueRapportImport(QDialog):
    """Résumé de l'import : comptes contrôlés, puis ce qu'il faut compléter, vérifier, relire."""
    aller_macros = Signal()

    def __init__(self, parent, rapport):
        super().__init__(parent)
        self.rapport = rapport
        self.setWindowTitle("Rapport d'import")
        self.resize(760, 560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)
        lay.addWidget(etiquette(rapport.titre or "Questionnaire importé", "titrePage", True))
        comptes = "   ·   ".join(
            f"{cle.replace('_', '-')} : {lu}" + ("" if annonce is None else (" ✓" if lu == annonce else f" ✗ ({annonce} annoncés)"))
            for cle, (lu, annonce) in rapport.comptes.items())
        controle = any(a is not None for _, a in rapport.comptes.values())
        entete = ("✓ Tous les éléments annoncés par le PDF ont été retrouvés.   " if rapport.comptes_ok
                  else "✗ Des éléments manquent : voir « À revoir ».   ") if controle else "Éléments importés : "
        etat = etiquette(entete + comptes, "aide", True)
        lay.addWidget(etat)

        self.liste = QListWidget()
        self.liste.setWordWrap(True)
        self.liste.setSelectionMode(QListWidget.NoSelection)
        for titre, symbole, elements in (("À compléter avant l'envoi", "✎", rapport.a_completer),
                                          ("Hypothèses à vérifier", "?", rapport.hypotheses),
                                          ("À revoir", "⚠", rapport.a_revoir)):
            if not elements:
                continue
            entete = QListWidgetItem(titre.upper())
            f = entete.font()
            f.setBold(True)
            entete.setFont(f)
            entete.setFlags(Qt.NoItemFlags)
            self.liste.addItem(entete)
            for m in elements:
                self.liste.addItem(QListWidgetItem(f"{symbole}   {m}"))
        if self.liste.count() == 0:
            self.liste.addItem("Rien à signaler.")
        lay.addWidget(self.liste, 1)
        lay.addWidget(etiquette(f"Non repris : {rapport.non_repris}.", "aideChamp", True))

        boutons = QHBoxLayout()
        boutons.addWidget(bouton("Copier le rapport", rappel=self.copier))
        boutons.addStretch(1)
        if any("macro" in m.lower() for m in rapport.a_completer):
            b = bouton("Compléter les macros", rappel=self._macros)
            boutons.addWidget(b)
        boutons.addWidget(bouton("Fermer", principal=True, rappel=self.accept))
        lay.addLayout(boutons)

    def copier(self):
        QGuiApplication.clipboard().setText(self.rapport.texte())

    def _macros(self):
        self.accept()
        self.aller_macros.emit()





def choisir_dans_designer(parent, url, login, mdp, zone_message=None):
    """Liste des questionnaires du compte Designer, avec recherche ; -> questionnaire choisi ou None."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from ..modeles.envoi import lister_designer
    from .choix_questionnaire import DialogueChoixQuestionnaire, libelle_designer

    def dire(texte):
        if zone_message is not None:
            zone_message.setText(texte)
    if not (url and login and mdp):
        dire("Renseignez l'adresse, l'identifiant et le mot de passe pour afficher vos questionnaires.")
        return None
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        liste = lister_designer(url, login, mdp)
    except Exception as e:  # noqa: BLE001 - message lisible
        dire(f"✗ {e}")
        return None
    finally:
        QApplication.restoreOverrideCursor()
    if not liste:
        dire("Aucun questionnaire dans ce compte Designer.")
        return None
    dire("")
    d = DialogueChoixQuestionnaire(parent, "Mes questionnaires du Designer",
                                   "Les vôtres et ceux partagés avec vous, les plus récents d'abord.", liste,
                                   libelle_designer)
    return d.selection() if d.exec() else None


class DialogueImportDesigner(QDialog):
    """Connexion et questionnaire à importer depuis le Designer."""

    def __init__(self, parent, reglages):
        from PySide6.QtWidgets import QFormLayout, QLineEdit
        from excel2suso.moteur.constantes import DESIGNER_URL
        super().__init__(parent)
        self.setWindowTitle("Importer depuis le Designer")
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(etiquette("Importer un questionnaire du Designer", "titreCarte"))
        lay.addWidget(etiquette("Tout le paramétrage est lu (macros, cascades, listes complètes, étiquettes, "
                                "traductions, règles critiques, tables, images) et converti en classeur.", "aide", True))
        f = QFormLayout()
        self.url = QLineEdit(reglages.get("designer", DESIGNER_URL))
        self.login = QLineEdit(reglages.get("login", ""))
        self.mdp = QLineEdit()
        self.mdp.setEchoMode(QLineEdit.Password)
        self.lien = QLineEdit(reglages.get("last_questionnaire", ""))
        self.lien.setPlaceholderText("Lien du questionnaire (…/q/details/…) ou identifiant")
        for libelle, champ in (("Adresse", self.url), ("Identifiant", self.login), ("Mot de passe", self.mdp)):
            f.addRow(libelle, champ)
        from .composants import CaseMemoire
        self.memoire = CaseMemoire(reglages, self.url, self.login, self.mdp)
        f.addRow("", self.memoire)
        ligne = QHBoxLayout()
        ligne.addWidget(self.lien, 1)
        ligne.addWidget(bouton("Choisir dans mes questionnaires…", rappel=self.choisir))
        f.addRow("Questionnaire", ligne)
        lay.addLayout(f)
        self.message = etiquette("", "aide", True)
        lay.addWidget(self.message)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        boutons.addWidget(bouton("Annuler", rappel=self.reject))
        self.b_ok = bouton("Importer", principal=True, rappel=self._valider)
        boutons.addWidget(self.b_ok)
        lay.addLayout(boutons)

    def qid(self):
        from ..modeles.outils import extraire_id_questionnaire
        return extraire_id_questionnaire(self.lien.text())

    def choisir(self):
        q = choisir_dans_designer(self, self.url.text().strip(), self.login.text().strip(), self.mdp.text(),
                                  self.message)
        if q:
            self.lien.setText(q["id"])

    def _valider(self):
        if not (self.url.text().strip() and self.login.text().strip() and self.mdp.text()):
            self.message.setText("Renseignez l'adresse, l'identifiant et le mot de passe.")
        elif not self.qid():
            self.message.setText("Lien ou identifiant du questionnaire non reconnu.")
        else:
            self.accept()


class DialogueImportHeadquarters(QDialog):
    """Connexion à Headquarters, choix du questionnaire et de sa version."""

    def __init__(self, parent, reglages):
        from PySide6.QtWidgets import QFormLayout, QLineEdit
        from .choix_questionnaire import ListeRecherche
        super().__init__(parent)
        self.setWindowTitle("Récupérer depuis Headquarters")
        self.setMinimumWidth(640)
        self.questionnaires = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(etiquette("Récupérer un questionnaire depuis Headquarters", "titreCarte"))
        lay.addWidget(etiquette("Pour un questionnaire importé sur votre serveur Headquarters, même s'il n'est pas "
                                "dans votre compte Designer. Avec un compte administrateur, tout est récupéré, "
                                "traductions et images comprises ; un compte « utilisateur API » donne le "
                                "questionnaire sans les traductions complètes ni les images. Si le questionnaire est "
                                "aussi accessible dans votre Designer, les tables et images en pleine qualité en "
                                "sont reprises automatiquement.", "aide", True))
        f = QFormLayout()
        self.url = QLineEdit(reglages.get("hq_url", ""))
        self.url.setPlaceholderText("https://monserveur.mysurvey.solutions")
        self.espace = QLineEdit(reglages.get("hq_espace", "primary"))
        self.login = QLineEdit(reglages.get("hq_login", ""))
        self.mdp = QLineEdit()
        self.mdp.setEchoMode(QLineEdit.Password)
        self.mdp.setPlaceholderText("Jamais enregistré")
        self.choix = ListeRecherche("Rechercher : titre, variable, version, identifiant…")
        self.choix.active.connect(lambda _: self._valider())
        for libelle, champ in (("Adresse du serveur", self.url), ("Espace de travail", self.espace),
                               ("Identifiant API", self.login), ("Mot de passe", self.mdp)):
            f.addRow(libelle, champ)
        from .composants import CaseMemoire
        self.memoire = CaseMemoire(reglages, self.url, self.login, self.mdp, service="hq")
        f.addRow("", self.memoire)
        self.b_lister = bouton("Afficher les questionnaires", rappel=self.lister)
        f.addRow("", self.b_lister)
        lay.addLayout(f)
        lay.addWidget(self.choix, 1)
        self.message = etiquette("", "aide", True)
        lay.addWidget(self.message)
        boutons = QHBoxLayout()
        boutons.addStretch(1)
        boutons.addWidget(bouton("Annuler", rappel=self.reject))
        self.b_ok = bouton("Récupérer", principal=True, rappel=self._valider)
        boutons.addWidget(self.b_ok)
        lay.addLayout(boutons)

    def _identifiants(self):
        return (self.url.text().strip(), self.espace.text().strip() or "primary", self.login.text().strip(),
                self.mdp.text())

    def lister(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        from ..modeles.envoi import lister_headquarters
        url, espace, login, mdp = self._identifiants()
        if not (url and login and mdp):
            self.message.setText("Renseignez l'adresse du serveur, l'identifiant et le mot de passe.")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.questionnaires = lister_headquarters(url, espace, login, mdp)
        except Exception as e:  # noqa: BLE001 - message lisible
            self.questionnaires = []
            self.message.setText(f"✗ {e}")
        else:
            self.memoire.apres_connexion()
            self.message.setText(f"✓ {len(self.questionnaires)} questionnaire(s) et version(s) dans l'espace "
                                 f"« {espace} »." if self.questionnaires else "Aucun questionnaire dans cet espace.")
        finally:
            QApplication.restoreOverrideCursor()
        from .choix_questionnaire import libelle_headquarters
        self.choix.remplir(self.questionnaires, libelle_headquarters)
        if self.questionnaires:
            self.choix.recherche.setFocus()

    def selection(self):
        return self.choix.selection()

    def _valider(self):
        url, _, login, mdp = self._identifiants()
        if not (url and login and mdp):
            self.message.setText("Renseignez l'adresse du serveur, l'identifiant et le mot de passe.")
        elif not self.selection():
            self.message.setText("Affichez les questionnaires puis choisissez-en un.")
        else:
            self.accept()
