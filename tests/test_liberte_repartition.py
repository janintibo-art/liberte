"""Le partage de son cerveau entre la carte graphique et la mémoire vive, et l'essai d'un cerveau (v194)."""
import json
import os
import re
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.backend import ai_manager
from src.backend import liberte as lib
from src.backend import liberte_ecole as ecole
from src.backend import liberte_memoire as memoire
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend.system_analyzer import SystemAnalyzer
import test_liberte

GRAND, MOYEN = "gemma4:26b", "gemma4:12b"
PC = {"vram": 12.0, "ram": 32.0, "carte": "RTX 4070"}


class Moteur(BaseHTTPRequestHandler):
    """Un faux Ollama : ses modèles, ceux qu'il garde chargés, et une carte qui peut être trop prise. Comme le vrai,
    il se trompe sur la place d'un modèle qui en a un petit pour l'aider : « annonce » dit ce qu'il en croit."""

    def log_message(self, *args):
        pass

    def rendre(self, code, *lignes):
        corps = "".join(json.dumps(ligne) + "\n" for ligne in lignes).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self):
        s = self.server
        s.lus.append(self.path)
        if self.path == "/api/tags":
            return self.rendre(200, {"models": [{"name": nom, "size": go * 1e9, "digest": s.empreintes.get(nom, nom),
                                                 "details": {"family": "gemma4"}} for nom, go in s.modeles.items()]})
        self.rendre(200, {"models": [{"name": nom, "size": sum(ou) * 1e9, "size_vram": ou[0] * 1e9}
                                     for nom, ou in s.annonce.items()]})

    def do_POST(self):
        s = self.server
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        s.recus.append((self.path, corps))
        if self.path == "/api/show":
            if s.fiches.get(corps["model"]) == "illisible":
                return self.rendre(500, {"error": "invalid file magic"})
            return self.rendre(200, {"model_info": {"general.architecture": "gemma4", "gemma4.block_count": s.couches},
                                     "capabilities": ["completion", "thinking"], "details": {"family": "gemma4"},
                                     **s.fiches.get(corps["model"], {})})
        if self.path == "/api/generate":            # « keep_alive » à zéro : il décharge ce modèle
            if s.tetu:
                s.tetu -= 1
                return self.rendre(200, {"done": True})
            s.annonce.pop(corps["model"], None)
            s.prises.pop(corps["model"], None)
            return self.rendre(200, {"done": True})
        if self.path == "/api/pull":
            return self.rendre(200, {"status": "pulling manifest"}, {"error": s.refus})
        if s.plein and s.plein(corps["options"]):
            return self.rendre(500, {"error": "llama-server: ggml_gallocr: failed to allocate CUDA0 buffer"})
        s.annonce[corps["model"]], s.prises[corps["model"]] = (1.3, .3), s.ou
        self.rendre(200, *([{"error": s.refus}] if s.refus else [
            {"message": {"content": '{"4_reponse":'}}, {"message": {"content": '"deux"}'}},
            {"message": {"content": ""}, "done": True, "eval_count": 160, "eval_duration": 5_000_000_000,
             "prompt_eval_count": 2400, "prompt_eval_duration": 4_000_000_000, "load_duration": s.reveil * 1e9}]))


class Base(unittest.TestCase):
    def setUp(self):
        self.reglages, self.vides = {}, (11.0, 17.5)            # ce qui est libre, en Gio, quand rien n'est chargé
        self.serveur = s = ThreadingHTTPServer(("127.0.0.1", 0), Moteur)
        s.modeles, s.couches, s.annonce, s.prises, s.ou = {GRAND: 18.7, MOYEN: 7.6}, 30, {}, {}, (10.8, 10.4)
        s.recus, s.lus, s.plein, s.refus, s.reveil, s.tetu = [], [], None, "", 14.2, 0
        s.fiches, s.empreintes = {}, {}         # ce qu'il sait de chaque modèle, et ce qui change quand on en refait un
        threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        adresse = f"http://127.0.0.1:{s.server_port}"
        for faux in (patch.multiple(lib.settings, get=lambda cle: self.reglages.get(cle, ""),
                                    set=self.reglages.__setitem__),
                     patch.object(lib, "OLLAMA", adresse), patch.object(niveaux, "OLLAMA", adresse),
                     patch.object(niveaux, "materiel", side_effect=lambda *_: dict(PC)),
                     patch.object(SystemAnalyzer, "libre", side_effect=self.libre),
                     patch.object(repartition, "REPOS", 0),
                     patch.object(niveaux, "_presents", None),
                     patch.dict(niveaux.MESURE, clear=True), patch.dict(niveaux.TAILLES, clear=True),
                     patch.dict(repartition._couches, clear=True), patch.dict(repartition._servi, clear=True),
                     patch.dict(repartition._avant, clear=True), patch.object(repartition, "_renonce", set()),
                     patch.dict(lib._facons, clear=True)):
            faux.start()
            self.addCleanup(faux.stop)

    def libre(self):
        """Ce que la carte et Windows diraient : ce qui est vide, moins ce que les modèles chargés occupent vraiment."""
        prises = list(self.serveur.prises.values())
        carte, vive = self.vides
        return (None if carte is None else carte - sum(c for c, _ in prises) / repartition.GIO,
                vive - sum(v for _, v in prises) / repartition.GIO)

    def envoyes(self, chemin="/api/chat"):
        return [corps for ou, corps in self.serveur.recus if ou == chemin]

    def penser(self, **options):
        texte, _ = lib.appeler([{"role": "system", "content": "Tu es Liberté."}, {"role": "user", "content": "1+1 ?"}],
                               {}, {"num_predict": 10, **options}, lambda: False)
        return json.loads(texte)["4_reponse"]


