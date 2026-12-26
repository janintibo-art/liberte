"""Les couleurs et la feuille de style de l'application de Liberté : nuit ou jour, taille des lettres réglable.

Les couleurs sont des variables du module : apply_theme() les change, et tout ce qui est affiché ensuite (la
feuille de style, la conversation, son code) prend les nouvelles valeurs.
"""

BASE_FONT_PT = 12

THEMES = {
    "sombre": {
        "ACCENT": "#58c79b", "ACCENT_HOVER": "#76d8b0", "ACCENT_TEXT": "#0c1512", "BG": "#15171c", "RAIL": "#0f1115",
        "SURFACE": "#1d2027", "SURFACE_2": "#272b34", "BORDER": "#323743", "TEXT": "#e9eaef", "TEXT_MUTED": "#9aa0b1",
        "GREEN": "#58c79b", "ORANGE": "#f0a941", "RED": "#ef6461", "CODE_BG": "#0c0d11", "CODE_FG": "#e4e6ee",
        "INLINE_CODE_BG": "#272b34", "BULLE": "#272b34", "BULLE_CLAUDE": "#2a2638",
    },
    "clair": {
        "ACCENT": "#1f8a63", "ACCENT_HOVER": "#18744f", "ACCENT_TEXT": "#ffffff", "BG": "#f7f6f2", "RAIL": "#eeede7",
        "SURFACE": "#ffffff", "SURFACE_2": "#e9e7df", "BORDER": "#d8d6cc", "TEXT": "#20221f", "TEXT_MUTED": "#62675f",
        "GREEN": "#1f8a63", "ORANGE": "#a86400", "RED": "#c43c3c", "CODE_BG": "#efeee8", "CODE_FG": "#20221f",
        "INLINE_CODE_BG": "#e6e5de", "BULLE": "#e9e7df", "BULLE_CLAUDE": "#e8e3f3",
    },
}

CURRENT_THEME = "sombre"
ACCENT = ACCENT_HOVER = ACCENT_TEXT = BG = RAIL = SURFACE = SURFACE_2 = BORDER = TEXT = TEXT_MUTED = ""
GREEN = ORANGE = RED = CODE_BG = CODE_FG = INLINE_CODE_BG = BULLE = BULLE_CLAUDE = ""


def apply_theme(name: str = "sombre", font_pt: int = 12) -> None:
    """Change les couleurs et la taille des lettres (à faire suivre de app.setStyleSheet(build_stylesheet()))."""
    global CURRENT_THEME, BASE_FONT_PT
    CURRENT_THEME = name if name in THEMES else "sombre"
    try:
        BASE_FONT_PT = max(9, min(20, int(font_pt)))
    except (TypeError, ValueError):
        BASE_FONT_PT = 12
    globals().update(THEMES[CURRENT_THEME])


