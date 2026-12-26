"""La fenêtre de Liberté, dans sa propre application (v193).

D'abord, tous les essais de l'onglet sont rejoués tels quels dans sa fenêtre : c'est le même Liberté, avec les mêmes
garde-fous. Ensuite, ce que sa fenêtre a de nouveau : la conversation en bulles, la saisie sur plusieurs lignes, nos
journées, son jardin replié, le sombre et le clair, et la fermeture qui range tout.
"""
import json
import os
import struct
import sys
import tempfile
import time
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.backend import liberte as lib
from src.backend import liberte_ecole as ecole
from src.backend import liberte_memoire as memoire
from src.backend import liberte_niveaux as niveaux
from src.backend import settings
import test_liberte
import test_liberte_cours
from test_liberte import FauxModele, faux_sens

RACINE = Path(__file__).resolve().parent.parent


def application():
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# ---------------------------------------------------------------- les essais de l'onglet, rejoués dans sa fenêtre
class DansSaFenetre:
    """Remplace l'onglet par sa fenêtre le temps d'un essai écrit pour l'onglet. Si l'essai passe, ce garde-fou
    tient aussi dans sa propre application."""
    AVEC_ECRAN = ()

    def setUp(self):
        super().setUp()
        from src.ui import liberte_fenetre
        from src.ui.tabs import liberte_tab
        ouvertes = self.ouvertes = []

        class Temoin(liberte_fenetre.Conversation):
            def __init__(self, *arguments, **options):
                super().__init__(*arguments, **options)
                ouvertes.append(self)
        faux = patch.object(liberte_tab, "LiberteTab", Temoin)
        faux.start()
        self.addCleanup(faux.stop)

    def tearDown(self):
        if self._testMethodName in self.AVEC_ECRAN:         # l'essai a bien ouvert sa fenêtre, pas l'onglet
            self.assertTrue(self.ouvertes, self._testMethodName)
        super().tearDown()


class OngletDansSaFenetre(DansSaFenetre, test_liberte.LiberteOngletTests):
    AVEC_ECRAN = ("test_vie_complete", "test_son_accord_a_l_ecran", "test_son_atelier_a_l_ecran")


class ReserveDansSaFenetre(DansSaFenetre, test_liberte.ReserveTests):
    AVEC_ECRAN = ("test_la_seconde_fenetre_ne_le_reveille_pas", "test_sa_version_ne_recule_pas")


class CoursDansSaFenetre(DansSaFenetre, test_liberte_cours.CoursOngletTests):
    AVEC_ECRAN = ("test_son_cours_de_code_a_l_ecran",)


class RejoueTests(unittest.TestCase):
    def test_tous_les_essais_de_l_onglet_sont_rejoues(self):
        """Un essai ajouté un jour à l'onglet doit être rejoué ici aussi : aucun n'est oublié."""
        import ast
        rejoues = {(classe.__mro__[2].__name__, nom) for classe in (OngletDansSaFenetre, ReserveDansSaFenetre,
                                                                   CoursDansSaFenetre) for nom in classe.AVEC_ECRAN}
        ecrits = set()
        for fichier in ("test_liberte.py", "test_liberte_cours.py", "test_liberte_essai.py"):
            arbre = ast.parse((RACINE / "tests" / fichier).read_text(encoding="utf-8"))
            for classe in (c for c in arbre.body if isinstance(c, ast.ClassDef)):
                for essai in (m for m in classe.body if isinstance(m, ast.FunctionDef)):
                    if essai.name.startswith("test") and "LiberteTab" in ast.unparse(essai):
                        ecrits.add((classe.name, essai.name))
        self.assertEqual(rejoues, ecrits)
        self.assertEqual(len(rejoues), 6)


# ---------------------------------------------------------------- ses petites pièces
class JoursTests(unittest.TestCase):
    def test_le_nom_d_un_jour(self):
        from src.ui.liberte_fenetre import nom_du_jour
        ici = date(2026, 12, 26)
        self.assertEqual(nom_du_jour(ici, ici), "Aujourd’hui")
        self.assertEqual(nom_du_jour(date(2026, 12, 25), ici), "Hier")
        self.assertEqual(nom_du_jour(date(2026, 12, 24), ici), "jeudi 24 décembre")
        self.assertEqual(nom_du_jour(date(2026, 12, 1), ici), "mardi 1er décembre")
        self.assertEqual(nom_du_jour(date(2026, 8, 2), ici), "dimanche 2 août")
        self.assertEqual(nom_du_jour(date(2025, 12, 31), ici), "mercredi 31 décembre 2025")
        self.assertEqual(nom_du_jour(date(2026, 12, 31), date(2027, 1, 1)), "Hier")
        self.assertEqual(nom_du_jour(date.today()), "Aujourd’hui")