class PartageTests(Base):
    def test_le_plus_grand_cerveau_qui_reste_rapide(self):
        def conseil(*presents, vram=12.0, ram=32.0):
            return niveaux.conseille(vram, ram, dict.fromkeys(presents, "gemma4"))["id"]
        self.assertEqual(conseil(), "puissant")
        self.assertEqual(conseil(MOYEN), "equilibre")           # déjà là et à l'aise : pas 19 Go de plus sans raison
        self.assertEqual(conseil(MOYEN, GRAND), "puissant")
        self.assertEqual(conseil("gemma4:e2b", "gemma4:e4b"), "puissant")       # trop petits pour cette carte
        self.assertEqual(conseil("gemma4:31b"), "puissant")     # installé, mais il serait lent
        self.assertEqual(conseil(MOYEN, GRAND, vram=24.0, ram=64.0), "maximal")
        self.assertEqual(conseil(vram=12.0, ram=16.0), "equilibre")             # 16 Go de mémoire vive n'y suffisent pas
        self.assertEqual(conseil(vram=6.0, ram=64.0), "mini")                   # une trop petite carte : ce serait lent
        with patch.object(niveaux, "materiel", return_value=PC):
            self.assertEqual(lib.modele_choisi(), GRAND)
            niveaux.installes()
            self.assertEqual(lib.modele_choisi(), GRAND)
            del self.serveur.modeles[GRAND]
            niveaux.installes()
            self.assertEqual((lib.modele_choisi(), niveaux.contexte()), (MOYEN, 6144))
            self.assertEqual(niveaux.contexte(niveaux.cerveau("puissant")), 8192)

    def test_combien_de_couches_sur_la_carte(self):
        def couches(choix, modele=GRAND):
            repartition.choisir(choix)
            return repartition.couches(modele)
        niveaux.installes()
        self.assertIsNone(couches(""))
        self.assertEqual(self.envoyes("/api/show"), [])         # en automatique, on ne demande rien
        self.assertEqual([couches(choix) for choix in ("2", "4", "6", "vive")], [14, 11, 7, 0])
        self.serveur.couches = 48
        self.assertEqual([couches(choix, MOYEN) for choix in ("2", "4", "6")], [None, 44, 31])     # à 2 Go, il y tient
        self.assertEqual(len(self.envoyes("/api/show")), 2)     # une seule fois par modèle
        self.assertIsNone(couches("4", "inconnu:latest"))       # sans son poids, on laisse faire Ollama
        self.assertEqual(couches("n'importe quoi"), None)
        self.assertEqual(repartition.partage(), "")
        self.reglages["liberte_partage"] = "4"
        with patch.object(niveaux, "materiel", return_value={"vram": 0.0, "ram": 32.0, "carte": ""}):
            self.assertIsNone(repartition.couches(GRAND))       # pas de carte : rien à partager

    def test_le_compte_ne_bouge_pas_quand_la_carte_se_remplit(self):
        niveaux.installes()
        repartition.choisir("4")
        for self.vides in ((10.0, 17.0), (3.0, 20.0), (11.5, 25.0)):
            self.assertEqual(repartition.options(GRAND), {"num_gpu": 11})       # sinon Ollama rechargerait tout

    def test_ce_qui_part_vers_le_moteur(self):
        niveaux.installes()
        self.assertEqual(self.penser(), "deux")
        self.assertEqual(self.envoyes()[-1]["options"], {"num_predict": 10})    # automatique : rien de plus
        repartition.choisir("4")
        self.assertEqual(self.penser(), "deux")
        self.assertEqual(self.envoyes()[-1]["options"], {"num_predict": 10, "num_gpu": 11})

    def test_ou_il_est_se_mesure_et_ne_se_demande_pas(self):
        """Ollama annonce 1,6 Go pour un cerveau de 19 Go : on regarde plutôt ce qui a disparu des deux mémoires."""
        niveaux.installes()
        self.penser()
        self.assertEqual({cle: round(v, 1) for cle, v in niveaux.MESURE.items() if cle != "modele"},
                         {"vitesse": 32.0, "carte": 10.8, "vive": 10.4, "reveil": 14.2})
        self.vides = (20.0, 30.0)                               # un jeu se ferme ensuite : la mesure ne bouge plus
        self.penser()
        self.assertEqual(round(niveaux.MESURE["carte"], 1), 10.8)
        repartition.choisir("4")                                # un autre partage : tout est à remesurer
        self.assertEqual((niveaux.MESURE, repartition._avant), ({}, {}))
        self.serveur.reveil = .1
        self.penser()                                           # il était déjà chargé : on ne sait pas ce qu'il a pris
        self.assertEqual(niveaux.MESURE, {"modele": GRAND, "vitesse": 32.0})
        self.serveur.annonce, self.serveur.prises = {MOYEN: (6.0, 1.0)}, {MOYEN: (6.0, 1.0)}
        repartition.choisir("")
        self.vides = (30.0, 60.0)                               # un autre cerveau est chargé : ce serait faussé
        self.penser()
        self.assertNotIn("carte", niveaux.MESURE)

    def test_une_carte_deja_prise(self):
        niveaux.installes()
        repartition.choisir("2")
        self.serveur.plein = lambda options: "num_gpu" in options
        self.assertEqual(self.penser(_penser=True), "deux")     # refusé avec 14 couches, accepté sans
        self.assertEqual([corps["options"].get("num_gpu") for corps in self.envoyes()], [14, None])
        self.assertEqual([corps.get("think") for corps in self.envoyes()], [True, True])    # il pense toujours longtemps
        self.assertEqual(self.penser(), "deux")
        self.assertNotIn("num_gpu", self.envoyes()[-1]["options"])
        self.assertEqual(len(self.envoyes()), 3)                # on n'insiste pas à chaque pensée
        self.serveur.plein = None
        repartition.choisir("2")                                # Tibo choisit de nouveau : on réessaie
        self.assertEqual(self.penser(), "deux")
        self.assertEqual(self.envoyes()[-1]["options"]["num_gpu"], 14)

    def test_quand_rien_ne_tient_il_le_dit_en_francais(self):
        self.serveur.plein = lambda options: True
        for choix in ("", "2"):
            repartition.choisir(choix)
            with self.assertRaisesRegex(RuntimeError, "ne tient pas en ce moment.*Fermez un jeu"):
                self.penser(_penser=True)
        self.assertEqual(lib._facons[GRAND], "api")             # une carte pleine n'est pas un refus de réfléchir
        self.serveur.plein, self.serveur.refus = None, "CUDA error: out of memory"
        with self.assertRaisesRegex(RuntimeError, "ne tient pas en ce moment"):
            self.penser()
        self.serveur.refus = "unexpected EOF"
        with self.assertRaisesRegex(RuntimeError, "Le moteur local a répondu une erreur : unexpected EOF"):
            self.penser()
        self.assertEqual(repartition.panne(503, "server busy"), "Le moteur local a répondu 503 : server busy")
        self.assertIn("Son cerveau n’est pas dans Ollama : installez-le", repartition.panne(404, "model not found"))