def build_stylesheet() -> str:
    petit, grand = max(8, BASE_FONT_PT - 2), BASE_FONT_PT + 5
    return f"""
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "Segoe UI", "Inter", "Arial";
    font-size: {BASE_FONT_PT}pt;
}}
QMainWindow, QDialog {{ background-color: {BG}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {SURFACE_2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px; }}

QFrame#Rail {{ background-color: {RAIL}; border: none; border-right: 1px solid {BORDER}; }}
QFrame#Rail QWidget {{ background-color: transparent; }}
QFrame#Cote {{ background-color: {RAIL}; border: none; border-left: 1px solid {BORDER}; }}
QFrame#Cote QWidget {{ background-color: transparent; }}
QLabel#Nom {{ font-size: {BASE_FONT_PT + 4}pt; font-weight: 600; }}
QLabel#Humeur {{ color: {TEXT_MUTED}; font-size: {petit}pt; }}
QLabel#Rubrique {{ color: {TEXT_MUTED}; font-size: {petit}pt; font-weight: 600; padding: 10px 10px 2px 10px; }}
QLabel#Title {{ font-size: {grand}pt; font-weight: 600; }}
QLabel#Entete {{ font-size: {BASE_FONT_PT + 1}pt; font-weight: 600; }}
QLabel#Muted {{ color: {TEXT_MUTED}; }}
QLabel#Status {{ color: {TEXT_MUTED}; font-style: italic; padding: 2px 6px; }}
QLabel#Note {{ color: {TEXT_MUTED}; font-size: {petit}pt; }}

QPushButton {{
    background-color: {SURFACE_2}; color: {TEXT}; border: 1px solid {BORDER}; border-radius: 8px; padding: 7px 14px;
}}
QPushButton:hover {{ border-color: {TEXT_MUTED}; }}
QPushButton:pressed {{ background-color: {BORDER}; }}
QPushButton:disabled {{ color: {TEXT_MUTED}; background-color: {SURFACE}; border-color: {SURFACE_2}; }}
QPushButton:focus {{ border: 1px solid {ACCENT}; }}
QPushButton#Primary {{ background-color: {ACCENT}; color: {ACCENT_TEXT}; border: 1px solid {ACCENT}; font-weight: 600; }}
QPushButton#Primary:hover {{ background-color: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#Primary:disabled {{ background-color: {SURFACE_2}; color: {TEXT_MUTED}; border-color: {SURFACE_2}; }}
QPushButton#Lien {{
    background-color: transparent; border: 1px solid transparent; border-radius: 8px; padding: 8px 10px; text-align: left;
}}
QPushButton#Lien:hover {{ background-color: {SURFACE_2}; }}
QPushButton#Lien:checked {{ background-color: {SURFACE_2}; }}
QPushButton#Lien:focus {{ border: 1px solid {ACCENT}; }}
QPushButton#Discret {{ background-color: transparent; border: 1px solid {BORDER}; color: {TEXT_MUTED}; padding: 6px 12px; }}
QPushButton#Discret:hover {{ color: {TEXT}; border-color: {TEXT_MUTED}; }}
QPushButton#Discret:checked {{ color: {TEXT}; background-color: {SURFACE_2}; border-color: {SURFACE_2}; }}
QPushButton#Discret:disabled {{ color: {BORDER}; border-color: {SURFACE_2}; background-color: transparent; }}
QPushButton#Envoi {{
    background-color: {ACCENT}; color: {ACCENT_TEXT}; border: none; border-radius: 18px; font-size: {BASE_FONT_PT + 5}pt;
    font-weight: 700; padding: 0px; min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px;
}}
QPushButton#Envoi:hover {{ background-color: {ACCENT_HOVER}; }}
QPushButton#Envoi:disabled {{ background-color: {SURFACE_2}; color: {TEXT_MUTED}; }}

QFrame#Composeur {{ background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 18px; }}
QFrame#Composeur[actif="true"] {{ border: 1px solid {ACCENT}; }}
QPlainTextEdit#Saisie {{ background-color: transparent; border: none; padding: 2px; font-size: {BASE_FONT_PT + 1}pt; }}
QTextBrowser#Fil {{ background-color: transparent; border: none; }}
QFrame#Card {{ background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#Card QLabel {{ background: transparent; }}
QFrame#Accueil {{ background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 16px; }}
QFrame#Accueil QLabel {{ background: transparent; }}

QListWidget, QTextEdit, QTextBrowser, QComboBox, QLineEdit, QPlainTextEdit {{
    background-color: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px;
    selection-background-color: {ACCENT}; selection-color: {ACCENT_TEXT};
}}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {ACCENT}; }}
QComboBox:disabled {{ color: {TEXT_MUTED}; border-color: {SURFACE_2}; }}
QListWidget::item {{ padding: 6px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {SURFACE_2}; color: {TEXT}; }}
QListWidget#Jours {{ background-color: transparent; border: none; padding: 0px 12px; outline: 0; }}
QListWidget#Jours::item {{ padding: 7px 0px; }}
QListWidget#Jours::item:hover {{ color: {ACCENT_HOVER}; background: transparent; }}
QListWidget#Jours::item:selected {{ color: {ACCENT}; background: transparent; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; border: 1px solid {BORDER}; selection-background-color: {SURFACE_2};
    selection-color: {TEXT}; }}
QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{
    width: 15px; height: 15px; border: 1px solid {TEXT_MUTED}; border-radius: 4px; background: transparent;
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border: 1px solid {ACCENT}; image: none; }}
QCheckBox::indicator:disabled {{ border-color: {BORDER}; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {BORDER}; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: transparent; color: {TEXT_MUTED}; padding: 8px 12px; border: none; border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}

QProgressBar {{ background: {SURFACE_2}; border: none; border-radius: 6px; height: 12px; text-align: center; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 6px; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 4px; min-width: 30px; }}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {{ background: {TEXT_MUTED}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; height: 0px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QSplitter::handle {{ background: {BORDER}; }}
QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 6px; }}
QMenu::item {{ padding: 8px 20px; border-radius: 6px; }}
QMenu::item:selected {{ background: {SURFACE_2}; color: {TEXT}; }}
"""


apply_theme()
