"""Thèmes clair et sombre : palette de couleurs et feuille de style Qt (QSS)."""

PALETTES = {
    "clair": {
        "fond": "#f6f7fb", "surface": "#ffffff", "surface2": "#f1f3f8", "bord": "#e3e6ee",
        "texte": "#1f2430", "texte2": "#5b6475", "texte3": "#646c7e", "sur_accent": "white",
        "accent": "#4f46e5", "accent_survol": "#4338ca", "accent_doux": "#eef0ff",
        "ok": "#047857", "ok_doux": "#e7f8f1", "err": "#dc2626", "err_doux": "#fdecec",
        "avert": "#d97706", "avert_doux": "#fff6e5", "barre": "#1e1b4b", "barre_texte": "#c7c9f5",
        "barre_actif": "#312e81", "selection": "#e0e3ff",
    },
    "sombre": {
        "fond": "#14161c", "surface": "#1c1f27", "surface2": "#242833", "bord": "#2e3340",
        "texte": "#e7e9ef", "texte2": "#a3aabb", "texte3": "#9098ab", "sur_accent": "#0e0f14",
        "accent": "#818cf8", "accent_survol": "#a5b4fc", "accent_doux": "#272a4a",
        "ok": "#34d399", "ok_doux": "#15302a", "err": "#f87171", "err_doux": "#3a1d20",
        "avert": "#fbbf24", "avert_doux": "#3a2f14", "barre": "#0e0f14", "barre_texte": "#9aa0b4",
        "barre_actif": "#272a4a", "selection": "#2d3160",
    },
}


FAMILLES_ICONES = []        # polices d'icônes chargées (communes avec l'application web)


def charger_polices_icones():
    """Charge les polices d'icônes embarquées (ressources/polices) et renvoie leurs familles, dans l'ordre.
    Elles ne contiennent que les symboles de l'interface : placées en tête, elles les dessinent à l'identique
    sur tous les systèmes et dans l'application web ; le texte garde la police du système."""
    if FAMILLES_ICONES:
        return list(FAMILLES_ICONES)
    from pathlib import Path
    from PySide6.QtGui import QFontDatabase
    dossier = Path(__file__).resolve().parents[1] / "ressources" / "polices"
    for f in sorted(dossier.glob("x2s-icones-*.ttf"), key=lambda p: int(p.stem.rsplit("-", 1)[1])):
        ident = QFontDatabase.addApplicationFont(str(f))
        if ident >= 0:
            FAMILLES_ICONES.extend(QFontDatabase.applicationFontFamilies(ident))
    # Les emoji de l'interface sont suivis du sélecteur de présentation texte (U+FE0E) : Qt 6.9+ les dessine
    # alors comme du texte, avec ces polices et la couleur du texte, et non avec la police emoji du système.
    return list(FAMILLES_ICONES)


def police_application():
    """Police de l'application : celle du système pour le texte, précédée des polices d'icônes embarquées.
    Utilisée par l'application et par les scripts de captures, pour un rendu identique."""
    import sys
    from PySide6.QtGui import QFont
    police = QFont("Segoe UI" if sys.platform.startswith("win") else "Inter")
    police.setStyleHint(QFont.SansSerif)
    police.setPointSize(10)
    police.setFamilies(charger_polices_icones() + police.families())
    return police


def palette(nom):
    return PALETTES.get(nom, PALETTES["clair"])