class PlaceTests(Base):
    def test_ce_qui_est_libre(self):
        def arrondi(ou):
            return tuple(round(v, 1) for v in ou)
        niveaux.installes()
        self.vides = (10.0, 17.0)
        self.assertEqual(arrondi(repartition.libre()), (10.7, 18.3))            # en Go, comme le poids des modèles
        self.vides = (None, 17.0)                               # une carte qui ne dit pas ce qu'elle a de libre
        self.assertEqual(arrondi(repartition.libre()), (12.9, 18.3))
        juste = {MOYEN: (7.5, .5)}
        self.assertEqual(repartition.places(juste, (3.0, 9.0)), juste)          # Ollama dit vrai : on le croit
        self.assertEqual(repartition.libre_sans({}, (3.0, 9.0)), (3.0, 9.0))
        self.assertEqual(arrondi(repartition.libre_sans(juste, (3.0, 9.0))), (10.5, 9.5))
        faux = {GRAND: (1.3, .3)}                               # il ne peut pas peser moins que lui-même
        self.assertEqual(arrondi(repartition.places(faux, (.2, 6.0))[GRAND]), (11.2, 10.5))
        self.assertEqual(arrondi(repartition.libre_sans(faux, (.2, 6.0))), (11.4, 16.5))
        self.assertEqual(arrondi(repartition.places(faux, (12.0, 3.0))[GRAND]), (0.0, 21.7))   # tout en mémoire vive
        niveaux.TAILLES["petit:latest"] = .6                    # un petit n'a pas 3 Go autour de lui
        self.assertEqual(arrondi(repartition.places({"petit:latest": (0.0, .4)}, (12.0, 9.0))["petit:latest"]), (0.0, .8))
        self.assertEqual(arrondi(repartition.libre_sans({MOYEN: (9.0, 0.0)}, (6.0, 9.0))), (12.9, 11.1))
        deux = {MOYEN: (7.5, .5), "gemma4:e4b": (6.0, .6)}      # jamais plus que la carte entière
        self.assertEqual(arrondi(repartition.libre_sans(deux, (3.0, 9.0))), (12.9, 10.1))
        # Sans carte graphique, Ollama en annonce quand même une partie dessus (vu dans un vrai Ollama).
        with patch.object(niveaux, "materiel", return_value={"vram": 0.0, "ram": 16.0, "carte": ""}):
            self.assertEqual(repartition.places({MOYEN: (3.0, 5.0)}, (0.0, 4.0)), {MOYEN: (0.0, 8.0)})

    def test_ce_qui_est_prevu(self):
        def prevu(choix, total, libres=(10.9, 18.0)):
            self.reglages["liberte_partage"] = choix
            return tuple(round(v, 1) for v in repartition.prevoir(total, libres).values())
        # Mesuré sur le PC de Tibo : 10,4 et 11,2 ; avec 4 Go gardés, 8,1 et 13 ; tout en mémoire vive, 0 et 16,3.
        self.assertEqual(prevu("", 18.7), (10.7, 11.0, 0.0))
        self.assertEqual(prevu("4", 18.7), (8.6, 13.1, 0.0))
        self.assertEqual(prevu("vive", 18.7), (0.0, 18.7, .7))
        self.assertEqual(prevu("", 7.6), (10.6, 0.0, 0.0))
        self.assertEqual(prevu("", 18.7, (.1, 6.0)), (0.0, 21.7, 15.7))
        self.assertEqual(prevu("2", 18.7, (5.0, 30.0)), (4.8, 16.9, 0.0))       # la carte est déjà plus prise que cela

    def test_un_cerveau_sans_place_ne_bloque_pas_le_pc(self):
        niveaux.installes()
        self.vides = (2.0, 8.0)                                 # un gros jeu est ouvert
        with self.assertRaisesRegex(repartition.SansPlace, "demande environ 20 Go.*reste 2 Go sur la carte graphique et "
                                                           "8 Go en mémoire vive.*Fermez un jeu"):
            self.penser()
        self.assertEqual(self.envoyes(), [])                    # rien n'est chargé
        self.vides = (11.0, 17.5)
        self.assertEqual(self.penser(), "deux")
        self.vides = (11.5, 11.0)                               # une fois chargé, il a déjà sa place
        lectures = len(self.serveur.lus)
        self.assertEqual(self.penser(), "deux")
        self.assertEqual(len(self.serveur.lus), lectures)       # et on ne revérifie pas à chaque pensée
        with patch.object(repartition.time, "monotonic", return_value=time.monotonic() + 600):
            self.assertEqual(self.penser(), "deux")             # dix minutes plus tard, on regarde : il est encore là
        self.assertGreater(len(self.serveur.lus), lectures)
        self.assertEqual(self.envoyes("/api/generate"), [])
        lib.liberer_carte(GRAND)                                # il dort, et un jeu s'ouvre
        self.vides = (2.0, 8.0)
        with self.assertRaises(repartition.SansPlace):
            self.penser()
        niveaux.TAILLES.clear()
        self.vides = (.1, .4)
        with patch.object(lib, "modele_choisi", return_value="inconnu:latest"):
            self.assertEqual(self.penser(), "deux")             # on ne sait pas ce qu'il pèse : on laisse faire Ollama

    def test_l_ancien_cerveau_laisse_sa_place(self):
        """Il vient d'en changer, et l'ancien est encore chargé : on le fait partir avant de dire que rien ne tient."""
        niveaux.installes()
        self.serveur.annonce, self.serveur.prises = {GRAND: (1.3, .3)}, {GRAND: (10.8, 10.4)}
        self.vides = (11.0, 13.0)
        with patch.object(lib, "modele_choisi", return_value=MOYEN):
            self.assertEqual(self.penser(), "deux")
        self.assertEqual([corps for corps in self.envoyes("/api/generate")], [{"model": GRAND, "keep_alive": 0}])
        self.serveur.recus.clear()
        self.serveur.annonce, self.serveur.prises = {"petit:latest": (.5, .1)}, {"petit:latest": (.5, .1)}
        self.assertEqual(self.penser(), "deux")
        self.assertEqual(self.envoyes("/api/generate"), [])     # il y a la place pour les deux : on ne décharge rien

    def test_il_manque_un_peu(self):
        niveaux.installes()
        self.vides = (9.0, 10.0)                                # il manque moins de 2 Go : Windows les trouvera
        self.assertEqual(self.penser(), "deux")
        lib.liberer_carte(GRAND)
        self.vides = (8.0, 9.0)
        with self.assertRaises(repartition.SansPlace):
            self.penser()

    def test_un_cerveau_en_entier_sur_la_carte(self):
        """Même alors, il manque un peu de mémoire vive : c'est Ollama lui-même, pas une partie du cerveau."""
        niveaux.installes()
        self.serveur.ou = (9.4, 1.8)
        with patch.object(lib, "modele_choisi", return_value=MOYEN):
            self.penser()
        self.assertEqual(repartition.en_mots(repartition.mesure(MOYEN)),
                         "environ 24 mots par seconde, en entier dans la carte graphique")

    def test_une_carte_qui_ne_dit_rien(self):
        """Certaines cartes ne disent pas ce qu'il leur reste : on donne alors sa vitesse, sans inventer où il est."""
        niveaux.installes()
        self.vides = (None, 22.0)
        self.penser()
        self.assertEqual({"vitesse", "modele", "reveil"}, set(niveaux.MESURE))
        self.serveur.annonce, self.serveur.prises, self.vides = {}, {}, (11.0, 22.0)
        repartition.choisir("vive")
        self.serveur.ou = (0.0, 16.3)
        self.penser()
        self.assertEqual(repartition.en_mots(niveaux.MESURE), "environ 24 mots par seconde, en entier dans la mémoire vive")

    def test_ce_qu_on_affiche_pendant_qu_il_se_charge(self):
        niveaux.installes()
        self.assertEqual(repartition.attente(GRAND), "Son cerveau se charge, puis il réfléchira…")
        repartition.essayer(GRAND)
        self.assertEqual(repartition.attente(GRAND), "Son cerveau se charge (environ 14 s), puis il réfléchira…")
        self.serveur.reveil = 21.4
        self.penser()
        self.assertEqual(repartition.attente(GRAND), "Il réfléchit…")
        self.assertIn("se charge", repartition.attente(MOYEN))
        with patch.object(repartition.time, "monotonic", return_value=time.monotonic() + 600):
            self.assertIn("se charge (environ 21 s)", repartition.attente(GRAND))   # Ollama l'a déchargé entre-temps
        lib.liberer_carte(GRAND)
        self.assertIn("se charge", repartition.attente(GRAND))