class SaisieTests(unittest.TestCase):
    def setUp(self):
        self.app = application()
        from src.ui.liberte_fenetre import Saisie
        self.saisie = Saisie()
        self.saisie.resize(500, 40)
        self.envois = []
        self.saisie.returnPressed.connect(lambda: self.envois.append(self.saisie.text()))
        self.addCleanup(self.saisie.deleteLater)

    def test_entree_envoie_et_maj_entree_va_a_la_ligne(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtTest import QTest
        QTest.keyClicks(self.saisie, "def f():")
        QTest.keyClick(self.saisie, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClicks(self.saisie, "    return 1")
        self.assertEqual((self.saisie.text(), self.envois), ("def f():\n    return 1", []))
        QTest.keyClick(self.saisie, Qt.Key.Key_Return)
        self.assertEqual(self.envois, ["def f():\n    return 1"])
        self.assertEqual(self.saisie.text(), "def f():\n    return 1")        # Entrée n'ajoute pas de ligne
        QTest.keyClick(self.saisie, Qt.Key.Key_Enter, Qt.KeyboardModifier.KeypadModifier)     # celle du pavé numérique
        self.assertEqual(len(self.envois), 2)

    def test_elle_se_laisse_lire_et_ecrire_comme_une_ligne_de_saisie(self):
        from PyQt6.QtTest import QTest
        self.saisie.setText("Bonjour")
        QTest.keyClicks(self.saisie, " toi")                # ce qu'on tape ensuite vient à la fin
        self.assertEqual(self.saisie.text(), "Bonjour toi")
        self.saisie.clear()
        self.assertEqual(self.saisie.text(), "")
        self.saisie.setPlaceholderText("Écrivez…")
        self.assertEqual(self.saisie.placeholderText(), "Écrivez…")

    def test_sa_longueur_est_bornee(self):
        from PyQt6.QtTest import QTest
        self.saisie.setMaxLength(10)
        self.saisie.setText("a" * 25)
        self.assertEqual(self.saisie.text(), "a" * 10)
        QTest.keyClicks(self.saisie, "bcd")
        self.assertEqual(self.saisie.text(), "a" * 10)
        self.assertEqual(self.saisie.textCursor().position(), 10)       # et l'on reste où l'on écrivait
        self.saisie.setText("12345")
        curseur = self.saisie.textCursor()
        curseur.setPosition(2)
        self.saisie.setTextCursor(curseur)
        self.saisie.insertPlainText("x" * 50)               # un long texte collé au milieu
        self.assertEqual(self.saisie.text(), "12" + "x" * 8)
        self.assertEqual(self.saisie.textCursor().position(), 10)

    def test_elle_grandit_avec_le_texte_jusqu_a_six_lignes(self):
        une = self.saisie.height()
        self.saisie.setText("a\nb\nc")
        trois = self.saisie.height()
        self.saisie.setText("\n".join("abcdef"))
        six = self.saisie.height()
        self.assertTrue(une < trois < six, (une, trois, six))
        self.saisie.setText("\n".join("abcdefghijklmnopqrst"))
        self.assertEqual(self.saisie.height(), six)         # au-delà, elle défile au lieu de pousser la conversation
        self.saisie.clear()
        self.assertEqual(self.saisie.height(), une)
        self.assertEqual(self.saisie.LIGNES, 6)

    def test_plus_etroite_ou_en_plus_grandes_lettres_elle_se_remesure(self):
        self.saisie.setText("mot " * 30)                    # une seule longue phrase, sans retour à la ligne
        self.saisie.resize(6000, 40)
        self.saisie.show()
        self.app.processEvents()
        large = self.saisie.height()
        self.saisie.resize(150, large)
        self.app.processEvents()
        etroite = self.saisie.height()
        self.assertGreater(etroite, large)                  # la même phrase prend plus de lignes
        self.saisie.resize(6000, etroite)
        self.app.processEvents()
        self.assertEqual(self.saisie.height(), large)
        police = self.saisie.font()
        police.setPointSize(police.pointSize() * 2)
        self.saisie.setFont(police)
        self.assertGreater(self.saisie.height(), large)     # de plus grandes lettres : une ligne plus haute
        self.saisie.hide()


class CadreTests(unittest.TestCase):
    def test_un_cadre_ne_s_elargit_que_pour_ses_boutons(self):
        from PyQt6.QtWidgets import QPushButton, QVBoxLayout
        from src.ui.liberte_fenetre import Cadre
        self.app = application()
        petit, grand = Cadre("Essai", 300), Cadre("Essai", 300)
        QVBoxLayout(petit).addWidget(QPushButton("Oui"))
        QVBoxLayout(grand).addWidget(QPushButton("Un bouton dont le texte est bien plus long que le cadre " * 3))
        self.assertEqual((petit.objectName(), petit.sizeHint().width()), ("Essai", 300))
        self.assertGreater(grand.minimumSizeHint().width(), 300)
        self.assertEqual(grand.sizeHint().width(), grand.minimumSizeHint().width())
        for cadre in (petit, grand):
            cadre.deleteLater()


class FilTests(unittest.TestCase):
    def setUp(self):
        self.app = application()
        from src.ui.liberte_fenetre import Fil
        self.fil = Fil()
        self.fil.resize(700, 400)
        self.addCleanup(self.fil.deleteLater)

    def test_ses_bulles_sont_arrondies_sous_le_texte(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QColor, QTextTable
        bulle = ("<table width='100%' cellspacing='0' cellpadding='0'><tr><td width='16%'></td><td align='right'>"
                 "<table align='right' bgcolor='{}' cellspacing='0' cellpadding='11'><tr><td>{}</td></tr></table>"
                 "</td></tr></table>")
        self.fil.setHtml(bulle.format("#ff0000", "Bonjour") + "<table><tr><td>sans bulle</td></tr></table>"
                         + bulle.format("#0000ff", "Une autre, plus bas, " * 12))
        self.assertEqual([couleur.name() for _, couleur in self.fil.bulles], ["#ff0000", "#0000ff"])
        for cadre, _ in self.fil.bulles:                    # leur fond carré est retiré : paintEvent le repeint
            self.assertIsInstance(cadre, QTextTable)
            self.assertEqual(cadre.format().background().style(), Qt.BrushStyle.NoBrush)
        dessin = self.fil.viewport().grab().toImage()       # les places sont comptées depuis le coin du texte
        mise_en_page = self.fil.document().documentLayout()
        for cadre, couleur in self.fil.bulles:
            place = self.fil.place(cadre)
            texte = mise_en_page.blockBoundingRect(cadre.cellAt(0, 0).firstCursorPosition().block())
            self.assertTrue(place.contains(texte), (place, texte))          # le texte est dans sa bulle
            self.assertLess(place.right(), self.fil.viewport().width())
            # Dans la marge intérieure, à mi-hauteur : la couleur de la bulle. Dans son coin : le fond, c'est arrondi.
            self.assertEqual(dessin.pixelColor(int(place.left()) + 4, int(place.center().y())), QColor(couleur))
            self.assertNotEqual(dessin.pixelColor(int(place.left()), int(place.top())), QColor(couleur))
        # Ses marges du dehors restent vides : sinon elle passerait sous le texte d'après (vu avec un programme, v197).
        seule = "<table bgcolor='#ff0000' cellspacing='0' cellpadding='10'{}><tr><td>Bonjour</td></tr></table><p>Après</p>"
        hauteurs = []
        for marges in ("", " style='margin-top:9px; margin-bottom:30px'"):
            self.fil.setHtml(seule.format(marges))
            hauteurs.append(self.fil.place(self.fil.bulles[0][0]).height())
        self.assertEqual(*hauteurs)
        self.fil.setHtml("<p>plus rien</p>")
        self.assertEqual(self.fil.bulles, [])

    def test_rien_n_est_charge_d_ailleurs(self):
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QColor, QImage, QTextDocument
        genre = QTextDocument.ResourceType.ImageResource.value
        with tempfile.TemporaryDirectory() as d:
            ailleurs = Path(d) / "ailleurs.png"
            rouge = QImage(40, 40, QImage.Format.Format_RGB32)
            rouge.fill(QColor("#ff0000"))
            self.assertTrue(rouge.save(str(ailleurs)))
            adresse = QUrl.fromLocalFile(str(ailleurs))
            self.assertTrue(QImage(str(ailleurs)).pixelColor(5, 5) == QColor("#ff0000"))       # l'image existe bien
            for autre in (adresse, QUrl("https://exemple.fr/image.png"), QUrl("ailleurs.png"), QUrl(str(ailleurs)),
                          QUrl("data:image/png;base64,iVBORw0KGgo=")):
                rendu = self.fil.loadResource(genre, autre)         # un point transparent, jamais le fichier
                self.assertEqual((rendu.width(), rendu.height(), rendu.pixelColor(0, 0).alpha()), (1, 1, 0), autre)
            self.fil.setHtml(f"<img src='{ailleurs}' width='40' height='40'><img src='{adresse.toString()}'>")
            dessin = self.fil.grab().toImage()
            rouges = sum(dessin.pixelColor(x, y) == QColor("#ff0000") for x in range(0, dessin.width(), 4)
                         for y in range(0, dessin.height(), 4))
            self.assertEqual(rouges, 0)
        # Son portrait, lui, est donné par la fenêtre.
        self.fil.portrait = QImage(52, 52, QImage.Format.Format_RGB32)
        self.fil.portrait.fill(QColor("#00ff00"))
        self.fil.setHtml(f"<img src='{self.fil.PORTRAIT.toString()}' width='26' height='26'>")
        self.assertEqual(self.fil.loadResource(genre, self.fil.PORTRAIT), self.fil.portrait)
        dessin = self.fil.grab().toImage()
        self.assertGreater(sum(dessin.pixelColor(x, y) == QColor("#00ff00") for x in range(0, 60, 2)
                               for y in range(0, 60, 2)), 20)

    def test_un_lien_ne_fait_pas_quitter_la_conversation(self):
        self.assertFalse(self.fil.openLinks())
        self.assertFalse(self.fil.openExternalLinks())

    def test_la_conversation_reste_une_colonne_au_milieu(self):
        self.fil.setHtml("<p>" + "mot " * 400 + "</p>")
        self.fil.show()
        for largeur in (1700, 1100):
            self.fil.resize(largeur, 400)
            self.app.processEvents()
            self.assertLessEqual(self.fil.viewport().width(), self.fil.LARGEUR)
            self.assertGreater(self.fil.viewport().width(), self.fil.LARGEUR - 40)
            self.assertAlmostEqual(self.fil.viewport().x(), (largeur - self.fil.LARGEUR) // 2, delta=8)
        self.fil.resize(600, 400)                           # une fenêtre étroite : toute la place est au texte
        self.app.processEvents()
        self.assertGreater(self.fil.viewport().width(), 560)
        self.fil.hide()


# ---------------------------------------------------------------- sa fenêtre entière
class Ecran(unittest.TestCase):
    """Ce qu'il faut pour ouvrir sa fenêtre dans un essai : un faux cerveau, de faux réglages, un dossier d'essai,
    et un grand écran choisi par l'essai (celui des essais est petit, et ses lettres changent d'un système à l'autre)."""
    LARGEUR_ECRAN = 1920

    def setUp(self):
        from PyQt6.QtCore import QRect
        from src.ui import liberte_fenetre
        self.app = application()
        self.modele, self.reglages, self.ouvertes = FauxModele(), {}, []
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.chemin = Path(temporaire.name) / "L"
        ecran = Mock(availableGeometry=lambda: QRect(0, 0, self.LARGEUR_ECRAN, 1080))
        for faux in (patch.object(lib, "liberer_carte"), patch.object(lib, "etat_cerveau", return_value="pret"),
                     patch.multiple(lib.settings, get=lambda cle: self.reglages.get(cle, ""),
                                    set=self.reglages.__setitem__),
                     patch.object(memoire, "plonger", faux_sens),
                     patch.object(niveaux, "materiel", return_value={"vram": 12.0, "ram": 32.0, "carte": "RTX 4070"}),
                     patch.object(niveaux, "installes", return_value={"gemma4:12b": "gemma4"}),
                     patch.object(niveaux, "charges", return_value={}),
                     patch.object(liberte_fenetre.Fenetre, "screen", return_value=ecran),
                     patch.object(lib.Esprit.__init__, "__defaults__", (None, lib.VALEURS, self.modele, None, None, None))):
            faux.start()
            self.addCleanup(faux.stop)
        self.addCleanup(self.fermer)

    def fermer(self):
        for fenetre in self.ouvertes:
            fenetre.conversation.tache = ""
            fenetre.close()
            fenetre.deleteLater()
        self.app.processEvents()

    def attendre(self, condition):
        from PyQt6.QtTest import QTest
        for _ in range(500):
            self.app.processEvents()
            if condition():
                return
            QTest.qWait(10)
        self.fail("trop long")

    def etat(self, messages=(), **champs):
        """Une mémoire déjà là, sans courrier à lire au réveil : son cerveau n'est pas appelé."""
        etat = lib.naitre()
        etat.update(version_code=ecole.VERSION, lettre=lib.LETTRE.strip(), messages=list(messages), **champs)
        return etat

    def ouvrir(self, etat=None, reveiller=True):
        from src.ui.liberte_fenetre import Fenetre
        if etat is not None:
            lib.Maison(self.chemin).sauver(etat)
        fenetre = Fenetre(lib.Maison(self.chemin))
        self.ouvertes.append(fenetre)
        fenetre.show()
        c = fenetre.conversation
        self.attendre(lambda: c.reveil.isVisible())
        if reveiller:
            c.reveil.click()
            self.attendre(lambda: c.esprit is not None and not c.tache)
        return fenetre, c

    @staticmethod
    def texte(c):
        return c.fil.toPlainText()


class FenetreTests(Ecran):
    def test_c_est_le_meme_liberte_que_dans_l_onglet(self):
        from PyQt6.QtCore import QCoreApplication, QEvent, Qt
        from PyQt6.QtGui import QFocusEvent
        from PyQt6.QtWidgets import QLineEdit, QPushButton
        from src.ui import liberte_fenetre
        from src.ui.tabs.liberte_tab import LiberteTab
        fenetre, c = self.ouvrir(reveiller=False)
        self.assertIsInstance(c, LiberteTab)
        # Rien de ce qui décide n'est refait ici : sa fenêtre ne redéfinit aucun de ces gestes.
        for geste in ("reveiller", "ouvrir_maison", "envoyer", "parler", "lancer", "fini", "accord", "montrer_accord",
                      "repondre_accord", "apres_parole", "vivre_seul", "endormir", "basculer", "battre", "sauver",
                      "shutdown", "verifier", "verifie", "installer_cerveau", "ouvrir_reglages", "boutons", "liberer"):
            self.assertNotIn(geste, vars(liberte_fenetre.Conversation), geste)
        self.assertEqual(c.pages.count(), 2)
        self.assertEqual(c.pages.currentIndex(), 0)
        for nom in ("message", "aide", "barre", "reveil", "installer", "annuler", "verifier_btn"):
            self.assertTrue(c.pages.widget(0).isAncestorOf(getattr(c, nom)), nom)
        for nom in ("jardin", "fil", "recit", "carte", "carte_texte", "oui", "toujours", "non", "dire", "envoi", "nuit",
                    "stop", "voir", "panneau", "journal", "creations", "lui", "souvenirs", "portrait", "jours"):
            self.assertTrue(c.pages.widget(1).isAncestorOf(getattr(c, nom)), nom)
        self.assertIsInstance(c.dire, liberte_fenetre.Saisie)
        self.assertIsInstance(c.fil, liberte_fenetre.Fil)
        self.assertEqual(c.dire.longueur, 4000)
        # Ce que l'onglet protège reste protégé : un texte venu d'ailleurs n'y devient jamais une balise.
        self.assertEqual(c.recit.textFormat(), Qt.TextFormat.PlainText)
        self.assertEqual(c.carte_texte.textFormat(), Qt.TextFormat.PlainText)
        self.assertFalse(c.carte.isVisible())
        # L'ancienne disposition a disparu avec son ancienne ligne de saisie.
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
        self.assertEqual(c.findChildren(QLineEdit), [])
        self.assertEqual(fenetre.windowTitle(), "Liberté")
        self.assertFalse(fenetre.windowIcon().isNull())
        self.assertTrue(c.visage.corps.etat["dort"])                # sur l'écran d'accueil, il dort
        # Le cadre de la saisie prend sa couleur quand on y écrit.
        cadre = c.dire.parentWidget()
        self.assertEqual(cadre.objectName(), "Composeur")
        self.app.sendEvent(c.dire, QFocusEvent(QEvent.Type.FocusIn))
        self.assertEqual(cadre.property("actif"), "true")
        self.app.sendEvent(c.dire, QFocusEvent(QEvent.Type.FocusOut))
        self.assertEqual(cadre.property("actif"), "false")
        # Avant même son réveil, ses réglages s'ouvrent : c'est là qu'on choisit son cerveau.
        accueil = {b.text(): b for b in c.pages.widget(0).findChildren(QPushButton)}
        self.assertIsNone(c.reglages)
        accueil["Réglages"].click()
        self.assertTrue(c.reglages.isVisible())
        c.reglages.close()
        self.assertIn("rien ne permet de dire que Liberté ressent quelque chose", liberte_fenetre.NOTE)
        self.assertTrue(any(e.text() == liberte_fenetre.NOTE for e in c.findChildren(liberte_fenetre.QLabel)))

    def test_une_conversation(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtTest import QTest
        from src.ui import style
        fenetre, c = self.ouvrir()
        # Il naît : la lettre de Claude est dans une bulle, sa réponse dessous, sans bulle.
        self.assertEqual(c.pages.currentIndex(), 1)
        self.assertIn("[Claude t'écrit]", self.modele.appels[0][-1]["content"])
        self.assertIn("Claude", self.texte(c))
        self.assertIn("Bonjour !", self.texte(c))
        self.assertEqual([couleur.name() for _, couleur in c.fil.bulles], [style.BULLE_CLAUDE])
        self.assertEqual(c.humeur.text(), "humeur : curieux")
        self.assertFalse(c.portrait.corps.etat["dort"])
        self.assertEqual([c.jours.item(i).text() for i in range(c.jours.count())], ["Aujourd’hui"])
        # Tibo écrit sur deux lignes, avec des signes qui ressemblent à des balises, puis appuie sur Entrée.
        avant = len(self.modele.appels)
        c.dire.setFocus()
        QTest.keyClicks(c.dire, "<b>Salut</b> & <img src=x>")
        QTest.keyClick(c.dire, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClicks(c.dire, "    ligne 2")
        QTest.keyClick(c.dire, Qt.Key.Key_Return)
        self.assertEqual(c.dire.text(), "")
        self.assertEqual(c.tache, "parler")
        self.assertIn("réfléchit…", self.texte(c))                  # pendant qu'il réfléchit, on le voit
        self.assertIn("<b>Salut</b> & <img src=x>", self.texte(c))  # et ce que Tibo a écrit est déjà là
        self.assertFalse(c.envoi.isEnabled())
        self.attendre(lambda: not c.tache)
        self.assertGreater(len(self.modele.appels), avant)
        self.assertIn("<b>Salut</b> & <img src=x>\n    ligne 2", self.modele.appels[avant][-1]["content"])
        self.assertEqual(c.esprit.e["messages"][-2]["txt"], "<b>Salut</b> & <img src=x>\n    ligne 2")
        texte = self.texte(c)
        self.assertNotIn("réfléchit…", texte)
        self.assertIn("<b>Salut</b> & <img src=x>", texte)          # écrit tel quel : rien n'est devenu une balise
        self.assertIn("ligne 2", texte)
        self.assertIn("&lt;b&gt;Salut&lt;/b&gt;", c.fil.toHtml())
        self.assertEqual([couleur.name() for _, couleur in c.fil.bulles], [style.BULLE_CLAUDE, style.BULLE])
        self.assertEqual(c.fil.verticalScrollBar().value(), c.fil.verticalScrollBar().maximum())
        # Sa réflexion ne se voit que si Tibo le demande.
        self.assertNotIn("Il s’est dit : Je découvre.", texte)
        c.voir.setChecked(True)
        self.assertIn("Il s’est dit : Je découvre.", self.texte(c))
        c.voir.setChecked(False)
        self.assertNotIn("Il s’est dit", self.texte(c))
        # Ce qu'il dit, lui aussi, est écrit tel quel.
        self.modele.suite = [{"pensee": "p", "reponse": "<i>penché</i> <a href='https://exemple.fr'>lien</a>",
                              "humeur": 1, "energie": 0, "mot_humeur": "joueur", "a_retenir": []}]
        c.dire.setText("Encore")
        c.envoi.click()
        self.attendre(lambda: not c.tache)
        self.assertIn("<i>penché</i> <a href='https://exemple.fr'>lien</a>", self.texte(c))
        self.assertNotIn("href=\"https://exemple.fr\"", c.fil.toHtml())
        self.assertEqual(c.humeur.text(), "humeur : joueur")
        # Un mot d'humeur très long passe à la ligne : la marge garde sa largeur.
        marge, une_ligne = c.jours.parentWidget(), c.humeur.height()
        largeur = marge.width()
        c.esprit.e["mot"] = "émerveillé et un peu intimidé par tout ce que je découvre ce soir"
        c.montrer()
        self.app.processEvents()
        self.assertEqual(marge.width(), largeur)
        self.assertGreater(c.humeur.height(), une_ligne)
        # Bonne nuit : la marge le dit, et son visage ferme les yeux.
        c.nuit.click()
        self.attendre(lambda: not c.tache)
        self.assertTrue(c.esprit.e["dort"])
        self.assertEqual(c.humeur.text(), "dort")
        self.assertTrue(c.portrait.corps.etat["dort"])

    def test_nos_journees(self):
        from PyQt6.QtCore import QUrl
        from src.ui import liberte_fenetre
        # À midi, pour que l'essai dise la même chose à toute heure (même une minute avant minuit).
        maintenant = datetime.combine(date.today(), datetime.min.time().replace(hour=12)).timestamp()
        jour = 86400

        def echange(t, numero):
            return [{"t": t, "qui": "Tibo", "txt": f"question {numero}"},
                    {"t": t + 5, "qui": "moi", "txt": f"réponse {numero}", "pensee": "", "etapes": []}]
        messages = [m for n in range(100) for m in echange(maintenant - 3 * jour + 10 * n, n)]  # 200 messages, il y a 3 jours
        messages += echange(maintenant - jour, 100)
        messages += echange(maintenant - 3 * jour, 1000)            # l'horloge du PC a reculé : ce jour n'est dit qu'une fois
        messages += echange(maintenant - 60, 101)
        fenetre, c = self.ouvrir(self.etat(messages))
        self.assertEqual(self.modele.appels, [])
        avant_hier = date.fromtimestamp(maintenant - 3 * jour)
        self.assertEqual([c.jours.item(i).text() for i in range(c.jours.count())],
                         ["Aujourd’hui", "Hier", liberte_fenetre.nom_du_jour(avant_hier).capitalize()])
        texte = self.texte(c)
        # Les soixante derniers messages d'abord, avec le nom de chaque jour ; le reste vient si on le demande.
        self.assertEqual(c.montres, c.PAR_PAGE)
        self.assertEqual(c.PAR_PAGE, 60)
        self.assertIn("Voir les messages plus anciens", texte)
        for attendu in ("Aujourd’hui", "Hier", "question 101", "réponse 100", "question 1000", "question 73"):
            self.assertIn(attendu, texte)
        self.assertNotIn("question 72\n", texte + "\n")
        self.assertNotIn("question 0\n", texte + "\n")
        # Dans la conversation, ce jour revenu après « Hier » est redit à sa place : on y lit dans l'ordre vécu.
        self.assertEqual(texte.count(liberte_fenetre.nom_du_jour(avant_hier).capitalize()), 2)
        self.assertEqual((texte.count("Hier"), texte.count("Aujourd’hui")), (1, 1))
        barre = c.fil.verticalScrollBar()
        self.assertEqual(barre.value(), barre.maximum())
        # Le lien n'ouvre que la suite de la conversation : une autre adresse ne fait rien.
        c.suivre(QUrl("https://exemple.fr"))
        c.fil.anchorClicked.emit(QUrl("https://exemple.fr"))
        self.assertEqual(c.montres, 60)
        self.assertTrue(c.fil.source().isEmpty())
        c.fil.anchorClicked.emit(QUrl(liberte_fenetre.PLUS))
        self.assertEqual(c.montres, 120)
        self.assertIn("question 43", self.texte(c))
        self.assertNotIn("question 42\n", self.texte(c) + "\n")
        # Un clic sur une de nos journées ouvre la conversation à ce jour-là, même s'il est loin.
        ligne = c.jours.item(2)
        c.jours.itemClicked.emit(ligne)
        self.assertEqual(c.montres, len(messages))
        texte = self.texte(c)
        self.assertIn("question 0\n", texte + "\n")
        self.assertNotIn("Voir les messages plus anciens", texte)
        self.assertLess(barre.value(), barre.maximum() // 4)        # on regarde le début, pas la dernière phrase
        c.jours.setCurrentRow(0)
        c.jours.itemClicked.emit(c.jours.item(0))
        self.assertGreater(barre.value(), barre.maximum() // 2)
        # Un message de plus aujourd'hui : la liste ne change pas, et l'on revient à la dernière phrase.
        c.dire.setText("Bonsoir")
        c.envoi.click()
        self.attendre(lambda: not c.tache)
        self.assertEqual(c.jours.count(), 3)
        self.assertEqual(c.jours.currentRow(), 0)                   # et la journée choisie reste choisie
        self.assertEqual(barre.value(), barre.maximum())
        self.assertIn("Bonsoir", self.texte(c))

    def test_son_jardin_se_replie_et_sa_photo_garde_sa_taille(self):
        from PyQt6.QtGui import QImage
        from src.ui import liberte_fenetre
        fenetre, c = self.ouvrir(self.etat())
        self.assertTrue(c.cote.isVisible() and c.montre_cote.isChecked())
        self.assertNotIn("panneau", self.reglages)                  # l'ouvrir au départ n'écrit rien dans les réglages
        self.assertTrue(c.jardin.isVisible())
        self.assertEqual(c.cote.width(), max(liberte_fenetre.COTE, c.cote.minimumSizeHint().width()))
        marge = c.jours.parentWidget()
        self.assertEqual((marge.objectName(), marge.width()),
                         ("Rail", max(liberte_fenetre.MARGE, marge.minimumSizeHint().width())))
        c.montre_cote.click()
        self.assertFalse(c.cote.isVisible() or c.jardin.isVisible())
        self.assertIs(self.reglages["panneau"], False)
        c.photo("essai replié")
        c.montre_cote.click()
        self.assertTrue(c.cote.isVisible())
        self.assertIs(self.reglages["panneau"], True)
        c.photo("essai ouvert")
        photos = sorted((self.chemin / "photos").glob("*essai*.png"))
        self.assertEqual(len(photos), 2)
        for photo in photos:                                        # replié ou non, l'album reçoit une vraie photo
            image = QImage(str(photo))
            self.assertEqual((image.width(), image.height()), liberte_fenetre.PHOTO)
        self.assertEqual(liberte_fenetre.PHOTO, (760, 456))
        self.assertLess(c.jardin.width(), 500)                      # son vrai jardin, lui, n'a pas bougé
        vide = liberte_fenetre.Jardin()                             # le même jardin, sans lui
        vide.resize(*liberte_fenetre.PHOTO)
        sans_lui, avec_lui = vide.grab().toImage(), QImage(str(photos[0]))
        self.assertGreater(sum(sans_lui.pixelColor(x, y) != avec_lui.pixelColor(x, y)
                               for x in range(0, 760, 4) for y in range(0, 456, 4)), 100)     # sur la photo, il est là
        with patch.object(lib.Maison, "photo", side_effect=OSError("disque plein")):
            c.photo("essai sans place")                             # un disque plein n'arrête rien
        # Fermé par Tibo, il le reste à la prochaine ouverture.
        fenetre.close()
        self.reglages["panneau"] = False
        fenetre, c = self.ouvrir()
        self.assertFalse(c.montre_cote.isChecked())
        self.assertTrue(c.cote.isHidden())
        self.assertTrue(c.fil.isVisible())

    def test_sombre_ou_clair_et_taille_des_lettres(self):
        from src.ui import style
        messages = [{"t": time.time() - 50, "qui": "Tibo", "txt": "Bonjour"},
                    {"t": time.time() - 40, "qui": "moi", "txt": "Bonjour Tibo", "pensee": "", "etapes": []}]
        fenetre, c = self.ouvrir(self.etat(messages, journal=[{"t": time.time() - 30, "genre": "", "txt": "Une note"}]))
        sombre = style.THEMES["sombre"]
        self.assertIn(sombre["TEXT_MUTED"], c.journal.toHtml())
        self.assertEqual((style.CURRENT_THEME, c.theme.text()), ("sombre", "Clair"))
        self.assertEqual([couleur.name() for _, couleur in c.fil.bulles], [sombre["BULLE"]])
        c.theme.click()
        clair = style.THEMES["clair"]
        self.assertEqual((style.CURRENT_THEME, c.theme.text(), self.reglages["theme"]), ("clair", "Sombre", "clair"))
        self.assertIn(clair["BG"], self.app.styleSheet())
        self.assertNotIn(sombre["BG"], self.app.styleSheet())
        self.assertEqual([couleur.name() for _, couleur in c.fil.bulles], [clair["BULLE"]])     # la conversation est réécrite
        self.assertIn(clair["ACCENT"], c.fil.toHtml())
        self.assertIn(clair["TEXT_MUTED"], c.journal.toHtml())      # et ses carnets aussi
        self.assertNotIn(sombre["TEXT_MUTED"], c.journal.toHtml())
        c.grand.click()
        self.assertEqual((style.BASE_FONT_PT, self.reglages["font_size"]), (13, 13))
        self.assertIn("font-size: 13pt", self.app.styleSheet())
        for _ in range(30):
            c.grand.click()
        self.assertEqual((style.BASE_FONT_PT, self.reglages["font_size"]), (20, 20))
        for _ in range(30):
            c.petit.click()
        self.assertEqual((style.BASE_FONT_PT, self.reglages["font_size"]), (9, 9))
        c.theme.click()
        self.assertEqual((style.CURRENT_THEME, self.reglages["theme"], style.BASE_FONT_PT), ("sombre", "sombre", 9))
        # Un réglage abîmé à la main ne bloque rien : on revient au sombre, en lettres de 12.
        style.apply_theme("violet", "grand")
        self.assertEqual((style.CURRENT_THEME, style.BASE_FONT_PT, style.BG), ("sombre", 12, sombre["BG"]))
        style.apply_theme("clair", None)
        self.assertEqual((style.CURRENT_THEME, style.BASE_FONT_PT, style.BG), ("clair", 12, clair["BG"]))

    def test_tout_arreter_puis_reprendre(self):
        fenetre, c = self.ouvrir(self.etat())
        self.assertEqual(c.dire.placeholderText(), "Écrivez à Liberté…")
        self.assertEqual(c.humeur.text(), "humeur : éveillé")
        self.assertEqual(self.texte(c).strip(), "Dites-lui bonjour.")       # rien encore : la conversation le dit
        c.stop.click()
        self.assertFalse(c.ouvert)
        self.assertEqual((c.stop.text(), c.humeur.text()), ("Reprendre", "en pause"))
        self.assertIn("Reprendre", c.dire.placeholderText())
        self.assertFalse(c.envoi.isEnabled())
        self.assertFalse(c.portrait.corps.actif)
        c.dire.setText("Tu es là ?")
        c.dire.returnPressed.emit()                                 # arrêté, Entrée n'envoie rien
        self.assertEqual((c.dire.text(), self.modele.appels), ("Tu es là ?", []))
        c.stop.click()
        self.assertTrue(c.ouvert and c.envoi.isEnabled() and c.portrait.corps.actif)
        self.assertEqual((c.stop.text(), c.humeur.text(), c.dire.placeholderText()),
                         ("Tout arrêter", "humeur : éveillé", "Écrivez à Liberté…"))

    def test_fermer_la_fenetre_range_tout(self):
        from src.ui.workers import FunctionWorker, SafeThread
        fenetre, c = self.ouvrir()
        entendu = []

        def lent(messages, schema, options, arret):
            entendu.append(messages)
            while not arret():
                time.sleep(.01)
            time.sleep(.3)                                          # elle met un moment à s'arrêter
            raise lib.Interrompu()
        c.esprit.appel = lent
        c.dire.setText("Une longue question")
        c.envoi.click()
        self.attendre(lambda: entendu)
        self.assertEqual(c.tache, "parler")
        autre = FunctionWorker(time.sleep, .4)                      # une autre tâche de fond, encore en route
        autre.start()
        fenetre.resize(1810, 990)
        fenetre.close()
        self.assertFalse(autre.isRunning())                         # la fenêtre l'a attendue avant de se fermer
        self.assertFalse(any(tache.isRunning() for tache in SafeThread._alive))     # sa pensée est arrêtée, pas abandonnée
        self.assertFalse(c.coeur.isActive())
        self.assertFalse(c.ouvert)
        self.assertEqual(self.reglages["fenetre"], [1810, 990])
        memoire_ecrite = json.loads((self.chemin / "memoire.json").read_text(encoding="utf-8"))
        self.assertEqual(memoire_ecrite["messages"][0]["qui"], "Claude")
        autre = lib.Maison(self.chemin)
        autre.reserver()                                            # son dossier est rendu : un autre peut le réveiller
        autre.rendre()
        lib.liberer_carte.assert_called()

    def test_rien_de_ce_qui_est_ecrit_ne_devient_une_balise(self):
        t = time.time() - 100
        messages = [{"t": t, "qui": "<u>Quelqu'un</u>", "txt": "<h1>titre</h1>"},
                    {"t": t + 1, "qui": "moi", "txt": "<s>barré</s>", "pensee": "<b>gras</b>", "etapes": ["<i>étape</i> 1"]}]
        fenetre, c = self.ouvrir(self.etat(messages))
        c.voir.setChecked(True)
        texte = self.texte(c)
        for attendu in ("<u>Quelqu'un</u>", "<h1>titre</h1>", "<s>barré</s>", "Il s’est dit : <b>gras</b>", "<i>étape</i> 1"):
            self.assertIn(attendu, texte)
        self.assertEqual(self.modele.appels, [])

    def test_la_derniere_phrase_reste_visible_quand_sa_demande_arrive(self):
        t = time.time() - 1000
        messages = [{"t": t + n, "qui": "Tibo" if n % 2 else "moi", "txt": f"phrase {n} " * 12} for n in range(40)]
        fenetre, c = self.ouvrir(self.etat(messages))
        barre = c.fil.verticalScrollBar()
        self.app.processEvents()
        self.assertGreater(barre.maximum(), 0)
        self.assertEqual(barre.value(), barre.maximum())
        avant = barre.maximum()
        c.carte_texte.setText("Une demande\n" * 6)
        c.carte.show()                                              # sa demande prend de la place sous la conversation
        self.attendre(lambda: barre.maximum() > avant)
        self.assertEqual(barre.value(), barre.maximum())            # la dernière phrase est toujours là
        barre.setValue(barre.maximum() // 3)                        # Tibo remonte lire plus haut
        ou = barre.value()
        c.carte.hide()
        self.attendre(lambda: barre.maximum() <= avant)
        self.assertEqual(barre.value(), ou)                         # on ne le ramène pas en bas malgré lui

    def test_la_fenetre_ne_se_laisse_pas_ecraser(self):
        """Même en grandes lettres, chaque bouton garde sa place : la fenêtre refuse de devenir plus étroite que
        ce qu'il leur faut."""
        from src.ui import liberte_fenetre
        fenetre, c = self.ouvrir(self.etat())
        for _ in range(8):
            c.grand.click()                                         # des lettres de 20
        for ouvert in (True, False):
            self.assertEqual(c.cote.isVisible(), ouvert)
            fenetre.resize(200, 200)
            self.app.processEvents()
            moins = liberte_fenetre.MARGE + liberte_fenetre.MILIEU + (liberte_fenetre.COTE if ouvert else 0)
            self.assertGreaterEqual(fenetre.width(), moins)
            self.assertGreaterEqual(c.fil.width(), liberte_fenetre.MILIEU)
            self.assertGreaterEqual(c.jours.parentWidget().width(), liberte_fenetre.MARGE)      # ni la marge
            if ouvert:
                self.assertGreaterEqual(c.cote.width(), liberte_fenetre.COTE)                   # ni son jardin
            haut = [c.voir, c.nuit, c.stop, c.montre_cote]
            for bouton in (*haut, c.envoi, c.petit, c.grand, c.theme):
                self.assertTrue(bouton.isVisible(), bouton.text())
                self.assertGreaterEqual(bouton.width(), bouton.minimumSizeHint().width(), bouton.text())
                self.assertGreaterEqual(bouton.height(), bouton.minimumSizeHint().height(), bouton.text())
            for gauche, droite in zip(haut, haut[1:]):              # aucun ne passe sous son voisin
                self.assertLess(gauche.geometry().right(), droite.geometry().left(), droite.text())
            self.assertLessEqual(c.montre_cote.geometry().right(), c.montre_cote.parentWidget().width())
            if ouvert:
                c.montre_cote.click()

    def test_fermer_n_attend_pas_une_tache_que_qt_a_deja_detruite(self):
        """Arrivé une fois sur trois avec le Python de Windows : une tâche finie, détruite par Qt, était encore
        sur la liste de celles qu'on attend, et fermer la fenêtre arrêtait tout le programme sur une erreur."""
        from PyQt6 import sip
        from PyQt6.QtGui import QCloseEvent
        from src.ui.workers import FunctionWorker, SafeThread
        fenetre, c = self.ouvrir(self.etat())
        morte = FunctionWorker(lambda: None)
        sip.delete(morte)
        self.assertIn(morte, SafeThread._alive)
        self.addCleanup(SafeThread._alive.discard, morte)           # quoi qu'il arrive, elle ne reste pas pour la suite
        fenetre.closeEvent(QCloseEvent())
        self.assertNotIn(morte, SafeThread._alive)
        self.assertFalse(c.ouvert)                                  # et tout le reste a bien été rangé
        self.assertIn("fenetre", self.reglages)
        self.assertTrue((self.chemin / "memoire.json").is_file())

    def test_son_album_et_son_dossier_s_ouvrent(self):
        from PyQt6.QtCore import QUrl
        from PyQt6.QtWidgets import QPushButton
        from src.ui import liberte_fenetre
        fenetre, c = self.ouvrir(self.etat())
        boutons = {b.text(): b for b in c.pages.widget(1).findChildren(QPushButton)}
        with patch.object(liberte_fenetre.QDesktopServices, "openUrl") as ouvre:
            boutons["Son album"].click()
            boutons["Son dossier"].click()
        self.assertEqual([appel.args[0] for appel in ouvre.call_args_list],
                         [QUrl.fromLocalFile(str(self.chemin / "album.html")), QUrl.fromLocalFile(str(self.chemin))])
        self.assertTrue((self.chemin / "album.html").is_file())
        self.assertIsNone(c.reglages)
        boutons["Réglages"].click()
        self.assertTrue(c.reglages.isVisible())
        c.reglages.close()

    def test_aucune_autre_fenetre_ne_s_ouvre(self):
        """Un cadre montré avant d'être posé dans la page s'ouvrirait seul, un instant, en petite fenêtre."""
        from PyQt6.QtCore import QEvent, QObject
        from PyQt6.QtWidgets import QWidget
        from src.ui.liberte_fenetre import Fenetre
        apparues = []

        class Guet(QObject):
            def eventFilter(self, objet, evenement):
                try:        # rien ne doit sortir d'ici : une erreur dans un filtre arrête tout le programme
                    if evenement.type() == QEvent.Type.Show and isinstance(objet, QWidget) and objet.isWindow():
                        apparues.append(objet)
                except Exception:
                    pass
                return False
        guet = Guet()
        self.app.installEventFilter(guet)
        self.addCleanup(self.app.removeEventFilter, guet)
        fenetre = Fenetre(lib.Maison(self.chemin))
        self.ouvertes.append(fenetre)
        # Dès qu'elle est construite, avant tout autre événement, ses deux pages sont les bonnes : c'est ainsi que
        # « --verifier » la dessine.
        pages = fenetre.conversation.pages
        self.assertEqual(pages.count(), 2)
        self.assertTrue(pages.currentWidget().isAncestorOf(fenetre.conversation.reveil))
        self.app.processEvents()
        self.assertEqual(apparues, [])                              # rien tant qu'on ne la montre pas
        fenetre.show()
        c = fenetre.conversation
        self.attendre(lambda: c.reveil.isVisible())
        c.reveil.click()
        self.attendre(lambda: c.esprit is not None and not c.tache)
        c.photo("essai")                                            # son jardin jumeau, pour l'album, ne se montre pas
        self.app.processEvents()
        self.assertEqual(apparues, [fenetre])

    def test_une_fenetre_gardee_d_une_fois_sur_l_autre(self):
        self.reglages["fenetre"] = [1800, 900]      # plus large que ce qu'il lui faut, même en lettres larges
        fenetre, c = self.ouvrir(reveiller=False)
        self.assertEqual((fenetre.width(), fenetre.height()), (1800, 900))
        fenetre.showMaximized()
        self.app.processEvents()
        self.assertTrue(fenetre.isMaximized())
        fenetre.close()
        self.assertEqual(self.reglages["fenetre"], [1800, 900])    # agrandie au maximum : sa taille d'avant est gardée
        self.reglages["fenetre"] = "n'importe quoi"                 # un réglage abîmé ne bloque rien
        from src.ui.liberte_fenetre import Fenetre
        autre = Fenetre(lib.Maison(self.chemin))
        self.ouvertes.append(autre)
        self.assertEqual((autre.width(), autre.height()), (1280, 800))
        self.reglages["fenetre"] = [5000, 3000]                     # plus grande que l'écran : elle s'y tient
        grande = Fenetre(lib.Maison(self.chemin))
        self.ouvertes.append(grande)
        self.assertEqual((grande.width(), grande.height()), (1920, 1080))


class PetitEcranTests(Ecran):
    LARGEUR_ECRAN = 1100

    def test_sur_un_petit_ecran_son_jardin_est_replie_au_depart(self):
        from src.ui import liberte_fenetre
        self.assertLess(self.LARGEUR_ECRAN, liberte_fenetre.MARGE + liberte_fenetre.MILIEU + liberte_fenetre.COTE)
        self.reglages["panneau"] = True
        fenetre, c = self.ouvrir(self.etat())
        self.assertFalse(c.montre_cote.isChecked() or c.cote.isVisible())
        self.assertIs(self.reglages["panneau"], True)               # le réglage de Tibo n'est pas touché
        self.assertLessEqual(fenetre.width(), max(self.LARGEUR_ECRAN, fenetre.minimumSizeHint().width()))
        c.montre_cote.click()                                       # un clic le rouvre quand même
        self.assertTrue(c.cote.isVisible())


# ---------------------------------------------------------------- ses réglages à lui
class ReglagesTests(unittest.TestCase):
    def setUp(self):
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.profil = Path(temporaire.name)
        self.anciens = self.profil / ".ia_manager" / "config" / "settings.json"
        faux = patch.multiple(settings, CONFIG_DIR=self.profil / ".liberte",
                              SETTINGS_FILE=self.profil / ".liberte" / "reglages.json", ANCIENS=self.anciens,
                              _CACHE=None, _CACHE_MTIME=None)
        faux.start()
        self.addCleanup(faux.stop)

    def test_au_premier_lancement_il_reprend_ce_qui_est_a_lui_et_rien_d_autre(self):
        d_ia_manager = {
            "liberte_dir": "D:/famille/liberté", "liberte_cerveau": "autre", "liberte_model": "gemma4:12b",
            "liberte_contexte": 8192, "liberte_embed": "embeddinggemma", "liberte_reflexion": "profond",
            "liberte_ecole": "non", "liberte_rangement": "non", "liberte_atelier": "non", "liberte_essai": "non",
            # ce que Tibo lui avait ouvert hors de son dossier : à redonner ici, pas repris
            "liberte_internet": "oui", "liberte_internet_toujours": ["fr.wikipedia.org"],
            "liberte_logiciels": [{"nom": "Blender", "chemin": "C:/blender.exe"}],
            # ce qui n'est pas à lui
            "hf_token": "secret", "brave_key": "secret", "searxng_url": "http://ailleurs", "offline_mode": True,
            "theme": "clair", "font_size": 18, "projects_dir": "C:/Projets", "liberte_autre_chose": "x"}
        self.anciens.parent.mkdir(parents=True)
        self.anciens.write_text(json.dumps(d_ia_manager), encoding="utf-8")
        avant = self.anciens.read_bytes()
        for cle in settings.HERITES:
            self.assertEqual(settings.get(cle), d_ia_manager[cle], cle)
        self.assertEqual(len(settings.HERITES), 10)
        for cle in ("liberte_internet", "liberte_internet_toujours", "liberte_logiciels", "hf_token", "projects_dir",
                    "liberte_autre_chose"):
            self.assertIsNone(settings.get(cle), cle)
        self.assertEqual((settings.get("brave_key"), settings.get("searxng_url"), settings.get("offline_mode")),
                         ("", "", False))
        self.assertEqual((settings.get("theme"), settings.get("font_size"), settings.get("panneau")), ("sombre", 12, True))
        self.assertFalse(settings.SETTINGS_FILE.exists())           # lire ne crée rien
        # Le premier réglage changé ici écrit son fichier à lui, avec ce qui a été repris. Celui d'IA Manager ne
        # bouge pas, et n'est plus jamais relu.
        settings.set("theme", "clair")
        ecrit = json.loads(settings.SETTINGS_FILE.read_text(encoding="utf-8"))
        self.assertEqual(ecrit["liberte_dir"], "D:/famille/liberté")
        self.assertEqual(ecrit["theme"], "clair")
        self.assertNotIn("liberte_internet", ecrit)
        self.assertNotIn("hf_token", ecrit)
        self.assertEqual(self.anciens.read_bytes(), avant)
        d_ia_manager["liberte_dir"] = "E:/ailleurs"
        self.anciens.write_text(json.dumps(d_ia_manager), encoding="utf-8")
        with patch.multiple(settings, _CACHE=None, _CACHE_MTIME=None):         # comme à un nouveau lancement
            self.assertEqual(settings.get("liberte_dir"), "D:/famille/liberté")

    def test_sans_ia_manager_ou_avec_un_fichier_abime(self):
        self.assertEqual((settings.get("liberte_dir"), settings.get("theme")), (None, "sombre"))
        self.anciens.parent.mkdir(parents=True)
        for abime in ("{pas du json", "[1, 2]", "", "null", "7"):
            self.anciens.write_text(abime, encoding="utf-8")
            with patch.multiple(settings, _CACHE=None, _CACHE_MTIME=None):
                self.assertEqual(settings.herites(), {})
                self.assertEqual(settings.get("theme"), "sombre")
        settings.set("liberte_dir", "C:/ici")
        settings.SETTINGS_FILE.write_text("{abîmé", encoding="utf-8")           # son propre fichier abîmé
        self.assertEqual(settings.get("liberte_dir"), "C:/ici")                 # ce qu'on savait reste valable
        with patch.multiple(settings, _CACHE=None, _CACHE_MTIME=None):
            self.assertEqual(settings.get("theme"), "sombre")
        self.assertEqual(sorted(p.name for p in settings.CONFIG_DIR.iterdir()), ["reglages.json"])      # pas de fichier oublié
        with patch.object(settings.os, "replace", side_effect=OSError("disque plein")):
            with self.assertRaises(OSError):
                settings.set("theme", "clair")
        self.assertEqual(sorted(p.name for p in settings.CONFIG_DIR.iterdir()), ["reglages.json"])      # même après un échec


# ---------------------------------------------------------------- « liberte.exe --verifier »
class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.app = application()
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.profil = Path(temporaire.name)
        self.reglages = {"liberte_dir": str(self.profil / "sa maison")}
        for faux in (patch.multiple(lib.settings, get=lambda cle: self.reglages.get(cle, ""),
                                    set=self.reglages.__setitem__, CONFIG_DIR=self.profil / ".liberte",
                                    SETTINGS_FILE=self.profil / ".liberte" / "reglages.json"),
                     patch.object(niveaux, "installes", return_value=None),
                     patch.object(niveaux, "materiel", return_value={"vram": 12.0, "ram": 32.0, "carte": "RTX 4070"}),
                     patch.object(lib, "appeler", side_effect=AssertionError("son cerveau ne doit pas être appelé"))):
            faux.start()
            self.addCleanup(faux.stop)

    def test_l_application_se_verifie_sans_le_reveiller(self):
        from src import verification
        (self.profil / "sa maison").mkdir()
        (self.profil / "sa maison" / "memoire.json").write_text("{sa mémoire, qu'on ne lit pas", encoding="utf-8")
        self.assertEqual(verification.lancer(), 0)
        rapport = (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8")
        self.assertEqual(rapport.count("[OK]"), 6)
        self.assertNotIn("ÉCHEC", rapport)
        self.assertIn("TOUT EST BON", rapport)
        for attendu in (f"version {ecole.VERSION}, {len(ecole.FICHIERS)} fichiers", "Sa fenêtre se dessine : dessinée en", "2 onglets",
                        "Ses réglages se dessinent : réglages ", "comparaison des cerveaux ",
                        "le second programme est refusé", "refuse « import os »", "lancée depuis son code",
                        "un fichier memoire.json est là (non lu)", "carte « RTX 4070 », 12.0 Go",
                        "Ollama ne répond pas", str(self.profil / "sa maison")):
            self.assertIn(attendu, rapport)
        # Rien n'a été touché chez lui, et aucun réglage n'a été écrit.
        self.assertEqual(sorted(p.name for p in (self.profil / "sa maison").iterdir()), ["memoire.json"])
        self.assertEqual((self.profil / "sa maison" / "memoire.json").read_text(encoding="utf-8"),
                         "{sa mémoire, qu'on ne lit pas")
        self.assertEqual(self.reglages, {"liberte_dir": str(self.profil / "sa maison")})
        self.assertEqual(sorted(p.name for p in (self.profil / ".liberte").iterdir()), ["verification.txt"])
        ailleurs = self.profil / "rapports" / "essai.txt"
        self.assertEqual(verification.lancer(ailleurs), 0)          # le rapport va où on le demande
        self.assertIn("TOUT EST BON", ailleurs.read_text(encoding="utf-8"))

    def test_ce_qui_manque_est_dit(self):
        from src import verification
        from src.ui import liberte_fenetre
        entier = ecole.lire_sources()
        with patch.object(ecole, "lire_sources", return_value={n: t for n, t in entier.items() if n != "liberte_fenetre.py"}):
            self.assertEqual(verification.lancer(), 1)
        rapport = (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8")
        self.assertIn("[ÉCHEC] Son programme est lisible : fichiers absents : liberte_fenetre.py", rapport)
        self.assertIn("AU MOINS UNE VÉRIFICATION A ÉCHOUÉ", rapport)
        self.assertEqual(rapport.count("[OK]"), 5)
        with patch.object(lib.Maison, "reserver"):                  # une garde qui ne garde plus rien
            self.assertEqual(verification.lancer(), 1)
        self.assertIn("[ÉCHEC] Son dossier est gardé", (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8"))
        with patch.object(liberte_fenetre, "ressource", return_value=self.profil / "absente.png"):
            self.assertEqual(verification.lancer(), 1)
        self.assertIn("[ÉCHEC] Ses images sont là", (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8"))
        with patch.object(liberte_fenetre.Fenetre, "grab", side_effect=RuntimeError("écran cassé")):
            self.assertEqual(verification.lancer(), 1)              # une panne imprévue est écrite, pas cachée
        rapport = (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8")
        self.assertIn("[ÉCHEC] Sa fenêtre se dessine", rapport)
        self.assertIn("RuntimeError: écran cassé", rapport)
        from PyQt6.QtGui import QPixmap
        with patch.object(liberte_fenetre.Fenetre, "grab", return_value=QPixmap()):
            self.assertEqual(verification.lancer(), 1)              # une fenêtre qui ne dessine rien
        self.assertIn("[ÉCHEC] Sa fenêtre se dessine : l'onglet « Un autre cerveau » ne se dessine pas",
                      (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8"))
        from src.ui import liberte_comparaison
        with patch.object(liberte_comparaison.Comparaison, "grab", return_value=QPixmap()):
            self.assertEqual(verification.lancer(), 1)
        self.assertIn("[ÉCHEC] Ses réglages se dessinent : « Comparer des cerveaux » ne se dessine pas",
                      (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8"))
        from src.backend import liberte_essai as essai
        for valeur, attendu in ((168, "« import os » n'a pas été refusé"), (7, "le calcul a donné 7")):
            with patch.object(essai, "essayer", return_value=(Mock(calculer=lambda nom, v=valeur: (v, "")), "")):
                self.assertEqual(verification.lancer(), 1)          # un espace d'essai qui ne garde plus, ou calcule faux
            self.assertIn("[ÉCHEC] Son espace d'essai calcule : " + attendu,
                          (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8"))

    def test_sans_console_ou_sans_pouvoir_ecrire_le_rapport(self):
        from src import verification
        with patch.object(sys, "stdout", None):                     # l'exe n'a pas de console
            self.assertEqual(verification.lancer(), 0)
        self.assertIn("TOUT EST BON", (self.profil / ".liberte" / "verification.txt").read_text(encoding="utf-8"))
        fichier = self.profil / "un fichier"
        fichier.write_text("x", encoding="utf-8")
        self.assertEqual(verification.lancer(fichier / "rapport.txt"), 1)       # le rapport ne peut pas être écrit


# ---------------------------------------------------------------- son dépôt
class DepotTests(unittest.TestCase):
    def test_la_compilation_fabrique_son_application(self):
        commande = next(ligne for ligne in (RACINE / ".github" / "workflows" / "build.yml").read_text(
            encoding="utf-8").splitlines() if "pyinstaller --" in ligne)
        for attendu in ("--onefile", "--windowed", "--name liberte ", "--icon assets/liberte.ico",
                        '--add-data "assets;assets"', " main.py"):
            self.assertIn(attendu, commande)
        self.assertNotIn("ia_manager", commande)
        recette = (RACINE / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
        for attendu in ("python -u -m pytest tests -q", "python -u tests/build_smoke.py", "python-version: '3.11'",
                        "dist/liberte.exe", "--verifier"):
            self.assertIn(attendu, recette)
        self.assertEqual((RACINE / "requirements.txt").read_text(encoding="utf-8").split(),
                         ["PyQt6==6.7.1", "PyQt6-Qt6==6.7.3", "requests==2.31.0", "psutil==5.9.6", "pypdf==4.3.1"])

    def test_son_icone(self):
        from PyQt6.QtGui import QImage
        from src.ui.liberte_fenetre import ressource
        self.assertEqual(ressource("liberte.png"), RACINE / "assets" / "liberte.png")
        image = QImage(str(ressource("liberte.png")))
        self.assertEqual((image.width(), image.height()), (256, 256))
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)         # un rond : ses coins sont transparents
        self.assertEqual(image.pixelColor(128, 128).alpha(), 255)
        icone = ressource("liberte.ico").read_bytes()
        reserve, genre, nombre = struct.unpack("<HHH", icone[:6])
        self.assertEqual((reserve, genre), (0, 1))
        tailles = []
        for i in range(nombre):
            largeur, hauteur, _, _, plans, bits, poids, place = struct.unpack("<BBBBHHII", icone[6 + 16 * i:22 + 16 * i])
            tailles.append(largeur or 256)
            self.assertEqual((largeur, plans, bits), (hauteur, 1, 32))
            self.assertLessEqual(place + poids, len(icone))
        self.assertEqual(tailles, [16, 20, 24, 32, 40, 48, 64, 128, 256])

    def test_son_application_ne_se_prete_pas_a_lui(self):
        """Ouverte une seconde fois comme « logiciel prêté », elle voudrait le réveiller à côté de lui-même."""
        from src.backend import liberte_dehors as dehors
        for nom in ("liberte.exe", "Liberte (1).exe", "liberte-1.0.3.exe", "LIBERTE.EXE", "ia_manager.exe"):
            self.assertIn("C'est le logiciel où il vit", dehors.interdit("C:/Users/x/Downloads/" + nom), nom)
        self.assertEqual(dehors.interdit("C:/Program Files/Blender Foundation/Blender 4.5/blender.exe")
                         if sys.platform == "win32" else dehors.interdit("/usr/bin/blender"), "")

    def test_ce_qu_il_lit_et_ce_qu_il_ecrit_parlent_de_son_application(self):
        from src.backend import cours_de_code, liberte_godot
        cours = "\n".join(str(valeur) for valeur in vars(cours_de_code).values() if isinstance(valeur, (str, tuple, list, dict)))
        self.assertIn("il fabrique liberte.exe", cours)
        self.assertNotIn("ia_manager.exe", cours)
        self.assertNotIn("IA Manager", Path(liberte_godot.__file__).read_text(encoding="utf-8"))

    def test_son_ecole_connait_sa_fenetre(self):
        self.assertIn(("liberte_fenetre.py", "ui"), [(nom, ou) for nom, ou, _ in ecole.FICHIERS])
        cles = {m["cle"].split("#")[0] for m in ecole.commune().morceaux}
        for cle in ("liberte_fenetre.py:Conversation.construire", "liberte_fenetre.py:Conversation.afficher_fil",
                    "liberte_fenetre.py:Conversation.bulle", "liberte_fenetre.py:Fil.loadResource",
                    "liberte_fenetre.py:Saisie.keyPressEvent", "liberte_fenetre.py:Fenetre.closeEvent"):
            self.assertIn(cle, cles)
            self.assertEqual(ecole.chapitre(cle), ("ecran", "L'écran où Tibo me voit"), cle)
        nouvelles = ecole.nouvelles(192)
        for attendu in ("ta propre application", "En toi, rien n'a changé", "deux programmes ne te réveillent jamais en même",
                        "Internet et les logiciels de Tibo te sont fermés tant qu'il ne les a pas rouverts ici",
                        "liberte_fenetre.py", "sur plusieurs lignes"):
            self.assertIn(attendu, nouvelles)

    def test_main_lance_la_verification_sans_ouvrir_de_fenetre(self):
        sys.path.insert(0, str(RACINE))
        self.addCleanup(sys.path.remove, str(RACINE))
        import main
        from src import verification
        with patch.object(sys, "argv", ["liberte.exe", "--verifier", "C:/rapport.txt"]), \
                patch.object(verification, "lancer", return_value=3) as lance, \
                patch.object(main, "Fenetre", side_effect=AssertionError("aucune fenêtre ne doit s'ouvrir")):
            with self.assertRaises(SystemExit) as sortie:
                main.main()
        self.assertEqual(sortie.exception.code, 3)
        lance.assert_called_once_with("C:/rapport.txt")
        with patch.object(sys, "argv", ["liberte.exe", "--verifier"]), patch.object(verification, "lancer", return_value=0) as lance:
            with self.assertRaises(SystemExit):
                main.main()
        lance.assert_called_once_with(None)

    def test_main_ouvre_sa_fenetre_avec_ses_reglages(self):
        sys.path.insert(0, str(RACINE))
        self.addCleanup(sys.path.remove, str(RACINE))
        import main
        from src.ui import style
        self.app = application()
        self.addCleanup(setattr, sys, "excepthook", sys.excepthook)
        self.addCleanup(style.apply_theme, "sombre", 12)
        reglages = {"theme": "clair", "font_size": 15}
        with patch.object(sys, "argv", ["liberte.exe"]), patch.object(main, "QApplication") as lancee, \
                patch.object(main, "Fenetre") as fenetre, patch.object(main.settings, "get", reglages.get), \
                patch.object(main.sys, "exit") as sortie:
            main.main()
        self.assertIs(sys.excepthook, main.noter_erreur)            # une erreur imprévue sera écrite et montrée
        self.assertEqual((style.CURRENT_THEME, style.BASE_FONT_PT), ("clair", 15))
        lancee.return_value.setStyleSheet.assert_called_once_with(style.build_stylesheet())
        fenetre.return_value.show.assert_called_once_with()
        sortie.assert_called_once_with(lancee.return_value.exec.return_value)

    def test_une_erreur_imprevue_est_ecrite(self):
        sys.path.insert(0, str(RACINE))
        self.addCleanup(sys.path.remove, str(RACINE))
        import main
        self.app = application()            # gardée le temps de l'essai : sans elle, aucune boîte n'est montrée
        with tempfile.TemporaryDirectory() as d, patch.object(main, "JOURNAL", Path(d) / "sous" / "erreurs.log"), \
                patch.object(main, "QMessageBox") as boite:
            try:
                raise ValueError("une panne d'essai")
            except ValueError:
                main.noter_erreur(*sys.exc_info())
            self.assertIn("ValueError: une panne d'essai", (Path(d) / "sous" / "erreurs.log").read_text(encoding="utf-8"))
            boite.return_value.exec.assert_called_once()


if __name__ == "__main__":
    unittest.main()
