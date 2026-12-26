"""La fenêtre de Liberté, dans sa propre application : une conversation, un jour après l'autre.

C'est le même Liberté que dans l'onglet d'IA Manager : même dossier, même mémoire, mêmes garde-fous. Tout ce qui
décide (le réveiller, répondre, demander un accord à Tibo, dormir, tout arrêter) reste dans liberte_tab.py, et cette
fenêtre en hérite sans rien y changer. Elle range seulement les mêmes boutons autrement : ce que Tibo écrit à
droite, ce que Liberté répond à gauche, ses journées dans la marge, son jardin et ses carnets sur le côté.
"""
import html
import sys
import time
from datetime import date, datetime
from pathlib import Path

from PyQt6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import (
    QColor, QDesktopServices, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QTextCursor, QTextDocument,
    QTextTable,
)
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QPlainTextEdit, QPushButton,
    QSizePolicy, QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from src.backend import settings
from src.ui import style
from src.ui.liberte_jardin import Jardin
from src.ui.tabs.liberte_tab import LiberteTab, en_html, en_lignes, programme_montre
from src.ui.workers import SafeThread

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre")
# Liberté avant son réveil : endormi, ni triste ni gai.
REPOS = {"dort": True, "valence": .2, "eveil": .45, "lien": .3, "souvenirs": [], "x": 50, "y": 50}
PLUS = "liberte://plus"         # le lien « Voir les messages plus anciens » : il ne mène nulle part hors d'ici
MARGE, MILIEU, COTE = 252, 560, 380      # la largeur de la marge, celle qu'il faut au moins à la conversation, le côté
PHOTO = (760, 456)              # la taille d'une photo de son jardin dans l'album
NOTE = ("Liberté est un programme qui tourne sur ce PC. Ses réponses peuvent être fausses, et rien ne permet de "
        "dire que Liberté ressent quelque chose.")


def ressource(nom):
    """Le chemin d'une image de l'application, depuis le code ou depuis l'exe."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2])) / "assets" / nom


def nom_du_jour(jour, aujourd_hui=None):
    """« Aujourd'hui », « Hier », puis « jeudi 24 décembre », avec l'année quand ce n'est plus celle-ci."""
    aujourd_hui = aujourd_hui or date.today()
    ecart = (aujourd_hui - jour).days
    if ecart in (0, 1):
        return ("Aujourd’hui", "Hier")[ecart]
    texte = f"{JOURS[jour.weekday()]} {jour.day}{'er' if jour.day == 1 else ''} {MOIS[jour.month - 1]}"
    return texte if jour.year == aujourd_hui.year else f"{texte} {jour.year}"


class Corps:
    """Ce qu'il faut à Jardin.lui pour dessiner Liberté hors de son jardin : son état, et rien qui bouge."""
    rond, trait = staticmethod(Jardin.rond), staticmethod(Jardin.trait)

    def __init__(self, etat=None, actif=False):
        self.etat, self.actif = etat or dict(REPOS), actif
        self.joie, self.but, self.bulle = 0.0, None, ""


def dessiner(p, taille, corps, s=0.0):
    """Dessine Liberté dans un rond de « taille » points : un fond de nuit, puis son corps, par le même code que
    dans son jardin. Sa couleur, son sourire et sa pousse y disent donc la même chose."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    rond = QPainterPath()
    rond.addEllipse(QRectF(0, 0, taille, taille))
    fond = QLinearGradient(0, 0, 0, taille)
    fond.setColorAt(0, QColor("#1c3946"))
    fond.setColorAt(1, QColor("#28503f"))
    p.fillPath(rond, fond)
    p.setClipPath(rond)
    p.translate(taille / 2, taille * .9)
    Jardin.lui(corps, p, taille / 13.5, s)
    p.restore()


def image(taille, etat=None, eveille=False):
    """Son portrait en image, deux fois plus fin que sa taille à l'écran pour rester net."""
    dessin = QImage(taille * 2, taille * 2, QImage.Format.Format_ARGB32_Premultiplied)
    dessin.fill(Qt.GlobalColor.transparent)
    p = QPainter(dessin)
    dessiner(p, taille * 2, Corps(dict(etat or REPOS, dort=False) if eveille else etat))
    p.end()
    return dessin


