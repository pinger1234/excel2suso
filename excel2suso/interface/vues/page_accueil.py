"""Page d'accueil : démarrer (vierge, exemple, fichier), fichiers récents, modèle Excel."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from .composants import Carte, CarteCliquable, bouton, etiquette


class PageAccueil(QScrollArea):
    def __init__(self, fenetre):
        super().__init__()
        self.fenetre = fenetre
        self.setWidgetResizable(True)
        contenu = QWidget()
        self.setWidget(contenu)
        externe = QHBoxLayout(contenu)
        colonne = QVBoxLayout()
        colonne.setSpacing(16)
        externe.addStretch(1)
        externe.addLayout(colonne, 8)
        externe.addStretch(1)

        colonne.addSpacing(26)
        tete = QHBoxLayout()
        tete.setSpacing(20)
        from .demarrage import image_logo
        tete.addWidget(image_logo(72), 0, Qt.AlignTop)
        titres = QVBoxLayout()
        titres.setSpacing(4)
        self.salut = etiquette("Bienvenue dans excel2suso", "grandTitre")
        titres.addWidget(self.salut)
        titres.addWidget(etiquette("Rédigez votre questionnaire ici ou dans Excel, vérifiez-le en direct, puis "
                                   "envoyez-le au Designer de Survey Solutions en un clic.", "sousTitre", True))
        tete.addLayout(titres, 1)
        colonne.addLayout(tete)
        colonne.addSpacing(8)

        self.recents = Carte("Reprendre")
        self.liste_recents = QVBoxLayout()
        self.liste_recents.setSpacing(2)
        self.recents.corps.addLayout(self.liste_recents)
        colonne.addWidget(self.recents)

        grille = QGridLayout()
        grille.setSpacing(12)
        cartes = [
            ("✚", "Nouveau questionnaire", "Une page blanche avec une première section.", fenetre.nouveau),
            ("📂\ufe0e", "Ouvrir un classeur…", "Un fichier .xlsx rempli à partir du modèle (Ctrl+O).", fenetre.ouvrir),
            ("✨\ufe0e", "Partir de l'exemple", "Un questionnaire complet qui montre toutes les possibilités.",
             fenetre.exemple),
            ("⬇", "Télécharger le modèle Excel", "Pour remplir le questionnaire dans Excel, puis l'ouvrir ici.",
             fenetre.telecharger_modele),
            ("⇅", "Importer depuis le Designer…", "Lit tout un questionnaire existant de votre compte et le "
             "convertit en classeur, sans rien deviner.", fenetre.importer_designer),
            ("⇩", "Récupérer depuis Headquarters…", "Un questionnaire importé sur votre serveur Headquarters, même "
             "absent de votre compte Designer.", fenetre.importer_headquarters),
            ("⇪", "Importer un PDF du Designer…", "Pour un questionnaire auquel vous n'avez pas accès : "
             "conversion de son export PDF.", fenetre.importer_pdf),
            ("⇄", "Convertir un formulaire ODK / KoboToolbox…", "Un formulaire XLSForm (ODK, KoboToolbox, SurveyCTO…) "
             "converti en questionnaire Survey Solutions.", fenetre.convertir_odk),
            ("⇆", "Récupérer depuis KoboToolbox…", "Un formulaire de votre compte KoboToolbox, avec ses fichiers "
             "joints, converti en questionnaire Survey Solutions.", fenetre.importer_kobo),
        ]
        for k, (symbole, titre, texte, action) in enumerate(cartes):
            carte = CarteCliquable(symbole, titre, texte, "carteSurvol")
            carte.clique.connect(action)
            grille.addWidget(carte, k // 2, k % 2, 1, 2 if k == len(cartes) - 1 and len(cartes) % 2 else 1)
        colonne.addLayout(grille)

        astuces = Carte("Astuces")
        for texte in ("Glissez un classeur .xlsx, un formulaire ODK / KoboToolbox ou l'export PDF d'un "
                      "questionnaire sur la fenêtre pour l'ouvrir.",
                      "Ctrl+Z / Ctrl+Y : annuler et rétablir, sur toutes les pages.",
                      "Dans la liste des questions : glissez-déposez pour réordonner, Ctrl+F pour chercher.",
                      "Dans les tableaux : copiez des cellules dans Excel puis Ctrl+V.",
                      "Les problèmes s'affichent en bas de la fenêtre : cliquez dessus pour aller à la ligne."):
            astuces.corps.addWidget(etiquette("•  " + texte, "aide", True))
        colonne.addWidget(astuces)
        colonne.addStretch(1)

    def rafraichir(self):
        while self.liste_recents.count():
            w = self.liste_recents.takeAt(0).widget()
            if w:
                w.deleteLater()
        fichiers = self.fenetre.reglages.fichiers_recents()
        self.recents.setVisible(bool(fichiers))
        self.salut.setText(f"{salutation()} — on reprend ?" if fichiers else "Bienvenue dans excel2suso")
        for chemin in fichiers[:5]:
            p = Path(chemin)
            b = bouton(f"📄\ufe0e   {p.name}      {date_relative(p)}   ·   {p.parent}", nom="plat", info=chemin,
                       rappel=lambda _=False, c=chemin: self.fenetre.ouvrir(c))
            b.setStyleSheet("text-align: left;")
            self.liste_recents.addWidget(b)


def salutation(maintenant=None):
    heure = (maintenant or datetime.now()).hour
    return "Bonjour" if 5 <= heure < 18 else "Bonsoir"


def date_relative(chemin, maintenant=None):
    """« modifié aujourd'hui à 15:40 », « hier à 09:12 », « le 28/11/2026 »."""
    try:
        quand = datetime.fromtimestamp(Path(chemin).stat().st_mtime)
    except OSError:
        return ""
    maintenant = maintenant or datetime.now()
    jours = (maintenant.date() - quand.date()).days
    if jours == 0:
        return f"modifié aujourd'hui à {quand:%H:%M}"
    if jours == 1:
        return f"modifié hier à {quand:%H:%M}"
    return f"modifié le {quand:%d/%m/%Y}"
