"""L'onglet « Un autre cerveau » : Tibo y parle avec un modèle, et rien ne change pour Liberté (v196)."""
import copy
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.backend import autre_cerveau as autre
from src.backend import liberte as lib
from src.backend import liberte_comparer as comparer
from src.backend import liberte_ecole as ecole
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend import local_jobs, settings
from test_liberte_comparer import Comparer
from test_liberte_fenetre import Ecran

HAUHAU, AGRESSIF, HERETIC, SUPER = (c["modele"] for c in comparer.PROPOSES)
MOYEN, GRAND = "gemma4:12b", "gemma4:26b"


def moi(texte):
    return {"qui": "moi", "txt": texte, "t": 1000.0}


def lui(texte, nom="Puissant"):
    return {"qui": "lui", "txt": texte, "t": 1001.0, "nom": nom, "modele": GRAND, "entiere": True}


def celui(modele, presents):
    return next(c for c in autre.cerveaux(presents) if c["modele"] == modele)


class MoteurTests(Comparer):
    def test_les_cerveaux_de_ce_pc(self):
        presents = dict.fromkeys((GRAND, HERETIC, "qwen3:32b", "embeddinggemma:latest"), "")
        liste = autre.cerveaux(presents)
        self.assertEqual([(c["nom"], c["installe"], c["debride"]) for c in liste], [
            ("Puissant", True, False), ("Heretic", True, True), ("qwen3:32b", True, False),
            ("Mini", False, False), ("Léger", False, False), ("Équilibré", False, False), ("Maximal", False, False),
            ("HauhauCS", False, True), ("HauhauCS-Aggressive", False, True), ("SuperGemma 4", False, True)])
        with patch.object(niveaux, "materiel", return_value={"vram": 0.0, "ram": 16.0, "carte": ""}):
            self.assertEqual([c["nom"] for c in autre.cerveaux(presents)], ["Puissant", "Heretic", "qwen3:32b", "Mini"])
        self.assertTrue(all(not c["installe"] for c in autre.cerveaux(None)))

    def test_celui_de_l_onglet(self):
        self.reglages["liberte_cerveau"] = "puissant"
        liste = autre.cerveaux(dict.fromkeys((MOYEN, GRAND, HERETIC), ""))
        self.assertEqual(autre.choisi(liste)["nom"], "Puissant")            # le même que Liberté, faute de mieux
        self.reglages[autre.REGLAGE] = HERETIC
        self.assertEqual(autre.choisi(liste)["nom"], "Heretic")
        self.assertEqual(lib.modele_choisi(), GRAND)                        # et celui de Liberté ne bouge pas
        self.assertEqual(autre.choisi(autre.cerveaux({MOYEN: ""}))["nom"], "Équilibré")     # ils ne sont plus là
        self.assertIsNone(autre.choisi(autre.cerveaux({})))

    def test_rien_de_liberte_ne_part(self):
        fait = autre.repondre(celui(HERETIC, {HERETIC: ""}), [moi("Bonjour"), lui("Salut."), moi("Raconte.")])
        self.assertEqual((fait["texte"], fait["coupee"], fait["oublies"]), ("Une réponse.", False, 0))
        corps = self.envoyes()[-1]
        self.assertEqual(corps["messages"], [{"role": "system", "content": autre.SYSTEME}, {"role": "user", "content": "Bonjour"},
                                             {"role": "assistant", "content": "Salut."}, {"role": "user", "content": "Raconte."}])
        self.assertNotRegex(json.dumps(corps, ensure_ascii=False), "Liberté|Tibo|Claude|valeur")
        self.assertEqual((corps["model"], corps["keep_alive"], corps["think"]), (HERETIC, "10m", False))
        self.assertEqual((corps["options"]["num_ctx"], corps["options"]["num_predict"]), (8192, autre.LONGUEUR))
        self.assertNotIn("temperature", corps["options"])                   # tel que son auteur l'a réglé

    def test_une_longue_discussion(self):
        messages = [m for i in range(20) for m in (moi(f"question {i} " + "x" * 900), lui(f"réponse {i} " + "y" * 900))]
        messages.append(moi("la dernière"))
        envoi, oublies = autre.a_envoyer(messages, 6144)
        self.assertGreater(oublies, 20)
        self.assertEqual(len(envoi) - 1 + oublies, len(messages))
        self.assertEqual((envoi[0]["role"], envoi[1]["role"], envoi[-1]["content"]), ("system", "user", "la dernière"))
        self.assertLessEqual(sum(len(m["content"]) for m in envoi), (6144 - autre.LONGUEUR - 200) * 3)
        self.assertEqual({autre.a_envoyer(messages, place)[0][1]["role"] for place in range(5000, 9000, 250)}, {"user"})
        self.assertEqual(autre.a_envoyer(messages, 65536)[1], 0)
        seule = [moi("z" * 90000)]                                          # la question part toujours
        self.assertEqual(autre.a_envoyer(seule, 6144), ([envoi[0], {"role": "user", "content": "z" * 90000}], 0))
        self.assertLess(autre.QUESTION, (6144 - autre.LONGUEUR - 200) * 3 - len(autre.SYSTEME))

    def test_le_meme_cerveau_ne_se_recharge_pas(self):
        """Même modèle que Liberté : même place de travail, et l'on ne croit pas que le sien est parti."""
        self.reglages["liberte_cerveau"] = "puissant"
        self.serveur.annonce[GRAND] = (1.3, .3)
        repartition.noter_reponse(GRAND)
        autre.repondre(celui(GRAND, {GRAND: ""}), [moi("Bonjour")])
        self.assertEqual(self.envoyes()[-1]["options"]["num_ctx"], niveaux.contexte())
        self.assertTrue(repartition.est_charge(GRAND))
        autre.repondre(celui(HERETIC, {HERETIC: ""}), [moi("Bonjour")])
        self.assertFalse(repartition.est_charge(GRAND))                     # celui-là, si
        self.reglages.update(liberte_cerveau="autre", liberte_model="mistral:7b")
        with patch.dict(niveaux.TAILLES, {"mistral:7b": 4.4}):
            sien = celui("mistral:7b", {"mistral:7b": ""})
            self.assertEqual((niveaux.contexte(sien), autre.contexte(sien)), (8192, niveaux.contexte()))

    def test_ses_discussions_sur_le_disque(self):
        self.assertEqual(autre.toutes(), [])
        une, deux = autre.nouvelle(), autre.nouvelle()
        une.update(titre="La première", t=10.0, messages=[moi("a"), lui("b")])
        deux.update(titre="La deuxième", t=20.0, messages=[moi("c")])
        self.assertEqual((autre.garder(une), autre.garder(deux)), ("", ""))
        self.assertEqual([d["titre"] for d in autre.toutes()], ["La deuxième", "La première"])
        self.assertEqual(autre.toutes()[1], une)
        dossier = settings.CONFIG_DIR / autre.DOSSIER
        (dossier / "abimee.json").write_text("{pas du json", encoding="utf-8")
        (dossier / "autre.json").write_text('{"titre": "x", "t": 1, "messages": [{"qui": "moi"}]}', encoding="utf-8")
        self.assertEqual(len(autre.toutes()), 2)
        self.assertTrue((dossier / "abimee.json").exists())                 # on ne l'efface pas pour autant
        self.assertEqual(autre.effacer(une), "")
        self.assertEqual(autre.effacer(une), "")
        self.assertEqual([d["id"] for d in autre.toutes()], [deux["id"]])
        for i, t in enumerate((5.0, 90.0, 40.0, 70.0, 30.0, 60.0)):
            autre.garder({**autre.nouvelle(), "titre": str(i), "t": t})
        self.assertEqual([d["t"] for d in autre.toutes()], [90.0, 70.0, 60.0, 40.0, 30.0, 20.0, 5.0])
        with patch.object(autre.os, "replace", side_effect=OSError("disque plein")):
            self.assertIn("n’a pas pu être enregistrée : disque plein", autre.garder(deux))
        self.assertEqual(list(dossier.glob("*.tmp")), [])                   # et aucun brouillon ne reste

    def test_un_disque_qui_refuse(self):
        settings.CONFIG_DIR.mkdir(parents=True)
        (settings.CONFIG_DIR / autre.DOSSIER).write_text("un fichier à la place du dossier", encoding="utf-8")
        self.assertIn("Cette discussion n’a pas pu être enregistrée", autre.garder(autre.nouvelle()))
        self.assertEqual(autre.toutes(), [])

    def test_son_titre(self):
        self.assertEqual(autre.titrer("  Bonjour\ntoi "), "Bonjour toi")
        long = autre.titrer("Explique-moi, avec des mots simples, comment marche un moteur de flipper")
        self.assertEqual(long, "Explique-moi, avec des mots simples, comment…")