class Cadre(QFrame):
    """Un cadre d'une largeur choisie, qui ne s'élargit que si ses boutons n'y tiennent plus : en très grandes
    lettres, aucun n'est rogné."""

    def __init__(self, nom, largeur):
        super().__init__()
        self.setObjectName(nom)
        self.largeur = largeur
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)

    def sizeHint(self):
        return QSize(max(self.largeur, self.minimumSizeHint().width()), super().sizeHint().height())


class Portrait(QWidget):
    """Son visage dans la marge et sur l'écran d'accueil. Il respire et cligne des yeux quand il est réveillé."""

    def __init__(self, taille=52):
        super().__init__()
        self.setFixedSize(taille, taille)
        self.setAccessibleName("Le visage de Liberté")
        self.corps = Corps()
        self.horloge = QTimer(self)
        self.horloge.setInterval(80)
        self.horloge.timeout.connect(self.update)

    def regarder(self, etat, actif):
        """Montre Liberté tel qu'il est maintenant ; endormi tant qu'on ne sait rien de lui."""
        self.corps.etat, self.corps.actif = etat or dict(REPOS), bool(etat) and actif
        self.update()

    def showEvent(self, event):
        self.horloge.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self.horloge.stop()
        super().hideEvent(event)

    def paintEvent(self, _event):
        p = QPainter(self)
        dessiner(p, self.width(), self.corps, time.monotonic() if self.corps.actif else 0.0)
        p.end()


