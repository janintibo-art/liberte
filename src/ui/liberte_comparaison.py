"""La page « Comparer des cerveaux » : une question, plusieurs cerveaux, leurs réponses côte à côte.

Liberté n'y est pas : ce sont des modèles seuls, sans ses souvenirs ni son caractère. Tibo y voit ce qui change d'un
cerveau à l'autre avant de décider quoi que ce soit."""
import re

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QTextCursor, QTextDocument
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QScrollArea, QSplitter, QTextBrowser, QVBoxLayout, QWidget,
)

from src.backend import liberte as lib
from src.backend import liberte_comparer as comparer
from src.backend import liberte_niveaux as niveaux
from src.backend import local_jobs
from src.ui.liberte_reglages import Liste, go
from src.ui.workers import CancellableFunctionWorker, DownloadWorker, FunctionWorker

_SANS_HTML = QTextDocument.MarkdownFeature.MarkdownDialectGitHub | QTextDocument.MarkdownFeature.MarkdownNoHTML
# Un programme dans la réponse d'un modèle : le décalage de sa barrière, la barrière, son langage, puis ses lignes.
_PROGRAMME = re.compile(r"^([ \t]*)(`{3,}|~{3,})([^\n]*)\n(.*?)(?:^[ \t]*\2|\Z)", re.S | re.M)


def programmes(texte):
    """Les programmes de cette réponse, au caractère près : (langage, programme)."""
    return [(p[3].strip(), re.sub(rf"(?m)^[ \t]{{0,{len(p[1])}}}", "", p[4]) if p[1] else p[4])
            for p in _PROGRAMME.finditer(texte)]


def mettre_en_page(page, texte):
    """Écrit dans cette page la réponse d'un modèle. Ses titres, ses listes, ses tableaux et son code sont mis en forme ;
    les balises qu'il écrirait restent du texte. Un programme écrit au milieu d'une liste en sort : Qt donnerait un numéro
    à chacune de ses lignes."""
    siens = iter(programmes(texte))

    def sorti(p):
        langage, source = next(siens)
        return "\n{0}{1}\n{2}\n{0}\n".format(p[2], langage, source.rstrip("\n"))
    page.setMarkdown(_PROGRAMME.sub(sorti, texte), _SANS_HTML)


class Demande(CancellableFunctionWorker):
    """Une question posée à un cerveau. Elle attend son tour dans la file des pensées de Liberté."""
    ecrit = pyqtSignal(str)         # tout ce qu'il a déjà écrit, au fur et à mesure

    def __init__(self, modele, question, avant):
        super().__init__(comparer.demander, modele, question, avant, queue_label="Comparaison de cerveaux")
        self.args += (self.ecrit.emit,)


class Colonne(QFrame):
    """La réponse d'un cerveau."""

    def __init__(self, nom):
        super().__init__()
        self.setObjectName("Card")
        self.setMinimumWidth(230)
        rang = QVBoxLayout(self)
        self.titre = QLabel(nom)
        self.titre.setObjectName("Entete")
        self.titre.setWordWrap(True)
        self.note = QLabel()
        self.note.setObjectName("Note")
        self.note.setWordWrap(True)
        self.texte = QTextBrowser()
        self.texte.setObjectName("Fil")
        self.texte.setAccessibleName(f"La réponse de {nom}")
        self.texte.setOpenLinks(False)      # un lien écrit par un modèle ne mène nulle part
        rang.addWidget(self.titre)
        rang.addWidget(self.note)
        rang.addWidget(self.texte, 1)

    def dire(self, note, texte="", en_cours=False):
        self.note.setText(note)
        mettre_en_page(self.texte.document(), texte)
        # On suit ce qui s'écrit ; une réponse finie se lit du début. Qt montre l'endroit du curseur quand la colonne paraît.
        self.texte.moveCursor(QTextCursor.MoveOperation.End if en_cours else QTextCursor.MoveOperation.Start)
        ascenseur = self.texte.verticalScrollBar()
        ascenseur.setValue(ascenseur.maximum() if en_cours else 0)