def feuille_de_style(nom):
    c = palette(nom)
    POLICES_ICONES_QSS = "".join(f'"{f}",' for f in FAMILLES_ICONES)
    return f"""
* {{ font-size: 10pt; }}
QWidget {{ color: {c['texte']}; }}
QMainWindow, #fond {{ background: {c['fond']}; }}
/* boîtes de dialogue : fond et texte du thème, quel que soit le mode clair/sombre du système */
QDialog, QMessageBox, QInputDialog, QFileDialog {{ background: {c['surface']}; color: {c['texte']}; }}
QMessageBox QLabel, QInputDialog QLabel, QDialog QLabel {{ color: {c['texte']}; background: transparent; }}
QMessageBox QPushButton, QInputDialog QPushButton {{ min-width: 90px; }}
QToolTip {{ background: {c['texte']}; color: {c['surface']}; border: none; padding: 6px 8px; border-radius: 6px; }}

/* --- barre latérale --- */
#barreLaterale {{ background: {c['barre']}; }}
#barreLaterale QLabel {{ color: {c['barre_texte']}; }}
#logo {{ color: white; font-size: 14pt; font-weight: 700; padding: 0; }}
#sousLogo {{ color: {c['barre_texte']}; font-size: 8.5pt; padding: 2px 18px 14px 18px; }}
#navigation {{ background: transparent; border: none; outline: none; }}
#navigation::item {{ color: {c['barre_texte']}; padding: 9px 14px; margin: 1px 10px; border-radius: 8px; }}
#navigation::item:hover {{ background: rgba(255,255,255,0.06); color: white; }}
#navigation::item:selected {{ background: {c['barre_actif']}; color: white; }}
#titreNav {{ color: {c['texte3']}; font-size: 8pt; font-weight: 600; padding: 14px 24px 4px 24px; }}

/* --- en-tête --- */
#entete {{ background: {c['surface']}; border-bottom: 1px solid {c['bord']}; }}
#titrePage {{ font-size: 15pt; font-weight: 700; }}
#nomFichier {{ color: {c['texte2']}; }}

/* --- cartes et textes --- */
#carte, QFrame#carte {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 12px; }}
#carteSurvol {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 12px; }}
#carteSurvol:hover {{ border-color: {c['accent']}; background: {c['accent_doux']}; }}
#titreCarte {{ font-size: 11pt; font-weight: 600; }}
#titreSection {{ color: {c['texte3']}; font-size: 8.5pt; font-weight: 700; }}
#aide {{ color: {c['texte2']}; }}
#aideChamp {{ color: {c['texte3']}; font-size: 8.5pt; }}
#grandTitre {{ font-size: 22pt; font-weight: 700; }}
#sousTitre {{ color: {c['texte2']}; font-size: 11pt; }}
#lien {{ color: {c['accent']}; }}

/* --- puces d'état --- */
#puceOk {{ background: {c['ok_doux']}; color: {c['ok']}; padding: 4px 12px; font-weight: 600; }}
#puceErr {{ background: {c['err_doux']}; color: {c['err']}; padding: 4px 12px; font-weight: 600; }}
#puceNeutre {{ background: {c['surface2']}; color: {c['texte2']}; padding: 4px 12px; font-weight: 600; }}

/* --- boutons --- */
QPushButton, QToolButton {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 8px;
    padding: 7px 14px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {c['accent']}; color: {c['accent']}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {c['accent_doux']}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {c['texte3']}; border-color: {c['bord']}; background: {c['surface2']}; }}
QPushButton#principal {{ background: {c['accent']}; color: {c['sur_accent']}; border: none; font-weight: 600; }}
QPushButton#principal:hover {{ background: {c['accent_survol']}; color: {c['sur_accent']}; }}
QPushButton#principal:disabled {{ background: {c['texte3']}; color: {c['surface']}; }}
QPushButton#danger:hover {{ border-color: {c['err']}; color: {c['err']}; }}
QToolButton#plat, QPushButton#plat {{ background: transparent; border: none; padding: 6px 8px; }}
QToolButton#plat:hover, QPushButton#plat:hover {{ background: {c['surface2']}; color: {c['texte']}; }}
QToolButton::menu-indicator {{ image: none; }}

/* --- champs --- */
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{ background: {c['surface']}; border: 1px solid {c['bord']};
    border-radius: 8px; padding: 6px 8px; selection-background-color: {c['accent']}; selection-color: white; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 2px solid {c['accent']}; }}
QLineEdit[erreur="true"], QPlainTextEdit[erreur="true"] {{ border: 2px solid {c['err']}; background: {c['err_doux']}; }}
QLineEdit#recherche {{ background: {c['surface2']}; border: 1px solid transparent; border-radius: 16px; padding: 6px 12px; }}
QLineEdit#recherche:focus {{ background: {c['surface']}; border-color: {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 8px;
    selection-background-color: {c['accent_doux']}; selection-color: {c['texte']}; padding: 4px; outline: none; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 2px solid {c['texte3']}; background: {c['surface']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}

/* --- listes et tableaux --- */
QListView, QTableView, QTreeView {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 10px;
    outline: none; alternate-background-color: {c['surface2']}; }}
QListView#listeQuestions {{ border: none; border-radius: 0; }}
QListWidget#completion {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 0; outline: none; }}
QListWidget#completion::item {{ border-radius: 6px; margin: 1px 3px; }}
QListWidget#completion::item:selected {{ background: {c['accent_doux']}; color: {c['texte']}; }}
QTableView {{ gridline-color: {c['bord']}; selection-background-color: {c['selection']}; selection-color: {c['texte']}; }}
QHeaderView::section {{ background: {c['surface2']}; color: {c['texte2']}; border: none; border-bottom: 1px solid {c['bord']};
    border-right: 1px solid {c['bord']}; padding: 6px 8px; font-weight: 600; }}
QTableCornerButton::section {{ background: {c['surface2']}; border: none; }}

/* --- divers --- */
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['bord']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['texte3']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['bord']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QSplitter::handle {{ background: {c['bord']}; }}
QProgressBar {{ background: {c['surface2']}; border: none; border-radius: 5px; height: 10px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['bord']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 26px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['accent_doux']}; color: {c['texte']}; }}
QMenu::separator {{ height: 1px; background: {c['bord']}; margin: 5px 8px; }}
QMenu::section {{ color: {c['texte3']}; font-size: 8pt; font-weight: 700; padding: 6px 12px 2px 12px; }}
#toast {{ background: {c['texte']}; color: {c['surface']}; border-radius: 10px; padding: 10px 16px; }}
#toastErr {{ background: {c['err']}; color: white; border-radius: 10px; padding: 10px 16px; }}
#panneauProblemes {{ background: {c['surface']}; border-top: 1px solid {c['bord']}; }}
#journal {{ background: {c['surface2']}; border: none; border-radius: 10px; font-family: {POLICES_ICONES_QSS}"Consolas","Menlo","DejaVu Sans Mono",monospace; font-size: 9pt; }}
#carteMode {{ background: {c['surface']}; border: 2px solid {c['bord']}; border-radius: 12px; }}
#carteMode[actif="true"] {{ border-color: {c['accent']}; background: {c['accent_doux']}; }}
#etapeNum {{ background: {c['accent']}; color: white; border-radius: 13px; font-weight: 700; }}
"""


