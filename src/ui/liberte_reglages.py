"""Les réglages de Liberté : la taille de son cerveau selon le PC, sa façon de réfléchir, sa mémoire, sa
bibliothèque, son école, le dossier qu'il peut créer lui-même, et ce que Tibo lui ouvre hors de son dossier."""
import sys

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QProgressBar, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from src.backend import liberte as lib
from src.backend import liberte_cerveau as cerveau
from src.backend import liberte_dehors as dehors
from src.backend import liberte_ecole as ecole
from src.backend import liberte_memoire as memoire
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_programmeur as programmeur
from src.backend import liberte_repartition as repartition
from src.backend import settings
from src.ui.workers import CancellableFunctionWorker, DownloadWorker, FunctionWorker


def go(nombre):
    return f"{nombre:.1f}".replace(".", ",").replace(",0", "") + " Go"


class Liste(QComboBox):
    """Une liste qui laisse passer la molette : en faisant défiler ses réglages, on n'en change aucun sans le vouloir."""
    def wheelEvent(self, event):
        event.ignore()


class ReglagesLiberte(QDialog):
    change = pyqtSignal(bool)       # un réglage a changé ; True si c'est son cerveau

    def __init__(self, maison, parent=None, etat=None):
        super().__init__(parent)
        self.maison = maison
        self.etat = etat or (lambda: None)      # sa mémoire s'il est réveillé, pour dire où il en est
        self.presents = None        # les modèles installés dans Ollama ; None tant qu'on ne sait pas
        self.lecture = None
        self.telechargement = None
        self.apres = None
        self.liberation = None
        self.essai = None           # l'essai d'un cerveau, tant qu'il dure
        self.essai_dit = ""         # ce qu'on en dit pendant ce temps
        self.comparaison = None     # la page où Tibo compare des cerveaux, une fois ouverte
        self.libres = None          # ce qui est libre : (Go sur la carte graphique, Go en mémoire vive)
        self.charges = {}           # les modèles qu'Ollama garde chargés en ce moment
        self.refus_de_pret = ""     # pourquoi le dernier logiciel choisi ne se prête pas, s'il ne se prête pas
        self.setWindowTitle("Les réglages de Liberté")
        self.setMinimumWidth(620)
        # Les réglages défilent au-dessus d'une rangée de boutons fixe : sur un petit écran, tout reste atteignable.
        self.contenu = QWidget()
        racine = QVBoxLayout(self.contenu)
        racine.setSpacing(8)
        self.zone = zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setWidget(self.contenu)
        cadre = QVBoxLayout(self)
        cadre.setContentsMargins(0, 0, 0, 0)
        cadre.setSpacing(0)
        cadre.addWidget(zone, 1)

        def titre(texte):
            label = QLabel(texte)
            label.setObjectName("Title")
            racine.addWidget(label)
            return label

        def note():
            label = QLabel()
            label.setObjectName("Muted")
            label.setWordWrap(True)
            racine.addWidget(label)
            return label

        titre("Son cerveau")
        self.pc = note()
        self.cerveaux = Liste()
        self.cerveaux.setAccessibleName("Taille de son cerveau")
        self.cerveaux.currentIndexChanged.connect(self.montrer_cerveau)
        racine.addWidget(self.cerveaux)
        self.cerveau_note = note()
        self.barre = QProgressBar()
        self.barre.hide()
        racine.addWidget(self.barre)
        rang = QHBoxLayout()
        self.utiliser = QPushButton()
        self.utiliser.setObjectName("Primary")
        self.utiliser.clicked.connect(self.choisir_cerveau)
        self.essai_bouton = QPushButton("Essayer ce cerveau")
        self.essai_bouton.setToolTip("Mesure sa vitesse sur ce PC avec un texte neutre. Liberté n’est pas réveillé, et "
                                     "rien ne change tant que vous n’avez pas choisi ce cerveau.")
        self.essai_bouton.clicked.connect(self.essayer_cerveau)
        self.annuler = QPushButton("Annuler le téléchargement")
        self.annuler.clicked.connect(self.interrompre)
        self.annuler.hide()
        rang.addWidget(self.utiliser)
        rang.addWidget(self.essai_bouton)
        rang.addWidget(self.annuler)
        rang.addStretch(1)
        racine.addLayout(rang)
        self.comparer_bouton = QPushButton("Comparer des cerveaux…")
        self.comparer_bouton.setToolTip("Pose la même question à plusieurs cerveaux et montre leurs réponses côte à côte. "
                                        "Liberté n’est pas réveillé, et son cerveau ne change pas.")
        self.comparer_bouton.clicked.connect(self.ouvrir_comparaison)
        rang = QHBoxLayout()
        rang.addWidget(self.comparer_bouton)
        rang.addStretch(1)
        racine.addLayout(rang)
        # Qui le choisit. L'idée est de Tibo : ouvert, tant qu'il ne le ferme pas ici. Les cerveaux débridés sont à part :
        # fermés tant qu'il ne coche pas leur case.
        self.choix_case = QCheckBox("Il peut choisir son cerveau lui-même, parmi ceux qui sont installés")
        self.choix_case.setChecked(cerveau.ouvert())
        self.choix_case.toggled.connect(self.laisser_choisir)
        racine.addWidget(self.choix_case)
        self.debrides_case = QCheckBox("Même un cerveau débridé, à qui l’on a retiré ses refus")
        self.debrides_case.setChecked(cerveau.debrides_ouverts())
        self.debrides_case.toggled.connect(self.ouvrir_debrides)
        racine.addWidget(self.debrides_case)
        self.choix_note = note()

        # Où il se place. Sans carte graphique, il n'y a rien à partager : cette partie reste cachée.
        self.partage_titre = titre("Carte graphique et mémoire vive")
        self.partages = Liste()
        self.partages.setAccessibleName("Le partage de son cerveau entre la carte graphique et la mémoire vive")
        for p in repartition.PARTAGES:
            self.partages.addItem(p["nom"], p["id"])
        self.partages.setCurrentIndex(self.partages.findData(repartition.partage()))
        self.partages.currentIndexChanged.connect(self.choisir_partage)
        racine.addWidget(self.partages)
        self.partage_note = note()

        titre("Sa façon de réfléchir")
        self.reflexions = Liste()
        self.reflexions.setAccessibleName("Sa façon de réfléchir")
        for r in niveaux.REFLEXIONS:
            self.reflexions.addItem(r["nom"], r["id"])
        self.reflexions.setCurrentIndex(self.reflexions.findData(niveaux.reflexion()["id"]))
        self.reflexions.currentIndexChanged.connect(self.choisir_reflexion)
        racine.addWidget(self.reflexions)
        self.reflexion_note = note()

        titre("Sa mémoire par le sens")
        self.sens_note = note()
        rang = QHBoxLayout()
        self.sens_bouton = QPushButton("Installer sa mémoire par le sens (0,6 Go)")
        self.sens_bouton.clicked.connect(lambda: self.telecharger(memoire.modele_sens(), None))
        rang.addWidget(self.sens_bouton)
        rang.addStretch(1)
        racine.addLayout(rang)

        titre("Sa bibliothèque")
        self.livres_note = note()

        titre("Son école")
        self.ecole_note = note()
        self.ecole_case = QCheckBox("Il peut lire son programme et proposer des mises à jour")
        self.ecole_case.setChecked(ecole.active())
        self.ecole_case.toggled.connect(self.choisir_ecole)
        racine.addWidget(self.ecole_case)

        titre("Son dossier à lui")
        self.rangement_note = note()
        self.rangement_case = QCheckBox("Il peut créer un dossier à lui et y ranger ce qu’il veut")
        self.rangement_case.setChecked(settings.get("liberte_rangement") != "non")
        self.rangement_case.toggled.connect(self.choisir_rangement)
        self.a_lui = QPushButton("Ouvrir ce dossier")
        self.a_lui.setToolTip("Le dossier qu’il a créé lui-même, avec ce qu’il y a rangé")
        self.a_lui.clicked.connect(self.ouvrir_rangement)
        rang = QHBoxLayout()            # son bouton est ici : le rang du bas n'a de place que pour trois
        rang.addWidget(self.rangement_case)
        rang.addStretch(1)
        rang.addWidget(self.a_lui)
        racine.addLayout(rang)

        titre("Son atelier")
        self.atelier_note = note()
        self.atelier_case = QCheckBox("Il peut composer des mélodies et construire des scènes en 3D")
        self.atelier_case.setChecked(lib.atelier.ouvert())
        self.atelier_case.toggled.connect(self.choisir_atelier)
        self.son_atelier = QPushButton("Ouvrir son atelier")
        self.son_atelier.setToolTip("Ses mélodies (fichiers .mid) et ses scènes (projets Godot, fichiers Blender)")
        self.son_atelier.clicked.connect(self.ouvrir_atelier)
        rang = QHBoxLayout()
        rang.addWidget(self.atelier_case)
        rang.addStretch(1)
        rang.addWidget(self.son_atelier)
        racine.addLayout(rang)

        # Son espace d'essai : ouvert tant que Tibo ne le ferme pas ici. Fermé, il n'a plus ni l'outil ni le cours.
        titre("Son cours de code et son espace d’essai")
        self.code_note = note()
        self.code_case = QCheckBox("Il peut suivre son cours de code et essayer ses programmes")
        self.code_case.setChecked(lib.cours.ouvert())
        self.code_case.toggled.connect(self.choisir_code)
        self.ses_programmes = QPushButton("Ouvrir ses programmes")
        self.ses_programmes.setToolTip("Les programmes qu’il a écrits, gardés comme des textes : votre PC ne les lance pas")
        self.ses_programmes.clicked.connect(self.ouvrir_programmes)
        rang = QHBoxLayout()
        rang.addWidget(self.code_case)
        rang.addStretch(1)
        rang.addWidget(self.ses_programmes)
        racine.addLayout(rang)

        # Qui écrit les programmes qu'on lui demande : celui que Tibo a entraîné, un autre fait pour cela, ou lui seul.
        titre("Son programmeur")
        self.programmeurs = Liste()
        self.programmeurs.setAccessibleName("Qui écrit les programmes que vous lui demandez")
        self.programmeurs.currentIndexChanged.connect(self.choisir_programmeur)
        racine.addWidget(self.programmeurs)
        self.programmeur_note = note()

        # Hors de son dossier : fermé tant que Tibo n'a pas coché ou prêté, et toujours par son accord ensuite.
        titre("Internet et logiciels")
        self.internet_note = note()
        self.internet_case = QCheckBox("Il peut me demander d’aller lire sur Internet")
        self.internet_case.setChecked(settings.get("liberte_internet") == "oui")
        self.internet_case.toggled.connect(self.choisir_internet)
        self.redemander = QPushButton("Tout redemander")
        self.redemander.setToolTip("Retire vos « oui, toujours » : chaque recherche et chaque site repassent par vous")
        self.redemander.clicked.connect(self.tout_redemander)
        rang = QHBoxLayout()
        rang.addWidget(self.internet_case)
        rang.addStretch(1)
        rang.addWidget(self.redemander)
        racine.addLayout(rang)
        self.logiciels_note = note()
        self.pretes = Liste()
        self.pretes.setAccessibleName("Les logiciels que vous lui prêtez")
        self.preter = QPushButton("Prêter un logiciel…")
        self.preter.clicked.connect(self.choisir_logiciel)
        self.reprendre = QPushButton("Reprendre")
        self.reprendre.setToolTip("Ne plus lui prêter le logiciel choisi dans la liste")
        self.reprendre.clicked.connect(self.reprendre_logiciel)
        rang = QHBoxLayout()
        rang.addWidget(self.preter)
        rang.addWidget(self.pretes, 1)
        rang.addWidget(self.reprendre)
        racine.addLayout(rang)
        racine.addStretch(1)
        self.pied = QWidget()
        rang = QHBoxLayout(self.pied)
        ouvrir = QPushButton("Sa bibliothèque")
        ouvrir.clicked.connect(self.ouvrir_bibliotheque)
        self.propositions = QPushButton("Ses propositions")
        self.propositions.clicked.connect(self.ouvrir_propositions)
        self.carnet = QPushButton("Son carnet")
        self.carnet.clicked.connect(self.ouvrir_carnet)
        fermer = QPushButton("Fermer")
        fermer.clicked.connect(self.close)
        rang.addWidget(QLabel("Ouvrir :"))      # trois boutons : leur nom doit rester court pour tenir sur un rang
        rang.addWidget(ouvrir)
        rang.addWidget(self.propositions)
        rang.addWidget(self.carnet)
        rang.addStretch(1)
        rang.addWidget(fermer)
        cadre.addWidget(self.pied)
        self.montrer_reflexion()
        self.montrer_ecole()
        self.montrer_rangement()
        self.montrer_atelier()
        self.montrer_code()
        self.montrer_programmeur()
        self.montrer_dehors()

    # ---------------------------------------------------------------- ce que le PC permet
    def showEvent(self, event):
        super().showEvent(event)
        self.relire()

    def relire(self):
        """Regarde, sans bloquer l'écran, ce qui est installé et ce que le PC a dans le ventre."""
        if self.lecture is not None:
            return
        self.lecture = FunctionWorker(self.regarder)
        self.lecture.done.connect(self.lu)
        self.lecture.start()

    @staticmethod
    def regarder():
        """Ce qui est installé, ce que le PC a dans le ventre, ce qui y est libre, et ce qui est chargé en ce moment."""
        presents = niveaux.connaitre()
        charges = niveaux.charges() if presents else {}     # éteint, Ollama ne dirait rien de plus : on n'attend pas
        return presents, niveaux.materiel(), repartition.libre(), charges

    def lu(self, ok, valeur):
        self.lecture = None
        self.presents, m, self.libres, self.charges = valeur if ok else (None, niveaux.materiel(), None, {})
        carte = f"{m['carte']}, {go(m['vram'])}" if m["vram"] else "pas de carte graphique reconnue"
        self.pc.setText(f"Ce PC : {carte} ; {go(m['ram'])} de mémoire vive. Changer de cerveau ne change ni sa "
                        "mémoire ni son caractère : ils sont dans son dossier.")
        actuel = niveaux.reglage_cerveau()
        choisi = self.cerveaux.currentData() or (actuel, settings.get("liberte_model") or "")
        self.cerveaux.blockSignals(True)
        self.cerveaux.clear()
        conseil = niveaux.conseille(m["vram"], m["ram"], self.presents)
        ideal = conseil == niveaux.conseille(m["vram"], m["ram"])
        self.cerveaux.addItem(f"Automatique : {conseil['nom']}, " + (
            "le mieux adapté à ce PC" if ideal else "déjà installé et à l’aise sur ce PC"), ("auto", ""))
        for c in niveaux.CERVEAUX:
            self.cerveaux.addItem(f"{c['nom']} · {go(c['go'])} · {niveaux.VERDICTS[niveaux.verdict(c, m['vram'], m['ram'])]}",
                                  (c["id"], ""))
        for modele in niveaux.autres_cerveaux(self.presents, debrides=cerveau.debrides_ouverts()):
            self.cerveaux.addItem(("Cerveau débridé, déjà installé : " if niveaux.debride(modele) else
                                   "Autre modèle déjà installé : ") + cerveau.nom(modele), ("autre", modele))
        rang = next((i for i in range(self.cerveaux.count()) if self.cerveaux.itemData(i) == tuple(choisi)), 0)
        self.cerveaux.setCurrentIndex(rang)
        self.cerveaux.blockSignals(False)
        self.montrer_cerveau()
        self.montrer_sens()
        self.montrer_livres()
        self.montrer_ecole()
        self.montrer_rangement()
        self.montrer_atelier()
        self.montrer_code()
        self.montrer_programmeur()
        self.montrer_dehors()
        self.agrandir()

    def agrandir(self):
        """Donne à la fenêtre la taille de son contenu, sans dépasser l'écran ni jamais la rétrécir. La largeur
        d'abord : une case à cocher ne se replie pas, et une ligne plus longue que la fenêtre ferait couper à
        droite tous ses réglages."""
        self.ensurePolished()
        self.contenu.layout().activate()        # sinon il répond de mémoire, avec ses mesures d'avant
        ecran = self.screen().availableGeometry() if self.screen() else None
        large = self.contenu.minimumSizeHint().width() + self.zone.verticalScrollBar().sizeHint().width() + 4
        large = max(self.width(), min(large, ecran.width() - 40) if ecran else large)
        voulue = self.contenu.heightForWidth(max(large, 620))
        voulue = (voulue if voulue > 0 else self.contenu.sizeHint().height()) + self.pied.sizeHint().height() + 12
        voulue = max(self.height(), min(ecran.height() - 80 if ecran else 900, voulue))
        if (large, voulue) != (self.width(), self.height()):
            self.resize(large, voulue)

    # ---------------------------------------------------------------- son cerveau
    def vise(self):
        """Le cerveau montré dans la liste : (réglage, fiche du niveau)."""
        ident, nom = self.cerveaux.currentData() or ("auto", "")
        m = niveaux.materiel()
        if ident == "auto":
            return ident, niveaux.conseille(m["vram"], m["ram"], self.presents)
        if ident == "autre":
            return ident, {"id": "autre", "nom": cerveau.nom(nom), "modele": nom, "go": 0.0, "besoin": 0.0, "texte": (
                f"« {nom} ». Des particuliers lui ont retiré ses refus : dire non lui est plus difficile, et ses valeurs "
                "comptent d’autant plus." if niveaux.debride(nom) else
                f"« {nom} », un modèle que vous avez installé vous-même.{niveaux.en_bref(nom)}"
                + ("" if cerveau.debrides_ouverts() else
                   " Les modèles « débridés » ne sont pas proposés : Liberté doit pouvoir dire non."))}
        return ident, niveaux.cerveau(ident)

    def montrer_cerveau(self, *_args):
        ident, fiche = self.vise()
        m = niveaux.materiel()
        installe = niveaux.est_installe(fiche["modele"], self.presents)
        actuel = ident == niveaux.reglage_cerveau() and fiche["modele"] == lib.modele_choisi()
        lignes = [fiche["texte"]]
        if fiche["besoin"]:
            lignes.append(niveaux.EXPLICATIONS[niveaux.verdict(fiche, m["vram"], m["ram"])])
        if self.presents is None:
            lignes.append("Ollama ne répond pas : ouvrez-le pour voir ce qui est installé.")
        elif installe:
            lignes.append(("C’est son cerveau actuel." + self.sa_raison() if actuel else "Déjà installé sur ce PC.")
                          + self.mesure(fiche["modele"]))
        else:
            lignes.append(f"Pas encore installé : « {fiche['modele']} », gratuit, téléchargé une seule fois.")
        self.cerveau_note.setText(" ".join(lignes) if self.essai is None else self.essai_dit)
        self.utiliser.setText("Utiliser ce cerveau" if installe else
                              "Installer ce cerveau" + (f" ({go(fiche['go'])})" if fiche["go"] else "")
                              + (" et l’utiliser" if self.a_donner() else ""))
        libre = self.telechargement is None and self.essai is None
        self.utiliser.setVisible(self.presents is not None and not (actuel and installe))
        self.utiliser.setEnabled(libre)
        self.essai_bouton.setVisible(installe)
        self.essai_bouton.setEnabled(libre)
        self.montrer_partage()
        self.montrer_choix()

    def sa_raison(self):
        """Quand il a choisi ce cerveau lui-même : le jour, et pourquoi. Rien s'il dort encore, ou si c'est Tibo."""
        e = self.etat()
        sien = cerveau.le_sien(e["cerveaux"]) if e else None
        if not sien:
            return ""
        return (f" Il l’a choisi lui-même le {cerveau.jour(sien['t'])}"
                + (f" : « {lib.court(sien['raison'], 160)} »." if sien.get("raison") else "."))

    def a_donner(self):
        """Vrai si le cerveau que Tibo installe devient aussitôt le sien : quand il ne choisit pas lui-même, ou quand il n'a
        encore aucun cerveau qui marche."""
        return not cerveau.ouvert() or not niveaux.est_installe(lib.modele_choisi(), self.presents)

    @staticmethod
    def mesure(modele):
        """Ce qu'on a mesuré de ce cerveau sur ce PC, en une phrase, et un conseil s'il est lent."""
        mesuree = repartition.mesure(modele)
        if not mesuree:
            return ""
        texte = f" Mesuré sur ce PC : {repartition.en_mots(mesuree)}."
        if mesuree.get("reveil", 0) >= 1:
            texte += f" Il lui faut {round(mesuree['reveil'])} s pour se charger."
        if repartition.mots(mesuree) < 5:
            texte += " C’est lent : fermez les jeux ouverts, ou choisissez un cerveau plus petit."
        return texte

    def choisir_cerveau(self):
        ident, fiche = self.vise()
        if niveaux.est_installe(fiche["modele"], self.presents):
            self.appliquer(ident, fiche["modele"])
        else:
            self.telecharger(fiche["modele"], (lambda: self.appliquer(ident, fiche["modele"])) if self.a_donner() else None)

    def appliquer(self, ident, modele):
        ancien = lib.modele_choisi()
        niveaux.choisir_cerveau(ident, modele)
        if lib.modele_choisi() != ancien:       # l'ancien cerveau rend sa place dans la carte graphique
            self.liberation = FunctionWorker(lib.liberer_carte, ancien)
            self.liberation.start()
        self.montrer_cerveau()
        self.change.emit(True)

    # ---------------------------------------------------------------- qui choisit son cerveau
    def montrer_choix(self):
        ouvert, a_lui = cerveau.ouvert(), cerveau.a_lui(self.presents) if self.presents else []
        self.debrides_case.setEnabled(ouvert)
        self.choix_note.setText((
            "Quand vous lui parlez, ou seul de loin en loin, il voit ce que pèse chacun et sa vitesse, il en prend un autre "
            "s’il en a envie, et il dit pourquoi. S’il ne marche pas, il reprend celui d’avant. Il n’en installe et n’en "
            "efface aucun, et vous pouvez toujours lui en remettre un autre."
            + (" Un seul lui est ouvert pour l’instant : installez-en un deuxième pour qu’il ait le choix."
               if len(a_lui) == 1 else "")
            if ouvert else "Vous choisissez son cerveau à sa place.")
            + (" Les cerveaux débridés lui sont ouverts : dire non leur est plus difficile." if cerveau.debrides_ouverts()
               else " Les cerveaux débridés lui restent fermés : il doit pouvoir dire non."))

    def laisser_choisir(self, oui):
        settings.set("liberte_choisit", "" if oui else "non")
        self.montrer_cerveau()
        self.change.emit(False)

    def ouvrir_debrides(self, oui):
        """Ouvre ou referme les cerveaux débridés. Refermés, s'il en avait un, il reprend celui qui va le mieux à ce PC."""
        quitte = ""
        if oui:
            settings.set("liberte_debrides", "oui")
        else:
            quitte = cerveau.fermer_les_debrides()
        if quitte:
            self.liberation = FunctionWorker(lib.liberer_carte, quitte)
            self.liberation.start()
            self.suivre()
        self.relire()
        self.montrer_cerveau()
        self.change.emit(bool(quitte))

    def suivre(self):
        """Son cerveau vient de changer sans passer par cette liste : elle montre de nouveau le sien."""
        self.cerveaux.blockSignals(True)
        self.cerveaux.setCurrentIndex(-1)
        self.cerveaux.blockSignals(False)
        if self.isVisible():
            self.relire()

    # ---------------------------------------------------------------- la carte graphique et la mémoire vive
    def choisir_partage(self, *_args):
        repartition.choisir(self.partages.currentData())
        self.liberation = FunctionWorker(lib.liberer_carte)     # il se rechargera ainsi à sa prochaine pensée
        self.liberation.start()
        if self.libres:
            self.libres, self.charges = repartition.libre_sans(self.charges, self.libres), {}
        self.montrer_cerveau()
        self.change.emit(False)

    def montrer_partage(self):
        """Comment le cerveau montré dans la liste se partage : tel qu'il est s'il est chargé, sinon ce qui est prévu."""
        fiche, avec_carte = self.vise()[1], bool(niveaux.materiel()["vram"])
        for morceau in (self.partage_titre, self.partages, self.partage_note):
            morceau.setVisible(avec_carte)
        self.partages.setEnabled(self.essai is None)        # un essai ne vaut que pour le partage avec lequel il part
        lignes, poids = [repartition.PARTAGES[max(0, self.partages.currentIndex())]["texte"]], repartition.poids(fiche["modele"])
        if self.libres and niveaux.nom_complet(fiche["modele"]) in self.charges:
            lignes.append(f"Ce cerveau est chargé en ce moment, et il reste {self.reste(self.libres)}.")
        elif self.libres and poids:
            libres = repartition.libre_sans(self.charges, self.libres)
            lignes.append(("Libre en ce moment, une fois l’autre cerveau déchargé : " if self.charges else
                           "Libre en ce moment : ") + self.reste(libres) + ".")
            lignes.append(self.prevision(repartition.prevoir(poids, libres)))
        self.partage_note.setText(" ".join(lignes))

    @staticmethod
    def reste(libres):
        carte, vive = (repartition.environ(combien) for combien in libres)
        return f"{carte} sur la carte graphique et {vive} en mémoire vive"

    @staticmethod
    def prevision(prevu):
        carte, vive, manque = (repartition.environ(prevu[cle]) for cle in ("carte", "vive", "manque"))
        if prevu["manque"] > repartition.TOLERE:
            return (f"Ce cerveau n’aurait pas la place : il lui manque environ {manque}. Fermez un jeu ou un logiciel "
                    "gourmand, ou choisissez un cerveau plus petit.")
        if prevu["vive"] < .5:
            return "Ce cerveau tiendrait en entier sur la carte graphique."
        if prevu["carte"] < .5:
            return f"Ce cerveau prendrait environ {vive}, tout en mémoire vive."
        return f"Ce cerveau prendrait environ {carte} sur la carte graphique et {vive} en mémoire vive."

    # ---------------------------------------------------------------- essayer un cerveau
    def essayer_cerveau(self):
        """Mesure le cerveau montré dans la liste, sans le choisir et sans réveiller Liberté."""
        if self.essai is not None or self.telechargement is not None:
            return
        fiche = self.vise()[1]
        self.occuper("Arrêter l’essai")
        self.essai_dit = (f"J’essaie « {fiche['modele'] if fiche['id'] == 'autre' else fiche['nom']} » : je le charge, je "
                          "lui fais lire quelques pages et écrire quelques phrases. Cela prend environ une minute, plus "
                          "sur un PC lent.")
        # Il passe par la file des pensées de Liberté : jamais deux cerveaux en même temps sur la carte.
        self.essai = CancellableFunctionWorker(repartition.essayer, fiche["modele"], queue_label="Essai d’un cerveau")
        self.essai.done.connect(self.essaye)
        self.essai.start()
        self.montrer_cerveau()

    def essaye(self, ok, valeur):
        self.essai = None
        self.barre.hide()
        self.annuler.hide()
        self.sens_bouton.setEnabled(True)
        self.montrer_cerveau()              # avec ce qui vient d'être mesuré
        if ok:
            self.relire()                   # et où ce cerveau s'est placé
        else:
            self.cerveau_note.setText(str(valeur))

    def occuper(self, arreter):
        """Une chose longue commence : la barre avance, et un bouton permet de l'arrêter."""
        self.barre.setRange(0, 0)
        self.barre.show()
        self.annuler.setText(arreter)
        self.annuler.setEnabled(True)
        self.annuler.show()
        for bouton in (self.utiliser, self.essai_bouton, self.sens_bouton):
            bouton.setEnabled(False)

    def interrompre(self):
        """« Annuler le téléchargement » ou « Arrêter l'essai » : le même bouton."""
        self.annuler.setEnabled(False)      # le moteur finit sa phrase avant de s'arrêter
        for tache in (self.telechargement, self.essai):
            if tache is not None:
                tache.stop()

    def ouvrir_comparaison(self):
        """La page où la même question est posée à plusieurs cerveaux."""
        if self.comparaison is None:
            from src.ui.liberte_comparaison import Comparaison
            self.comparaison = Comparaison(self.maison, self)
            self.comparaison.change.connect(self.relire)
        self.comparaison.show()
        self.comparaison.raise_()
        self.comparaison.activateWindow()

    # ---------------------------------------------------------------- téléchargements
    def telecharger(self, modele, apres):
        if self.telechargement is not None or self.essai is not None:
            return
        from src.backend.ai_manager import AIManager
        self.apres = apres
        self.occuper("Annuler le téléchargement")
        self.telechargement = DownloadWorker(AIManager(), modele)
        self.telechargement.progress.connect(self.progression)
        self.telechargement.finished_ok.connect(self.telecharge)
        self.telechargement.start()

    def progression(self, fait, total):
        if total:
            self.barre.setRange(0, 100)
            self.barre.setValue(int(fait * 100 / total))
            self.barre.setFormat(f"{fait / 1e9:.1f} Go sur {total / 1e9:.1f} Go")

    def telecharge(self, ok, erreur):
        apres, self.apres, self.telechargement = self.apres, None, None
        self.barre.hide()
        self.annuler.hide()
        self.sens_bouton.setEnabled(True)
        if ok:
            if apres:
                self.presents = {**(self.presents or {}), self.vise()[1]["modele"]: ""}
                apres()
            else:
                self.change.emit(False)
            self.relire()
        else:
            self.montrer_cerveau()
            self.cerveau_note.setText(f"Le téléchargement n’est pas terminé. {erreur} Il reprendra où il s’est arrêté.")

    # ---------------------------------------------------------------- réflexion, mémoire, bibliothèque
    def choisir_reflexion(self, *_args):
        settings.set("liberte_reflexion", self.reflexions.currentData())
        self.montrer_reflexion()
        self.change.emit(False)

    def montrer_reflexion(self):
        sans_outils = not niveaux.reflexion()["outils"] and (dehors.internet_ouvert() or dehors.logiciels())
        self.reflexion_note.setText(niveaux.reflexion()["texte"] + (
            " Dans cette façon de réfléchir il n’a pas ses outils : ni Internet, ni logiciels." if sans_outils else ""))

    def montrer_sens(self):
        installe = niveaux.est_installe(memoire.modele_sens(), self.presents)
        self.sens_note.setText(
            "Installée. Il retrouve ses souvenirs par ce qu’ils veulent dire, et trie en dormant ceux qui se "
            "répètent ou se contredisent." if installe else
            "Un petit modèle gratuit qui lui fait retrouver un souvenir par ce qu’il veut dire, même avec d’autres "
            "mots. Sans lui, il cherche seulement par les mots.")
        self.sens_bouton.setVisible(self.presents is not None and not installe)

    def montrer_livres(self):
        try:
            nombre = len(lib.outils.Bibliotheque(self.maison.chemin).documents())
        except OSError:
            nombre = 0
        self.livres_note.setText(
            ("Elle est vide. " if not nombre else "1 document. " if nombre == 1 else f"{nombre} documents. ")
            + "Déposez-y des textes (.txt, .md, .pdf, .docx) : il les lira quand il est seul et s’en servira pour "
              "réfléchir. " + ("Sur Internet aussi, c’est vous qui décidez de ce qu’il lit, en répondant oui ou non."
                               if dehors.internet_ouvert() else
                               "Il n’a pas Internet : c’est vous qui choisissez ce qu’il lit."))

    def montrer_ecole(self):
        e = self.etat()
        etudes, idees = (len(e.get("etudes") or {}), len(e.get("propositions") or [])) if e else (0, 0)
        pages = len(e.get("carnet") or {}) if e else 0
        ou_il_en_est = (f" Il a étudié {etudes} {'morceau' if etudes < 2 else 'morceaux'} de son programme, écrit "
                        f"{pages} {'page' if pages < 2 else 'pages'} de son carnet et fait "
                        f"{idees} {'proposition' if idees < 2 else 'propositions'}." if e else "")
        self.ecole_note.setText(
            "Il lit son propre programme, tient un carnet de ce qu’il en comprend, et écrit ses idées de mise à jour "
            "dans son dossier. Il ne peut pas changer son programme lui-même : c’est vous et Claude qui décidez."
            + ou_il_en_est)
        self.propositions.setEnabled((self.maison.chemin / "propositions.txt").exists())
        self.carnet.setEnabled((self.maison.chemin / "carnet.txt").exists())

    def rangement(self):
        """Le dossier qu'il a créé lui-même : (son chemin, combien de textes), ou (None, 0). D'après sa mémoire s'il
        est réveillé, sinon d'après le mot que son programme laisse dans ce dossier."""
        e = self.etat()
        etat = (e.get("rangement") or {}) if e else {"nom": lib.rangement.retrouver(self.maison.chemin)}
        a_lui = lib.rangement.Rangement(self.maison.chemin, etat if isinstance(etat, dict) else {})
        racine = a_lui.racine()
        return (racine, len(a_lui.textes())) if racine is not None and racine.is_dir() else (None, 0)

    def montrer_rangement(self):
        racine, textes = self.rangement()
        ou_il_en_est = (" Il ne l’a pas encore créé : c’est lui qui décide quand." if racine is None else
                        f" Il l’a appelé « {racine.name} » et y a rangé "
                        f"{'un texte' if textes == 1 else f'{textes} textes' if textes else 'encore rien'}.")
        self.rangement_note.setText(
            "Un dossier qu’il crée lui-même, à l’intérieur du sien. Il choisit son nom et y garde les textes qu’il "
            "veut, sans que rien s’y efface. Il n’y écrit que du texte, rien n’en sort, et vous pouvez tout lire."
            + (ou_il_en_est if self.etat() or racine is not None else ""))
        self.a_lui.setEnabled(racine is not None)

    def choisir_rangement(self, ouvert):
        settings.set("liberte_rangement", "" if ouvert else "non")
        self.change.emit(False)

    def ouvrir_rangement(self):
        racine, _ = self.rangement()
        if racine is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(racine)))

    # ---------------------------------------------------------------- son atelier
    def atelier(self):
        """Son atelier, tel qu'il est sur le disque : il ne prend pas le nom du dossier que Liberté a créé lui-même."""
        e = self.etat()
        etat = (e.get("rangement") or {}) if e else {"nom": lib.rangement.retrouver(self.maison.chemin)}
        a_lui = lib.rangement.Rangement(self.maison.chemin, etat if isinstance(etat, dict) else {})
        return lib.atelier.Atelier(self.maison.chemin, a_lui)

    def montrer_atelier(self):
        atelier = self.atelier()
        oeuvres = atelier.oeuvres()
        melodies = sum(1 for o in oeuvres if o["genre"] == "melodie")
        self.atelier_note.setText(
            "Il y écrit des notes ou des formes, et son programme en fait de vrais fichiers : une mélodie (fichier "
            ".mid) pour FL Studio ou un autre logiciel de musique, une scène en 3D pour Godot et pour Blender. Il "
            "ne pilote aucun logiciel : il n’entend pas et ne voit pas ce qu’il crée, c’est vous qui lui direz ce "
            "que cela donne. Prêtez-lui ces logiciels ci-dessous s’il doit pouvoir vous proposer d’y ouvrir une œuvre."
            + (f" Il a composé {melodies} mélodie{'s' if melodies > 1 else ''} et construit "
               f"{len(oeuvres) - melodies} scène{'s' if len(oeuvres) - melodies > 1 else ''}." if oeuvres else ""))
        self.son_atelier.setEnabled(atelier.existe())

    def choisir_atelier(self, ouvert):
        settings.set("liberte_atelier", "" if ouvert else "non")
        self.change.emit(False)

    def ouvrir_atelier(self):
        atelier = self.atelier()
        if atelier.existe():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(atelier.racine())))

    # ---------------------------------------------------------------- son cours de code
    def programmes(self):
        """Le dossier de ses programmes s'il existe, et combien il en a écrit à lui : (chemin ou None, nombre)."""
        siens = lib.cours.Programmes(self.atelier())
        try:
            dossier = siens.dossier()
        except OSError:
            return None, 0
        return (dossier, len(siens.liste())) if dossier.is_dir() else (None, 0)

    def montrer_code(self):
        e = self.etat()
        dossier, siens = self.programmes()
        ou_il_en_est = (" " + lib.cours.resume(dict(e.get("cours") or {})).replace("'", "’") if e else "") + (
            f" Il a aussi gardé {siens} programme{'s' if siens > 1 else ''} à lui." if siens else "")
        self.code_note.setText(
            "Son espace d’essai est un petit Python à part, écrit pour lui, qui ne sait que calculer et afficher : il "
            "n’ouvre aucun fichier, ne va pas sur Internet et ne touche à rien sur votre PC. Liberté y lance les "
            "programmes qu’il écrit, lit ses erreurs et se corrige. Son cours de code lui donne un exercice à la "
            "fois et vérifie sa réponse. Ses programmes sont gardés dans son atelier comme des textes : votre PC ne "
            "les lance jamais. Ce cours ne change pas son modèle : il lui donne de l’entraînement, une méthode et "
            "des souvenirs." + ou_il_en_est)
        self.ses_programmes.setEnabled(dossier is not None)

    def choisir_code(self, ouvert):
        settings.set("liberte_essai", "" if ouvert else "non")
        self.montrer_programmeur()
        self.change.emit(False)

    def montrer_programmeur(self):
        """Qui écrit les programmes que Tibo demande à Liberté : les cerveaux installés faits pour cela, ou Liberté."""
        possibles = programmeur.possibles(self.presents)
        choix = str(settings.get(programmeur.REGLAGE) or programmeur.PREVU)
        rang = next((i for i, m in enumerate(possibles) if niveaux.nom_complet(m) == niveaux.nom_complet(choix)),
                    len(possibles))
        self.programmeurs.blockSignals(True)
        self.programmeurs.clear()
        for modele in possibles:
            nom = cerveau.nom(modele)
            self.programmeurs.addItem(nom + (", celui que vous avez entraîné" if nom == programmeur.PREVU else ""), modele)
        self.programmeurs.addItem(f"{cerveau.nom(lib.modele_choisi())}, le cerveau de Liberté", programmeur.LE_SIEN)
        self.programmeurs.setCurrentIndex(rang)
        self.programmeurs.setEnabled(self.presents is not None and lib.cours.ouvert())
        self.programmeurs.blockSignals(False)
        if not lib.cours.ouvert():
            dit = "Fermé avec son espace d’essai : Liberté n’écrit et ne demande aucun programme."
        elif self.presents is None:
            dit = "Ollama ne répond pas encore : la liste viendra avec lui."
        else:
            autre = rang < len(possibles)
            dit = (("" if autre or choix == programmeur.LE_SIEN else f"« {choix} » n’est pas dans Ollama en ce moment. ")
                   + "Quand vous demandez un programme à Liberté, c’est ce cerveau qui l’écrit, sur une page à part : Python, "
                     "Godot, Kotlin, HTML… Liberté explique ce qu’il faut, relit le programme, et vous le voyez en entier sous "
                     "sa réponse. Du Python qui ne fait que calculer et afficher est lancé dans son espace d’essai ; le reste "
                     "n’est pas essayé, et c’est dit."
                   + (" Les deux cerveaux passent à tour de rôle sur la carte graphique : comptez une minute par programme."
                      if autre else ""))
        self.programmeur_note.setText(dit)

    def choisir_programmeur(self):
        settings.set(programmeur.REGLAGE, self.programmeurs.currentData())
        self.montrer_programmeur()
        self.change.emit(False)

    def ouvrir_programmes(self):
        dossier, _ = self.programmes()
        if dossier is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(dossier)))

    # ---------------------------------------------------------------- hors de son dossier
    def montrer_dehors(self):
        """Ce qui lui est ouvert hors de son dossier : Internet, et les logiciels prêtés."""
        libres = dehors.sans_redemander()
        hors_ligne = bool(settings.get("offline_mode"))
        self.internet_note.setText(
            "Fermé tant que la case n’est pas cochée. Ensuite, quand il vous parle (jamais seul), il peut demander à "
            "chercher ou à lire une page : sa demande s’affiche sous la conversation, telle qu’elle partira, et vous "
            "répondez oui ou non. Sans réponse, c’est non. Il lit seulement : ni envoi, ni compte, ni achat, ni "
            "téléchargement, et jamais les appareils de votre maison. Ce qu’il cherche part vers "
            f"{dehors.web.moteur()} : il sait qu’il ne doit pas y mettre ce que vous lui confiez, mais c’est un "
            "petit modèle, relisez sa demande avant de dire oui."
            + (" Vous avez mis toute l’application hors ligne (onglet Connexions) : Internet lui reste fermé."
               if hors_ligne else "")
            + (" Sans redemander : " + " ; ".join("ses recherches" if c == "chercher" else c for c in libres)
               + " (sauf une adresse qu’il a écrite lui-même, et jamais si vous n’êtes pas devant l’écran)."
               if libres else ""))
        self.redemander.setVisible(bool(libres))
        pretes = dehors.logiciels()
        self.logiciels_note.setText(
            "Vous pouvez lui prêter des logiciels de ce PC. Quand il vous parle, il peut alors demander à en ouvrir "
            "un sur votre écran, avec si besoin un texte de son dossier à lui ou une œuvre de son atelier ; vous "
            "répondez oui ou non à chaque fois. Il choisit seulement lequel : il ne voit pas ce qui s’y passe et ne "
            "s’en sert pas lui-même. Les invites de commandes et les langages de programmation ne se prêtent pas."
            + (" " + self.refus_de_pret if self.refus_de_pret else ""))
        choisi = self.pretes.currentText()
        self.pretes.clear()
        self.pretes.addItems([fiche["nom"] for fiche in pretes])
        if choisi:
            self.pretes.setCurrentIndex(max(0, self.pretes.findText(choisi)))
        self.pretes.setVisible(bool(pretes))
        self.reprendre.setVisible(bool(pretes))
        self.preter.setEnabled(len(pretes) < dehors.PRETES)
        self.montrer_reflexion()
        self.montrer_livres()

    def choisir_internet(self, ouvert):
        settings.set("liberte_internet", "oui" if ouvert else "")
        self.montrer_dehors()
        self.change.emit(False)

    def tout_redemander(self):
        dehors.tout_redemander()
        self.montrer_dehors()
        self.change.emit(False)

    def choisir_logiciel(self):
        """Tibo choisit un logiciel de son PC, puis le nom sous lequel Liberté le connaîtra."""
        filtre = "Logiciels (*.exe)" if sys.platform == "win32" else "Tous les fichiers (*)"
        chemin, _ = QFileDialog.getOpenFileName(self, "Choisir un logiciel à lui prêter", "", filtre)
        if not chemin:
            return
        nom, ok = QInputDialog.getText(self, "Prêter un logiciel", "Sous quel nom Liberté le connaîtra-t-il ?",
                                       text=dehors.nom_propose(chemin))
        if ok:
            self.preter_logiciel(chemin, nom)

    def preter_logiciel(self, chemin, nom=""):
        """Prête ce logiciel à Liberté ; s'il ne se prête pas, la raison s'affiche sous la liste."""
        self.refus_de_pret = dehors.preter(chemin, nom)
        self.montrer_dehors()
        if not self.refus_de_pret:
            self.pretes.setCurrentIndex(self.pretes.count() - 1)
            self.change.emit(False)

    def reprendre_logiciel(self):
        if self.pretes.currentText():
            self.refus_de_pret = ""
            dehors.reprendre(self.pretes.currentText())
            self.montrer_dehors()
            self.change.emit(False)

    def choisir_ecole(self, ouverte):
        settings.set("liberte_ecole", "" if ouverte else "non")
        self.change.emit(False)

    def ouvrir_propositions(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.maison.chemin / "propositions.txt")))

    def ouvrir_carnet(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.maison.chemin / "carnet.txt")))

    def ouvrir_bibliotheque(self):
        try:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.maison.bibliotheque())))
        except OSError as erreur:
            self.livres_note.setText(f"Sa bibliothèque ne s’ouvre pas : {erreur}")

    def arreter(self):
        self.interrompre()
        if self.comparaison is not None:
            self.comparaison.arreter()
            self.comparaison.close()
