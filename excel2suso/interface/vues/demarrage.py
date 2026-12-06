"""Identité visuelle d'excel2suso : logo, écran de démarrage et fenêtre « À propos »."""

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout,
                               QWidget)

from excel2suso import __version__

RESSOURCES = Path(__file__).resolve().parent.parent / "ressources"
NUIT, AMBRE, INDIGO = "#1E1B4B", "#FBBF24", "#4F46E5"
SITE = "https://pinger1234.github.io/excel2suso/"
DEPOT = "https://github.com/pinger1234/excel2suso"


def logo(taille):
    """Le monogramme x2s à la taille demandée (pixels logiques, net sur écran haute densité)."""
    image = QPixmap(str(RESSOURCES / "icone.png"))
    if image.isNull():
        return image
    ratio = QApplication.instance().devicePixelRatio() if QApplication.instance() else 1
    image = image.scaled(round(taille * ratio), round(taille * ratio), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    image.setDevicePixelRatio(ratio)
    return image


def image_logo(taille, parent=None, bordure=False):
    """Le logo dans une étiquette ; bordure=True le détache d'un fond sombre de la même couleur."""
    l = QLabel(parent)
    l.setPixmap(logo(taille))
    l.setFixedSize(taille, taille)
    if bordure:
        l.setStyleSheet(f"border: 1px solid rgba(255, 255, 255, 0.28); border-radius: {round(taille * 0.2)}px;")
    l.setAccessibleName("Logo excel2suso")
    return l


class EcranDemarrage(QWidget):
    """Écran affiché pendant le chargement : logo, nom, version et étape en cours.

    Reste au moins DUREE_MIN ms pour ne pas clignoter, puis s'efface en fondu quand la fenêtre est prête."""
    DUREE_MIN = 900

    def __init__(self):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(520, 320)
        self.setWindowTitle("excel2suso")
        fond = QFrame(self)
        fond.setObjectName("demarrage")
        fond.setGeometry(0, 0, 520, 320)
        fond.setStyleSheet(f"""
            #demarrage {{ background: #FFFFFF; border: 1px solid #DADCEA; border-radius: 18px; }}
            #demarrage QLabel {{ background: transparent; }}
            #nomDemarrage {{ color: {NUIT}; font-size: 24pt; font-weight: 700; }}
            #sousTitreDemarrage {{ color: #4A4D63; font-size: 10.5pt; }}
            #etapeDemarrage {{ color: #5B5E78; font-size: 9pt; }}
            #versionDemarrage {{ color: #7A7D96; font-size: 8.5pt; }}
            QProgressBar {{ background: #E8E9F3; border: none; border-radius: 2px; }}
            QProgressBar::chunk {{ background: {INDIGO}; border-radius: 2px; }}""")
        lay = QVBoxLayout(fond)
        lay.setContentsMargins(40, 40, 40, 28)
        lay.setSpacing(0)
        haut = QHBoxLayout()
        haut.setSpacing(22)
        haut.addWidget(image_logo(96))
        titres = QVBoxLayout()
        titres.setSpacing(4)
        titres.addStretch(1)
        nom = QLabel("excel2suso")
        nom.setObjectName("nomDemarrage")
        titres.addWidget(nom)
        sous = QLabel("Questionnaires Survey Solutions\nrédigés dans Excel")
        sous.setObjectName("sousTitreDemarrage")
        titres.addWidget(sous)
        titres.addStretch(1)
        haut.addLayout(titres, 1)
        lay.addLayout(haut)
        lay.addStretch(1)
        self.etape = QLabel("Démarrage…")
        self.etape.setObjectName("etapeDemarrage")
        lay.addWidget(self.etape)
        lay.addSpacing(10)
        self.barre = QProgressBar()
        self.barre.setTextVisible(False)
        self.barre.setFixedHeight(4)
        self.barre.setRange(0, 100)
        lay.addWidget(self.barre)
        lay.addSpacing(14)
        version = QLabel(f"Version {__version__}")
        version.setObjectName("versionDemarrage")
        lay.addWidget(version)
        self._montre = None

    def montrer(self):
        ecran = QApplication.primaryScreen()
        if ecran:
            zone = ecran.availableGeometry()
            self.move(zone.center().x() - self.width() // 2, zone.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        self._montre = QTimer()
        self._montre.setSingleShot(True)
        self._montre.start(self.DUREE_MIN)
        QApplication.processEvents()

    def avancer(self, texte, pourcentage):
        """Affiche l'étape en cours ; appelé entre les étapes longues du lancement."""
        self.etape.setText(texte)
        self.barre.setValue(pourcentage)
        QApplication.processEvents()

    def terminer(self, fenetre):
        """Montre la fenêtre principale une fois la durée minimale écoulée, puis efface l'écran en fondu."""
        self.avancer("Prêt", 100)
        restant = self._montre.remainingTime() if self._montre and self._montre.isActive() else 0

        def basculer():
            fenetre.show()
            fenetre.raise_()
            fenetre.activateWindow()
            self._fondu = QPropertyAnimation(self, b"windowOpacity")
            self._fondu.setDuration(220)
            self._fondu.setStartValue(1.0)
            self._fondu.setEndValue(0.0)
            self._fondu.setEasingCurve(QEasingCurve.InOutQuad)
            self._fondu.finished.connect(self.close)
            self._fondu.start()

        QTimer.singleShot(max(0, restant), basculer)


class DialogueAPropos(QDialog):
    """« À propos d'excel2suso » : logo, version, liens et confidentialité en une phrase."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("À propos d'excel2suso")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 28, 28, 22)
        lay.setSpacing(14)
        haut = QHBoxLayout()
        haut.setSpacing(18)
        haut.addWidget(image_logo(72))
        titres = QVBoxLayout()
        titres.setSpacing(2)
        nom = QLabel("excel2suso")
        nom.setObjectName("titrePage")
        titres.addWidget(nom)
        version = QLabel(f"Version {__version__}")
        version.setObjectName("aide")
        titres.addWidget(version)
        titres.addStretch(1)
        haut.addLayout(titres, 1)
        lay.addLayout(haut)
        texte = QLabel("Rédigez vos questionnaires Survey Solutions dans Excel ou dans excel2suso, vérifiez-les, "
                       "envoyez-les dans le Designer et récupérez ceux de Headquarters.\n\n"
                       "excel2suso ne communique qu'avec le Designer et le serveur Headquarters que vous indiquez. "
                       "Aucune donnée n'est envoyée ailleurs.")
        texte.setWordWrap(True)
        texte.setObjectName("aide")
        lay.addWidget(texte)
        liens = QLabel(f'<a href="{SITE}">Site et téléchargements</a>   ·   <a href="{DEPOT}">Code source</a>'
                       f'   ·   <a href="{DEPOT}/tree/main/docs">Guide d\'utilisation</a>')
        liens.setOpenExternalLinks(True)
        liens.setTextInteractionFlags(Qt.TextBrowserInteraction)
        lay.addWidget(liens)
        from .composants import bouton
        bas = QHBoxLayout()
        bas.addStretch(1)
        bas.addWidget(bouton("Fermer", principal=True, rappel=self.accept))
        lay.addLayout(bas)


# ------------------------------------------------------------------ activité (envoi, compilation)
class ActiviteLogo(QWidget):
    """Le logo dans l'en-tête pendant un envoi ou une compilation : un arc ambre tourne autour ;
    à la fin, une pastille ambre (✓) ou rouge (✗) reste quelques secondes."""
    TAILLE = 34

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(self.TAILLE, self.TAILLE)
        self._image = logo(self.TAILLE - 8)
        self._angle = 0
        self._etat = None            # None, "actif", "ok", "err"
        self._tic = QTimer(self)
        self._tic.setInterval(30)
        self._tic.timeout.connect(self._tourner)
        self._effacer = QTimer(self)
        self._effacer.setSingleShot(True)
        self._effacer.timeout.connect(lambda: self.definir(None))
        self.hide()

    def definir(self, etat, info=""):
        self._etat = etat
        self.setToolTip(info)
        self._effacer.stop()
        if etat == "actif":
            self._tic.start()
        else:
            self._tic.stop()
            if etat in ("ok", "err"):
                self._effacer.start(6000)
        self.setVisible(etat is not None)
        self.update()

    def _tourner(self):
        self._angle = (self._angle - 12) % 360
        self.update()

    def paintEvent(self, _):
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(4, 4, self._image)
        cadre = QRectF(1.5, 1.5, self.TAILLE - 3, self.TAILLE - 3)
        if self._etat == "actif":
            p.setPen(QPen(QColor(AMBRE), 3, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(cadre, self._angle * 16, 100 * 16)
        elif self._etat in ("ok", "err"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(AMBRE if self._etat == "ok" else "#E11D48"))
            p.drawEllipse(QRectF(self.TAILLE - 15, self.TAILLE - 15, 14, 14))
            p.setPen(QPen(QColor(NUIT if self._etat == "ok" else "#FFFFFF"), 2))
            f = p.font()
            f.setPixelSize(10)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(self.TAILLE - 15, self.TAILLE - 15, 14, 14), Qt.AlignCenter,
                       "✓" if self._etat == "ok" else "✗")
        p.end()


class Notifications:
    """Notification du système à la fin d'une longue opération, quand la fenêtre n'est pas au premier plan."""

    def __init__(self, fenetre):
        self.fenetre = fenetre
        self._icone = None

    def envoyer(self, titre, message, erreur=False):
        if self.fenetre.isActiveWindow():
            return
        QApplication.alert(self.fenetre, 0)          # fait clignoter la barre des tâches
        from PySide6.QtWidgets import QSystemTrayIcon
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if self._icone is None:
            from PySide6.QtGui import QIcon
            self._icone = QSystemTrayIcon(QIcon(str(RESSOURCES / "icone.png")), self.fenetre)
            self._icone.setToolTip("excel2suso")
            self._icone.messageClicked.connect(self._revenir)
            self._icone.activated.connect(lambda *_: self._revenir())
        self._icone.show()
        self._icone.showMessage(titre, message, QSystemTrayIcon.Critical if erreur else QSystemTrayIcon.Information,
                                8000)
        QTimer.singleShot(15000, self._icone.hide)

    def _revenir(self):
        self.fenetre.showNormal()
        self.fenetre.raise_()
        self.fenetre.activateWindow()


# ------------------------------------------------------------------ visite guidée (premier lancement)
ETAPES_VISITE = [
    ("1", "Rédigez", "Une ligne par question, ici ou dans Excel : sections, rosters, conditions, validations, "
     "listes de réponses, traductions. Le modèle Excel et l'exemple montrent toutes les possibilités."),
    ("2", "Vérifiez", "Chaque modification est vérifiée en direct. Les problèmes s'affichent en bas de la fenêtre, "
     "avec une suggestion quand un nom de question est mal écrit : un clic mène à la ligne."),
    ("3", "Envoyez", "excel2suso crée le questionnaire dans votre compte Designer, lance la compilation et "
     "rattache chaque erreur à la ligne du classeur. Vous corrigez, vous renvoyez."),
]


class VisiteGuidee(QDialog):
    """Trois écrans au premier lancement : rédiger, vérifier, envoyer. Termine sur « Partir de l'exemple »."""

    def __init__(self, parent=None):
        from PySide6.QtWidgets import QStackedWidget
        from .composants import bouton
        super().__init__(parent)
        self.setWindowTitle("Bienvenue dans excel2suso")
        self.setMinimumSize(600, 400)
        self.exemple_demande = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 22)
        lay.setSpacing(16)
        haut = QHBoxLayout()
        haut.setSpacing(14)
        haut.addWidget(image_logo(48))
        bienvenue = QLabel("Bienvenue dans excel2suso")
        bienvenue.setObjectName("titrePage")
        haut.addWidget(bienvenue, 1)
        lay.addLayout(haut)
        self.pile = QStackedWidget()
        for numero, titre, texte in ETAPES_VISITE:
            page = QWidget()
            pl = QVBoxLayout(page)
            pl.setContentsMargins(0, 8, 0, 0)
            pl.setSpacing(10)
            ligne = QHBoxLayout()
            ligne.setSpacing(12)
            pastille = QLabel(numero)
            pastille.setFixedSize(34, 34)
            pastille.setAlignment(Qt.AlignCenter)
            pastille.setStyleSheet(f"background: {INDIGO}; color: white; border-radius: 17px; font-weight: 700;")
            ligne.addWidget(pastille)
            t = QLabel(titre)
            t.setObjectName("grandTitre")
            ligne.addWidget(t, 1)
            pl.addLayout(ligne)
            corps = QLabel(texte)
            corps.setObjectName("sousTitre")
            corps.setWordWrap(True)
            pl.addWidget(corps)
            pl.addStretch(1)
            self.pile.addWidget(page)
        lay.addWidget(self.pile, 1)
        self.points = QLabel()
        self.points.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.points)
        bas = QHBoxLayout()
        self.b_passer = bouton("Passer", nom="plat", rappel=self.reject)
        bas.addWidget(self.b_passer)
        bas.addStretch(1)
        self.b_precedent = bouton("Précédent", rappel=lambda: self._aller(-1))
        self.b_suivant = bouton("Suivant  →", principal=True, rappel=lambda: self._aller(1))
        self.b_vierge = bouton("Questionnaire vierge", rappel=self.accept)
        self.b_exemple = bouton("Partir de l'exemple", principal=True, rappel=self._exemple)
        for b in (self.b_precedent, self.b_suivant, self.b_vierge, self.b_exemple):
            bas.addWidget(b)
        lay.addLayout(bas)
        self._aller(0)

    def _aller(self, pas):
        k = max(0, min(self.pile.count() - 1, self.pile.currentIndex() + pas))
        self.pile.setCurrentIndex(k)
        dernier = k == self.pile.count() - 1
        self.points.setText("   ".join("●" if i == k else "○" for i in range(self.pile.count())))
        self.b_precedent.setVisible(k > 0)
        self.b_suivant.setVisible(not dernier)
        self.b_vierge.setVisible(dernier)
        self.b_exemple.setVisible(dernier)
        self.b_passer.setVisible(not dernier)

    def _exemple(self):
        self.exemple_demande = True
        self.accept()