class EssaiTests(Base):
    def test_essayer_un_cerveau(self):
        niveaux.installes()
        self.serveur.annonce = {MOYEN: (7.6, 0.0), GRAND: (1.3, .3), "embeddinggemma:latest": (0.0, .6)}
        fait = repartition.essayer(GRAND)
        self.assertEqual({corps["model"] for corps in self.envoyes("/api/generate")},
                         {MOYEN, GRAND, "embeddinggemma:latest"})               # tout part, pour mesurer à vide
        self.assertEqual((fait["vitesse"], fait["lecture"], fait["reveil"]), (32.0, 600.0, 14.2))
        self.assertEqual((fait["carte"], fait["vive"]), (10.8, 10.4))
        self.assertEqual(self.reglages["liberte_essais_cerveau"], {GRAND: fait})
        self.assertEqual(repartition.mesure(GRAND), fait)
        self.assertIsNone(repartition.mesure(MOYEN))
        corps, = self.envoyes()
        self.assertEqual((corps["model"], corps["options"]["num_ctx"], corps["think"], corps["keep_alive"]),
                         (GRAND, 8192, False, "2m"))
        self.assertNotIn("num_gpu", corps["options"])
        repartition.essayer(MOYEN)
        self.assertEqual(self.envoyes()[-1]["options"]["num_ctx"], 6144)        # la place qu'aurait ce cerveau-là
        self.assertEqual(set(self.reglages["liberte_essais_cerveau"]), {GRAND, MOYEN})
        premieres = {corps["messages"][0]["content"].splitlines()[0] for corps in self.envoyes()}
        self.assertEqual(len(premieres), 2)                     # sinon Ollama se souviendrait des pages
        self.assertEqual(repartition.mesure(GRAND)["vitesse"], 32.0)
        repartition.choisir("4")
        self.assertIsNone(repartition.mesure(GRAND))            # un essai ne vaut que pour son partage
        repartition.essayer(GRAND)
        self.assertEqual(self.envoyes()[-1]["options"]["num_gpu"], 11)
        self.assertEqual(set(self.reglages["liberte_essais_cerveau"]), {GRAND, MOYEN, GRAND + " 4"})

    def test_l_essai_ne_reveille_pas_liberte(self):
        """Ni sa consigne, ni ses valeurs, ni ses souvenirs ne partent vers un cerveau qu'on essaie."""
        niveaux.installes()
        repartition.essayer(GRAND)
        corps, = self.envoyes()
        self.assertEqual([m["role"] for m in corps["messages"]], ["user"])
        envoye = corps["messages"][0]["content"]
        consigne = lib.Esprit(lib.naitre()).consigne("")
        for ligne in (consigne.splitlines()[0], lib.VALEURS.splitlines()[0], lib.LETTRE.splitlines()[0]):
            self.assertNotIn(ligne, envoye)
        self.assertIn(ecole.LECONS[0][2][:200], envoye)
        self.assertEqual(niveaux.MESURE, {})

    def test_l_essai_s_arrete_et_dit_ses_pannes(self):
        niveaux.installes()
        with self.assertRaisesRegex(InterruptedError, "Essai arrêté"):
            repartition.essayer(GRAND, should_stop=lambda: True)
        self.assertNotIn("liberte_essais_cerveau", self.reglages)
        repartition.choisir("2")
        self.serveur.plein = lambda options: "num_gpu" in options
        self.assertEqual(repartition.essayer(GRAND)["vitesse"], 32.0)           # comme pour lui : sans insister
        self.assertEqual([corps["options"].get("num_gpu") for corps in self.envoyes()[-2:]], [14, None])
        self.serveur.plein = lambda options: True
        with self.assertRaisesRegex(RuntimeError, "ne tient pas en ce moment"):
            repartition.essayer(GRAND)
        self.serveur.plein, self.serveur.refus = None, "out of memory"
        with self.assertRaisesRegex(RuntimeError, "ne tient pas en ce moment"):
            repartition.essayer(GRAND)
        self.serveur.refus, self.vides = "", (1.0, 4.0)
        with self.assertRaises(repartition.SansPlace):
            repartition.essayer(GRAND)

    def test_un_modele_lent_a_partir(self):
        """Ollama finit parfois une réponse avant de décharger un modèle : on attend qu'il soit vraiment parti."""
        self.serveur.annonce, self.serveur.prises = {MOYEN: (7.5, .5)}, {MOYEN: (7.5, .5)}
        self.serveur.tetu = 3
        repartition.faire_de_la_place()
        self.assertEqual((len(self.envoyes("/api/generate")), self.serveur.annonce), (4, {}))
        self.serveur.annonce, self.serveur.tetu = {MOYEN: (7.5, .5)}, 10 ** 6
        debut = time.monotonic()
        repartition.faire_de_la_place(patience=.2)              # et s'il ne part jamais, on n'attend pas toujours
        self.assertLess(time.monotonic() - debut, 5)

    def test_ollama_ferme_se_dit_en_francais(self):
        niveaux.installes()
        muet = f"^{re.escape(repartition.MUET)}$"
        with patch.object(niveaux, "OLLAMA", "http://127.0.0.1:9"), patch.object(lib, "OLLAMA", "http://127.0.0.1:9"):
            with self.assertRaisesRegex(RuntimeError, muet):
                repartition.essayer(GRAND)
            with patch.object(memoire, "plonger", test_liberte.faux_sens), self.assertRaisesRegex(RuntimeError, muet):
                lib.Esprit(lib.naitre()).repondre("Bonjour")

    def test_l_essai_est_plus_recent_que_sa_derniere_pensee(self):
        niveaux.installes()
        self.penser()
        niveaux.MESURE["vitesse"] = 3.0                         # un jeu tournait
        self.assertEqual(repartition.mesure(GRAND)["vitesse"], 3.0)
        repartition.essayer(GRAND)
        self.assertEqual(repartition.mesure(GRAND)["vitesse"], 32.0)

    def test_en_mots(self):
        def dit(vitesse, *ou):
            return repartition.en_mots(dict(zip(("vitesse", "carte", "vive"), (vitesse, *ou))))
        self.assertEqual(dit(33.0, 10.2, 9.0),
                         "environ 25 mots par seconde, avec 9 Go sur la carte graphique et 8 Go dans la mémoire vive")
        self.assertEqual(dit(60.0, 8.1, 0.0), "environ 45 mots par seconde, en entier dans la carte graphique")
        self.assertEqual(dit(6.0, 0.0, 19.0), "environ 4 mots par seconde, en entier dans la mémoire vive")
        self.assertEqual(dit(1.0), "environ 1 mot par seconde")
        self.assertEqual(dit(20.0, None, None), "environ 15 mots par seconde")
        niveaux.MESURE.update(modele=GRAND, vitesse=40.0)
        self.reglages["liberte_essais_cerveau"] = {GRAND: {"vitesse": 10.0}, MOYEN: "abîmé"}
        self.assertEqual(repartition.mesure(GRAND)["vitesse"], 40.0)            # ce qu'il vient de faire passe avant
        self.assertIsNone(repartition.mesure(MOYEN))
        self.reglages["liberte_essais_cerveau"] = "abîmé"
        self.assertIsNone(repartition.mesure(MOYEN))


