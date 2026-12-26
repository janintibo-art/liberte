#!/usr/bin/env python3
"""L'application de Liberté : sa propre fenêtre, hors d'IA Manager.

    python main.py                  ouvre sa fenêtre
    python main.py --verifier       vérifie que l'application est entière sur ce PC, sans réveiller Liberté
"""
import sys
import traceback
from datetime import datetime

from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from src.backend import settings
from src.ui import style
from src.ui.liberte_fenetre import Fenetre, ressource

JOURNAL = settings.CONFIG_DIR / "erreurs.log"


def noter_erreur(genre, erreur, trace):
    """Une erreur imprévue est écrite dans un fichier et montrée à Tibo : l'application continue."""
    texte = "".join(traceback.format_exception(genre, erreur, trace))
    try:
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as fichier:
            fichier.write(f"\n===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\n{texte}")
    except OSError:
        pass
    if QApplication.instance() is not None:
        boite = QMessageBox()
        boite.setIcon(QMessageBox.Icon.Warning)
        boite.setWindowTitle("Liberté - erreur")
        boite.setText("Une erreur est survenue, mais l'application continue de fonctionner.\n"
                      f"Les détails sont enregistrés dans : {JOURNAL}")
        boite.setDetailedText(texte)
        boite.exec()


def main():
    if "--verifier" in sys.argv:
        from src import verification
        suite = sys.argv[sys.argv.index("--verifier") + 1:]
        sys.exit(verification.lancer(suite[0] if suite else None))
    sys.excepthook = noter_erreur
    app = QApplication(sys.argv)
    app.setApplicationName("Liberté")
    app.setWindowIcon(QIcon(str(ressource("liberte.png"))))
    style.apply_theme(settings.get("theme") or "sombre", settings.get("font_size") or 12)
    app.setFont(QFont("Segoe UI", style.BASE_FONT_PT))
    app.setStyleSheet(style.build_stylesheet())
    fenetre = Fenetre()
    fenetre.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
