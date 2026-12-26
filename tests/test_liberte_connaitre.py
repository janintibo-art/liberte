"""Ce que l'application sait de chaque cerveau installé : ce dont il est capable, à quoi il sert, et sa propre consigne
(v197)."""
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import requests

from src.backend import autre_cerveau as autre
from src.backend import liberte as lib
from src.backend import liberte_cerveau as cerveau
from src.backend import liberte_comparer as comparer
from src.backend import liberte_niveaux as niveaux
from test_autre_cerveau import GRAND, celui, lui, moi
from test_liberte_comparer import Comparer

CODE, TIBO, VIDEO, TRIEUR = "cerveau-code:latest", "cerveau-tibo:latest", "hf.co/Kijai/SkyReels:Q5_K_M", "embeddinggemma:latest"
CONSIGNE = "Tu es cerveau-code, un assistant de programmation spécialisé en Python et Godot 4."
FICHES = {CODE: {"capabilities": ["tools", "completion"], "system": CONSIGNE + "\n",
                 "details": {"parent_model": "cerveau-code-Q4_K_M.gguf", "parameter_size": "7.6B"}},
          TIBO: {"capabilities": ["completion", "vision"], "details": {"parent_model": GRAND, "parameter_size": "25.2B"}},
          VIDEO: {"capabilities": None, "details": {"family": "hyvid", "parameter_size": "12.8B"}},
          TRIEUR: {"capabilities": ["embedding"], "details": {"parameter_size": "307.58M"}}}