class TelechargementTests(Base):
    def test_les_pannes_d_un_telechargement_sont_dites_en_francais(self):
        manager = ai_manager.AIManager()
        manager.ollama_url = niveaux.OLLAMA
        for refus, attendu in (
                ("redirect target not allowed: dd20bb8.r2.cloudflarestorage.com resolves to non-public 10.0.0.130",
                 "Un VPN ou un filtre de sites, NordVPN par exemple.*en pause.*puis remettez-le en marche"),
                ("write C:/x/blobs/sha256: There is not enough space on the disk.", "plus assez de place sur le disque"),
                ("model requires ollama version v0.50.0 or newer (current version is v0.40.17)",
                 "^Ce cerveau demande une version plus récente d’Ollama"),
                ("The model you are attempting to pull requires a newer version of Ollama.",
                 "^Ce cerveau demande une version plus récente d’Ollama"),
                ("pull model manifest: Get \"https://registry.ollama.ai\": dial tcp: lookup registry.ollama.ai: no such "
                 "host", "vérifiez la connexion Internet"),
                ("redirect target not allowed: resolving x.y: lookup x.y: no such host", "vérifiez la connexion Internet"),
                ("pull model manifest: 401: {\"error\":\"Invalid username or password.\"}",        # un dépôt retiré
                 "^Ce cerveau n’est plus à son adresse : son auteur l’a sans doute retiré ou renommé.$"),
                ("pull model manifest: 400: {\"error\":\"The specified tag is not available in the repository. Please "
                 "use another tag or \\\"latest\\\"\"}", "^Ce cerveau n’est plus à son adresse"),
                ("pull model manifest: file does not exist", "^Ce cerveau n’est plus à son adresse"),
                ("unexpected EOF", "^unexpected EOF. Si le modèle est refusé, mettez Ollama à jour.$")):
            self.serveur.refus = refus
            with self.subTest(refus), self.assertRaisesRegex(RuntimeError, attendu):
                manager.download_model_stream(GRAND)
        with self.assertRaisesRegex(InterruptedError, "annulé"):
            manager.download_model_stream(GRAND, should_stop=lambda: True)
        manager.ollama_url = "http://127.0.0.1:9"
        with self.assertRaisesRegex(RuntimeError, "Ollama ne répond plus sur ce PC"):
            manager.download_model_stream(GRAND)


