"""L'onglet « Un autre cerveau » : Tibo y choisit un cerveau et parle avec lui.

Ce n'est pas Liberté qui répond ici, et rien n'y change pour Liberté : ni son cerveau, ni sa mémoire, ni son dossier.
L'écran a la forme du sien (la marge, la conversation, la saisie), sans son visage ni sa couleur.
"""
import functools
import html
import re
import time
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QTextDocument
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton,
    QVBoxLayout, QWidget,
)

from src.backend import autre_cerveau as autre
from src.backend import liberte as lib
from src.backend import liberte_comparer as comparer
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend import local_jobs, settings
from src.ui import style
from src.ui.liberte_comparaison import mettre_en_page, programmes
from src.ui.liberte_fenetre import MARGE, MILIEU, Cadre, Fil, Saisie, nom_du_jour
from src.ui.liberte_reglages import Liste, go
from src.ui.tabs.liberte_tab import COPIER, en_lignes
from src.ui.workers import CancellableFunctionWorker, DownloadWorker, FunctionWorker

AVIS = ("Ce n’est pas Liberté qui répond ici : c’est un modèle seul, sans ses souvenirs ni ses valeurs. Ses réponses peuvent "
        "être fausses. Rien ici ne change quoi que ce soit pour Liberté.")
_BLOC = re.compile(r"((?:<pre [^>]*>.*?</pre>\s*)+)", re.S)       # les lignes d'un programme, à la suite
FERME = "Ollama ne répond pas : ouvrez-le depuis le menu Démarrer, puis vérifiez à nouveau."


@functools.lru_cache(maxsize=300)
def en_page(texte):
    """Ce qu'écrit un modèle, mis en page pour l'écran."""
    page = QTextDocument()
    mettre_en_page(page, texte)
    return re.search(r"<body[^>]*>(.*)</body>", page.toHtml(), re.S).group(1)


def code_de(bloc, texte):
    """Le programme montré dans ce bloc, tel que le modèle l'a écrit dans sa réponse. L'écran, lui, a changé ses
    tabulations en espaces : Godot n'en voudrait plus dans un script qui a des tabulations."""
    page = QTextDocument()
    page.setHtml(bloc)
    vu = page.toPlainText()
    return next((ecrit for _, ecrit in programmes(texte) if ecrit.split() == vu.split()), vu.strip("\n") + "\n")


def aux_couleurs(page, codes=None, texte=""):
    """Les couleurs du moment : un fond à part pour le code, des traits fins pour les tableaux, des liens lisibles de nuit
    comme de jour. « codes » reçoit les programmes de la page, venue de ce texte ; chacun a alors son lien « Copier »."""
    def en_bloc(bloc):
        copier = ""
        if codes is not None:
            codes.append((bloc[1], texte))
            copier = (f"<p style='margin-top:2px; margin-bottom:8px'><a href='{COPIER}{len(codes) - 1}' "
                      f"style='color:{style.ACCENT}'>Copier</a></p>")
        return (f"<table width='100%' bgcolor='{style.CODE_BG}' cellspacing='0' cellpadding='10' border='0'>"
                f"<tr><td>{bloc[1].strip()}</td></tr></table>{copier}")
    page = page.replace('<table border="1" cellspacing="2">', '<table border="1" cellspacing="0" cellpadding="6" '
                        f'style="border-style:solid; border-color:{style.BORDER}; margin-top:6px; margin-bottom:6px">')
    page = page.replace("color:#0000ff;", f"color:{style.ACCENT};").replace(
        '<pre style="', f'<pre style=" white-space:pre-wrap; color:{style.CODE_FG};')
    return _BLOC.sub(en_bloc, page)


class Reponse(CancellableFunctionWorker):
    """La réponse d'un cerveau. Elle attend son tour dans la file des pensées de Liberté : une seule à la fois."""
    ecrit = pyqtSignal(str)         # tout ce qu'il a déjà écrit, au fur et à mesure

    def __init__(self, c, messages):
        super().__init__(autre.repondre, c, messages, queue_label="Un autre cerveau")
        self.args += (self.ecrit.emit,)