class FauxCerveau:
    """Un modèle qui écrit ce qu'on lui dit d'écrire. « debut » part aussitôt ; la suite attend que la porte s'ouvre."""

    def __init__(self):
        self.recus, self.debut, self.dit, self.panne, self.porte = [], "", "Une réponse.", "", threading.Event()
        self.porte.set()

    def __call__(self, modele, messages, reglages, recevoir=None, should_stop=lambda: False, garde="2m"):
        self.recus.append((modele, messages))
        if self.debut:
            recevoir(self.debut)
        while not self.porte.wait(.01):
            if should_stop():
                raise InterruptedError("Essai arrêté.")
        if self.panne:
            raise RuntimeError(self.panne)
        return {"texte": self.dit, "coupee": False, "vitesse": 40.0, "duree": 3.0, "reveil": 1.0}


class OngletTests(Ecran):
    def setUp(self):
        super().setUp()
        self.presents, self.cerveau = {GRAND: "gemma4", HERETIC: "gemma4"}, FauxCerveau()
        self.addCleanup(self.cerveau.porte.set)
        self.reglages["liberte_cerveau"] = "puissant"
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        for faux in (patch.object(settings, "CONFIG_DIR", Path(dossier.name) / "app"),
                     patch.object(niveaux, "installes", side_effect=lambda: self.presents and dict(self.presents)),
                     patch.object(comparer, "parler", self.cerveau), patch.object(comparer, "disque", return_value=165.0)):
            faux.start()
            self.addCleanup(faux.stop)

    def onglet(self, reveiller=True, etat=None):
        fenetre, c = self.ouvrir(etat or self.etat(), reveiller)
        fenetre.onglets.setCurrentIndex(1)
        a = fenetre.autre
        self.attendre(lambda: a.lecture is None and a.discussions is not None)
        return fenetre, c, a

    def envoyer(self, a, texte, attendre=True):
        a.dire.setText(texte)
        a.envoyer()
        if attendre:
            self.attendre(lambda: a.demande is None)

    def prendre(self, a, nom):
        a.choix.setCurrentIndex(next(i for i, c in enumerate(a.cerveaux) if c["nom"] == nom))

    def test_parler_avec_un_cerveau(self):
        _, _, a = self.onglet()
        self.assertEqual((a.celui()["nom"], a.dire.placeholderText()), ("Puissant", "Écrivez à « Puissant »…"))
        self.assertIn("C’est aussi le cerveau de Liberté : ici, il répond seul", a.note.text())
        self.assertFalse(a.action.isVisible() or a.stop.isVisible() or a.barre.isVisible() or a.effacer_bouton.isEnabled())
        self.assertIn("Choisissez un cerveau, puis écrivez-lui.", a.fil.toPlainText())
        self.cerveau.debut = "Une"
        self.cerveau.porte.clear()
        self.envoyer(a, "Bonjour toi", attendre=False)
        self.assertEqual((a.dire.text(), a.envoi.isEnabled(), a.stop.isVisible()), ("", False, True))
        self.assertIn("se charge, puis il répondra…", a.etat.text())
        self.attendre(lambda: a.en_partie)
        self.assertEqual(a.etat.text(), "« Puissant » écrit…")
        self.assertRegex(a.fil.toPlainText(), r"Bonjour toi\s+Puissant\s+Une")
        self.assertFalse(a.effacer_bouton.isEnabled())
        self.envoyer(a, "Tu m'entends ?", attendre=False)                   # il répond déjà : le message attend dans la saisie
        self.assertEqual((a.dire.text(), len(self.cerveau.recus)), ("Tu m'entends ?", 1))
        a.dire.clear()
        self.cerveau.porte.set()
        self.attendre(lambda: a.demande is None)
        self.assertRegex(a.fil.toPlainText(), r"Puissant \d\d:\d\d\s+Une réponse\.")
        self.assertEqual(a.etat.text(), "Environ 30 mots par seconde, 3 s.")
        self.assertEqual([a.anciennes.item(i).text() for i in range(a.anciennes.count())], ["Bonjour toi"])
        self.assertEqual([m["txt"] for m in autre.toutes()[0]["messages"]], ["Bonjour toi", "Une réponse."])
        self.envoyer(a, "Et encore ?")
        self.assertEqual([m["content"] for m in self.cerveau.recus[-1][1]],
                         [autre.SYSTEME, "Bonjour toi", "Une réponse.", "Et encore ?"])

    def test_sa_propre_consigne_se_voit(self):
        """Un cerveau réglé par quelqu'un garde ici la consigne qu'il a reçue, et l'écran la montre."""
        self.presents["cerveau-code:latest"] = "qwen2"
        niveaux._sus["cerveau-code:latest"] = {"empreinte": "", "sait": ("completion",), "source": "", "milliards": 7.6,
                                               "consigne": "Tu es cerveau-code,\nun assistant.  "}
        _fenetre, _c, a = self.onglet()
        self.prendre(a, "cerveau-code")                     # son nom, sans « :latest »
        self.assertIn("Fait pour écrire du code. Il garde ici la consigne de celui qui l’a fait : « Tu es cerveau-code, un "
                      "assistant ».", a.note.text())
        self.envoyer(a, "Bonjour")
        self.assertEqual([m["role"] for m in self.cerveau.recus[-1][1]], ["user"])
        self.prendre(a, "Heretic")
        self.assertNotIn("consigne", a.note.text())
        self.envoyer(a, "Et toi ?")
        self.assertEqual(self.cerveau.recus[-1][1][0], {"role": "system", "content": autre.SYSTEME})

    def test_rien_ne_change_pour_liberte(self):
        """Le cœur de la demande : pendant qu'on parle ici, ni sa mémoire, ni son dossier, ni ses réglages ne bougent."""
        fenetre, c, a = self.onglet()
        c.sauver()

        def maison():
            return {f.relative_to(self.chemin): f.read_bytes() for f in self.chemin.rglob("*") if f.is_file()
                    and f.name not in ("memoire.json", "album.html", "journal.txt", "ouvert.verrou")}

        def siens():
            return {cle: valeur for cle, valeur in self.reglages.items() if cle.startswith("liberte")}
        avant = copy.deepcopy(c.esprit.e), maison(), siens(), lib.modele_choisi(), len(self.modele.appels)
        self.prendre(a, "Heretic")
        self.envoyer(a, "Un secret pour toi seul : flûtiau")
        self.prendre(a, "Puissant")
        self.envoyer(a, "Et toi ?")
        self.cerveau.panne = "panne"
        self.envoyer(a, "Encore")
        apres = copy.deepcopy(c.esprit.e), maison(), siens(), lib.modele_choisi(), len(self.modele.appels)
        for cle in ("vecu", "valence", "eveil", "lien", "energie", "x", "y"):       # le temps passe pour lui comme d'habitude
            avant[0].pop(cle, None)
            apres[0].pop(cle, None)
        self.assertEqual(avant, apres)
        self.assertEqual(self.reglages[autre.REGLAGE], GRAND)
        self.assertNotIn("flûtiau", c.esprit.consigne("un secret : flûtiau ?", []))
        self.assertFalse((self.chemin / autre.DOSSIER).exists())
        self.assertFalse([m for m, *_ in ecole.FICHIERS if "autre" in m])           # il n'apprend rien de cet onglet
        self.assertNotIn("onglet", ecole.nouvelles(195))

    def test_changer_de_cerveau_en_route(self):
        _, _, a = self.onglet()
        self.envoyer(a, "Bonjour")
        self.prendre(a, "Heretic")
        self.assertIn("Il ne sait presque plus dire non : c’est à vous de juger ce qu’il écrit.", a.note.text())
        self.cerveau.dit = "Autre chose."
        self.envoyer(a, "Et toi ?")
        self.assertEqual([modele for modele, _ in self.cerveau.recus], [GRAND, HERETIC])
        self.assertRegex(a.fil.toPlainText(), r"(?s)Puissant.*Une réponse.*Heretic.*Autre chose")
        self.assertEqual((self.reglages[autre.REGLAGE], lib.modele_choisi()), (HERETIC, GRAND))

    def test_arreter_garde_ce_qui_est_ecrit(self):
        _, _, a = self.onglet()
        self.cerveau.debut = "Il était une fois"
        self.cerveau.porte.clear()
        self.envoyer(a, "Raconte", attendre=False)
        self.attendre(lambda: a.en_partie)
        a.stop.click()
        self.assertFalse(a.stop.isEnabled())
        self.attendre(lambda: a.demande is None)
        self.assertEqual(a.etat.text(), "Arrêté.")
        self.assertRegex(a.fil.toPlainText(), r"Il était une fois\s+\(réponse interrompue\)")
        self.assertEqual([m["txt"] for m in autre.toutes()[0]["messages"]], ["Raconte", "Il était une fois"])
        self.assertEqual(a.dire.text(), "")

    def test_sans_un_mot_la_question_revient(self):
        _, _, a = self.onglet()
        self.cerveau.porte.clear()
        self.envoyer(a, "Raconte", attendre=False)
        self.attendre(lambda: self.cerveau.recus)
        a.stop.click()
        self.attendre(lambda: a.demande is None)
        self.assertEqual((a.dire.text(), a.discussion["messages"], a.anciennes.count(), autre.toutes()), ("Raconte", [], 0, []))
        self.cerveau.porte.set()
        a.envoyer()
        self.attendre(lambda: a.demande is None)
        self.cerveau.panne = "Ollama ne répond plus sur ce PC."
        self.envoyer(a, "La suite")
        self.assertEqual((a.dire.text(), a.etat.text()), ("La suite", "Ollama ne répond plus sur ce PC."))
        self.assertEqual([m["txt"] for m in autre.toutes()[0]["messages"]], ["Raconte", "Une réponse."])
        self.cerveau.panne, self.cerveau.dit = "", ""
        a.dire.clear()
        self.envoyer(a, "Et là ?")
        self.assertEqual((a.dire.text(), a.etat.text()), ("Et là ?", "Il n’a rien répondu."))

    def test_ses_mots_ne_se_perdent_pas(self):
        """Rien n'est venu, et Tibo a déjà écrit la suite, ou lit une autre discussion : sa question revient quand même."""
        _, _, a = self.onglet()
        self.envoyer(a, "La première")
        a.neuve.click()
        self.cerveau.panne = "Ollama ne répond plus sur ce PC."
        self.cerveau.porte.clear()
        self.envoyer(a, "La deuxième", attendre=False)
        a.dire.setText("et aussi ceci")
        a.ouvrir_discussion(a.anciennes.item(1))
        self.cerveau.porte.set()
        self.attendre(lambda: a.demande is None)
        self.assertEqual((a.dire.text(), a.etat.text()),
                         ("La deuxième\net aussi ceci", "Dans « La deuxième » : Ollama ne répond plus sur ce PC."))
        self.assertEqual([d["titre"] for d in autre.toutes()], ["La première"])

    def test_plusieurs_discussions(self):
        _, _, a = self.onglet()
        self.envoyer(a, "La première")
        a.neuve.click()
        self.assertEqual((a.discussion["messages"], a.anciennes.count()), ([], 1))
        self.cerveau.debut = "Je cherche"
        self.cerveau.porte.clear()
        self.envoyer(a, "La deuxième", attendre=False)
        self.attendre(lambda: a.en_partie)
        self.assertEqual([a.anciennes.item(i).text() for i in range(2)], ["La deuxième", "La première"])
        a.ouvrir_discussion(a.anciennes.item(1))                            # on relit l'autre pendant qu'il écrit
        self.assertNotIn("Je cherche", a.fil.toPlainText())
        self.assertEqual(self.cerveau.recus[-1][1][1:], [{"role": "user", "content": "La deuxième"}])
        self.cerveau.porte.set()
        self.attendre(lambda: a.demande is None)
        self.assertNotIn("La deuxième", a.fil.toPlainText())
        self.assertEqual({d["titre"]: [m["txt"] for m in d["messages"]] for d in autre.toutes()},
                         {"La première": ["La première", "Une réponse."], "La deuxième": ["La deuxième", "Une réponse."]})
        with patch.object(a, "confirmer", return_value=False):
            a.effacer_bouton.click()
        self.assertEqual(len(autre.toutes()), 2)
        with patch.object(a, "confirmer", return_value=True):
            with patch.object(autre, "effacer", return_value="Cette discussion n’a pas pu être effacée : occupée"):
                a.effacer_bouton.click()
            self.assertEqual((a.anciennes.count(), a.etat.text()), (2, "Cette discussion n’a pas pu être effacée : occupée"))
            self.assertTrue(a.discussion["messages"])
            a.effacer_bouton.click()
        self.assertEqual([d["titre"] for d in autre.toutes()], ["La deuxième"])
        self.assertEqual((a.anciennes.count(), a.discussion["messages"]), (1, []))
        a.ouvrir_discussion(a.anciennes.item(0))
        self.assertIn("La deuxième", a.fil.toPlainText())

    def test_elles_sont_la_la_prochaine_fois(self):
        _, _, a = self.onglet()
        self.envoyer(a, "À retenir")
        self.fermer()
        self.ouvertes.clear()
        _, _, a = self.onglet()
        self.assertEqual(a.anciennes.item(0).text(), "À retenir")
        self.assertEqual(a.discussion["messages"], [])                      # on commence toujours une nouvelle discussion

    def test_installer_un_cerveau(self):
        from src.ui import onglet_autre_cerveau as ecran
        _, _, a = self.onglet()
        self.prendre(a, "HauhauCS")
        self.assertEqual((a.action.text(), a.envoi.isEnabled()), ("Installer (18 Go)", False))
        self.assertEqual(a.dire.placeholderText(), "Installez ce cerveau, ou choisissez-en un autre en haut.")
        self.assertNotIn(autre.REGLAGE, self.reglages)                      # le regarder n'est pas le prendre
        a.relire()
        self.attendre(lambda: a.lecture is None)
        self.assertEqual(a.celui()["nom"], "HauhauCS")                      # et il reste sous ses yeux
        with patch.object(comparer, "disque", return_value=20.0):
            a.action.click()
        self.assertIn("il ne reste que 20 Go sur le disque", a.etat.text())
        with patch.object(ecran, "DownloadWorker") as telecharger:
            a.action.click()
            self.assertEqual(telecharger.call_args.args[1], HAUHAU)
            self.assertTrue(a.annuler.isVisible() and a.barre.isVisible() and not a.action.isVisible())
            a.progression(int(9e9), int(18e9))
            self.assertEqual((a.barre.value(), a.barre.format()), (50, "9,0 Go sur 18,0 Go"))
            self.prendre(a, "Heretic")                                      # pendant ce temps, on parle avec un autre
            self.envoyer(a, "Bonjour")
            self.prendre(a, "HauhauCS")
            a.annuler.click()
            self.assertTrue(a.telechargement.stop.called)
            a.telecharge(False, "Téléchargement annulé.")
            self.assertEqual(a.etat.text(), "Le téléchargement n’est pas terminé. Téléchargement annulé. Il reprendra où il "
                                            "s’est arrêté.")
            a.action.click()
            self.presents[HAUHAU] = "gemma4"
            a.telecharge(True, "")
        self.assertEqual(a.etat.text(), "« HauhauCS » est installé.")
        self.assertEqual((a.celui()["nom"], a.envoi.isEnabled(), self.reglages[autre.REGLAGE]), ("HauhauCS", True, HAUHAU))
        self.assertEqual(lib.modele_choisi(), GRAND)                        # Liberté garde le sien
        self.attendre(lambda: a.lecture is None)
        self.envoyer(a, "Bonjour")
        self.assertEqual(self.cerveau.recus[-1][0], HAUHAU)

    def test_ollama_ferme_ou_vide(self):
        self.presents = None
        _, _, a = self.onglet(reveiller=False)
        self.assertEqual((a.action.text(), a.action.isEnabled(), a.choix.count()), ("Vérifier à nouveau", True, 0))
        self.assertIn("Ollama ne répond pas", a.note.text())
        self.assertFalse(a.envoi.isEnabled())
        with patch.object(niveaux, "installes", side_effect=RuntimeError("réponse illisible")):
            a.action.click()
            self.attendre(lambda: a.lecture is None)
        self.assertEqual((a.action.text(), a.choix.count()), ("Vérifier à nouveau", 0))    # on n'en sait rien : on ne dit rien
        self.presents = {}
        a.action.click()
        self.attendre(lambda: a.lecture is None and a.choix.count())
        self.assertEqual((a.celui()["nom"], a.action.text(), a.envoi.isEnabled()), ("Mini", "Installer (4,6 Go)", False))
        a.relire()
        self.attendre(lambda: a.lecture is None)
        self.assertEqual(a.celui()["nom"], "Mini")
        self.presents = {GRAND: "gemma4"}
        a.relire()
        self.attendre(lambda: a.lecture is None)
        self.assertEqual((a.celui()["nom"], a.envoi.isEnabled()), ("Puissant", True))
        self.presents = {MOYEN: "gemma4"}                                   # celui qu'on regardait a été retiré
        a.relire()
        self.attendre(lambda: a.lecture is None)
        self.assertEqual(a.celui()["nom"], "Équilibré")

    def test_chacun_son_tour(self):
        """Une seule réflexion à la fois sur la carte : chacun attend que l'autre ait fini, et l'écran le dit."""
        fenetre, c, a = self.onglet()
        jeton = local_jobs.reserve("Liberté")
        self.addCleanup(local_jobs.release, jeton)
        self.envoyer(a, "Bonjour", attendre=False)
        self.assertEqual(a.etat.text(), "Liberté finit d’abord sa pensée, puis ce sera à « Puissant ».")
        self.assertEqual(self.cerveau.recus, [])
        local_jobs.release(jeton)
        self.attendre(lambda: a.demande is None)
        self.assertEqual(len(self.cerveau.recus), 1)

    def test_liberte_ne_vit_pas_seul_quand_on_est_ailleurs(self):
        fenetre, c, a = self.onglet()
        c.repit = 0
        c.battre()
        self.assertEqual(c.tache, "")                       # la carte graphique reste libre pour cet onglet
        fenetre.onglets.setCurrentIndex(0)
        c.battre()
        self.assertEqual(c.tache, "seul")
        self.attendre(lambda: not c.tache)

    def test_il_attend_un_oui_et_l_onglet_le_dit(self):
        fenetre, c, a = self.onglet()
        c.montrer_accord({"demande": {"texte": "Je voudrais lire une page."}, "fini": threading.Event(), "reponse": ""})
        self.assertEqual(fenetre.onglets.tabText(0), "Liberté attend votre réponse")
        c.repondre_accord("non")
        self.assertEqual(fenetre.onglets.tabText(0), "Liberté")

    def test_tout_arreter_libere_aussi_ce_cerveau(self):
        fenetre, c, a = self.onglet()
        self.prendre(a, "Heretic")
        self.envoyer(a, "Bonjour")
        lib.liberer_carte.reset_mock()
        c.stop.click()
        self.assertEqual(c.recit.text(), "Tout est arrêté, la carte graphique est libérée.")
        self.attendre(lambda: any(appel.args == (HERETIC,) for appel in lib.liberer_carte.call_args_list))
        c.stop.click()                                      # il reprend
        self.envoyer(a, "Encore")
        self.cerveau.porte.clear()
        self.envoyer(a, "Et encore", attendre=False)
        self.attendre(lambda: len(self.cerveau.recus) == 3)
        a.liberation = None
        c.stop.click()                                      # l'autre écrit encore : on ne dit pas que la carte est libre
        self.assertEqual(c.recit.text(), "Liberté est arrêté. Un autre cerveau se sert encore de la carte graphique.")
        self.assertIsNone(a.liberation)
        self.cerveau.porte.set()
        self.attendre(lambda: a.demande is None)

    def test_fermer_pendant_qu_il_ecrit(self):
        fenetre, _, a = self.onglet()
        self.prendre(a, "Heretic")
        self.cerveau.debut = "Je commence"
        self.cerveau.porte.clear()
        self.envoyer(a, "Raconte", attendre=False)
        self.attendre(lambda: a.en_partie)
        lib.liberer_carte.reset_mock()
        fenetre.close()
        self.assertEqual([m["txt"] for m in autre.toutes()[0]["messages"]], ["Raconte", "Je commence"])
        self.assertIn((HERETIC,), [appel.args for appel in lib.liberer_carte.call_args_list])
        self.assertEqual(local_jobs.state()["active"], "")

    def test_ce_qu_il_ecrit_reste_du_texte(self):
        """Un modèle ne peut ni changer la page, ni faire lire un fichier, ni faire ouvrir un lien."""
        _, _, a = self.onglet()
        lus = []
        self.cerveau.dit = ("**gras** <script>x</script> ![photo](file:///etc/passwd) [ici](https://exemple.fr)\n\n"
                            "```python\nif a < b:\n    print('<b>')\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |")
        with patch("src.ui.liberte_fenetre.QDesktopServices.openUrl", side_effect=lus.append):
            self.envoyer(a, "<img src='file:///etc/passwd'> & <b>moi</b>")
        texte = a.fil.toPlainText()
        for attendu in ("<img src='file:///etc/passwd'> & <b>moi</b>", "gras <script>x</script>", "if a < b:", "print('<b>')"):
            self.assertIn(attendu, texte.replace("\xa0", " "))
        self.assertNotIn("**", texte)
        self.assertEqual(len(a.fil.bulles), 2)              # sa question, et le fond de son programme
        self.assertFalse(a.fil.openLinks())
        self.assertIn("<b>&lt;b&gt;x</b>", a.reponse("<b>x", "Bonjour"))       # ni par le nom d'un modèle
        self.assertEqual(lus, [])

    def test_copier_un_programme(self):
        """Sous chaque programme, « Copier » le met dans le presse-papiers tel qu'il est écrit."""
        from PyQt6.QtCore import QUrl
        _, _, a = self.onglet()
        joueur = "extends Node2D\n\nfunc _ready():\n\tif 1 < 2:\n\t\tprint(\"a & b\")\n\n\nfunc fin():\n\tpass"
        methode = "    def f(self):\n        return 'é  è'"      # à coller dans une classe : son décalage est à lui
        self.cerveau.dit = (f"Voici :\n\n```gdscript\n{joueur}\n```\n\nPuis :\n\n~~~python\n{methode}\n~~~\n\n1. Dans une liste :\n"
                            "   ```python\n   if True:\n       print(1)\n   ```\n2. La suite.\n")
        self.envoyer(a, "Un script")
        self.assertEqual((a.fil.toPlainText().count("Copier"), len(a.codes)), (3, 3))
        self.assertRegex(a.fil.toPlainText(), r"Dans une liste :\s+if True:\n    print\(1\)\s+Copier\s+La suite\.")   # d'un seul tenant
        for rang, attendu in ((0, joueur), (1, methode), (2, "if True:\n    print(1)")):
            a.fil.anchorClicked.emit(QUrl(f"liberte://copier/{rang}"))
            self.assertEqual(self.app.clipboard().text(), attendu + "\n")
        self.assertEqual(a.etat.text(), "Ce programme est copié : collez-le où vous voulez.")
        for ailleurs in ("liberte://copier/3", "liberte://copier/", "liberte://copier/-1", "https://exemple.fr/0"):
            self.app.clipboard().setText("rien")
            a.fil.anchorClicked.emit(QUrl(ailleurs))
            self.assertEqual(self.app.clipboard().text(), "rien", ailleurs)
        self.cerveau.dit = "Sans programme."
        self.envoyer(a, "Merci")
        self.assertEqual(len(a.codes), 3)                   # ceux qu'on voit encore, sans les compter deux fois

    def test_les_couleurs_changent_avec_les_autres(self):
        from src.ui import style
        _, c, a = self.onglet()
        self.envoyer(a, "Bonjour")
        couleur = a.fil.bulles[0][1].name()
        c.habiller(bascule=True)
        self.addCleanup(c.habiller, 0, True)
        self.assertEqual((couleur, a.fil.bulles[0][1].name()), (style.THEMES["sombre"]["BULLE"], style.THEMES["clair"]["BULLE"]))

    def test_on_peut_relire_plus_haut_pendant_qu_il_ecrit(self):
        _, _, a = self.onglet()
        self.cerveau.dit = "Une ligne.\n\n" * 60
        self.envoyer(a, "Bonjour")
        barre = a.fil.verticalScrollBar()
        self.assertGreater(barre.maximum(), 200)
        self.assertEqual(barre.value(), barre.maximum())
        self.cerveau.porte.clear()
        self.envoyer(a, "Encore", attendre=False)
        a.il_ecrit("Une ligne.\n\n" * 5)
        self.assertEqual(barre.value(), barre.maximum())    # on suit ce qui s'écrit
        barre.setValue(40)
        a.il_ecrit("Une ligne.\n\n" * 30)
        self.assertEqual(barre.value(), 40)                 # sauf si Tibo relit plus haut
        self.cerveau.porte.set()
        self.attendre(lambda: a.demande is None)
        self.assertEqual(barre.value(), 40)

    def test_les_longues_reponses(self):
        _, _, a = self.onglet()
        fait = {"texte": "Un début", "coupee": True, "vitesse": 40.0, "duree": 3.0, "reveil": 1.0}
        with patch.object(comparer, "parler", return_value=fait), \
                patch.object(autre, "a_envoyer", return_value=([], 4)):
            self.envoyer(a, "Raconte")
        self.assertIn("écrivez « continue » pour lire la suite", a.etat.text())
        self.assertIn("il n’en relit plus le début", a.etat.text())
        self.assertIn("(réponse interrompue)", a.fil.toPlainText())


if __name__ == "__main__":
    unittest.main()
