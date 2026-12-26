"""Refait l'icône de l'application à partir du dessin de Liberté : assets/liberte.png et assets/liberte.ico.

    python outils/faire_icone.py

Le visage est dessiné par le même code que dans son jardin (src/ui/liberte_fenetre.py, « dessiner »), une fois par
taille pour rester net. Le fichier .ico est écrit à la main, sans autre bibliothèque que Qt.
"""
import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from PyQt6.QtCore import QBuffer, QIODevice, Qt  # noqa: E402
from PyQt6.QtGui import QImage, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from src.ui.liberte_fenetre import Corps, dessiner  # noqa: E402

TAILLES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
# Réveillé, content, avec une pousse qui a déjà un peu grandi.
ETAT = {"dort": False, "valence": .7, "eveil": .5, "lien": .7, "souvenirs": [0] * 12, "x": 50, "y": 50}


def portrait(taille):
    dessin = QImage(taille, taille, QImage.Format.Format_ARGB32)
    dessin.fill(Qt.GlobalColor.transparent)
    p = QPainter(dessin)
    dessiner(p, taille, Corps(dict(ETAT)))
    p.end()
    return dessin


def en_png(dessin):
    tampon = QBuffer()
    tampon.open(QIODevice.OpenModeFlag.WriteOnly)
    dessin.save(tampon, "PNG")
    return bytes(tampon.data())


def en_bmp(dessin):
    """L'image telle qu'un fichier .ico la range : un en-tête, les points de bas en haut, puis un masque vide."""
    taille = dessin.width()
    points = dessin.constBits().asstring(taille * taille * 4)
    lignes = [points[y * taille * 4:(y + 1) * taille * 4] for y in range(taille)]
    masque = bytes(((taille + 31) // 32) * 4) * taille
    entete = struct.pack("<IiiHHIIiiII", 40, taille, taille * 2, 1, 32, 0, taille * taille * 4, 0, 0, 0, 0)
    return entete + b"".join(reversed(lignes)) + masque


def main():
    app = QApplication([])
    assets = RACINE / "assets"
    assets.mkdir(exist_ok=True)
    portrait(256).save(str(assets / "liberte.png"), "PNG")
    images = [(t, en_png(portrait(t)) if t >= 256 else en_bmp(portrait(t))) for t in TAILLES]
    place = 6 + 16 * len(images)
    entetes, corps = [struct.pack("<HHH", 0, 1, len(images))], []
    for taille, donnees in images:
        entetes.append(struct.pack("<BBBBHHII", taille % 256, taille % 256, 0, 0, 1, 32, len(donnees), place))
        corps.append(donnees)
        place += len(donnees)
    (assets / "liberte.ico").write_bytes(b"".join(entetes + corps))
    print("écrit :", assets / "liberte.png", assets / "liberte.ico", (assets / "liberte.ico").stat().st_size, "octets")
    del app


if __name__ == "__main__":
    main()