class AutreCerveau(QWidget):
    PAR_PAGE = 60           # les messages montrés, les plus récents

    def __init__(self):
        super().__init__()
        self.presents = None        # les modèles installés ; None tant qu'on ne sait pas, ou si Ollama est fermé
        self.cerveaux = []
        self.voulu = False          # vrai si c'est Tibo qui a choisi le cerveau montré dans la liste
        self.discussions = None     # lues quand Tibo ouvre cet onglet pour la première fois
        self.discussion = autre.nouvelle()
        self.lecture = None
        self.telechargement = None
        self.arrivant = None        # le cerveau qui se télécharge
        self.demande = None         # la réponse en cours
        self.en_cours = None        # (la discussion, le cerveau) de cette réponse
        self.en_partie = ""         # ce qu'il en a déjà écrit
        self.arretee = False
        self.servi = ("", 0.0)      # le dernier cerveau qui a répondu ici, et quand
        self.au_bas = True
        self.codes = []             # les programmes affichés en ce moment, pour leur lien « Copier »
        self.liberation = None
        large = QHBoxLayout(self)
        large.setContentsMargins(0, 0, 0, 0)
        large.setSpacing(0)
        large.addWidget(self.marge())
        large.addWidget(self.milieu(), 1)
        self.montrer()
        self.afficher()

    def marge(self):
        """À gauche : ce qu'est cet onglet, et les discussions gardées."""
        cadre = Cadre("Rail", MARGE)
        v = QVBoxLayout(cadre)
        v.setContentsMargins(12, 16, 12, 12)
        v.setSpacing(4)
        nom = QLabel("Un autre cerveau")
        nom.setObjectName("Nom")
        nom.setWordWrap(True)
        nom.setIndent(6)
        sous = QLabel("Un modèle seul, pas Liberté.")
        sous.setObjectName("Humeur")
        sous.setWordWrap(True)
        sous.setIndent(6)
        self.neuve = self.lien("+ Nouvelle discussion", "Recommencer à zéro : il ne relit pas les autres discussions",
                               self.recommencer)
        rubrique = QLabel("DISCUSSIONS")
        rubrique.setObjectName("Rubrique")
        self.anciennes = QListWidget()
        self.anciennes.setObjectName("Jours")
        self.anciennes.setAccessibleName("Les discussions gardées")
        self.anciennes.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.anciennes.setWordWrap(True)
        self.anciennes.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.anciennes.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.anciennes.itemClicked.connect(self.ouvrir_discussion)
        self.effacer_bouton = self.lien("Effacer cette discussion", "Après vous l’avoir demandé", self.effacer)
        v.addWidget(nom)
        v.addWidget(sous)
        v.addSpacing(8)
        v.addWidget(self.neuve)
        v.addWidget(rubrique)
        v.addWidget(self.anciennes, 1)
        v.addWidget(self.effacer_bouton)
        return cadre

    @staticmethod
    def lien(texte, aide, action):
        bouton = QPushButton(texte)
        bouton.setObjectName("Lien")
        bouton.setToolTip(aide)
        bouton.clicked.connect(action)
        return bouton

    def milieu(self):
        """Au milieu : le cerveau choisi, la conversation, et la saisie."""
        cadre = QWidget()
        v = QVBoxLayout(cadre)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        haut = QHBoxLayout()
        haut.setContentsMargins(16, 10, 14, 2)
        haut.setSpacing(8)
        self.choix = Liste()
        self.choix.setAccessibleName("Le cerveau de cet onglet")
        self.choix.setToolTip("Le cerveau avec lequel vous parlez ici. Celui de Liberté ne change pas.")
        self.choix.currentIndexChanged.connect(self.choisir)
        self.action = QPushButton()             # « Installer (18 Go) », ou « Vérifier à nouveau » si Ollama est fermé
        self.action.setObjectName("Primary")
        self.action.clicked.connect(self.agir)
        self.annuler = QPushButton("Annuler le téléchargement")
        self.annuler.setObjectName("Discret")
        self.annuler.clicked.connect(self.annuler_telechargement)
        self.stop = QPushButton("Arrêter")
        self.stop.setObjectName("Discret")
        self.stop.setToolTip("Arrête la réponse en cours. Ce qu’il a déjà écrit reste.")
        self.stop.clicked.connect(self.interrompre)
        haut.addWidget(self.choix, 1)
        for bouton in (self.action, self.annuler, self.stop):
            haut.addWidget(bouton)
        v.addLayout(haut)
        self.note = QLabel()
        self.note.setObjectName("Note")
        self.note.setWordWrap(True)
        self.barre = QProgressBar()
        for morceau in (self.note, self.barre):
            rang = QHBoxLayout()
            rang.setContentsMargins(20, 2, 20, 4)
            rang.addWidget(morceau)
            v.addLayout(rang)
        self.fil = Fil()
        self.fil.setAccessibleName("Conversation avec un autre cerveau")
        self.fil.anchorClicked.connect(self.suivre)
        self.fil.setMinimumWidth(MILIEU)
        ascenseur = self.fil.verticalScrollBar()
        ascenseur.valueChanged.connect(self.descendu)
        ascenseur.rangeChanged.connect(self.agrandi)
        v.addWidget(self.fil, 1)
        bas = QWidget()
        bas.setMaximumWidth(Fil.LARGEUR)
        b = QVBoxLayout(bas)
        b.setContentsMargins(16, 4, 16, 10)
        b.setSpacing(8)
        self.etat = QLabel()
        self.etat.setObjectName("Muted")
        self.etat.setWordWrap(True)
        composeur = QFrame()
        composeur.setObjectName("Composeur")
        c = QHBoxLayout(composeur)
        c.setContentsMargins(14, 8, 8, 8)
        self.dire = Saisie()
        self.dire.setAccessibleName("Écrire à ce cerveau")
        self.dire.setToolTip("Entrée pour envoyer, Maj+Entrée pour aller à la ligne")
        self.dire.setMaxLength(autre.QUESTION)
        self.dire.returnPressed.connect(self.envoyer)
        self.envoi = QPushButton("↑")
        self.envoi.setObjectName("Envoi")
        self.envoi.setToolTip("Envoyer (Entrée)")
        self.envoi.setAccessibleName("Envoyer")
        self.envoi.clicked.connect(self.envoyer)
        c.addWidget(self.dire, 1)
        c.addWidget(self.envoi, 0, Qt.AlignmentFlag.AlignBottom)
        avis = QLabel(AVIS)
        avis.setObjectName("Note")
        avis.setWordWrap(True)
        avis.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        for morceau in (self.etat, composeur, avis):
            b.addWidget(morceau)
        rang = QHBoxLayout()
        rang.addStretch(1)
        rang.addWidget(bas, 100)
        rang.addStretch(1)
        v.addLayout(rang)
        return cadre

    # ---------------------------------------------------------------- les cerveaux de ce PC
    def showEvent(self, event):
        super().showEvent(event)
        if self.discussions is None:
            self.discussions = autre.toutes()
            self.ranger()
        self.relire()
        self.dire.setFocus()

    def relire(self):
        """Regarde, sans figer l'écran, quels cerveaux sont installés."""
        if self.lecture is None:
            self.lecture = FunctionWorker(niveaux.connaitre)
            self.lecture.done.connect(self.lu)
            self.lecture.start()

    def lu(self, ok, valeur):
        self.lecture = None
        self.presents = valeur if ok else None
        self.lister()

    def lister(self):
        """Remplit la liste des cerveaux. Celui que Tibo y a choisi le reste, sauf s'il vient d'être retiré de ce PC."""
        regarde = self.celui()
        self.cerveaux = [] if self.presents is None else autre.cerveaux(self.presents)      # Ollama fermé : on n'en sait rien
        garde = next((c for c in self.cerveaux if regarde and c["modele"] == regarde["modele"]), None)
        if not (garde and (garde["installe"] or self.voulu and not regarde["installe"])):
            garde, self.voulu = autre.choisi(self.cerveaux), False
        self.choix.blockSignals(True)
        self.choix.clear()
        for c in self.cerveaux:
            self.choix.addItem(" · ".join([c["nom"], *["débridé"] * c["debride"],
                                           *([] if c["installe"] else [f"à installer ({go(c['go'])})"])]))
        self.choix.setCurrentIndex(self.cerveaux.index(garde) if garde else 0 if self.cerveaux else -1)
        self.choix.blockSignals(False)
        self.montrer()

    def celui(self):
        """Le cerveau choisi dans la liste, ou None."""
        rang = self.choix.currentIndex()
        return self.cerveaux[rang] if 0 <= rang < len(self.cerveaux) else None

    def choisir(self, *_args):
        c, self.voulu = self.celui(), True
        if c and c["installe"]:
            settings.set(autre.REGLAGE, c["modele"])
        self.montrer()

    def montrer(self):
        """Ce qui est possible en ce moment : écrire, installer, arrêter, effacer."""
        c, occupe = self.celui(), self.demande is not None
        pret = bool(c and c["installe"] and self.presents)
        ferme = self.presents is None
        self.choix.setEnabled(bool(self.cerveaux) and not ferme)
        self.action.setVisible(ferme or bool(c) and not pret and c is not self.arrivant)
        self.action.setText("Vérifier à nouveau" if ferme else f"Installer ({go(c['go'])})" if c else "")
        self.action.setEnabled(self.lecture is None and (ferme or self.telechargement is None))
        self.annuler.setVisible(self.telechargement is not None)
        self.barre.setVisible(self.telechargement is not None)
        self.stop.setVisible(occupe)
        self.stop.setEnabled(occupe and not self.arretee)
        self.envoi.setEnabled(pret and not occupe)
        self.dire.setPlaceholderText(f"Écrivez à « {c['nom']} »…" if pret else
                                     "Installez ce cerveau, ou choisissez-en un autre en haut." if c else "")
        self.note.setText(self.du_cerveau(c))
        self.effacer_bouton.setEnabled(bool(self.discussion["messages"]) and self.discussion is not self.celle_qui_attend())

    def du_cerveau(self, c):
        """Ce qu'on dit du cerveau choisi, sous la liste."""
        if self.presents is None:
            return FERME if self.lecture is None else "Je regarde les cerveaux de ce PC…"
        if c is None:
            return ""
        dits, sienne = [c["texte"]], " ".join(autre.consigne(c).split())
        if sienne:
            dits.append(f"Il garde ici la consigne de celui qui l’a fait : « {lib.court(sienne, 220).rstrip('.')} ».")
        if not c["installe"]:
            dits.append(f"Pas encore installé : gratuit, téléchargé une seule fois par Ollama ({go(c['go'])}).")
        mesuree = repartition.mesure(c["modele"]) if c["installe"] else None
        if mesuree:
            dits.append(f"Sur ce PC : {repartition.en_mots(mesuree)}.")
        if c["debride"]:
            dits.append("Il ne sait presque plus dire non : c’est à vous de juger ce qu’il écrit.")
        elif c["modele"] == lib.modele_choisi():
            dits.append("C’est aussi le cerveau de Liberté : ici, il répond seul, sans rien savoir de Liberté.")
        return " ".join(dits)

    # ---------------------------------------------------------------- installer
    def agir(self):
        if self.presents is None:
            self.relire()
            self.montrer()
        elif self.celui():
            self.installer(self.celui())

    def installer(self, c):
        if self.telechargement is not None:
            return
        libre = comparer.disque()
        if libre is not None and libre < c["go"] + comparer.DISQUE:
            self.etat.setText(f"« {c['nom']} » pèse {go(c['go'])} et il ne reste que {go(round(libre))} sur le disque. Windows a "
                              "besoin d’en garder un peu : libérez d’abord de la place.")
            return
        from src.backend.ai_manager import AIManager
        self.arrivant = c
        self.telechargement = DownloadWorker(AIManager(), c["modele"])
        self.telechargement.progress.connect(self.progression)
        self.telechargement.finished_ok.connect(self.telecharge)
        self.barre.setRange(0, 0)
        self.annuler.setEnabled(True)
        self.etat.setText(f"« {c['nom']} » se télécharge. Vous pouvez parler avec un autre en attendant.")
        self.montrer()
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
        suite = " Il reprendra où il s’est arrêté." if self.barre.maximum() else ""      # rien n'était encore arrivé
        self.etat.setText(f"« {c['nom']} » est installé." if ok else f"Le téléchargement n’est pas terminé. {erreur}{suite}")
        if ok:
            self.presents = {**(self.presents or {}), c["modele"]: ""}
            if self.celui() and self.celui()["modele"] == c["modele"]:
                settings.set(autre.REGLAGE, c["modele"])
            self.lister()
            self.relire()
        self.montrer()

    # ---------------------------------------------------------------- les discussions
    def celle_qui_attend(self):
        """La discussion où un cerveau est en train de répondre, ou None."""
        return self.en_cours[0] if self.en_cours else None

    def ranger(self):
        """La liste des discussions, la plus récente en haut."""
        self.discussions = sorted(self.discussions or [], key=lambda d: -d["t"])
        self.anciennes.clear()
        for d in self.discussions:
            ligne = QListWidgetItem(d["titre"] or "Sans titre")
            ligne.setData(Qt.ItemDataRole.UserRole, d["id"])
            ligne.setToolTip(nom_du_jour(datetime.fromtimestamp(d["t"]).date()).capitalize())
            self.anciennes.addItem(ligne)
            if d is self.discussion:
                self.anciennes.setCurrentItem(ligne)

    def montrer_discussion(self, d):
        self.discussion = d
        self.etat.setText("")
        self.ranger()
        self.montrer()
        self.afficher(au_bas=True)
        self.dire.setFocus()

    def recommencer(self):
        self.montrer_discussion(autre.nouvelle())

    def ouvrir_discussion(self, ligne):
        d = next((d for d in self.discussions if d["id"] == ligne.data(Qt.ItemDataRole.UserRole)), None)
        if d is not None and d is not self.discussion:
            self.montrer_discussion(d)

    def confirmer(self, d):
        boite = QMessageBox(QMessageBox.Icon.Question, "Effacer cette discussion",
                            f"Effacer « {d['titre']} » pour de bon ? Elle ne pourra pas être retrouvée.", parent=self)
        oui = boite.addButton("L’effacer", QMessageBox.ButtonRole.AcceptRole)
        boite.setDefaultButton(boite.addButton("La garder", QMessageBox.ButtonRole.RejectRole))
        boite.exec()
        return boite.clickedButton() is oui

    def effacer(self):
        d = self.discussion             # le bouton est éteint si elle est vide, ou si un cerveau est en train d'y répondre
        if not self.confirmer(d):
            return
        erreur = autre.effacer(d)
        if not erreur:
            self.discussions = [autre_d for autre_d in self.discussions or [] if autre_d is not d]
            self.recommencer()
        self.etat.setText(erreur)

    def garder(self, d):
        """Enregistre cette discussion, et la remonte en haut de la liste."""
        d["t"] = time.time()
        if all(autre_d is not d for autre_d in self.discussions or []):
            self.discussions = [d, *(self.discussions or [])]
        self.ranger()
        return autre.garder(d)

    # ---------------------------------------------------------------- parler
    def envoyer(self):
        texte, c = self.dire.text().strip(), self.celui()
        if not texte or not self.envoi.isEnabled():
            return
        d = self.discussion
        d["titre"] = d["titre"] or autre.titrer(texte)
        d["messages"].append({"qui": "moi", "txt": texte, "t": time.time()})
        self.dire.clear()
        self.en_cours, self.en_partie, self.arretee = (d, c), "", False
        self.demande = Reponse(c, d["messages"])
        self.demande.ecrit.connect(self.il_ecrit)
        self.demande.done.connect(self.repondu)
        self.etat.setText(self.garder(d) or self.attente(c))
        self.demande.start()
        self.montrer()
        self.afficher(au_bas=True)

    def attente(self, c):
        """Ce qu'on affiche avant son premier mot."""
        occupee = local_jobs.state()["active"]
        if occupee:
            return ("Liberté finit d’abord sa pensée" if occupee == "Liberté" else "Un autre travail se termine d’abord"
                    ) + f", puis ce sera à « {c['nom']} »."
        modele, quand = self.servi
        if modele == c["modele"] and time.monotonic() - quand < 540:
            return f"« {c['nom']} » réfléchit…"
        reveil = (repartition.mesure(c["modele"]) or {}).get("reveil") or 0
        return f"« {c['nom']} » se charge" + (f" (environ {round(reveil)} s)" if reveil >= 2 else "") + ", puis il répondra…"

    def il_ecrit(self, texte):
        if self.en_cours is None or not texte:
            return
        self.en_partie = texte
        if self.discussion is self.en_cours[0]:
            if not self.arretee:
                self.etat.setText(f"« {self.en_cours[1]['nom']} » écrit…")
            self.afficher()

    def repondu(self, ok, valeur):
        (d, c), partie, arretee = self.en_cours, self.en_partie, self.arretee
        self.demande = self.en_cours = None
        self.en_partie, self.arretee = "", False
        texte = valeur["texte"] if ok else partie
        if ok or partie:
            self.servi = (c["modele"], time.monotonic())
        dit, titre = self.noter(d, c, texte, valeur if ok else {}) if texte else "", d["titre"]
        if not texte:           # rien n'est venu : la question revient dans la saisie, devant ce que Tibo y a écrit depuis
            self.dire.setText("\n".join(t for t in (d["messages"].pop()["txt"], self.dire.text()) if t))
            if d["messages"]:
                self.garder(d)
            else:
                d["titre"] = ""
                autre.effacer(d)
                self.discussions = [autre_d for autre_d in self.discussions or [] if autre_d is not d]
                self.ranger()
        if self.discussion is d or not texte:
            fait = (comparer.en_mots(valeur) + "." if ok and texte else "Il n’a rien répondu." if ok else
                    "Arrêté." if arretee else str(valeur))
            if ok and valeur["coupee"]:
                fait += " Sa réponse est longue : écrivez « continue » pour lire la suite."
            if ok and valeur["oublies"]:
                fait += " Cette discussion est devenue longue pour lui : il n’en relit plus le début."
            ailleurs = "" if self.discussion is d else f"Dans « {titre} » :"       # il lisait une autre discussion
            self.etat.setText(" ".join(t for t in (ailleurs, dit, fait[:1].upper() + fait[1:]) if t))
        self.montrer()
        self.afficher()

    def noter(self, d, c, texte, fait):
        """Range ce qu'il a répondu dans la discussion où la question a été posée."""
        d["messages"].append({"qui": "lui", "txt": texte, "t": time.time(), "nom": c["nom"], "modele": c["modele"],
                              "entiere": bool(fait) and not fait.get("coupee")})
        return self.garder(d)

    def interrompre(self):
        if self.demande is not None:
            self.arretee = True
            self.etat.setText("Je l’arrête…")       # le moteur finit sa phrase, ou de se charger, avant de s'arrêter
            self.demande.stop()
            self.montrer()

    # ---------------------------------------------------------------- l'écran
    def descendu(self, valeur):
        self.au_bas = valeur >= self.fil.verticalScrollBar().maximum() - 4

    def agrandi(self, _mini, maxi):
        """La place a changé : la dernière phrase reste visible, sauf si Tibo est remonté lire plus haut."""
        if self.au_bas:
            self.fil.verticalScrollBar().setValue(maxi)

    def afficher(self, au_bas=False):
        """Écrit la discussion. On suit ce qui s'écrit, sauf si Tibo est remonté lire plus haut."""
        barre = self.fil.verticalScrollBar()
        avant, suivre, self.codes = barre.value(), au_bas or self.au_bas, []
        blocs = [self.bulle(m) if m["qui"] == "moi" else
                 self.reponse(m.get("nom") or "?", m["txt"], m["t"], m.get("entiere", True))
                 for m in self.discussion["messages"][-self.PAR_PAGE:]]
        if self.en_cours and self.discussion is self.en_cours[0]:
            blocs.append(self.reponse(self.en_cours[1]["nom"], self.en_partie or "…"))
        self.fil.setHtml("".join(blocs) or f"<p align='center' style='color:{style.TEXT_MUTED}; margin-top:40px'>"
                                           "Choisissez un cerveau, puis écrivez-lui.<br>Vous pouvez en changer en cours de "
                                           "route : chaque réponse est signée.</p>")
        barre.setValue(barre.maximum() if suivre else avant)
        self.au_bas = suivre

    @staticmethod
    def heure(t):
        return (f" <span style='color:{style.TEXT_MUTED}; font-size:small'>{datetime.fromtimestamp(t):%H:%M}</span>"
                if t else "")

    def reponse(self, nom, texte, t=None, entiere=True):
        """La réponse d'un cerveau, signée de son nom, sur toute la largeur."""
        fin = "" if entiere else f"<p style='color:{style.TEXT_MUTED}'><i>(réponse interrompue)</i></p>"
        return ("<table width='100%' cellspacing='0' cellpadding='0' border='0' style='margin-top:14px'><tr>"
                f"<td><p style='margin-bottom:2px'><b>{html.escape(nom)}</b>{self.heure(t)}</p>"
                f"{aux_couleurs(en_page(texte), self.codes, texte)}{fin}</td></tr></table>")

    def suivre(self, adresse):
        """« Copier », sous un programme. Les autres liens, écrits par un modèle, ne mènent nulle part."""
        dit = adresse.toString()
        numero = dit.removeprefix(COPIER) if dit.startswith(COPIER) else ""
        if numero.isdecimal() and int(numero) < len(self.codes):
            QApplication.clipboard().setText(code_de(*self.codes[int(numero)]))
            self.etat.setText("Ce programme est copié : collez-le où vous voulez.")

    @staticmethod
    def bulle(m):
        """Ce que Tibo a écrit, tel quel, dans une bulle à droite."""
        return ("<table width='100%' cellspacing='0' cellpadding='0' border='0' style='margin-top:14px'><tr>"
                f"<td width='16%'></td><td align='right'><table align='right' bgcolor='{style.BULLE}' cellspacing='0' "
                f"cellpadding='11' border='0'><tr><td>{en_lignes(m['txt'])}</td></tr></table></td></tr></table>")

    # ---------------------------------------------------------------- partir
    def liberer(self):
        """Tibo a tout arrêté : ce cerveau rend aussi sa place dans la carte graphique, s'il ne sert pas en ce moment."""
        if self.servi[0] and self.demande is None:
            self.liberation = FunctionWorker(lib.liberer_carte, self.servi[0])
            self.servi = ("", 0.0)
            self.liberation.start()

    def arreter(self):
        """L'application se ferme : ce qui est déjà écrit est gardé, plus rien ne se télécharge, la carte est libérée."""
        if self.telechargement is not None:
            self.telechargement.stop()
        modele = self.servi[0]
        if self.demande is not None:
            (d, c), self.en_cours = self.en_cours, None
            self.demande.done.disconnect(self.repondu)
            self.demande.stop()
            self.demande = None
            modele = c["modele"]
            if self.en_partie:
                self.noter(d, c, self.en_partie, {})
        if modele:
            lib.liberer_carte(modele)
