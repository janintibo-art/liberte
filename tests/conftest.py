"""Une seule application Qt pour tous les essais, tenue du premier au dernier et habillée comme la vraie.

Sans personne pour la tenir, Python l'efface, et elle emporte ses fenêtres avec elle : un essai qui ferme ensuite la
sienne tombe sur un écran déjà parti. Et quand on lui retire sa feuille de style pour la remettre plus tard, Qt garde la
trace d'objets effacés : tout s'arrête net au changement suivant. La vraie application ne fait ni l'un ni l'autre."""
import gc
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def habiller(app):
    from src.ui import style
    style.apply_theme("sombre", 12)
    if app.styleSheet() != style.build_stylesheet():
        app.setStyleSheet(style.build_stylesheet())


@pytest.fixture(scope="session")
def application():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture(autouse=True)
def ecran(application):
    """Chaque essai commence avec le même écran, quoi qu'ait changé le précédent. Ses fenêtres fermées partent avec
    lui : personne ne le fait ici à la place de la boucle de Qt, et elles s'entasseraient."""
    from PyQt6.QtCore import QEvent
    habiller(application)
    yield
    application.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    if application.topLevelWidgets():
        gc.collect()