class SavoirTests(Comparer):
    def setUp(self):
        super().setUp()
        s = self.serveur
        s.modeles = {GRAND: 18.7, CODE: 4.7, TIBO: 18.7, VIDEO: 9.4, TRIEUR: .6}
        s.fiches.update(FICHES)

    def demandes(self):
        return [corps["model"] for corps in self.envoyes("/api/show")]

    def test_une_seule_question_par_modele(self):
        niveaux.installes()
        self.assertEqual((self.demandes(), niveaux.details(CODE)), ([], {}))        # la liste seule n'en demande rien
        presents = niveaux.connaitre()
        self.assertEqual((set(presents), sorted(self.demandes())), (set(self.serveur.modeles), sorted(self.serveur.modeles)))
        self.assertEqual({**niveaux.details("cerveau-code"), "empreinte": ""}, {
            "sait": ("tools", "completion"), "consigne": CONSIGNE, "source": "cerveau-code-Q4_K_M.gguf", "milliards": 7.6,
            "empreinte": ""})
        self.assertAlmostEqual(niveaux.details(TRIEUR)["milliards"], .30758)
        self.assertEqual(niveaux.details("un-inconnu"), {})
        niveaux.connaitre()
        self.assertEqual(len(self.demandes()), 5)
        self.serveur.empreintes[CODE] = "refait"            # réentraîné, puis installé sous le même nom
        self.serveur.fiches[CODE] = {**FICHES[CODE], "system": "Tu es cerveau-code 2."}
        niveaux.connaitre()
        self.assertEqual((self.demandes()[5:], niveaux.details(CODE)["consigne"]), ([CODE], "Tu es cerveau-code 2."))

    def test_un_modele_illisible_n_arrete_pas_les_autres(self):
        self.serveur.fiches[CODE] = "illisible"
        self.assertEqual(set(niveaux.connaitre()), set(self.serveur.modeles))
        self.assertEqual((niveaux.details(CODE), niveaux.details(TIBO)["source"]), ({}, GRAND))
        self.assertIn(CODE, niveaux.autres_cerveaux(niveaux.connaitre()))
        self.assertEqual(self.demandes().count(CODE), 2)            # on le redemande la fois d'après
        self.assertEqual(self.demandes().count(TIBO), 1)

    def test_sans_passer_par_un_relais(self):
        """Un relais réglé dans Windows ne sait rien d'Ollama : on lui parle directement."""
        relais = {"HTTP_PROXY": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "NO_PROXY": "", "no_proxy": ""}
        with patch.dict(os.environ, relais):
            niveaux.connaitre()
        self.assertEqual(niveaux.details(CODE)["consigne"], CONSIGNE)

    def test_ce_qu_on_a_vu_se_relit_sans_rien_demander(self):
        """L'écran s'en sert : sous Windows, demander à un Ollama fermé le figerait deux secondes."""
        with patch.object(niveaux, "installes", side_effect=AssertionError("on dérange Ollama")):
            for vus, attendu in ((None, {}), ({GRAND: "gemma4"}, {GRAND: "gemma4"})):
                with patch.object(niveaux, "_presents", vus):
                    self.assertEqual(niveaux.presents(), attendu)

    def test_liberte_le_sait_aussi_quand_il_choisit(self):
        """Ce que fait chaque cerveau est sous ses yeux, quand on lui parle comme quand il est seul."""
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        esprit = lib.Esprit(maison=dossier.name)
        dit = esprit.choisir("")
        self.assertIn("- cerveau-code : 5 Go, à l’aise sur ce PC. Un modèle que Tibo a installé lui-même. Fait pour écrire du code.\n", dit)
        # Tiré de « Puissant », il en a la vitesse : on ne lui dit pas que chaque réponse prendrait plusieurs minutes.
        self.assertIn("- cerveau-tibo : 19 Go, réparti entre la carte et la mémoire vive. Un modèle que Tibo a installé lui-même. Fait "
                      f"à partir de « {GRAND} ».\n", dit)
        niveaux._sus.clear()
        esprit.e["seul"] = cerveau.MOMENT
        questions = []
        with patch.object(esprit, "_questionner", side_effect=lambda messages, *_, **__: questions.append(messages) or 1 / 0):
            with self.assertRaises(ZeroDivisionError):
                esprit.vivre_seul()
        self.assertIn(f"Fait à partir de « {GRAND} ».", questions[0][-1]["content"])

    def test_ollama_s_arrete_en_route(self):
        niveaux.connaitre()
        self.serveur.empreintes[TIBO] = "refait"
        essais = []

        def coupe(session, nom):
            essais.append(nom)
            raise requests.ConnectionError("fermé")
        with patch.object(niveaux, "_fiche", coupe):
            niveaux._sus.pop(CODE)
            self.assertEqual(set(niveaux.connaitre()), set(self.serveur.modeles))
        self.assertEqual(len(essais), 1)                            # inutile d'insister pour les suivants
        self.assertEqual(niveaux.details(TIBO)["source"], GRAND)    # ce qu'on savait reste su
        with patch.object(niveaux, "installes", return_value=None):
            self.assertIsNone(niveaux.connaitre())

    def test_seuls_ceux_qui_parlent_sont_proposes(self):
        presents = niveaux.connaitre()
        self.assertEqual(niveaux.autres_cerveaux(presents), [CODE, TIBO])
        for liste in (autre.cerveaux(presents), comparer.cerveaux(presents), cerveau.fiches(presents)):
            modeles = {c["modele"] for c in liste}
            self.assertLessEqual({GRAND, CODE, TIBO}, modeles)
            self.assertFalse({VIDEO, TRIEUR} & modeles)

    def test_un_ollama_trop_ancien_pour_le_dire(self):
        for modele in self.serveur.modeles:
            self.serveur.fiches[modele] = {"capabilities": None}
        presents = niveaux.connaitre()
        self.assertEqual(niveaux.autres_cerveaux(presents), [CODE, TIBO, VIDEO])    # on devine d'après le nom

    def test_ce_qu_on_dit_de_chacun(self):
        niveaux.connaitre()
        self.assertEqual(niveaux.en_bref(CODE), " Fait pour écrire du code.")
        self.assertEqual(niveaux.en_bref(TIBO), f" Fait à partir de « {GRAND} ».")
        for nom, dit in (("devstral:24b", "écrire du code"), ("qwen2.5-coder:7b", "écrire du code"),
                         ("qwen3-vl:32b", "regarder des images"), ("llama3.2-vision:11b", "regarder des images"),
                         ("minicpm-v:8b", "regarder des images"), ("medgemma:27b", "la médecine")):
            self.assertEqual(niveaux.en_bref(nom), f" Fait pour {dit}.")
        for nom in ("qwen3:32b", "gemma-decoder:7b", "un-vlan:7b"):
            self.assertEqual(niveaux.en_bref(nom), "")
        with patch.dict(niveaux._sus, {"llama3.2:1b": {"milliards": 1.2}, "llama3.1:8b": {"milliards": 8.0},
                                       "a:latest": {"source": "sha256-811882f6"}, "b:latest": {"source": r"C:\essai\b.gguf"}}):
            self.assertEqual(niveaux.en_bref("llama3.2:1b"), " Petit : il parle, mais raisonne peu.")
            self.assertEqual([niveaux.en_bref(nom) for nom in ("llama3.1:8b", "a", "b")], ["", "", ""])

    def test_les_listes_le_disent(self):
        presents = niveaux.connaitre()
        sienne = celui(CODE, presents)
        self.assertEqual(sienne["nom"], "cerveau-code")
        self.assertEqual(sienne["texte"], "Un modèle que vous avez installé vous-même. Fait pour écrire du code.")
        textes = {f["nom"]: f["texte"] for f in cerveau.fiches(presents)}
        self.assertEqual(textes["cerveau-tibo"], f"Un modèle que Tibo a installé lui-même. Fait à partir de « {GRAND} ».")
        self.assertIn(f"Fait à partir de « {GRAND} ».",
                      next(c["texte"] for c in comparer.cerveaux(presents) if c["modele"] == TIBO))

    def test_il_garde_sa_propre_consigne(self):
        presents = niveaux.connaitre()
        autre.repondre(celui(CODE, presents), [moi("Bonjour"), lui("Salut."), moi("Écris une boucle.")])
        corps = self.envoyes()[-1]
        self.assertEqual([m["role"] for m in corps["messages"]], ["user", "assistant", "user"])     # Ollama y met la sienne
        self.assertEqual(set(corps["options"]), {"num_ctx", "num_predict"})     # ses réglages aussi restent les siens
        autre.repondre(celui(TIBO, presents), [moi("Bonjour")])                 # celui-ci n'en a pas
        self.assertEqual(self.envoyes()[-1]["messages"][0], {"role": "system", "content": autre.SYSTEME})

    def test_une_longue_consigne_prend_sa_place(self):
        messages = [m for i in range(20) for m in (moi(f"question {i} " + "x" * 900), lui(f"réponse {i} " + "y" * 900))]
        messages.append(moi("la dernière"))
        longue = "Tu es un modèle. " * 300
        envoi, oublies = autre.a_envoyer(messages, 6144, longue)
        self.assertEqual((envoi[0]["role"], len(envoi) + oublies), ("user", len(messages)))
        self.assertLessEqual(sum(len(m["content"]) for m in envoi) + len(longue), (6144 - autre.LONGUEUR - 200) * 3)
        self.assertGreater(oublies, autre.a_envoyer(messages, 6144)[1])


if __name__ == "__main__":
    unittest.main()