class Comparaison(QDialog):
    change = pyqtSignal()           # un cerveau a été installé ou retiré : les réglages relisent ce qui est là

    def __init__(self, maison, parent=None):
        super().__init__(parent)
        self.maison = maison
        self.presents = None        # les modèles installés dans Ollama ; None tant qu'on ne sait pas
        self.libre = None           # Go libres sur le disque
        self.liste = []             # ce qu'on peut comparer (voir comparer.cerveaux)
        self.coches = None          # les modèles cochés ; None tant qu'on ne sait pas ce qui est installé
        self.gardees = comparer.reponses()
        self.rates = {}             # ce qui n'a pas abouti : {(modèle, question, consigne): (ce qu'on en dit, texte)}
        self.colonnes = {}          # {modèle: sa colonne}
        self.file = []              # les modèles à qui il reste à demander
        self.en_tout = 0            # à combien on demande, pour dire où on en est
        self.en_cours = None        # (modèle, question, consigne) de la demande en cours
        self.en_partie = ""         # ce que ce modèle a déjà écrit
        self.arrete = False         # Tibo a cliqué « Arrêter »
        self.arrivant = None        # le cerveau qui se télécharge
        self.message = ""           # ce qu'on dit sous la liste : un téléchargement, une panne
        self.lecture = self.demande = self.telechargement = self.retrait = None
        self.setWindowTitle("Comparer des cerveaux")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        ecran = self.screen().availableGeometry() if self.screen() else None
        self.resize(min(1280, ecran.width() - 40) if ecran else 1280, min(820, ecran.height() - 80) if ecran else 820)
        racine = QVBoxLayout(self)
        self.dire_note(racine, "La même question à chacun, l’un après l’autre. Ce n’est pas Liberté qui répond : ce sont "
                               "des modèles seuls, sans ses souvenirs ni son caractère. On leur demande seulement de "
                               "répondre en français, en dix phrases au plus.")
        self.partage = QSplitter()
        self.partage.setChildrenCollapsible(False)
        self.partage.addWidget(self.cote_cerveaux())
        self.partage.addWidget(self.cote_question())
        self.partage.setStretchFactor(1, 1)
        racine.addWidget(self.partage, 1)
        self.copier = QPushButton("Copier les réponses")
        self.copier.setToolTip("La question et toutes les réponses affichées, en texte simple, à coller où vous voulez")
        self.copier.clicked.connect(self.copier_reponses)
        fermer = QPushButton("Fermer")
        fermer.clicked.connect(self.close)
        rang = QHBoxLayout()
        rang.addStretch(1)
        rang.addWidget(self.copier)
        rang.addWidget(fermer)
        racine.addLayout(rang)
        for bouton in self.findChildren(QPushButton):
            bouton.setAutoDefault(False)    # la touche Entrée ne lance rien toute seule
        self.choisir_question()

    @staticmethod
    def dire_note(dans, texte="", nom="Muted"):
        label = QLabel(texte)
        label.setObjectName(nom)
        label.setWordWrap(True)
        dans.addWidget(label)
        return label

    @staticmethod
    def defilant(contenu):
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setWidget(contenu)
        return zone

    def cote_cerveaux(self):
        """À gauche : les cerveaux, installés ou à installer."""
        cote = self.gauche = QWidget()
        rang = QVBoxLayout(cote)
        rang.setContentsMargins(0, 0, 8, 0)
        self.choix = QWidget()
        self.rangs = QVBoxLayout(self.choix)
        self.rangs.setContentsMargins(0, 0, 8, 0)
        zone = self.defilant(self.choix)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rang.addWidget(zone, 1)
        self.cerveaux_note = self.dire_note(rang)
        self.barre = QProgressBar()
        self.barre.hide()
        self.annuler = QPushButton("Annuler le téléchargement")
        self.annuler.clicked.connect(self.annuler_telechargement)
        self.annuler.hide()
        rang.addWidget(self.barre)
        rang.addWidget(self.annuler)
        return cote

    def cote_question(self):
        """À droite : la question, puis les réponses."""
        cote = QWidget()
        rang = QVBoxLayout(cote)
        rang.setContentsMargins(8, 0, 0, 0)
        self.questions = Liste()
        self.questions.setAccessibleName("La question")
        for q in comparer.QUESTIONS:
            self.questions.addItem(q["nom"], q["texte"])
        self.questions.addItem("Votre propre question", "")
        self.questions.currentIndexChanged.connect(self.choisir_question)
        rang.addWidget(self.questions)
        self.question = QPlainTextEdit()
        self.question.setAccessibleName("Le texte de la question")
        self.question.setPlaceholderText("Écrivez votre question ici")
        self.question.setTabChangesFocus(True)
        self.question.textChanged.connect(self.montrer)
        rang.addWidget(self.question)
        self.regarder = self.dire_note(rang)
        self.valeurs = QCheckBox("Avec les valeurs de Liberté")
        self.valeurs.setToolTip("Donne d’abord à chacun les valeurs que vous et Claude transmettez à Liberté, et le droit "
                                "de dire non. Rien d’autre de Liberté ne leur est donné.")
        self.valeurs.toggled.connect(self.montrer)
        self.poser = QPushButton("Poser la question")
        self.poser.setObjectName("Primary")
        self.poser.clicked.connect(self.demander)
        self.stop = QPushButton("Arrêter")
        self.stop.clicked.connect(self.interrompre)
        self.stop.hide()
        ligne = QHBoxLayout()
        ligne.addWidget(self.valeurs)
        ligne.addStretch(1)
        ligne.addWidget(self.stop)
        ligne.addWidget(self.poser)
        rang.addLayout(ligne)
        self.etat = self.dire_note(rang)
        reponses = QWidget()
        self.cote_a_cote = QHBoxLayout(reponses)
        self.cote_a_cote.setContentsMargins(0, 0, 0, 0)
        rang.addWidget(self.defilant(reponses), 1)
        return cote

    def showEvent(self, event):
        super().showEvent(event)
        self.question.setFixedHeight(self.question.fontMetrics().lineSpacing() * 3 + 26)       # trois lignes, puis il défile
        self.relire()

    # ---------------------------------------------------------------- les cerveaux
    def relire(self):
        """Regarde, sans bloquer l'écran, quels modèles sont installés et la place qui reste sur le disque."""
        if self.lecture is None:
            self.lecture = FunctionWorker(self.regarder_ce_pc)
            self.lecture.done.connect(self.lu)
            self.lecture.start()

    @staticmethod
    def regarder_ce_pc():
        niveaux.materiel()          # gardé ensuite : la page saura sans attendre quel cerveau Liberté a sur ce PC
        return niveaux.connaitre(), comparer.disque()

    def lu(self, ok, valeur):
        self.lecture = None
        self.presents, self.libre = valeur if ok else (None, None)
        self.liste = comparer.cerveaux(self.presents)
        if self.coches is None and self.presents is not None:   # d'abord celui de Liberté, et ceux installés d'ici
            self.coches = {lib.modele_choisi(), *(c["modele"] for c in self.liste if c["propose"] and c["installe"])}
        self.montrer_cerveaux()
        self.montrer()

    def compares(self):
        """Les cerveaux cochés et installés, dans l'ordre de la liste."""
        return [c for c in self.liste if c["installe"] and c["modele"] in (self.coches or ())]

    def montrer_cerveaux(self):
        while self.rangs.count():
            vieux = self.rangs.takeAt(0).widget()
            if vieux is not None:
                vieux.hide()
                vieux.deleteLater()
        annonce = False
        for c in self.liste:
            if c["propose"] and not annonce:
                annonce = True
                self.dire_note(self.rangs, "Quatre modèles débridés : des particuliers ont retiré ses refus à celui de "
                                           "Google et les ont publiés gratuitement. Personne ne les a vérifiés pour vous."
                               + (f" Il reste {go(round(self.libre))} sur le disque." if self.libre else ""), "Note")
            self.rangs.addWidget(self.rang_de(c))
        self.rangs.addStretch(1)
        self.dire_du_cerveau(self.message)
        for morceau in self.choix.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
            if self.rangs.indexOf(morceau) >= 0:
                morceau.show()              # sans attendre : un morceau encore caché ne compte pas dans la largeur
        self.rangs.activate()
        self.gauche.setMinimumWidth(max(300, self.choix.minimumSizeHint().width() + 28))       # aucun bouton rogné

    def rang_de(self, c):
        """Une ligne de la liste : la case, ce qu'est ce cerveau, et de quoi l'installer ou le retirer."""
        cadre, occupe = QWidget(), self.demande is not None
        rang = QVBoxLayout(cadre)
        rang.setContentsMargins(0, 4, 0, 4)
        rang.setSpacing(2)
        case = QCheckBox(c["nom"])
        case.setChecked(c["installe"] and c["modele"] in (self.coches or ()))
        case.setEnabled(c["installe"] and not occupe)
        case.toggled.connect(lambda coche, modele=c["modele"]: self.cocher(modele, coche))
        ligne = QHBoxLayout()
        ligne.addWidget(case, 1)
        if c["propose"]:
            bouton = QPushButton("Retirer" if c["installe"] else f"Installer ({go(c['go'])})")
            bouton.setAutoDefault(False)
            sien = c["installe"] and c["modele"] == niveaux.cerveau_choisi()["modele"]
            bouton.setToolTip(comparer.CELUI_DE_LIBERTE if sien else
                              "Efface ce cerveau du disque, après vous l’avoir demandé" if c["installe"] else
                              f"Ollama télécharge « {c['modele']} », une seule fois")
            bouton.setEnabled(self.presents is not None and self.telechargement is None and self.retrait is None
                              and not sien and not (c["installe"] and occupe))
            bouton.clicked.connect(lambda _=False, c=c: self.retirer(c) if c["installe"] else self.installer(c))
            ligne.addWidget(bouton)
        rang.addLayout(ligne)
        self.dire_note(rang, c["texte"], "Note").setIndent(24)
        return cadre

    def cocher(self, modele, coche):
        self.coches = {*(self.coches or ()), modele} if coche else {m for m in self.coches or () if m != modele}
        self.montrer()

    def dire_du_cerveau(self, texte):
        self.message = texte
        self.cerveaux_note.setText(texte if self.presents is not None else
                                   "Ollama ne répond pas : ouvrez-le depuis le menu Démarrer, puis rouvrez cette page.")
        self.cerveaux_note.setVisible(bool(self.cerveaux_note.text()))

    # ---------------------------------------------------------------- installer, retirer
    def installer(self, c):
        if self.telechargement is not None:
            return
        libre = comparer.disque()
        if libre is not None and libre < c["go"] + comparer.DISQUE:
            self.dire_du_cerveau(f"« {c['nom']} » pèse {go(c['go'])} et il ne reste que {go(round(libre))} sur le disque. "
                                 "Windows a besoin d’en garder un peu : libérez d’abord de la place.")
            return
        from src.backend.ai_manager import AIManager
        self.arrivant = c
        self.telechargement = DownloadWorker(AIManager(), c["modele"])
        self.telechargement.progress.connect(self.progression)
        self.telechargement.finished_ok.connect(self.telecharge)
        self.barre.setRange(0, 0)
        self.barre.show()
        self.annuler.setEnabled(True)
        self.annuler.show()
        self.message = f"« {c['nom']} » se télécharge. Vous pouvez comparer les autres en attendant."
        self.montrer_cerveaux()
        self.telechargement.start()

    def progression(self, fait, total):
        if total:
            self.barre.setRange(0, 100)
            self.barre.setValue(int(fait * 100 / total))
            self.barre.setFormat(f"{fait / 1e9:.1f} Go sur {total / 1e9:.1f} Go".replace(".", ","))

    def annuler_telechargement(self):
        self.annuler.setEnabled(False)
        if self.telechargement is not None:
            self.telechargement.stop()

    def telecharge(self, ok, erreur):
        c, self.arrivant, self.telechargement = self.arrivant, None, None
        self.barre.hide()
        self.annuler.hide()
        if ok:
            self.presents = {**(self.presents or {}), c["modele"]: ""}
            self.liste = comparer.cerveaux(self.presents)
            self.coches = {*(self.coches or ()), c["modele"]}
        suite = " Il reprendra où il s’est arrêté." if self.barre.maximum() else ""      # rien n'était encore arrivé
        self.message = "" if ok else f"Le téléchargement n’est pas terminé. {erreur}{suite}"
        self.montrer_cerveaux()
        self.montrer()
        if ok:
            self.relire()
            self.change.emit()

    def confirmer(self, c):
        boite = QMessageBox(QMessageBox.Icon.Question, "Retirer ce cerveau",
                            f"Retirer « {c['nom']} » de ce PC ? Cela libère {go(c['go'])} sur le disque. Ses réponses "
                            "restent ici. Pour l’interroger encore, il faudra le télécharger de nouveau.", parent=self)
        oui = boite.addButton("Le retirer", QMessageBox.ButtonRole.AcceptRole)
        boite.setDefaultButton(boite.addButton("Le garder", QMessageBox.ButtonRole.RejectRole))
        boite.exec()
        return boite.clickedButton() is oui

    def retirer(self, c):
        """Efface du disque un cerveau proposé ici, seulement si Tibo le confirme."""
        if self.retrait is not None or not self.confirmer(c):
            return
        self.retrait = FunctionWorker(comparer.retirer, c["modele"])
        self.retrait.done.connect(self.retire)
        self.montrer_cerveaux()
        self.retrait.start()

    def retire(self, ok, erreur):
        self.retrait = None
        self.message = "" if ok else f"Ce cerveau n’a pas pu être retiré. {erreur}"
        self.montrer_cerveaux()
        if ok:
            self.relire()
            self.change.emit()

    # ---------------------------------------------------------------- la question
    def choisir_question(self, *_args):
        """Met la question choisie dans la zone de texte, où Tibo peut encore la changer."""
        if self.questions.currentData():
            self.question.setPlainText(self.questions.currentData())
        else:
            self.question.clear()
            self.question.setFocus()

    def posee(self):
        """La question telle qu'elle partira, et ce qu'on dit avant elle : (question, consigne ou « »)."""
        return self.question.toPlainText().strip(), comparer.consigne(self.ses_valeurs()) if self.valeurs.isChecked() else ""

    def ses_valeurs(self):
        """Ses valeurs telles que Tibo les a peut-être changées dans son dossier, sinon celles de son programme."""
        try:
            return (self.maison.chemin / "valeurs.txt").read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            return lib.VALEURS

    def montrer(self, *_args):
        """Ce que chaque cerveau coché a déjà répondu à cette question, et ce qu'on peut faire maintenant."""
        question, avant = self.posee()
        rang = next((i for i, q in enumerate(comparer.QUESTIONS) if q["texte"] == question), len(comparer.QUESTIONS))
        self.questions.blockSignals(True)       # la liste suit ce qui est écrit : une question changée est la sienne
        self.questions.setCurrentIndex(rang)
        self.questions.blockSignals(False)
        prevue = rang < len(comparer.QUESTIONS)
        self.regarder.setText("À regarder : " + comparer.QUESTIONS[rang]["regarder"] if prevue else "")
        self.regarder.setVisible(prevue)
        compares, libre = self.compares(), self.demande is None
        self.ranger_colonnes(compares)
        faits = {m: comparer.reponse(self.gardees, m, question, avant) for m in self.colonnes}
        if libre:
            for modele, fait in faits.items():
                self.colonnes[modele].dire(*((comparer.en_mots(fait), fait["texte"]) if fait else
                                             self.rates.get((modele, question, avant), ("Pas encore interrogé.",))))
            self.dire_etat("" if compares else "Cochez au moins un cerveau installé, puis posez la question.")
        for morceau in (self.questions, self.question, self.valeurs):
            morceau.setEnabled(libre)
        self.stop.setVisible(not libre)
        self.poser.setVisible(libre)
        self.poser.setEnabled(bool(question and compares))
        self.poser.setText("Reposer la question" if faits and all(faits.values()) else "Poser la question")
        self.copier.setEnabled(any(faits.values()))

    def dire_etat(self, texte):
        self.etat.setText(texte)
        self.etat.setVisible(bool(texte))

    def ranger_colonnes(self, compares):
        """Une colonne par cerveau comparé. Celles qui restent gardent leur texte."""
        voulues = [c["modele"] for c in compares]
        if voulues == list(self.colonnes):
            return
        for modele in [m for m in self.colonnes if m not in voulues]:
            colonne = self.colonnes.pop(modele)
            self.cote_a_cote.removeWidget(colonne)
            colonne.hide()
            colonne.deleteLater()
        self.colonnes = {c["modele"]: self.colonnes.get(c["modele"]) or Colonne(c["nom"]) for c in compares}
        for colonne in self.colonnes.values():
            self.cote_a_cote.removeWidget(colonne)
            self.cote_a_cote.addWidget(colonne, 1)

    def dire(self, modele, *quoi, **comment):
        if modele in self.colonnes:         # Ollama a pu se fermer entre-temps : sa colonne n'est plus là
            self.colonnes[modele].dire(*quoi, **comment)

    # ---------------------------------------------------------------- demander à chacun
    def demander(self):
        """Pose la question à ceux qui n'y ont pas encore répondu ; à tous, s'ils y ont déjà tous répondu."""
        question, avant = self.posee()
        modeles = [c["modele"] for c in self.compares()]
        if self.demande is not None or not question or not modeles:
            return
        self.file = [m for m in modeles if comparer.reponse(self.gardees, m, question, avant) is None] or modeles
        self.en_tout, self.arrete = len(self.file), False
        for modele in self.file:
            self.rates.pop((modele, question, avant), None)
            self.dire(modele, "Attend son tour.")
        self.suivant()

    def suivant(self):
        """Au tour du prochain cerveau de la file. S'il n'y en a plus, la page redevient libre."""
        self.demande = self.en_cours = None
        self.en_partie = ""
        if self.file:
            modele = self.file.pop(0)
            self.en_cours = (modele, *self.posee())
            self.demande = Demande(*self.en_cours)
            self.demande.ecrit.connect(self.il_ecrit)
            self.demande.done.connect(self.repondu)
            occupee = local_jobs.state()["active"]
            self.dire(modele, "Liberté finit d’abord sa pensée, puis ce sera à lui." if occupee == "Liberté" else
                      "Un autre cerveau finit d’abord sa réponse, puis ce sera à lui." if occupee else
                      "Il se charge, puis il répondra. Un gros cerveau met du temps à se charger.")
            self.dire_etat(f"Cerveau {self.en_tout - len(self.file)} sur {self.en_tout}.")
            self.stop.setEnabled(True)
            self.demande.start()
        self.montrer_cerveaux()             # pendant qu'on demande, on ne coche plus et on ne retire plus
        self.montrer()

    def il_ecrit(self, texte):
        if self.en_cours is not None:
            self.en_partie = texte
            self.dire(self.en_cours[0], "Il répond…", texte, en_cours=True)

    def repondu(self, ok, valeur):
        modele, question, avant = self.en_cours
        if ok and valeur["texte"]:
            self.gardees = comparer.garder(modele, question, avant, valeur)
            self.dire(modele, comparer.en_mots(valeur), valeur["texte"])
        else:
            dit = "Arrêté." if self.arrete else "Il n’a rien répondu." if ok else str(valeur)
            self.rates[self.en_cours] = (dit, self.en_partie)
            self.dire(modele, dit, self.en_partie)
        self.suivant()

    def interrompre(self):
        """Arrête celui qui répond ; les suivants ne seront pas interrogés."""
        self.file = []
        if self.demande is not None:
            self.arrete = True
            self.stop.setEnabled(False)     # le moteur finit sa phrase avant de s'arrêter
            self.dire_etat("Je l’arrête…")
            self.demande.stop()

    # ---------------------------------------------------------------- copier, fermer
    def copier_reponses(self):
        question, avant = self.posee()
        faits = [(c["nom"], c["modele"], comparer.reponse(self.gardees, c["modele"], question, avant))
                 for c in self.compares()]
        QGuiApplication.clipboard().setText(comparer.en_texte(question, bool(avant), [f for f in faits if f[2]]))
        self.dire_etat("Les réponses sont copiées.")

    def arreter(self):
        """L'application se ferme : plus rien ne se télécharge et plus personne ne répond."""
        self.interrompre()
        self.annuler_telechargement()
