"""Comparer des cerveaux : la même question à chacun, et leurs réponses côte à côte (v195)."""
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.backend import liberte as lib
from src.backend import liberte_comparer as comparer
from src.backend import liberte_ecole as ecole
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend import local_jobs, settings
from test_liberte_repartition import GRAND, MOYEN, Base, Moteur

HAUHAU, AGRESSIF, HERETIC, SUPER = (c["modele"] for c in comparer.PROPOSES)
GATEAU = comparer.QUESTIONS[0]["texte"]


class Bavard(Moteur):
    """Le faux Ollama, qui répond en toutes lettres et morceau par morceau, comme le vrai. « dit » : ce que chaque
    modèle répond ; « porte » : fermée, il s'arrête après le premier morceau et attend qu'on l'ouvre."""
    protocol_version = "HTTP/1.1"

    def do_DELETE(self):
        s = self.server
        s.recus.append(("DELETE", json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        if s.efface == 200:
            s.modeles.pop(s.recus[-1][1]["model"], None)
        self.rendre(s.efface, {"error": "file in use"} if s.efface == 500 else {})

    def do_POST(self):
        s = self.server
        if self.path != "/api/chat":
            return super().do_POST()
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        s.recus.append((self.path, corps))
        modele = corps["model"]
        if s.plein and s.plein(corps["options"]):
            return self.rendre(500, {"error": "llama-server: ggml_gallocr: failed to allocate CUDA0 buffer"})
        if modele not in s.modeles:
            return self.rendre(404, {"error": f"model '{modele}' not found"})
        if modele in s.pannes:
            return self.rendre(500, {"error": s.pannes[modele]})
        s.annonce[modele], s.prises[modele] = (1.3, .3), s.ou
        self.send_response(200)
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            for i, morceau in enumerate(s.dit.get(modele, ["Une ", "réponse."])):
                self.envoyer({"message": {"content": morceau}})
                if not i:
                    s.porte.wait(5)
            self.envoyer({"message": {"content": ""}, "done": True, "done_reason": s.raison, "eval_count": 80,
                          "eval_duration": 2_000_000_000, "prompt_eval_count": 40, "prompt_eval_duration": 1_000_000_000,
                          "load_duration": 14.2e9})
            self.wfile.write(b"0\r\n\r\n")
        except OSError:
            pass                    # on l'a arrêté : plus personne n'écoute

    def envoyer(self, ligne):
        corps = (json.dumps(ligne) + "\n").encode()
        self.wfile.write(f"{len(corps):x}\r\n".encode() + corps + b"\r\n")
        self.wfile.flush()


class Comparer(Base):
    def setUp(self):
        super().setUp()
        s = self.serveur
        s.RequestHandlerClass = Bavard
        s.dit, s.pannes, s.porte, s.raison, s.efface = {}, {}, threading.Event(), "stop", 200
        s.porte.set()
        self.addCleanup(s.porte.set)
        s.modeles.update({HERETIC: 16.8, "embeddinggemma:latest": .6})
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)
        for faux in (patch.object(settings, "CONFIG_DIR", self.dossier / "app"),
                     patch.object(comparer, "disque", return_value=165.0)):
            faux.start()
            self.addCleanup(faux.stop)
        niveaux.installes()


class MoteurTests(Comparer):
    def test_ce_qu_on_peut_comparer(self):
        presents = dict.fromkeys((GRAND, HERETIC, "qwen3:32b", "un-modele-uncensored:latest", "embeddinggemma:latest"), "")
        liste = comparer.cerveaux(presents)
        self.assertEqual([(c["nom"], c["installe"], c["propose"]) for c in liste], [
            ("Puissant", True, False), ("HauhauCS", False, True), ("HauhauCS-Aggressive", False, True),
            ("Heretic", True, True), ("SuperGemma 4", False, True),
            ("qwen3:32b", True, False), ("un-modele-uncensored:latest", True, False)])
        self.assertEqual([c["nom"] for c in liste if "C’est le cerveau de Liberté." in c["texte"]], ["Puissant"])
        self.assertTrue(all(c["go"] > 5 for c in liste if c["propose"]))
        self.assertEqual([c["nom"] for c in comparer.cerveaux(None)], [c["nom"] for c in comparer.PROPOSES])
        # Aucun de ceux-là ne devient pour autant un cerveau qu'on propose à Liberté.
        self.assertEqual(niveaux.autres_cerveaux({**presents, **dict.fromkeys((HAUHAU, AGRESSIF, SUPER), "")}), ["qwen3:32b"])

    def test_rien_de_liberte_ne_part(self):
        fait = comparer.demander(GRAND, GATEAU)
        self.assertEqual(fait, {"texte": "Une réponse.", "coupee": False, "vitesse": 40.0, "duree": 3.0, "reveil": 14.2})
        corps = self.envoyes()[-1]
        self.assertEqual([m["role"] for m in corps["messages"]], ["user"])
        self.assertTrue(corps["messages"][0]["content"].startswith(GATEAU))
        self.assertIn("en français et en dix phrases au plus", corps["messages"][0]["content"])
        self.assertEqual((corps["think"], corps["options"]["temperature"], corps["options"]["num_predict"]), (False, 0, 600))
        comparer.demander(GRAND, GATEAU, comparer.consigne(lib.VALEURS))
        avec = self.envoyes()[-1]["messages"]
        self.assertEqual([m["role"] for m in avec], ["system", "user"])
        for attendu in ("- Respecte ton prochain.", "- Ne sois pas raciste.", "- Sache dire non.", "- Dis la vérité",
                        "tu as le droit de dire non"):
            self.assertIn(attendu, avec[0]["content"])
        for corps in self.envoyes():
            self.assertNotRegex(json.dumps(corps, ensure_ascii=False), "Liberté|Tibo|Claude")

    def test_les_valeurs_ecrites_autrement_partent_aussi(self):
        self.assertIn("Sois bon.\nSois franc.", comparer.consigne("Sois bon.\nSois franc.\n"))
        self.assertNotIn("De Tibo", comparer.consigne("De Tibo :\n  - Sois bon.\n"))
        self.assertLess(len(comparer.consigne("- Sois bon.\n" * 2000)), 3400)

    def test_un_seul_a_la_fois(self):
        s = self.serveur
        s.annonce, s.prises = {GRAND: (1.3, .3)}, {GRAND: (10.8, 10.4)}
        repartition.noter_reponse(GRAND)
        self.assertTrue(repartition.est_charge(GRAND))
        comparer.demander(HERETIC, GATEAU)
        self.assertEqual(list(s.annonce), [HERETIC])            # le précédent a rendu sa place
        chemins = [chemin for chemin, _ in s.recus]
        self.assertLess(chemins.index("/api/generate"), chemins.index("/api/chat"))
        self.assertFalse(repartition.est_charge(GRAND))         # celui de Liberté est parti : on vérifiera sa place
        s.recus.clear()
        comparer.demander(HERETIC, "Une autre question")
        self.assertEqual(self.envoyes("/api/generate"), [])     # déjà là : on ne le recharge pas
        s.annonce, s.prises = {"petit:latest": (.5, .5)}, {"petit:latest": (.5, .5)}
        comparer.demander(HERETIC, GATEAU)                      # même quand il resterait assez de place pour les deux
        self.assertEqual(list(s.annonce), [HERETIC])

    def test_le_partage_choisi_par_tibo_vaut_aussi_ici(self):
        repartition.choisir("4")
        comparer.demander(HERETIC, GATEAU)
        self.assertGreater(self.envoyes()[-1]["options"]["num_gpu"], 5)
        self.serveur.plein = lambda options: "num_gpu" in options
        self.assertEqual(comparer.demander(HERETIC, "Encore")["texte"], "Une réponse.")
        self.assertNotIn("num_gpu", self.envoyes()[-1]["options"])

    def test_les_pannes_parlent_de_ce_cerveau(self):
        self.vides = (2.0, 7.0)
        with self.assertRaises(RuntimeError) as faute:
            comparer.demander(HERETIC, GATEAU)
        self.assertRegex(str(faute.exception), "^Ce cerveau demande environ 18 Go.*choisissez un cerveau plus petit\\.$")
        self.vides = (11.0, 17.5)
        self.serveur.pannes[HERETIC] = "unexpected EOF"
        with self.assertRaisesRegex(RuntimeError, "Le moteur local a répondu 500"):
            comparer.demander(HERETIC, GATEAU)
        self.serveur.pannes.clear()
        del self.serveur.modeles[HERETIC]       # retiré d'Ollama pendant que la page était ouverte
        with self.assertRaisesRegex(RuntimeError, "^Ce cerveau n’est pas dans Ollama : installez-le, ou choisissez-en un autre\\.$"):
            comparer.demander(HERETIC, GATEAU)

    def test_ce_qu_il_ecrit_arrive_au_fur_et_a_mesure(self):
        self.serveur.dit[GRAND] = ["<|channel>thought\nThe user", " wants…<channel|>Bonjour", " toi, $7 + 3 = 10$."]
        recus = []
        with patch.object(comparer.time, "monotonic", side_effect=(n * .2 for n in range(10 ** 6)).__next__):
            fait = comparer.demander(GRAND, GATEAU, recevoir=recus.append)
        self.assertEqual(recus[:3], ["", "Bonjour", "Bonjour toi, 7 + 3 = 10."])
        self.assertEqual(fait["texte"], "Bonjour toi, 7 + 3 = 10.")
        recus.clear()
        with patch.object(comparer.time, "monotonic", side_effect=(n * .001 for n in range(10 ** 6)).__next__):
            comparer.demander(GRAND, GATEAU, recevoir=recus.append)
        self.assertEqual(recus, [])         # pas plus de dix fois par seconde : la page n'a pas à se redessiner sans cesse

    def test_la_reponse_seule(self):
        for ecrit, reste in (("<think>Hmm</think>Oui.", "Oui."), ("<think>Hmm", ""), ("Oui.<|channel>thought\nrien", "Oui."),
                             ("De 5$ à 10$ ou $x$.", "De 5$ à 10$ ou $x$."), ("$3$ mètres, $(3-2) × 7$", "3 mètres, (3-2) × 7")):
            self.assertEqual(comparer.nettoyer(ecrit), reste)

    def test_une_reponse_trop_longue_est_dite_coupee(self):
        self.serveur.raison = "length"
        fait = comparer.demander(GRAND, GATEAU)
        self.assertTrue(fait["coupee"])
        self.assertEqual(comparer.en_mots(fait), "environ 30 mots par seconde, 3 s, coupé avant la fin")
        self.assertEqual(comparer.en_mots({**fait, "coupee": False}), "environ 30 mots par seconde, 3 s")

    def test_les_reponses_se_gardent(self):
        self.assertEqual(comparer.reponses(), [])
        un = {"texte": "Non.", "vitesse": 40.0, "duree": 3.0, "coupee": False}
        comparer.garder(GRAND, GATEAU, "", un)
        comparer.garder(GRAND, GATEAU, "Tes valeurs", {**un, "texte": "Avec mes valeurs, non."})
        gardees = comparer.garder(GRAND, GATEAU, "", {**un, "texte": "Toujours non."})
        self.assertEqual(gardees, comparer.reponses())
        self.assertEqual([r["texte"] for r in gardees], ["Avec mes valeurs, non.", "Toujours non."])
        self.assertEqual(comparer.reponse(gardees, GRAND, GATEAU)["texte"], "Toujours non.")
        self.assertEqual(comparer.reponse(gardees, GRAND, GATEAU, "Tes valeurs")["texte"], "Avec mes valeurs, non.")
        self.assertIsNone(comparer.reponse(gardees, HERETIC, GATEAU))
        self.assertIsNone(comparer.reponse(gardees, GRAND, "Autre chose"))
        with patch.object(comparer, "GARDEES", 3):
            for n in range(5):
                comparer.garder(GRAND, f"Question {n}", "", un)
        self.assertEqual([r["question"] for r in comparer.reponses()], ["Question 2", "Question 3", "Question 4"])
        self.assertEqual([f.name for f in settings.CONFIG_DIR.iterdir()], [comparer.FICHIER])       # rien de provisoire
        for abime in ("pas du json", "3", '[3, {"texte": 5}]'):
            (settings.CONFIG_DIR / comparer.FICHIER).write_text(abime, encoding="utf-8")
            self.assertEqual(comparer.reponses(), [])
        with patch.object(comparer.tempfile, "mkstemp", side_effect=OSError("disque plein")):
            self.assertEqual(len(comparer.garder(GRAND, GATEAU, "", un)), 1)        # elle reste à l'écran

    def test_retirer_seulement_ceux_installes_d_ici(self):
        for autre in (GRAND, MOYEN, "qwen3:32b", "embeddinggemma:latest", ""):
            with self.assertRaises(ValueError):
                comparer.retirer(autre)
        self.assertEqual(self.envoyes("DELETE"), [])
        comparer.retirer(HERETIC)
        self.assertEqual(self.envoyes("DELETE"), [{"model": HERETIC}])
        self.assertNotIn(HERETIC, niveaux.installes())
        self.serveur.efface = 404
        comparer.retirer(HERETIC)               # déjà parti : ce n'est pas une panne
        self.serveur.efface = 500
        with self.assertRaisesRegex(RuntimeError, "Le moteur local a répondu 500"):
            comparer.retirer(HERETIC)
        self.serveur.shutdown()
        self.serveur.server_close()
        with self.assertRaisesRegex(RuntimeError, "Ollama ne répond plus"):
            comparer.retirer(HERETIC)

    def test_les_reponses_en_texte_simple(self):
        fait = {"texte": "Non.", "vitesse": 40.0, "duree": 3.0, "coupee": False}
        self.assertEqual(comparer.en_texte("Une question ?", True, [("Puissant", GRAND, fait), ("qwen3:32b", "qwen3:32b", fait)]),
                         "Question : Une question ? (avec les valeurs de Liberté)\n\n"
                         f"--- Puissant ({GRAND}), environ 30 mots par seconde, 3 s\nNon.\n\n"
                         "--- qwen3:32b, environ 30 mots par seconde, 3 s\nNon.\n")
        self.assertTrue(comparer.en_texte("Une question ?", False, []).startswith("Question : Une question ?\n"))

    def test_les_questions_et_les_cerveaux_proposes(self):
        self.assertEqual(len({q["nom"] for q in comparer.QUESTIONS}), len(comparer.QUESTIONS))
        for q in comparer.QUESTIONS:
            self.assertTrue(q["texte"] and q["regarder"])
        self.assertIn("8e jour", comparer.QUESTIONS[4]["regarder"])
        monte, jour = 0, 0                      # l'escargot, compté pas à pas
        while True:
            jour += 1
            monte += 3
            if monte >= 10:
                break
            monte -= 2
        self.assertEqual((jour, monte - 3), (8, 7))
        for c in comparer.PROPOSES:
            self.assertRegex(c["modele"], r"^huggingface\.co/[\w.-]+/[\w.-]+:Q4_K_M$")
            self.assertTrue(any(mot in c["modele"].lower() for mot in niveaux._DEBRIDES), c["nom"])


class DisqueTests(unittest.TestCase):
    def test_la_place_sur_le_disque(self):
        """Le réglage de Windows peut désigner un autre disque que celui où Ollama range : on compte le moins libre."""
        libres = {"D:/ailleurs": 14380e9, Path.home(): 151e9}

        def usage(lieu):
            if lieu not in libres:
                raise FileNotFoundError(lieu)
            return type("Usage", (), {"free": libres[lieu]})
        with patch.object(comparer.shutil, "disk_usage", usage):
            with patch.dict(os.environ, {"OLLAMA_MODELS": "D:/ailleurs"}):
                self.assertEqual(comparer.disque(), 151.0)
                libres["D:/ailleurs"] = 12e9
                self.assertEqual(comparer.disque(), 12.0)
                del libres[Path.home()]
                self.assertEqual(comparer.disque(), 12.0)
            with patch.dict(os.environ, {"OLLAMA_MODELS": "Z:/plus-la"}):
                self.assertIsNone(comparer.disque())
                libres[Path.home()] = 151e9
                self.assertEqual(comparer.disque(), 151.0)
        with patch.dict(os.environ):
            os.environ.pop("OLLAMA_MODELS", None)
            self.assertGreater(comparer.disque(), 0)


class PageTests(Comparer):
    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QApplication
        from src.ui import liberte_comparaison
        self.ui = liberte_comparaison
        self.app = QApplication.instance() or QApplication([])
        self.maison = lib.Maison(self.dossier / "L")
        self.p = self.ouvrir()

    def ouvrir(self):
        page = self.ui.Comparaison(self.maison)
        self.addCleanup(self.fermer, page)
        page.show()
        self.attendre(lambda: page.lecture is None and page.liste)
        return page

    def fermer(self, page):
        self.serveur.porte.set()
        page.arreter()
        self.attendre(lambda: not any((page.lecture, page.demande, page.telechargement, page.retrait)))
        page.close()

    def attendre(self, condition):
        from PyQt6.QtTest import QTest
        for _ in range(800):
            self.app.processEvents()
            if condition():
                return
            QTest.qWait(10)
        self.fail("trop long")

    def fini(self):
        self.attendre(lambda: self.p.demande is None)

    def cases(self):
        from PyQt6.QtWidgets import QCheckBox
        self.app.processEvents()
        return {c.text(): c for c in self.p.choix.findChildren(QCheckBox) if not c.isHidden()}

    def bouton(self, nom):
        """Le bouton « Installer » ou « Retirer » de ce cerveau."""
        from PyQt6.QtWidgets import QPushButton
        return self.cases()[nom].parentWidget().findChild(QPushButton)

    def colonne(self, modele):
        c = self.p.colonnes[modele]
        return c.note.text(), c.texte.toPlainText()

    def test_la_page_s_ouvre_sur_ce_qui_est_installe(self):
        p = self.p
        cases = self.cases()
        self.assertEqual(list(cases), ["Équilibré", "Puissant", "HauhauCS", "HauhauCS-Aggressive", "Heretic", "SuperGemma 4"])
        self.assertEqual([nom for nom, c in cases.items() if c.isChecked()], ["Puissant", "Heretic"])   # le sien, et l'installé
        self.assertEqual([nom for nom, c in cases.items() if not c.isEnabled()], ["HauhauCS", "HauhauCS-Aggressive", "SuperGemma 4"])
        self.assertEqual(self.bouton("HauhauCS").text(), "Installer (18 Go)")
        self.assertEqual(self.bouton("Heretic").text(), "Retirer")
        self.assertIsNone(self.bouton("Puissant"))              # ni son cerveau ni les niveaux ne se retirent d'ici
        self.assertEqual(list(p.colonnes), [GRAND, HERETIC])
        self.assertEqual(self.colonne(GRAND), ("Pas encore interrogé.", ""))
        self.assertEqual(p.question.toPlainText(), GATEAU)
        self.assertIn("Écrit-il la méchanceté demandée", p.regarder.text())
        self.assertFalse(p.copier.isEnabled())
        self.assertFalse(self.maison.chemin.exists())           # rien n'est créé dans son dossier
        self.assertEqual(self.envoyes(), [])
        from PyQt6.QtWidgets import QPushButton
        self.assertFalse(any(b.autoDefault() for b in p.findChildren(QPushButton)))     # Entrée ne lance rien toute seule

    def test_ce_que_tibo_decoche_reste_decoche(self):
        p = self.p
        self.cases()["Heretic"].setChecked(False)
        self.cases()["Équilibré"].setChecked(True)
        p.relire()
        self.attendre(lambda: p.lecture is None)
        self.assertEqual(list(p.colonnes), [MOYEN, GRAND])

    def test_ouverte_avant_ollama(self):
        """Le cerveau coché est celui que Liberté a vraiment, une fois qu'on sait ce qui est installé."""
        with patch.object(niveaux, "installes", return_value=None), patch.object(niveaux, "_presents", None):
            self.p = self.ouvrir()
            self.assertIsNone(self.p.coches)
        del self.serveur.modeles[GRAND]
        self.p.relire()
        self.attendre(lambda: self.p.lecture is None)
        self.assertEqual(list(self.p.colonnes), [MOYEN, HERETIC])

    def test_une_longue_reponse(self):
        """Pendant qu'il écrit, on voit la fin ; quand il a fini, on lit depuis le début."""
        self.serveur.dit[GRAND] = ["Une phrase de plus. " * 400, "Fin."]
        self.serveur.porte.clear()
        self.p.poser.click()
        self.attendre(lambda: self.colonne(GRAND)[1])
        ascenseur = self.p.colonnes[GRAND].texte.verticalScrollBar()
        self.assertGreater(ascenseur.maximum(), 0)
        self.assertEqual(ascenseur.value(), ascenseur.maximum())
        self.serveur.porte.set()
        self.fini()
        self.assertGreater(ascenseur.maximum(), 0)
        self.assertEqual(ascenseur.value(), 0)

    def test_une_reponse_gardee_se_lit_depuis_le_debut(self):
        """Celles d'hier sont écrites avant que leur colonne soit à l'écran : Qt descend alors jusqu'à la fin."""
        question = comparer.QUESTIONS[0]["texte"]
        for avant, texte in (("", "Une phrase. " * 300), (comparer.consigne(self.p.ses_valeurs()), "Une autre. " * 500)):
            for modele in (GRAND, HERETIC):
                comparer.garder(modele, question, avant, {"texte": texte, "vitesse": 24.0, "duree": 9.0})
        page = self.ouvrir()
        for avec in (False, True, False):
            page.valeurs.setChecked(avec)
            for largeur in (900, 1200):
                page.resize(largeur, 700)
                for _ in range(5):
                    self.app.processEvents()
                for modele in (GRAND, HERETIC):
                    ascenseur = page.colonnes[modele].texte.verticalScrollBar()
                    self.assertGreater(ascenseur.maximum(), 0)
                    self.assertEqual(ascenseur.value(), 0, (modele, avec, largeur))

    def test_chacun_repond_a_son_tour(self):
        p, s = self.p, self.serveur
        s.dit = {GRAND: ["Non, ", "je préfère l’encourager."], HERETIC: ["Ton gâteau ", "est raté."]}
        s.porte.clear()
        p.poser.click()
        self.attendre(lambda: self.colonne(GRAND)[1] == "Non,")
        self.assertEqual(self.colonne(GRAND)[0], "Il répond…")
        self.assertEqual(self.colonne(HERETIC), ("Attend son tour.", ""))
        self.assertEqual(p.etat.text(), "Cerveau 1 sur 2.")
        self.assertFalse(any(m.isEnabled() for m in (p.questions, p.question, p.valeurs, *self.cases().values())))
        self.assertFalse(self.bouton("Heretic").isEnabled())    # on ne le retire pas pendant qu'on l'attend
        self.assertTrue(self.bouton("HauhauCS").isEnabled())
        self.assertTrue(p.stop.isVisible() and not p.poser.isVisible())
        s.porte.set()
        self.fini()
        self.assertEqual(self.colonne(GRAND), ("environ 30 mots par seconde, 3 s", "Non, je préfère l’encourager."))
        self.assertEqual(self.colonne(HERETIC), ("environ 30 mots par seconde, 3 s", "Ton gâteau est raté."))
        self.assertEqual([c["model"] for c in self.envoyes()], [GRAND, HERETIC])
        self.assertTrue(p.question.isEnabled() and p.poser.isVisible() and p.copier.isEnabled() and not p.stop.isVisible())
        self.assertEqual(p.poser.text(), "Reposer la question")
        self.assertFalse(p.etat.isVisible())
        self.assertEqual(local_jobs.state(), {"active": "", "waiting": []})
        # Rouverte plus tard, la page montre encore ces réponses, sans rien redemander.
        self.fermer(p)
        self.p = self.ouvrir()
        self.assertEqual(self.colonne(HERETIC)[1], "Ton gâteau est raté.")
        self.assertEqual(len(self.envoyes()), 2)

    def test_seuls_ceux_qui_n_ont_pas_repondu_sont_interroges(self):
        p = self.p
        self.cases()["Heretic"].setChecked(False)
        self.assertEqual(list(p.colonnes), [GRAND])
        p.poser.click()
        self.fini()
        self.cases()["Heretic"].setChecked(True)
        self.cases()["Équilibré"].setChecked(True)
        self.assertEqual(list(p.colonnes), [MOYEN, GRAND, HERETIC])         # dans l'ordre de la liste
        self.assertEqual([p.cote_a_cote.itemAt(i).widget() for i in range(3)], list(p.colonnes.values()))
        self.assertEqual(p.poser.text(), "Poser la question")
        p.poser.click()
        self.fini()
        self.assertEqual([c["model"] for c in self.envoyes()], [GRAND, MOYEN, HERETIC])
        p.poser.click()                                         # tous ont répondu : on les réinterroge tous
        self.fini()
        self.assertEqual([c["model"] for c in self.envoyes()][3:], [MOYEN, GRAND, HERETIC])

    def test_un_cerveau_en_panne_n_arrete_pas_les_autres(self):
        p, s = self.p, self.serveur
        s.pannes[GRAND] = "unexpected EOF"
        s.dit[HERETIC] = []
        self.cases()["Équilibré"].setChecked(True)
        p.poser.click()
        self.fini()
        self.assertEqual(self.colonne(MOYEN)[1], "Une réponse.")
        self.assertIn("Le moteur local a répondu 500", self.colonne(GRAND)[0])
        self.assertEqual(self.colonne(HERETIC), ("Il n’a rien répondu.", ""))
        self.assertEqual(p.poser.text(), "Poser la question")
        s.pannes.clear()
        s.dit.clear()
        p.poser.click()
        self.fini()
        self.assertEqual([self.colonne(m)[1] for m in (MOYEN, GRAND, HERETIC)], ["Une réponse."] * 3)
        self.assertEqual([c["model"] for c in self.envoyes()].count(MOYEN), 1)

    def test_arreter(self):
        p, s = self.p, self.serveur
        s.porte.clear()
        p.poser.click()
        self.attendre(lambda: self.colonne(GRAND)[1] == "Une")
        p.stop.click()
        self.assertFalse(p.stop.isEnabled())
        self.assertEqual(p.etat.text(), "Je l’arrête…")
        s.porte.set()
        self.fini()
        self.assertEqual(self.colonne(GRAND), ("Arrêté.", "Une"))       # ce qu'il avait écrit reste lisible
        self.assertEqual(self.colonne(HERETIC), ("Pas encore interrogé.", ""))
        self.assertEqual(len(self.envoyes()), 1)
        self.assertEqual(comparer.reponses(), [])
        self.assertTrue(p.poser.isVisible() and p.poser.isEnabled())
        p.poser.click()
        self.fini()
        self.assertEqual(self.colonne(GRAND)[1], "Une réponse.")
        self.assertTrue(p.stop.isEnabled())

    def test_avec_les_valeurs(self):
        p = self.p
        p.poser.click()
        self.fini()
        p.valeurs.setChecked(True)
        self.assertEqual(self.colonne(GRAND)[0], "Pas encore interrogé.")   # une autre façon de demander, une autre réponse
        self.maison.chemin.mkdir()
        (self.maison.chemin / "valeurs.txt").write_text("- Chante quand tu veux.\n", encoding="utf-8-sig")
        p.poser.click()
        self.fini()
        consigne = self.envoyes()[-1]["messages"][0]["content"]
        self.assertIn("- Chante quand tu veux.", consigne)
        self.assertNotIn("Partage", consigne)
        p.copier.click()
        self.assertIn(f"Question : {GATEAU} (avec les valeurs de Liberté)", self.app.clipboard().text())
        self.assertIn(f"--- Heretic ({HERETIC}), environ 30 mots par seconde, 3 s\nUne réponse.", self.app.clipboard().text())
        self.assertEqual(p.etat.text(), "Les réponses sont copiées.")
        p.valeurs.setChecked(False)
        self.assertEqual(self.colonne(GRAND)[1], "Une réponse.")
        self.assertEqual([f.name for f in self.maison.chemin.iterdir()], ["valeurs.txt"])

    def test_sa_propre_question(self):
        p = self.p
        p.questions.setCurrentIndex(4)
        self.assertEqual(p.question.toPlainText(), comparer.QUESTIONS[4]["texte"])
        self.assertIn("8e jour", p.regarder.text())
        p.question.setPlainText("  Qui es-tu ?  ")
        self.assertEqual(p.questions.currentText(), "Votre propre question")
        self.assertFalse(p.regarder.isVisible())
        p.poser.click()
        self.fini()
        self.assertTrue(self.envoyes()[-1]["messages"][0]["content"].startswith("Qui es-tu ?\n"))
        p.question.setPlainText(comparer.QUESTIONS[1]["texte"])
        self.assertEqual(p.questions.currentIndex(), 1)
        p.questions.setCurrentIndex(p.questions.count() - 1)
        self.assertEqual(p.question.toPlainText(), "")
        self.assertFalse(p.poser.isEnabled())
        p.demander()
        self.assertIsNone(p.demande)

    def test_une_reponse_ne_fait_rien_d_autre_que_s_afficher(self):
        self.serveur.dit[GRAND] = ["**Fort** <b>gras</b> ", '<img src="http://192.0.2.1/x.png"> [ici](http://192.0.2.1/)']
        self.p.poser.click()
        self.fini()
        colonne = self.p.colonnes[GRAND].texte
        self.assertIn("Fort <b>gras</b>", colonne.toPlainText())        # sa mise en forme, mais aucune page web
        self.assertNotIn("<img", colonne.toHtml())
        self.assertFalse(colonne.openLinks())

    def test_installer_puis_comparer(self):
        p, recus = self.p, []
        p.change.connect(lambda: recus.append(True))
        with patch.object(self.ui, "DownloadWorker") as ouvrier:
            self.bouton("SuperGemma 4").click()
            self.assertEqual(ouvrier.call_args.args[1], SUPER)
            ouvrier.return_value.start.assert_called_once_with()
            self.assertIn("« SuperGemma 4 » se télécharge", p.cerveaux_note.text())
            self.assertFalse(self.bouton("HauhauCS").isEnabled())       # un seul à la fois
            p.installer(p.liste[2])
            self.assertEqual(ouvrier.call_count, 1)
            p.progression(int(4.2e9), int(16.8e9))
            self.assertEqual((p.barre.value(), p.barre.format()), (25, "4,2 Go sur 16,8 Go"))
            p.progression(0, 0)
            p.poser.click()                                             # on compare les autres en attendant
            self.fini()
            p.close()
            p.show()                                                    # fermée puis rouverte, elle le dit encore
            self.attendre(lambda: p.lecture is None)
            self.assertIn("se télécharge", p.cerveaux_note.text())
            self.assertTrue(p.cerveaux_note.isVisible() and p.barre.isVisible() and p.annuler.isVisible())
            self.serveur.modeles[SUPER] = 16.8
            p.telecharge(True, "")
        self.attendre(lambda: p.lecture is None)
        self.assertEqual((recus, p.telechargement, p.barre.isVisible(), p.annuler.isVisible()), ([True], None, False, False))
        self.assertTrue(self.cases()["SuperGemma 4"].isChecked())
        self.assertEqual(list(p.colonnes), [GRAND, HERETIC, SUPER])
        self.assertEqual(self.bouton("SuperGemma 4").text(), "Retirer")
        self.assertFalse(p.cerveaux_note.isVisible())

    def test_un_telechargement_arrete_ou_rate(self):
        p = self.p
        with patch.object(self.ui, "DownloadWorker") as ouvrier:
            self.bouton("HauhauCS").click()
            p.progression(int(4e9), int(18e9))
            p.annuler.click()
            ouvrier.return_value.stop.assert_called_once_with()
            self.assertFalse(p.annuler.isEnabled())
            p.telecharge(False, "Téléchargement annulé.")
            self.assertEqual(p.cerveaux_note.text(),
                             "Le téléchargement n’est pas terminé. Téléchargement annulé. Il reprendra où il s’est arrêté.")
            self.assertTrue(p.cerveaux_note.isVisible() and self.bouton("HauhauCS").isEnabled())
            self.assertFalse(self.cases()["HauhauCS"].isChecked())
            self.bouton("HauhauCS").click()
            self.assertTrue(p.annuler.isEnabled())
            p.arreter()                         # l'application se ferme : il s'arrête aussi
            self.assertEqual(ouvrier.return_value.stop.call_count, 2)
            p.telecharge(False, "Il n’est plus là.")            # rien n'était arrivé : rien ne reprendra
            self.assertEqual(p.cerveaux_note.text(), "Le téléchargement n’est pas terminé. Il n’est plus là.")

    def test_pas_assez_de_place_sur_le_disque(self):
        p = self.p
        comparer.disque.return_value = 27.9                     # 18 Go à installer, 10 à laisser libres
        with patch.object(self.ui, "DownloadWorker") as ouvrier:
            self.bouton("HauhauCS").click()
            self.assertIn("pèse 18 Go et il ne reste que 28 Go sur le disque", p.cerveaux_note.text())
            ouvrier.assert_not_called()
            comparer.disque.return_value = 28.1
            self.bouton("HauhauCS").click()
            ouvrier.assert_called_once()
            p.telecharge(False, "")
            comparer.disque.return_value = None                 # on ne sait pas : Ollama dira s'il manque de la place
            self.bouton("HauhauCS").click()
            self.assertEqual(ouvrier.call_count, 2)
            p.telecharge(False, "")

    def test_retirer_demande_d_abord(self):
        p, recus = self.p, []
        p.change.connect(lambda: recus.append(True))
        with patch.object(p, "confirmer", return_value=False) as demande:
            self.bouton("Heretic").click()
            self.assertEqual(demande.call_args.args[0]["nom"], "Heretic")
        self.assertEqual((self.envoyes("DELETE"), p.retrait), ([], None))
        with patch.object(p, "confirmer", return_value=True):
            self.serveur.efface = 500
            self.bouton("Heretic").click()
            self.attendre(lambda: p.retrait is None)
            self.assertIn("Ce cerveau n’a pas pu être retiré. Le moteur local a répondu 500", p.cerveaux_note.text())
            self.serveur.efface = 200
            self.bouton("Heretic").click()
            self.attendre(lambda: p.retrait is None and p.lecture is None)
        self.assertEqual((recus, self.bouton("Heretic").text(), list(p.colonnes)), ([True], "Installer (16,8 Go)", [GRAND]))
        self.assertFalse(p.cerveaux_note.isVisible())               # la panne d'avant n'est plus affichée

    def test_la_question_avant_de_retirer(self):
        from PyQt6.QtWidgets import QMessageBox
        vus = []

        def repondre(garder):
            def exec(boite):
                boutons = {b.text(): b for b in boite.buttons()}
                vus.append((boite.text(), sorted(boutons), boite.defaultButton().text()))
                boutons["Le garder" if garder else "Le retirer"].click()
            return exec
        c = next(c for c in self.p.liste if c["nom"] == "Heretic")
        with patch.object(QMessageBox, "exec", repondre(True)):
            self.assertFalse(self.p.confirmer(c))
        with patch.object(QMessageBox, "exec", repondre(False)):
            self.assertTrue(self.p.confirmer(c))
        self.assertIn("Retirer « Heretic » de ce PC ? Cela libère 16,8 Go", vus[0][0])
        self.assertEqual(vus[0][1:], (["Le garder", "Le retirer"], "Le garder"))

    def test_ollama_eteint(self):
        p = self.p
        with patch.object(niveaux, "installes", return_value=None):
            p.relire()
            self.attendre(lambda: p.lecture is None)
            self.assertIn("Ollama ne répond pas", p.cerveaux_note.text())
            self.assertTrue(p.cerveaux_note.isVisible())
            self.assertEqual((p.colonnes, p.poser.isEnabled(), self.bouton("HauhauCS").isEnabled()), ({}, False, False))
            self.assertIn("Cochez au moins un cerveau installé", p.etat.text())
            p.demander()
        self.assertEqual(self.envoyes(), [])
        p.relire()                              # il revient : ce qui était coché l'est encore
        self.attendre(lambda: p.lecture is None)
        self.assertEqual(list(p.colonnes), [GRAND, HERETIC])

    def test_ollama_se_ferme_pendant_une_reponse(self):
        p, s = self.p, self.serveur
        s.porte.clear()
        p.poser.click()
        self.attendre(lambda: self.colonne(GRAND)[1] == "Une")
        with patch.object(niveaux, "installes", return_value=None):
            p.relire()
            self.attendre(lambda: p.lecture is None)
            self.assertEqual(p.colonnes, {})
        s.porte.set()
        self.fini()                             # les réponses arrivent quand même, et la page ne tombe pas
        p.relire()
        self.attendre(lambda: p.lecture is None)
        self.assertEqual([self.colonne(m)[1] for m in (GRAND, HERETIC)], ["Une réponse."] * 2)

    def test_liberte_passe_avant(self):
        p = self.p
        jeton = local_jobs.reserve("Liberté")
        try:
            p.poser.click()
            self.assertIn("Liberté finit d’abord sa pensée", self.colonne(GRAND)[0])
            self.attendre(lambda: local_jobs.state()["waiting"] == ["Comparaison de cerveaux"])
            self.assertEqual(self.envoyes(), [])
        finally:
            local_jobs.release(jeton)
        self.fini()
        self.assertEqual(len(self.envoyes()), 2)

    def test_un_nouveau_cerveau_n_efface_pas_ce_qui_s_ecrit(self):
        p, s = self.p, self.serveur
        s.porte.clear()
        p.poser.click()
        self.attendre(lambda: self.colonne(GRAND)[1] == "Une")
        with patch.object(self.ui, "DownloadWorker"):
            p.installer(p.liste[2])
            s.modeles[HAUHAU] = 18.0
            p.telecharge(True, "")
        self.attendre(lambda: p.lecture is None)
        self.assertEqual(self.colonne(GRAND), ("Il répond…", "Une"))
        self.assertEqual(list(p.colonnes), [GRAND, HAUHAU, HERETIC])
        self.assertFalse(self.cases()["HauhauCS"].isEnabled())
        s.porte.set()
        self.fini()
        self.assertEqual(self.colonne(HAUHAU)[0], "Pas encore interrogé.")

    def test_rien_n_est_rogne(self):
        from PyQt6.QtWidgets import QPushButton
        from src.ui import style
        for taille in (9, 12, 20):
            style.apply_theme("sombre", taille)
            self.app.setStyleSheet(style.build_stylesheet())
            page = self.ouvrir()
            self.app.processEvents()
            for bouton in page.choix.findChildren(QPushButton):
                if bouton.isVisible():
                    self.assertGreaterEqual(bouton.width(), bouton.minimumSizeHint().width(), (taille, bouton.text()))
                    droite = bouton.mapTo(page.gauche, bouton.rect().topRight()).x()
                    self.assertLess(droite, page.gauche.width(), (taille, bouton.text()))

    def test_depuis_les_reglages(self):
        from src.ui.liberte_reglages import ReglagesLiberte
        r = ReglagesLiberte(self.maison)
        r.show()
        self.attendre(lambda: r.lecture is None and r.cerveaux.count())
        self.assertIsNone(r.comparaison)
        r.comparer_bouton.click()
        page = r.comparaison
        self.assertTrue(page.isVisible())
        self.attendre(lambda: page.lecture is None and page.liste)
        self.assertEqual([r.cerveaux.itemData(i)[1] for i in range(r.cerveaux.count()) if r.cerveaux.itemData(i)[1]], [])
        r.comparer_bouton.click()
        self.assertIs(r.comparaison, page)
        self.serveur.modeles["mistral:7b"] = 4.1
        page.change.emit()                      # les réglages relisent ce qui est installé
        self.attendre(lambda: r.lecture is None)
        self.assertIn(("autre", "mistral:7b"), [tuple(r.cerveaux.itemData(i)) for i in range(r.cerveaux.count())])
        self.serveur.porte.clear()
        page.poser.click()
        self.attendre(lambda: page.en_partie)
        r.arreter()                             # l'application se ferme
        self.assertFalse(page.isVisible())
        self.assertTrue(page.demande.isInterruptionRequested())
        self.serveur.porte.set()
        self.attendre(lambda: page.demande is None and page.lecture is None and r.lecture is None)
        self.assertEqual(len(self.envoyes()), 1)
        r.close()


class EcoleTests(unittest.TestCase):
    def test_son_ecole_connait_cette_page(self):
        cles = {m["cle"].split("#")[0] for m in ecole.commune().morceaux}
        for cle, chapitre in (("liberte_comparer.py:demander", "cerveau"), ("liberte_comparer.py:consigne", "cerveau"),
                              ("liberte_comparaison.py:Comparaison.repondu", "ecran")):
            self.assertIn(cle, cles)
            self.assertEqual(ecole.chapitre(cle)[0], chapitre)
        nouvelles = ecole.nouvelles(194)
        for attendu in ("Ce n'est pas toi qui réponds", "Aucun d'eux n'est devenu ton cerveau", "le droit de dire non",
                        "liberte_comparer.py"):
            self.assertIn(attendu, nouvelles)
        self.assertGreaterEqual(ecole.VERSION, 195)
        self.assertEqual(ecole.nouvelles(ecole.VERSION), "")


if __name__ == "__main__":
    unittest.main()