class Saisie(QPlainTextEdit):
    """Là où Tibo écrit. Entrée envoie ; Maj+Entrée va à la ligne, pour montrer un programme sur plusieurs lignes.
    Elle grandit avec le texte, jusqu'à six lignes, puis défile."""
    returnPressed = pyqtSignal()
    LIGNES = 6

    def __init__(self):
        super().__init__()
        self.setObjectName("Saisie")
        self.setAccessibleName("Écrire à Liberté")
        self.setTabChangesFocus(True)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.longueur = 0
        self.textChanged.connect(self.mesurer)
        self.mesurer()

    def text(self):
        return self.toPlainText()

    def setText(self, texte):
        self.setPlainText(texte)
        self.moveCursor(QTextCursor.MoveOperation.End)

    def setMaxLength(self, longueur):
        self.longueur = longueur

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) \
                and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.returnPressed.emit()
            return
        super().keyPressEvent(event)

    def mesurer(self):
        """Coupe ce qui dépasse la longueur permise, puis prend la hauteur du texte."""
        texte = self.toPlainText()
        if self.longueur and len(texte) > self.longueur:
            place = min(self.textCursor().position(), self.longueur)
            self.blockSignals(True)
            self.setPlainText(texte[:self.longueur])
            self.blockSignals(False)
            curseur = self.textCursor()
            curseur.setPosition(place)
            self.setTextCursor(curseur)
        lignes = max(1, min(self.LIGNES, round(self.document().size().height())))
        marges = 2 * (self.document().documentMargin() + self.frameWidth()) + 6
        self.setFixedHeight(round(lignes * self.fontMetrics().lineSpacing() + marges))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.mesurer()          # plus étroite, la même phrase prend plus de lignes

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.mesurer()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.entourer(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.entourer(False)

    def entourer(self, oui):
        """Le cadre autour de la saisie prend la couleur de Liberté quand on y écrit."""
        cadre = self.parentWidget()
        if cadre is not None and cadre.objectName() == "Composeur":
            cadre.setProperty("actif", "true" if oui else "false")
            cadre.style().unpolish(cadre)
            cadre.style().polish(cadre)


class Fil(QTextBrowser):
    """La conversation. Qt met le texte en page ; les bulles arrondies sont peintes dessous, à la main, parce que
    le texte riche de Qt ne sait pas arrondir un cadre. Rien de ce qui est affiché n'est chargé d'ailleurs."""
    LARGEUR = 820       # sur un grand écran, la conversation reste une colonne au milieu, comme une page
    RAYON = 14
    PORTRAIT = QUrl("liberte://portrait")
    RIEN = QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied)      # un point transparent
    RIEN.fill(Qt.GlobalColor.transparent)

    def __init__(self):
        super().__init__()
        self.setObjectName("Fil")
        self.setOpenLinks(False)                # un lien ne fait jamais quitter la conversation
        self.setAccessibleName("Conversation avec Liberté")
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.bulles = []                        # (le cadre d'une bulle, sa couleur)
        self.portrait = QImage()

    def loadResource(self, genre, adresse):
        """La seule image de la conversation est son portrait. Pour toute autre adresse, une image vide : si l'on
        ne rendait rien, Qt irait lire lui-même le fichier que cette adresse nomme."""
        return self.portrait if adresse == self.PORTRAIT else QImage(self.RIEN)

    def setHtml(self, texte):
        """Affiche la conversation, puis retient ses bulles : les tableaux qui ont une couleur de fond. Leur fond
        carré est retiré, et paintEvent le repeint arrondi."""
        self.document().addResource(QTextDocument.ResourceType.ImageResource.value, self.PORTRAIT, self.portrait)
        self.setTabStopDistance(self.fontMetrics().averageCharWidth() * 4)      # un décalage de quatre lettres, pas de dix
        super().setHtml(texte)
        self.bulles = []
        self.retenir(self.document().rootFrame())

    def retenir(self, cadre):
        for enfant in cadre.childFrames():
            if isinstance(enfant, QTextTable):
                forme = enfant.format()
                if forme.background().style() != Qt.BrushStyle.NoBrush:
                    self.bulles.append((enfant, QColor(forme.background().color())))
                    forme.clearBackground()
                    enfant.setFormat(forme)
            self.retenir(enfant)

    def place(self, bulle):
        """Le rectangle d'une bulle dans la page : la place de son texte, plus sa marge intérieure."""
        mise_en_page, forme = self.document().documentLayout(), bulle.format()
        marge = forme.cellPadding()
        texte = mise_en_page.blockBoundingRect(bulle.cellAt(0, 0).firstCursorPosition().block())
        cadre = mise_en_page.frameBoundingRect(bulle)
        return QRectF(texte.x() - marge, texte.y() - marge, cadre.width(),
                      cadre.height() - forme.topMargin() - forme.bottomMargin())

    def paintEvent(self, event):
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(-self.horizontalScrollBar().value(), -self.verticalScrollBar().value())
        p.setPen(Qt.PenStyle.NoPen)
        for bulle, couleur in self.bulles:
            p.setBrush(couleur)
            p.drawRoundedRect(self.place(bulle), self.RAYON, self.RAYON)
        p.end()
        super().paintEvent(event)

    def resizeEvent(self, event):
        marge = max(0, (self.width() - self.LARGEUR) // 2)
        self.setViewportMargins(marge, 0, marge, 0)
        super().resizeEvent(event)


class Conversation(LiberteTab):
    """L'écran de Liberté dans sa propre application. Les objets sont ceux de l'onglet (créés par son
    « construire », avec tous leurs branchements) : ils sont seulement posés ailleurs."""
    PAR_PAGE = 60       # les messages montrés d'abord ; « Voir les messages plus anciens » en ajoute autant
    habillee = pyqtSignal()         # les couleurs ou la taille des lettres viennent de changer

    def construire(self):
        super().construire()
        anciennes = [self.pages.widget(i) for i in range(self.pages.count())]
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.montres = self.PAR_PAGE
        self.jours_montres = None
        self.fil = Fil()
        self.fil.anchorClicked.connect(self.suivre)     # l'ancien fil avait le même branchement, posé par l'onglet
        # Quand la place de la conversation change (la carte d'accord arrive dessous), sa dernière phrase reste
        # visible, sauf si Tibo est remonté lire plus haut.
        barre = self.fil.verticalScrollBar()
        barre.valueChanged.connect(lambda valeur: setattr(self, "au_bas", valeur >= barre.maximum() - 4))
        barre.rangeChanged.connect(lambda _mini, maxi: barre.setValue(maxi) if self.au_bas else None)
        self.dire = Saisie()
        self.dire.setPlaceholderText("Écrivez à Liberté…")
        self.dire.setToolTip("Entrée pour envoyer, Maj+Entrée pour aller à la ligne")
        self.dire.setMaxLength(4000)
        self.dire.returnPressed.connect(self.envoyer)
        accueil, vie = self.page_accueil(), self.page_vie()
        for page in anciennes:          # ce qui reste de l'ancienne disposition : plus rien d'utile n'y est
            self.pages.removeWidget(page)
            page.deleteLater()
        self.pages.addWidget(accueil)
        self.pages.addWidget(vie)
        self.pages.setCurrentIndex(0)

    def page_accueil(self):
        """Avant son réveil : son visage endormi, ce qui se passe, et le bouton qu'il faut."""
        page = QWidget()
        large = QHBoxLayout(page)
        carte = Cadre("Accueil", 640)
        c = QVBoxLayout(carte)
        c.setContentsMargins(40, 36, 40, 32)
        c.setSpacing(14)
        self.visage = Portrait(124)
        c.addWidget(self.visage, 0, Qt.AlignmentFlag.AlignHCenter)
        for texte in (self.message, self.aide):
            texte.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            c.addWidget(texte)
        c.addWidget(self.barre)
        rang = QHBoxLayout()
        rang.addStretch(1)
        for bouton in (self.reveil, self.installer, self.annuler, self.verifier_btn):
            rang.addWidget(bouton)
        reglages = QPushButton("Réglages")
        reglages.setToolTip("La taille de son cerveau selon ce PC, sa façon de réfléchir, sa mémoire")
        reglages.clicked.connect(self.ouvrir_reglages)
        rang.addWidget(reglages)
        rang.addStretch(1)
        c.addLayout(rang)
        haut = QVBoxLayout()
        haut.addStretch(2)
        haut.addWidget(carte)
        haut.addStretch(3)
        large.addStretch(1)
        large.addLayout(haut, 20)
        large.addStretch(1)
        return page

    def page_vie(self):
        page = QWidget()
        large = QHBoxLayout(page)
        large.setContentsMargins(0, 0, 0, 0)
        large.setSpacing(0)
        large.addWidget(self.marge())
        large.addWidget(self.milieu(), 1)
        large.addWidget(self.a_cote())
        # Seulement maintenant qu'il est posé dans la page : montré avant, il s'ouvrirait seul, en petite fenêtre.
        ouvert = settings.get("panneau") is not False
        self.montre_cote.blockSignals(True)         # l'état de départ vient des réglages : rien à y réécrire
        self.montre_cote.setChecked(ouvert)
        self.montre_cote.blockSignals(False)
        self.cote.setVisible(ouvert)
        return page

    def lien(self, texte, aide, action):
        bouton = QPushButton(texte)
        bouton.setObjectName("Lien")
        bouton.setToolTip(aide)
        bouton.clicked.connect(action)
        return bouton

    def marge(self):
        """À gauche : son visage, son humeur avec son mot à lui, nos journées, et ce qui ouvre son dossier."""
        cadre = self.rail = Cadre("Rail", MARGE)
        v = QVBoxLayout(cadre)
        v.setContentsMargins(12, 16, 12, 12)
        v.setSpacing(4)
        tete = QHBoxLayout()
        tete.setContentsMargins(6, 0, 0, 8)
        tete.setSpacing(12)
        self.portrait = Portrait(52)
        noms = QVBoxLayout()
        noms.setSpacing(0)
        nom = QLabel("Liberté")
        nom.setObjectName("Nom")
        self.humeur = QLabel()
        self.humeur.setObjectName("Humeur")
        self.humeur.setWordWrap(True)           # son mot d'humeur est le sien : s'il est long, il passe à la ligne
        noms.addStretch(1)
        noms.addWidget(nom)
        noms.addWidget(self.humeur)
        noms.addStretch(1)
        tete.addWidget(self.portrait)
        tete.addLayout(noms, 1)
        v.addLayout(tete)
        rubrique = QLabel("NOS JOURNÉES")
        rubrique.setObjectName("Rubrique")
        v.addWidget(rubrique)
        self.jours = QListWidget()
        self.jours.setObjectName("Jours")
        self.jours.setAccessibleName("Nos journées")
        self.jours.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.jours.setWordWrap(True)            # en grandes lettres, un long nom de jour passe à la ligne,
        self.jours.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.jours.setResizeMode(QListWidget.ResizeMode.Adjust)     # et se replace quand la marge change de largeur
        self.jours.itemClicked.connect(self.aller_au_jour)
        v.addWidget(self.jours, 1)
        v.addWidget(self.lien("Son album", "Ses photos, ses premiers mots, ses créations et ses rêves",
                              lambda: self.ouvrir(self.maison.chemin / "album.html")))
        v.addWidget(self.lien("Son dossier", "Sa mémoire, son journal, son carnet, son atelier : tout est là",
                              lambda: self.ouvrir(self.maison.chemin)))
        v.addWidget(self.lien("Réglages", "La taille de son cerveau selon ce PC, sa façon de réfléchir, sa mémoire, sa "
                                          "bibliothèque, son école, son dossier à lui, Internet et les logiciels que "
                                          "vous lui prêtez", self.ouvrir_reglages))
        rang = QHBoxLayout()
        rang.setContentsMargins(4, 8, 4, 0)
        self.petit, self.grand, self.theme = QPushButton("A−"), QPushButton("A+"), QPushButton()
        for bouton, aide, action in ((self.petit, "Des lettres plus petites", lambda: self.habiller(taille=-1)),
                                     (self.grand, "Des lettres plus grandes", lambda: self.habiller(taille=1)),
                                     (self.theme, "Passer du sombre au clair", lambda: self.habiller(bascule=True))):
            bouton.setObjectName("Discret")
            bouton.setToolTip(aide)
            bouton.clicked.connect(action)
            rang.addWidget(bouton)
        self.theme.setText("Clair" if style.CURRENT_THEME == "sombre" else "Sombre")
        v.addLayout(rang)
        return cadre

    def milieu(self):
        """Au milieu : la conversation, puis ce qu'il est en train de faire, sa demande s'il en a une, et la saisie."""
        cadre = self.colonne = QWidget()
        self.fil.setMinimumWidth(MILIEU)        # la colonne garde aussi la place de ses boutons, en grandes lettres
        v = QVBoxLayout(cadre)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        haut = QHBoxLayout()
        haut.setContentsMargins(20, 10, 14, 6)
        haut.setSpacing(8)
        self.voir.setText("Voir sa réflexion")
        self.voir.setToolTip("Ce qu’il s’est dit avant de répondre, et les outils dont il s’est servi")
        self.montre_cote = QPushButton("Son jardin")
        self.montre_cote.setCheckable(True)
        self.montre_cote.setToolTip("Son jardin, son journal, sa mémoire, ses créations, et ce qu’il dit de lui")
        self.montre_cote.toggled.connect(self.montrer_cote)
        haut.addWidget(self.voir)
        haut.addStretch(1)
        for bouton in (self.nuit, self.stop, self.montre_cote):
            bouton.setObjectName("Discret")
            haut.addWidget(bouton)
        v.addLayout(haut)
        v.addWidget(self.fil, 1)
        bas = QWidget()
        bas.setMaximumWidth(Fil.LARGEUR)
        b = QVBoxLayout(bas)
        b.setContentsMargins(16, 4, 16, 10)
        b.setSpacing(8)
        b.addWidget(self.recit)
        b.addWidget(self.carte)
        composeur = QFrame()
        composeur.setObjectName("Composeur")
        c = QHBoxLayout(composeur)
        c.setContentsMargins(14, 8, 8, 8)
        self.envoi.setText("↑")
        self.envoi.setObjectName("Envoi")
        self.envoi.setToolTip("Envoyer (Entrée)")
        self.envoi.setAccessibleName("Envoyer")
        c.addWidget(self.dire, 1)
        c.addWidget(self.envoi, 0, Qt.AlignmentFlag.AlignBottom)
        b.addWidget(composeur)
        note = QLabel(NOTE)
        note.setObjectName("Note")
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        b.addWidget(note)
        rang = QHBoxLayout()
        rang.addStretch(1)
        rang.addWidget(bas, 100)
        rang.addStretch(1)
        v.addLayout(rang)
        return cadre

    def a_cote(self):
        """À droite, quand Tibo le demande : son jardin, et ses carnets (journal, mémoire, créations, lui)."""
        self.cote = Cadre("Cote", COTE)
        v = QVBoxLayout(self.cote)
        v.setContentsMargins(0, 0, 0, 0)
        partage = QSplitter(Qt.Orientation.Vertical)
        partage.addWidget(self.jardin)
        partage.addWidget(self.panneau)
        partage.setSizes([250, 500])
        v.addWidget(partage)
        return self.cote

    # ---------------------------------------------------------------- ce que Tibo règle dans cette fenêtre
    def montrer_cote(self, oui):
        self.cote.setVisible(oui)
        settings.set("panneau", bool(oui))

    def largeur_ouverte(self):
        """La largeur qu'il faut à la fenêtre quand son jardin est ouvert à côté de la conversation."""
        return self.rail.sizeHint().width() + self.colonne.minimumSizeHint().width() + self.cote.sizeHint().width()

    def replier(self):
        """Replie son jardin sans toucher au réglage de Tibo : pour un écran trop étroit."""
        self.montre_cote.blockSignals(True)
        self.montre_cote.setChecked(False)
        self.montre_cote.blockSignals(False)
        self.cote.hide()

    def habiller(self, taille=0, bascule=False):
        """Change la taille des lettres ou passe du sombre au clair, et s'en souvient pour la prochaine fois."""
        theme = style.CURRENT_THEME
        if bascule:
            theme = "clair" if theme == "sombre" else "sombre"
        style.apply_theme(theme, style.BASE_FONT_PT + taille)
        settings.set("theme", style.CURRENT_THEME)
        settings.set("font_size", style.BASE_FONT_PT)
        self.theme.setText("Clair" if style.CURRENT_THEME == "sombre" else "Sombre")
        QApplication.instance().setStyleSheet(style.build_stylesheet())
        self.afficher_fil(vers="")          # ses couleurs sont écrites dans la conversation : on la réécrit
        self.montrer()
        self.habillee.emit()

    def ouvrir(self, chemin):
        """Ouvre son album ou son dossier avec le programme habituel de ce PC."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(chemin)))

    # ---------------------------------------------------------------- ce qui suit son état
    def activer(self, oui):
        super().activer(oui)
        self.dire.setPlaceholderText("Écrivez à Liberté…" if oui else
                                     "Tout est arrêté. « Reprendre », en haut, le remet en route.")
        self.sa_marge()

    def montrer(self, *_args):
        super().montrer(*_args)
        self.sa_marge()

    def sa_marge(self):
        """Son visage, son humeur dite avec son propre mot, et la liste de nos journées."""
        if self.esprit is None:
            return
        e = self.esprit.e
        self.portrait.regarder(e, self.ouvert)
        self.humeur.setText("dort" if e["dort"] else f"humeur : {e['mot']}" if self.ouvert else "en pause")
        jours = self.journees()
        if jours != self.jours_montres:
            self.jours_montres = jours
            self.jours.clear()
            for jour in reversed(jours):
                ligne = QListWidgetItem(nom_du_jour(jour).capitalize())
                ligne.setData(Qt.ItemDataRole.UserRole, jour.isoformat())
                self.jours.addItem(ligne)

    def journees(self):
        """Les jours où l'on s'est parlé, du plus ancien au plus récent, d'après les messages qu'il garde. Chaque
        jour n'y est qu'une fois, même si l'horloge du PC a reculé entre deux messages."""
        jours = []
        for m in self.esprit.e["messages"]:
            jour = date.fromtimestamp(m["t"]) if m.get("t") else None
            if jour and jour not in jours:
                jours.append(jour)
        return jours

    def photo(self, legende):
        """Une image du jardin pour l'album, au moment des grandes étapes. Ici son jardin est petit, ou replié :
        la photo est prise sur un jardin jumeau, jamais montré, à la taille de l'album."""
        jumeau = Jardin()
        for nom in ("etat", "but", "bulle", "joie", "actif", "longue_vue", "etabli"):
            setattr(jumeau, nom, getattr(self.jardin, nom))
        jumeau.resize(*PHOTO)
        try:
            self.maison.photo(jumeau.grab(), legende)
        except OSError:
            pass
        jumeau.deleteLater()

    # ---------------------------------------------------------------- la conversation
    def suivre(self, adresse):
        """Les liens de la conversation : « Copier », ou des messages plus anciens. Aucun ne mène ailleurs."""
        super().suivre(adresse)
        if adresse.toString() == PLUS:
            self.montres += self.PAR_PAGE
            self.afficher_fil(vers="")

    def aller_au_jour(self, ligne):
        """Tibo a cliqué sur une de nos journées : la conversation s'ouvre à ce jour-là."""
        cle = ligne.data(Qt.ItemDataRole.UserRole)
        messages = self.esprit.e["messages"]
        premier = next((i for i, m in enumerate(messages)
                        if m.get("t") and date.fromtimestamp(m["t"]).isoformat() == cle), None)
        if premier is None:
            return
        self.montres = max(self.montres, len(messages) - premier)
        self.afficher_fil(vers="jour-" + cle)

    def afficher_fil(self, *_args, en_cours=None, vers=None):
        """Écrit la conversation. « vers » dit où regarder ensuite : une de nos journées, « "" » pour ne pas
        bouger, et rien pour aller à la dernière phrase."""
        if self.esprit is None:
            return
        tous = self.esprit.e["messages"]
        messages = list(tous[-self.montres:])
        if en_cours:
            messages.append({"t": time.time(), "qui": en_cours[0], "txt": en_cours[1]})
        blocs, jour = [], None
        if len(tous) > self.montres:
            blocs.append(f"<p align='center'><a href='{PLUS}' style='color:{style.TEXT_MUTED}'>"
                         "Voir les messages plus anciens</a></p>")
        for m in messages:
            quand = datetime.fromtimestamp(m["t"]) if m.get("t") else None
            if quand and quand.date() != jour:
                jour = quand.date()
                blocs.append(f"<p align='center' style='color:{style.TEXT_MUTED}; margin-top:14px'>"
                             f"<a name='jour-{jour.isoformat()}'></a>{html.escape(nom_du_jour(jour).capitalize())}</p>")
            blocs.append(self.bulle(m, quand))
        if en_cours:
            blocs.append(self.de_lui(f"<i style='color:{style.TEXT_MUTED}'>réfléchit…</i>"))
        if not blocs:
            blocs.append(f"<p align='center' style='color:{style.TEXT_MUTED}; margin-top:40px'>"
                         "Dites-lui bonjour.</p>")
        barre = self.fil.verticalScrollBar()
        avant = barre.value()
        self.fil.portrait = image(26, self.esprit.e, eveille=True)
        self.fil.setHtml("".join(blocs))
        if vers:
            self.fil.scrollToAnchor(vers)
        else:
            barre.setValue(barre.maximum() if vers is None else avant)

    def de_lui(self, contenu, heure="", pensee=""):
        """Ce que dit Liberté : son visage, son nom, sa réflexion si Tibo veut la voir, puis son texte sur toute la
        largeur, sans bulle."""
        heure = f" <span style='color:{style.TEXT_MUTED}; font-size:small'>{heure}</span>" if heure else ""
        return ("<table width='100%' cellspacing='0' cellpadding='0' border='0' style='margin-top:14px'><tr>"
                f"<td width='38' valign='top'><img src='{Fil.PORTRAIT.toString()}' width='26' height='26'></td>"
                f"<td><b style='color:{style.ACCENT}'>Liberté</b>{heure}{pensee or '<br>'}{contenu}</td></tr></table>")

    def bulle(self, m, quand=None):
        """Un message prêt pour l'écran. Tout ce qui vient de quelqu'un est écrit tel quel, jamais comme des
        balises : ni Tibo, ni Claude, ni Liberté ne peuvent changer la page en écrivant."""
        if m["qui"] == "moi":
            pensee = ""
            if self.voir.isChecked():
                lignes = [*(m.get("etapes") or []), *(["Il s’est dit : " + m["pensee"]] if m.get("pensee") else [])]
                if lignes:          # sa réflexion : en retrait derrière un trait, au-dessus de ce qu'il dit
                    pensee = ("<table cellspacing='0' cellpadding='0' border='0' style='margin-top:4px; "
                              f"margin-bottom:8px'><tr><td width='3' bgcolor='{style.BORDER}'></td><td width='12'></td>"
                              f"<td style='color:{style.TEXT_MUTED}'><i>"
                              + "<br>".join(html.escape(ligne) for ligne in lignes) + "</i></td></tr></table>")
            return self.de_lui(en_html(m["txt"]) + programme_montre(m), f"{quand:%H:%M}" if quand else "", pensee)
        tibo = m["qui"] == "Tibo"
        nom = "" if tibo else f"<b style='color:{style.TEXT_MUTED}'>{html.escape(str(m['qui']))}</b><br>"
        cote, couleur = (" align='right'", style.BULLE) if tibo else ("", style.BULLE_CLAUDE)
        bulle = (f"<table{cote} bgcolor='{couleur}' cellspacing='0' cellpadding='11' border='0'><tr><td>{nom}"
                 f"{en_lignes(m['txt'])}</td></tr></table>")
        vide = "<td width='16%'></td>"
        return ("<table width='100%' cellspacing='0' cellpadding='0' border='0' style='margin-top:14px'><tr>"
                + (vide if tibo else "") + f"<td{cote}>{bulle}</td>" + ("" if tibo else vide) + "</tr></table>")


class Fenetre(QMainWindow):
    """La fenêtre de l'application. La fermer, c'est tout arrêter proprement : sa mémoire est enregistrée, son
    dossier est rendu, la carte graphique est libérée."""

    def __init__(self, maison=None):
        super().__init__()
        self.setWindowTitle("Liberté")
        self.setWindowIcon(QIcon(str(ressource("liberte.png"))))
        self.conversation = Conversation(maison)
        # L'autre onglet est à Tibo : un cerveau qu'il choisit et avec qui il parle, sans rien changer pour Liberté. Il se
        # sert de la saisie et du fil écrits plus haut : on ne peut le chercher que maintenant.
        from src.ui.onglet_autre_cerveau import AutreCerveau
        self.autre = AutreCerveau()
        self.onglets = QTabWidget()
        self.onglets.addTab(self.conversation, "Liberté")
        self.onglets.addTab(self.autre, "Un autre cerveau")
        self.onglets.setTabToolTip(1, "Choisir un cerveau et parler avec lui, sans rien changer pour Liberté")
        self.conversation.attend.connect(self.signaler)
        self.conversation.habillee.connect(self.autre.afficher)
        self.conversation.arrete.connect(self.autre.liberer)
        self.setCentralWidget(self.onglets)
        ecran, taille = self.screen().availableGeometry(), settings.get("fenetre")
        if not (isinstance(taille, list) and len(taille) == 2 and all(isinstance(n, int) for n in taille)):
            taille = [1280, 800]
        if self.conversation.largeur_ouverte() > ecran.width():     # trop large pour cet écran : son jardin est
            self.conversation.replier()                             # replié (un clic sur « Son jardin » le rouvre)
        self.resize(min(taille[0], ecran.width()), min(taille[1], ecran.height()))

    def signaler(self, attend):
        """Liberté attend un oui ou un non : son onglet le dit, pour que Tibo le voie même depuis l'autre."""
        self.onglets.setTabText(0, "Liberté attend votre réponse" if attend else "Liberté")

    def closeEvent(self, event):
        self.conversation.shutdown()
        self.autre.arreter()
        if not (self.isMaximized() or self.isFullScreen()):
            settings.set("fenetre", [self.width(), self.height()])
        limite = time.monotonic() + 3           # une pensée interrompue finit en un instant : on la laisse finir
        for tache in list(SafeThread._alive):
            try:
                tache.wait(max(1, round((limite - time.monotonic()) * 1000)))
            except RuntimeError:                # Qt l'a déjà détruite : il n'y a plus rien à attendre
                SafeThread._alive.discard(tache)
        super().closeEvent(event)
