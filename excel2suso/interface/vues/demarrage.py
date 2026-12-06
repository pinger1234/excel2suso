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