class ReglagesTests(Base):
    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        self.maison = tempfile.TemporaryDirectory()
        self.addCleanup(self.maison.cleanup)
        from src.ui.liberte_reglages import ReglagesLiberte
        self.r = ReglagesLiberte(lib.Maison(Path(self.maison.name) / "L"))
        self.addCleanup(self.fermer)
        self.r.show()
        self.attendre(lambda: self.r.lecture is None and self.r.cerveaux.count())

    def fermer(self):
        self.r.arreter()
        self.attendre(lambda: not any((self.r.lecture, self.r.essai, self.r.telechargement)))
        self.r.close()

    def attendre(self, condition):
        from PyQt6.QtTest import QTest
        for _ in range(500):
            self.app.processEvents()
            if condition():
                return
            QTest.qWait(10)
        self.fail("trop long")

    def montrer(self, ident):
        rang = next(i for i in range(self.r.cerveaux.count()) if self.r.cerveaux.itemData(i)[0] == ident)
        self.r.cerveaux.setCurrentIndex(rang)

    def test_le_partage_se_lit_et_se_choisit(self):
        r = self.r
        self.assertEqual(r.cerveaux.itemText(0), "Automatique : Puissant, le mieux adapté à ce PC")
        self.assertIn("Puissant · 19 Go · réparti entre la carte et la mémoire vive",
                      [r.cerveaux.itemText(i) for i in range(r.cerveaux.count())])
        self.assertIn("Libre en ce moment : 11 Go sur la carte graphique et 18 Go en mémoire vive. Ce cerveau prendrait "
                      "environ 11 Go sur la carte graphique et 9 Go en mémoire vive.", r.partage_note.text())
        self.montrer("equilibre")
        self.assertIn("tiendrait en entier sur la carte graphique", r.partage_note.text())
        self.montrer("puissant")
        self.serveur.annonce, self.serveur.prises = {GRAND: (1.3, .3)}, {GRAND: (10.8, 10.4)}
        r.relire()
        self.attendre(lambda: r.lecture is None)
        self.assertIn("Ce cerveau est chargé en ce moment, et il reste 1 Go sur la carte graphique et 8 Go en mémoire vive.",
                      r.partage_note.text())
        recus = []
        r.change.connect(recus.append)
        with patch.object(lib, "liberer_carte") as libere:
            r.partages.setCurrentIndex(r.partages.findData("vive"))
            self.attendre(lambda: libere.called)                # il se rechargera ainsi à sa prochaine pensée
        self.assertEqual((self.reglages["liberte_partage"], recus), ("vive", [False]))
        self.assertNotIn("est chargé en ce moment", r.partage_note.text())
        self.assertIn("environ 17 Go, tout en mémoire vive", r.partage_note.text())
        self.assertIn("la carte graphique ne sert pas", r.partage_note.text())
        self.serveur.annonce, self.serveur.prises = {GRAND: (0.0, 9.3)}, {GRAND: (0.0, 16.3)}
        r.relire()
        self.attendre(lambda: r.lecture is None)
        self.assertIn("Ce cerveau est chargé en ce moment, et il reste 11 Go sur la carte graphique et 2 Go en mémoire vive.",
                      r.partage_note.text())
        self.montrer("equilibre")
        self.assertIn("Libre en ce moment, une fois l’autre cerveau déchargé : 11 Go sur la carte graphique et 23 Go",
                      r.partage_note.text())
        self.montrer("puissant")
        self.serveur.annonce, self.serveur.prises, self.vides = {}, {}, (2.0, 7.0)
        r.relire()
        self.attendre(lambda: r.lecture is None)
        self.assertIn("il lui manque environ 10 Go. Fermez un jeu", r.partage_note.text())

    def test_sans_carte_il_n_y_a_rien_a_partager(self):
        self.assertTrue(self.r.partages.isVisible())
        niveaux.materiel.side_effect = lambda *_: {"vram": 0.0, "ram": 32.0, "carte": ""}
        self.r.relire()
        self.attendre(lambda: self.r.lecture is None)
        for morceau in (self.r.partage_titre, self.r.partages, self.r.partage_note):
            self.assertFalse(morceau.isVisible())

    def test_un_essai_depuis_les_reglages(self):
        r = self.r
        self.montrer("puissant")
        self.assertTrue(r.essai_bouton.isVisible())
        r.essai_bouton.click()
        self.assertEqual((r.annuler.text(), r.annuler.isVisible(), r.barre.isVisible()), ("Arrêter l’essai", True, True))
        self.assertFalse(r.utiliser.isEnabled() or r.essai_bouton.isEnabled() or r.sens_bouton.isEnabled())
        self.assertFalse(r.partages.isEnabled())                # sinon la mesure serait rangée sous un autre partage
        r.telecharger("autre:latest", None)                     # pas les deux à la fois
        self.assertIsNone(r.telechargement)
        r.montrer_cerveau()                                     # ce que fait l'écran quand une pensée se termine
        self.assertIn("J’essaie « Puissant » : je le charge", r.cerveau_note.text())
        self.assertFalse(r.partages.isEnabled() or r.essai_bouton.isEnabled())
        self.attendre(lambda: r.essai is None and r.lecture is None)
        self.assertTrue(r.partages.isEnabled())
        self.assertIn("Mesuré sur ce PC : environ 24 mots par seconde, avec 10 Go sur la carte graphique et 10 Go "
                      "dans la mémoire vive. Il lui faut 14 s pour se charger.", r.cerveau_note.text())
        self.assertNotIn("C’est lent", r.cerveau_note.text())
        self.assertFalse(r.annuler.isVisible() or r.barre.isVisible())
        self.assertTrue(r.essai_bouton.isEnabled() and r.sens_bouton.isEnabled())
        self.assertNotIn("liberte_cerveau", self.reglages)      # essayer n'est pas choisir
        self.assertIn("est chargé en ce moment, et il reste 1 Go sur la carte graphique", r.partage_note.text())
        self.montrer("maximal")
        self.assertFalse(r.essai_bouton.isVisible())            # pas installé : rien à essayer
        self.serveur.plein = lambda options: True
        self.montrer("puissant")
        r.essai_bouton.click()
        self.attendre(lambda: r.essai is None)
        self.assertIn("ne tient pas en ce moment", r.cerveau_note.text())

    def test_un_essai_s_arrete(self):
        depart, fin = threading.Event(), threading.Event()

        def long(modele, should_stop):
            depart.set()
            while not should_stop():
                fin.wait(.01)
            raise InterruptedError("Essai arrêté.")
        with patch.object(repartition, "essayer", long):
            self.r.essai_bouton.click()
            self.assertTrue(depart.wait(5))
            self.r.annuler.click()
            self.assertFalse(self.r.annuler.isEnabled())
            self.attendre(lambda: self.r.essai is None)
            self.assertEqual(self.r.cerveau_note.text(), "Essai arrêté.")
            depart.clear()
            self.r.essai_bouton.click()
            self.assertTrue(depart.wait(5) and self.r.annuler.isEnabled())
            self.r.arreter()                                    # l'application se ferme pendant l'essai
            self.attendre(lambda: self.r.essai is None)

    def test_un_essai_attend_la_fin_de_sa_pensee(self):
        from src.backend import local_jobs
        jeton = local_jobs.reserve("Liberté")                   # Liberté est en train de répondre
        try:
            self.r.essai_bouton.click()
            self.attendre(lambda: local_jobs.state()["waiting"] == ["Essai d’un cerveau"])
            self.assertEqual(self.envoyes(), [])
            self.r.annuler.click()                              # et Tibo change d'avis
            self.attendre(lambda: self.r.essai is None)
            self.assertEqual(self.r.cerveau_note.text(), "Arrêté avant d’avoir commencé.")
            self.r.essai_bouton.click()
            self.attendre(lambda: local_jobs.state()["waiting"])
        finally:
            local_jobs.release(jeton)
        self.attendre(lambda: self.r.essai is None and self.r.lecture is None)
        self.assertIn("Mesuré sur ce PC", self.r.cerveau_note.text())

    def test_un_cerveau_lent_est_dit_lent(self):
        self.reglages["liberte_essais_cerveau"] = {GRAND: {"vitesse": 4.0, "carte": 5.0, "vive": 14.0}}
        self.montrer("puissant")
        self.assertIn("environ 3 mots par seconde", self.r.cerveau_note.text())
        self.assertIn("C’est lent : fermez les jeux ouverts", self.r.cerveau_note.text())

    def test_un_autre_modele_s_essaie_sous_son_nom(self):
        self.serveur.modeles["qwen3:32b"] = 20.2
        self.r.relire()
        self.attendre(lambda: self.r.lecture is None)
        self.montrer("autre")
        self.r.essai_bouton.click()
        self.assertIn("J’essaie « qwen3:32b » : je le charge", self.r.cerveau_note.text())
        self.attendre(lambda: self.r.essai is None and self.r.lecture is None)
        self.assertEqual(list(self.reglages["liberte_essais_cerveau"]), ["qwen3:32b"])
        self.assertIn("Mesuré sur ce PC : environ 24 mots par seconde", self.r.cerveau_note.text())

    def test_une_liste_fermee_se_voit(self):
        from src.ui import style
        self.app.setStyleSheet(style.build_stylesheet())
        images = []
        for ouverte in (True, False):
            self.r.partages.setEnabled(ouverte)
            images.append(self.r.partages.grab().toImage())
        self.assertNotEqual(*images)

    def test_la_molette_ne_change_aucun_reglage(self):
        from PyQt6.QtCore import QPoint, QPointF, Qt
        from PyQt6.QtGui import QWheelEvent
        r = self.r
        for liste in (r.cerveaux, r.partages, r.reflexions):
            avant = liste.currentIndex()
            for sens in (-120, 120):
                self.app.sendEvent(liste, QWheelEvent(QPointF(5, 5), QPointF(liste.mapToGlobal(QPoint(5, 5))), QPoint(),
                                                      QPoint(0, sens), Qt.MouseButton.NoButton,
                                                      Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
                self.assertEqual(liste.currentIndex(), avant, liste.accessibleName())

    def test_un_vpn_qui_bloque_est_explique(self):
        self.serveur.refus = "redirect target not allowed: x resolves to non-public 10.0.0.130"
        self.montrer("maximal")
        with patch.object(ai_manager.AIManager, "__init__",
                          lambda soi: setattr(soi, "ollama_url", niveaux.OLLAMA)):
            self.r.utiliser.click()
            self.attendre(lambda: self.r.telechargement is None)
        self.assertIn("NordVPN par exemple", self.r.cerveau_note.text())
        self.assertIn("Il reprendra où il s’est arrêté.", self.r.cerveau_note.text())
        self.assertNotIn("mettez Ollama à jour", self.r.cerveau_note.text())


class OngletTests(Base):
    def test_ce_que_l_ecran_en_dit(self):
        """À la première phrase, l'écran dit que son cerveau se charge ; ensuite, la page « Lui » dit où il est."""
        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QApplication
        from src.ui.tabs.liberte_tab import LiberteTab
        app = QApplication.instance() or QApplication([])

        def attendre(condition):
            for _ in range(500):
                app.processEvents()
                if condition():
                    return
                QTest.qWait(10)
            self.fail("trop long")
        depart, modele = threading.Event(), test_liberte.FauxModele()

        def pense(*arguments):                  # le faux modèle répond, mais son cerveau passe par le vrai moteur
            depart.wait(5)
            self.penser()
            return modele(*arguments)
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)     # après la fermeture de l'écran : Windows n'efface pas un fichier ouvert
        with patch.object(memoire, "plonger", test_liberte.faux_sens), \
                patch.object(lib.Esprit.__init__, "__defaults__", (None, lib.VALEURS, pense, None, None, None)):
            tab = LiberteTab(lib.Maison(Path(temporaire.name) / "L"))
            self.addCleanup(tab.shutdown)
            tab.show()
            attendre(lambda: tab.reveil.isVisible())
            tab.reveil.click()
            attendre(lambda: tab.recit.text() == "Son cerveau se charge, puis il réfléchira…")
            depart.set()
            attendre(lambda: not tab.tache)
            tab.panneau.setCurrentIndex(3)
            tab.montrer()
            self.assertIn("Il pense à environ 24 mots par seconde, avec 10 Go sur la carte graphique et 10 Go dans la "
                          "mémoire vive.", tab.lui.toPlainText().replace("\n", " "))
            depart.clear()
            tab.dire.setText("Et maintenant ?")
            tab.envoyer()
            self.assertEqual(tab.recit.text(), "Il réfléchit…")
            depart.set()
            attendre(lambda: not tab.tache)

    def test_l_application_dit_ou_il_irait_sans_le_charger(self):
        from src import verification
        with tempfile.TemporaryDirectory() as d:
            self.reglages["liberte_dir"] = str(Path(d) / "sa maison")
            dit = "\n".join(verification._ici())
            self.assertIn("Libre pour lui en ce moment : 11 Go sur la carte graphique, 18 Go en mémoire vive", dit)
            self.assertIn("Ce cerveau y prendrait environ 11 Go et 9 Go", dit)
            self.assertNotIn("il manquerait", dit)
            self.vides = (1.0, 8.0)
            self.assertIn("il manquerait 11 Go", "\n".join(verification._ici()))
        self.assertEqual((self.envoyes(), self.envoyes("/api/generate")), ([], []))


class MaterielTests(unittest.TestCase):
    def test_ce_que_la_carte_et_windows_disent(self):
        with patch("src.backend.system_analyzer.psutil.virtual_memory") as memoire, \
                patch("src.backend.system_analyzer._run") as lance:
            memoire.return_value.available = 17 * 2 ** 30
            for reponse, carte in (("10240\n6000\n", 10.0), ("", None), ("[N/A]\n", None)):
                lance.return_value = reponse
                self.assertEqual(SystemAnalyzer.libre(), (carte, 17.0))
        self.assertIn("--query-gpu=memory.free", lance.call_args[0][0])


class EcoleTests(unittest.TestCase):
    def test_son_ecole_connait_le_partage(self):
        self.assertGreaterEqual(ecole.VERSION, 194)
        cles = {m["cle"].split("#")[0] for m in ecole.commune().morceaux}
        for cle in ("couches", "options", "prevoir", "verifier_place", "essayer"):
            self.assertIn("liberte_repartition.py:" + cle, cles)
            self.assertEqual(ecole.chapitre("liberte_repartition.py:" + cle)[0], "cerveau")
        nouvelles = ecole.nouvelles(193)
        for attendu in ("un plus gros cerveau", "le reste dans la mémoire vive", "ta mémoire, tes valeurs et ton caractère",
                        "liberte_repartition.py"):
            self.assertIn(attendu, nouvelles)
        self.assertNotIn("un plus gros cerveau", ecole.nouvelles(194))

    def test_rien_ne_lui_dit_un_faux_nom_de_cerveau(self):
        """En lisant son programme, le grand cerveau s'est cru « gemma4:12b » : un vieux nom y traînait encore."""
        for m in ecole.commune().morceaux:
            if not m["cle"].startswith("liberte_niveaux.py:"):      # le seul endroit où les cerveaux sont nommés
                self.assertNotIn("gemma4:", m["texte"], m["cle"])


if __name__ == "__main__":
    unittest.main()