def appliquer(app, nom):
    """Applique le thème à toute l'application : palette Qt (utilisée par les boîtes de dialogue et les
    éléments natifs), mode clair/sombre demandé au système, puis feuille de style."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPalette

    c = palette(nom)
    try:  # Qt 6.8+ : ne pas suivre le mode sombre de Windows/macOS quand le thème clair est choisi
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark if nom == "sombre" else Qt.ColorScheme.Light)
    except AttributeError:
        pass
    p = QPalette()
    roles = {
        QPalette.Window: c["surface"], QPalette.WindowText: c["texte"], QPalette.Base: c["surface"],
        QPalette.AlternateBase: c["surface2"], QPalette.Text: c["texte"], QPalette.Button: c["surface"],
        QPalette.ButtonText: c["texte"], QPalette.ToolTipBase: c["texte"], QPalette.ToolTipText: c["surface"],
        QPalette.Highlight: c["accent"], QPalette.HighlightedText: "#ffffff", QPalette.PlaceholderText: c["texte3"],
        QPalette.Link: c["accent"], QPalette.BrightText: c["err"],
    }
    for role, couleur in roles.items():
        p.setColor(role, QColor(couleur))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(c["texte3"]))
    app.setPalette(p)
    app.setStyleSheet(feuille_de_style(nom))
