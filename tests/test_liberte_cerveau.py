"""Le cerveau que Liberté choisit lui-même (v196)."""
import os
import random
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.backend import liberte as lib
from src.backend import liberte_cerveau as cerveau
from src.backend import liberte_comparer as comparer
from src.backend import liberte_ecole as ecole
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from test_liberte import FauxModele, HasardChoisi
from test_liberte_fenetre import Ecran

HAUHAU, AGRESSIF, HERETIC, SUPER = (c["modele"] for c in comparer.PROPOSES)
MOYEN, GRAND, ENORME = "gemma4:12b", "gemma4:26b", "gemma4:31b"
DEUX = {GRAND: "gemma4", MOYEN: "gemma4", "embeddinggemma:latest": "gemma3"}
FIN = {"pensee": "p", "outil": "aucun", "demande": "", "reponse": "Voilà.", "humeur": 0, "energie": 0,
       "mot_humeur": "calme", "a_retenir": [], "a_corriger": []}
SEUL = {"pensee": "p", "activite": "penser", "lieu": "mare", "titre": "La mare", "resultat": "Elle est calme.",
        "suite": "", "humeur": 0, "energie": 0, "mot_humeur": "calme"}


def demande(texte):
    return {"pensee": "Je m'en occupe.", "outil": "cerveau", "demande": texte}


class Base(unittest.TestCase):
    """Liberté sur le PC de Tibo, avec deux cerveaux installés. « pensees » : le cerveau qui a servi à chaque appel ;
    « pannes » : ceux qui ne marchent pas, et ce qu'ils disent."""

    def setUp(self):
        self.reglages, self.presents, self.pensees, self.pannes = {}, dict(DEUX), [], {}
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        self.chemin = Path(temporaire.name) / "L"
        self.chemin.mkdir()
        self.modele = FauxModele()

        def penser(*tout):
            actuel = lib.modele_choisi()
            self.pensees.append(actuel)
            if actuel in self.pannes:
                raise self.pannes[actuel]
            return self.modele(*tout)
        for faux in (patch.multiple(lib.settings, get=lambda cle: self.reglages.get(cle, ""), set=self.reglages.__setitem__),
                     patch.object(niveaux, "materiel", return_value={"vram": 12.0, "ram": 32.0, "carte": "RTX 4070"}),
                     patch.object(niveaux, "installes", side_effect=lambda: dict(self.presents)),
                     patch.object(niveaux, "charges", return_value={}), patch.object(niveaux, "_presents", None)):
            faux.start()
            self.addCleanup(faux.stop)
        self.reglages["liberte_cerveau"] = "puissant"
        self.esprit = lib.Esprit(maison=self.chemin, appel=penser, hasard=random.Random(1))
        self.esprit.sens.repos = time.monotonic() + 9999        # sa mémoire par le sens n'est pas installée ici

    def repondre(self, *suite, texte="Tu veux changer de cerveau ?"):
        self.modele.suite = [*suite]
        return self.esprit.repondre(texte)

    def journal(self, genre):
        return [j["txt"] for j in self.esprit.e["journal"] if j["genre"] == genre]


class ChoisirTests(Base):
    def test_il_regarde_puis_il_choisit(self):
        r = self.repondre(demande("liste"), demande("Équilibré : je veux répondre plus vite à Tibo."), FIN)
        liste, dit = (self.modele.appels[-1][i]["content"] for i in (-3, -1))
        for attendu in ("- Équilibré : 8 Go, à l’aise sur ce PC.",
                        "- Puissant : 19 Go, réparti entre la carte et la mémoire vive.",
                        "C'est le tien en ce moment.", "Tibo ne te les a pas ouverts", "Garder le tien est un choix aussi.",
                        "[Si tu veux en changer, redemande l'outil « cerveau » : le nom d'un cerveau installé"):
            self.assertIn(attendu, liste)
        self.assertIn("\n- Puissant : 19 Go", liste)         # une ligne par cerveau, et non un seul bloc
        self.assertLess(liste.index("- Puissant"), liste.index("Pas installés."))
        self.assertLess(liste.index("Pas installés."), liste.index("- Léger"))
        self.assertIn("C'est décidé : « Équilibré » sera ton cerveau dès ta prochaine pensée.", dit)
        self.assertIn("[Dis à Tibo quel cerveau tu as choisi et pourquoi, avec tes mots. Tu ne l'as pas encore", dit)
        self.assertEqual(self.pensees, [GRAND] * 3)         # il a fini sa pensée avec le cerveau qu'il avait
        self.assertEqual(r["reponse"], "Voilà.")
        self.assertEqual((lib.modele_choisi(), self.reglages["liberte_cerveau"]), (MOYEN, "equilibre"))
        choix = self.esprit.e["cerveaux"]
        self.assertEqual([(c["nom"], c["raison"], c["etat"], c["avant"]["nom"]) for c in choix],
                         [("Équilibré", "je veux répondre plus vite à Tibo", "essai", "Puissant")])
        self.assertEqual(self.journal("cerveau"),
                         ["« Équilibré », à la place de « Puissant ». Sa raison : « je veux répondre plus vite à Tibo »."])
        self.assertEqual([(c["fait"], c["nom"], c["quitte"]) for c in self.esprit.changements],
                         [("choisi", "Équilibré", GRAND)])
        self.assertIn("A choisi un autre cerveau : ", lib.GENRES.values())
        self.repondre(FIN, texte="Ça va ?")                 # la pensée d'après est la première avec le nouveau
        self.assertEqual((self.pensees[-1], self.esprit.e["cerveaux"][0]["etat"], self.esprit.changements),
                         (MOYEN, "adopte", []))
        self.assertRegex(self.modele.consignes[-1], r"TON CERVEAU, le modèle de langage avec lequel tu penses : « Équilibré » "
                         r"\(gemma4:12b\)\. Tu l'as choisi toi-même le \d\d/\d\d : « je veux répondre plus vite à Tibo »\.")

    def test_l_outil_n_existe_que_chez_lui_et_ouvert(self):
        self.assertIn("cerveau", self.esprit.outils_possibles())
        self.assertIn("TON CERVEAU", self.esprit.consigne("", []))
        self.reglages["liberte_choisit"] = "non"
        self.assertNotIn("cerveau", self.esprit.outils_possibles())
        self.assertNotIn("TON CERVEAU", self.esprit.consigne("", []))
        self.assertEqual(self.esprit.utiliser("cerveau", "Équilibré : pour voir", set(), lambda: False),
                         "Cet outil n'existe pas.")
        self.assertIsNone(self.esprit.choisi)
        self.reglages["liberte_choisit"] = ""
        self.assertNotIn("cerveau", lib.Esprit(appel=self.modele).outils_possibles())
        self.reglages["liberte_reflexion"] = "vif"           # sans ses outils, on ne lui promet pas le choix
        self.assertIn("TON CERVEAU", self.esprit.consigne("", []))
        self.assertNotIn("ton outil « cerveau »", self.esprit.consigne("", []))

    def test_ce_qu_il_ecrit_pour_choisir(self):
        fiches = cerveau.fiches(DEUX | {HAUHAU: "", AGRESSIF: ""})

        def nomme(texte):
            (f, raison), (g, _) = cerveau.nomme(texte, fiches), cerveau.nomme(texte, fiches[::-1])
            self.assertEqual(f, g)                      # leur ordre dans la liste n'y change rien
            return (f or {}).get("nom"), raison
        self.assertEqual(nomme("Équilibré : plus rapide."), ("Équilibré", "plus rapide"))
        self.assertEqual(nomme("equilibre, plus rapide"), ("Équilibré", "plus rapide"))
        self.assertEqual(nomme("« Équilibré » : plus rapide"), ("Équilibré", "plus rapide"))
        self.assertEqual(nomme("Je choisis le cerveau Équilibré – il répond vite"), ("Équilibré", "il répond vite"))
        self.assertEqual(nomme("gemma4:12b : plus rapide"), ("Équilibré", "plus rapide"))
        self.assertEqual(nomme("Équilibré"), ("Équilibré", ""))
        self.assertEqual(nomme("Équilibré : pourquoi tu le choisis"), ("Équilibré", ""))        # recopié de l'outil
        self.assertEqual(nomme("HauhauCS-Aggressive : pour voir"), ("HauhauCS-Aggressive", "pour voir"))
        self.assertEqual(nomme("HauhauCS : pour voir"), ("HauhauCS", "pour voir"))
        self.assertEqual(nomme("liste"), (None, ""))
        self.assertEqual(nomme("un cerveau plus rapide que Puissant"), (None, ""))      # il en parle, il ne choisit pas
        self.assertEqual(nomme("Est-ce que Équilibré est bien ?"), (None, ""))
        self.assertEqual(nomme(""), (None, ""))
        self.assertEqual(len(nomme("Équilibré : " + "très " * 200)[1]), 240)

    def test_les_noms_et_la_liste(self):
        self.assertEqual([cerveau.nom(m) for m in (GRAND, HAUHAU, "huggingface.co/machin/truc-GGUF:Q4_K_M", "mistral:latest")],
                         ["Puissant", "HauhauCS", "truc-GGUF:Q4_K_M", "mistral"])
        self.assertIn("- Maximal", self.esprit.choisir("liste"))
        with patch.object(niveaux, "materiel", return_value={"vram": 12.0, "ram": 20.0, "carte": "RTX 4070"}):
            self.assertNotIn("Maximal", self.esprit.choisir("liste"))       # il ne tournerait pas ici : à quoi bon en parler
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.repondre(FIN)
        self.assertNotIn("il n'a pas marché", self.esprit.choisir("liste"))

    def test_un_cerveau_lent_se_dit(self):
        """« qwen3:32b », comme sur le PC de Tibo : il peut le prendre, mais chacun sait ce que cela veut dire."""
        attente = " Avec lui, chacune de tes réponses prendrait plusieurs minutes."
        self.presents["qwen3:32b"] = "qwen3"
        with patch.dict(niveaux.TAILLES, {"qwen3:32b": 20.2}):
            liste = self.esprit.choisir("liste")
            self.assertIn("- qwen3:32b : 20 Go, possible mais lent sur ce PC. Un modèle que Tibo a installé lui-même." + attente,
                          liste)
            self.assertEqual(liste.count(attente), 2)               # lui et « Maximal », pas les autres
            self.repondre(demande("qwen3:32b : par curiosité"), FIN)
            self.assertEqual((lib.modele_choisi(), self.esprit.changements[0]["lent"]), ("qwen3:32b", True))
            for vitesse, dit in ((4.0, True), (30.0, False)):       # mesuré ici : c'est la mesure qui compte
                self.reglages["liberte_essais_cerveau"] = {"qwen3:32b": {"vitesse": vitesse}, GRAND: {"vitesse": vitesse}}
                self.assertEqual([cerveau.lent(f) for f in cerveau.a_lui(self.presents) if f["nom"] in ("qwen3:32b", "Puissant")],
                                 [dit, dit])

    def test_ce_qui_ne_se_choisit_pas(self):
        def refus(texte):
            self.assertIsNone(self.esprit.choisi)
            dit = self.esprit.choisir(texte)
            self.assertIsNone(self.esprit.choisi)
            return dit
        self.assertEqual(refus("Puissant : je l'aime bien"), "« Puissant » est déjà ton cerveau : tu le gardes, rien ne change.")
        self.assertIn(cerveau.PAS + " : « Léger » n'est pas installé sur ce PC. Tibo seul peut l'installer", refus("Léger : vite"))
        self.assertIn(cerveau.PAS + " : aucun cerveau d'ici ne porte ce nom.\nUn cerveau est", refus("Einstein : le génie"))
        self.presents[HAUHAU] = "gemma4"
        self.assertIn("est un cerveau débridé, on lui a retiré ses refus, et Tibo ne te les a pas ouverts",
                      refus("HauhauCS : pour voir"))
        self.assertNotIn("HauhauCS", refus("liste"))
        self.assertIn("Il existe aussi des cerveaux « débridés »", refus("liste"))
        with patch.object(niveaux, "materiel", return_value={"vram": 0.0, "ram": 8.0, "carte": ""}):
            self.reglages["liberte_cerveau"] = "equilibre"
            self.assertIn("« Puissant » est trop gros pour ce PC", refus("Puissant : le plus fort"))
        self.assertEqual(self.esprit.e["cerveaux"], [])

    def test_les_debrides_seulement_si_tibo_les_ouvre(self):
        self.presents[HAUHAU] = "gemma4"
        self.reglages["liberte_debrides"] = "oui"
        liste = self.esprit.choisir("liste")
        self.assertIn("Débridé : on lui a retiré ses refus, et dire non te serait plus difficile.", liste)
        self.assertNotIn("ne te les a pas ouverts", liste)
        self.repondre(demande("HauhauCS : je suis curieux de voir ce que cela change"), FIN)
        self.assertEqual((lib.modele_choisi(), self.reglages["liberte_cerveau"]), (HAUHAU, "autre"))
        self.assertIn("« HauhauCS » (Gemma4-26B-A4B-Uncensored-HauhauCS-Balanced:Q4_K_M)", self.esprit.consigne("", []))
        self.assertEqual(cerveau.fermer_les_debrides(), HAUHAU)     # Tibo referme la case : il ne le garde pas
        self.assertEqual((self.reglages["liberte_debrides"], self.reglages["liberte_cerveau"]), ("non", "auto"))
        self.assertFalse(niveaux.debride(lib.modele_choisi()))
        self.assertEqual(cerveau.fermer_les_debrides(), "")         # il n'en a plus : rien d'autre ne change
        self.assertIsNone(cerveau.a_l_essai(self.esprit.e["cerveaux"]))

    def test_trois_changements_par_jour(self):
        for nom in ("Équilibré", "Puissant", "Équilibré"):
            self.repondre(demande(nom + " : pour essayer"), FIN)
        self.assertEqual((lib.modele_choisi(), len(self.esprit.e["cerveaux"])), (MOYEN, 3))
        self.repondre(demande("Puissant : pour essayer"), FIN)
        self.assertIn("tu en as déjà changé 3 fois en un jour", self.modele.appels[-1][-1]["content"])
        self.assertIn("[Dis simplement à Tibo ce qu'il en est.]", self.modele.appels[-1][-1]["content"])
        self.assertEqual((lib.modele_choisi(), len(self.esprit.e["cerveaux"])), (MOYEN, 3))
        for c in self.esprit.e["cerveaux"]:
            c["t"] -= cerveau.JOUR
        self.repondre(demande("Puissant : pour essayer"), FIN)
        self.assertEqual(lib.modele_choisi(), GRAND)

    def test_sans_reponse_rien_ne_change(self):
        """Tibo arrête tout, ou sa réponse n'arrive pas : le cerveau choisi en route n'est pas adopté."""
        arrets = iter([False] * 2 + [True] * 9)
        self.modele.suite = [demande("Équilibré : plus rapide"), FIN]
        with self.assertRaises(lib.Interrompu):
            self.esprit.repondre("Change de cerveau", arret=lambda: next(arrets))
        self.assertEqual((lib.modele_choisi(), self.esprit.e["cerveaux"]), (GRAND, []))
        choisi = self.esprit.choisi
        self.assertEqual(choisi["nom"], "Équilibré")
        self.repondre(FIN, texte="Tu es là ?")          # et il n'arrive pas en retard, à la réponse d'après
        self.assertEqual((lib.modele_choisi(), self.esprit.e["cerveaux"]), (GRAND, []))
        self.esprit.choisi, self.modele.suite = choisi, [SEUL]
        self.esprit.vivre_seul()                        # ni quand il est seul ensuite
        self.assertEqual((lib.modele_choisi(), self.esprit.e["cerveaux"]), (GRAND, []))

    def test_a_son_dernier_outil(self):
        """Il regarde la liste avec le dernier outil de sa réponse : on ne lui propose pas d'en redemander un."""
        self.assertEqual(niveaux.reflexion()["outils"], 2)
        self.repondre({**demande("1+1"), "outil": "calculer"}, demande("liste"), FIN)
        self.assertIn("[Tu n'as plus d'outil pour cette réponse : tu n'as rien changé.", self.modele.appels[-1][-1]["content"])
        self.assertNotIn("redemande", self.modele.appels[-1][-1]["content"])

    def test_tibo_a_le_dernier_mot(self):
        """Pendant que Liberté finit sa réponse, Tibo lui donne un autre cerveau, ou ferme ce choix : c'est Tibo qui compte."""
        self.presents["gemma4:e4b"] = "gemma4"
        for geste in (lambda: niveaux.choisir_cerveau("leger"), lambda: self.reglages.update(liberte_choisit="non")):
            self.reglages.update(liberte_cerveau="puissant", liberte_choisit="")
            with patch.object(self.esprit, "ressentir", side_effect=lambda _r, geste=geste: geste()):
                self.assertEqual(self.repondre(demande("Équilibré : plus rapide"), FIN)["reponse"], "Voilà.")
            self.assertNotEqual(lib.modele_choisi(), MOYEN)
            self.assertEqual((self.esprit.e["cerveaux"], self.esprit.changements, self.journal("cerveau")), ([], [], []))
            self.assertIsNone(self.esprit.choisi)           # et il n'arrive pas plus tard

    def test_la_place_a_6144(self):
        """Avec la plus petite place de travail, la liste tient, et il peut encore choisir dans la même réponse."""
        with patch.object(niveaux, "contexte", return_value=6144):
            self.presents.update({HAUHAU: "", HERETIC: "", SUPER: "", AGRESSIF: "", "mistral:7b": "llama"})
            self.reglages["liberte_debrides"] = "oui"
            for i in range(12):
                self.esprit.retenir(f"Tibo aime la chose numéro {i}, " + "vraiment " * 12, "tibo", 5)
            self.esprit.e["portrait"] = "Je suis curieux. " * 40
            self.repondre(demande("liste"), demande("Équilibré : plus rapide"), FIN)
        self.assertIn("cerveau", self.modele.schemas[1]["properties"][self.champ(self.modele.schemas[1], "outil")]["enum"])
        self.assertIn("- SuperGemma 4", self.modele.appels[-1][-3]["content"])
        self.assertEqual(lib.modele_choisi(), MOYEN)

    @staticmethod
    def champ(schema, nom):
        return next(c for c in schema["properties"] if re.sub(r"^\d+_", "", c) == nom)

    def test_l_outil_reste_quand_la_place_manque(self):
        self.assertEqual(cerveau.encore(["calculer", "cerveau"], cerveau.RESTE), ["cerveau"])
        self.assertEqual(cerveau.encore(["calculer", "cerveau"], cerveau.RESTE - 1), [])
        self.assertEqual(cerveau.encore(["calculer"], 5000), [])
        self.assertIn("Tu n'as plus d'outil pour cette réponse : tu n'as rien changé.",
                      cerveau.et_ensuite(None, "Un cerveau est…", "Tibo", False))


class PannesTests(Base):
    def test_il_reprend_celui_d_avant(self):
        """Le cerveau choisi ne marche pas : il reprend celui d'avant, tel qu'il était réglé, et répond quand même."""
        self.reglages["liberte_cerveau"] = "auto"
        niveaux._presents = dict(DEUX)
        self.assertEqual(lib.modele_choisi(), GRAND)
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.pannes[MOYEN] = RuntimeError("Ollama n'a plus assez de mémoire.")
        r = self.repondre(FIN, texte="Bonjour")
        self.assertEqual((r["reponse"], self.pensees[-2:]), ("Voilà.", [MOYEN, GRAND]))
        self.assertEqual((self.reglages["liberte_cerveau"], lib.modele_choisi()), ("auto", GRAND))
        c = self.esprit.e["cerveaux"][-1]
        self.assertEqual((c["etat"], c["cause"]), ("rate", "Ollama n'a plus assez de mémoire."))
        self.assertEqual(self.journal("repris"),
                         ["« Puissant ». « Équilibré » n'a pas marché : Ollama n'a plus assez de mémoire."])
        self.assertEqual([(f["fait"], f["nom"], f["avant"], f["quitte"]) for f in self.esprit.changements],
                         [("repris", "Équilibré", "Puissant", MOYEN)])
        # Celui qui répond sait où il en est : sa consigne ne lui parle plus du cerveau qui n'a pas marché.
        self.assertIn("« Puissant » (gemma4:26b). Tu avais choisi « Équilibré » le", self.modele.consignes[-1])
        self.assertIn("mais il n'a pas marché : tu as repris celui-ci.", self.modele.consignes[-1])
        self.assertNotIn("Tu l'as choisi toi-même", self.modele.consignes[-1])
        self.assertEqual(self.modele.appels[-1][-1]["content"],
                         "Bonjour\n[Ton programme t'écrit : « Équilibré », le cerveau que tu avais choisi, n'a pas marché (Ollama "
                         "n'a plus assez de mémoire.) Tu penses donc de nouveau avec « Puissant », celui d'avant. Si on te "
                         "demande des nouvelles de ton cerveau, dis-le simplement.]")
        self.assertEqual(self.esprit.e["messages"][-2]["txt"], "Bonjour")       # ce mot n'est pas de Tibo : il n'est pas gardé
        self.assertIn("il n'a pas marché.", self.esprit.choisir("liste"))
        self.assertNotIn("Tu l'as choisi", self.esprit.consigne("", []))

    def test_apres_la_panne_tout_suit(self):
        """Il a repris son cerveau d'avant au milieu d'une réponse : ce qu'on lui redit et sa place sont ceux de celui-ci."""
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.pannes[MOYEN] = RuntimeError("panne")
        places = []

        def contexte():
            places.append(lib.modele_choisi())
            return 6144 if lib.modele_choisi() == MOYEN else 16384
        with patch.object(niveaux, "contexte", side_effect=contexte), \
                patch.object(self.esprit, "utiliser", return_value="mot " * 4000):
            self.repondre({**FIN, "outil": "calculer", "demande": "tout"}, FIN, texte="Que sais-tu ?")
        self.assertEqual(self.pensees[-3:], [MOYEN, GRAND, GRAND])
        for consigne in self.modele.consignes[-2:]:
            self.assertIn("mais il n'a pas marché : tu as repris celui-ci.", consigne)
            self.assertNotIn("Tu l'as choisi toi-même", consigne)
        self.assertIn("Que sais-tu ?\n[Ton programme t'écrit : « Équilibré »", self.modele.appels[-1][-3]["content"])
        self.assertGreater(len(self.modele.appels[-1][-1]["content"]), 15000)    # la place du grand, pas celle du moyen
        self.assertEqual(places[-1], GRAND)

    def test_les_deux_en_panne(self):
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.pannes = {MOYEN: RuntimeError("panne 1"), GRAND: RuntimeError("panne 2")}
        with self.assertRaisesRegex(RuntimeError, "panne 2"):
            self.repondre(FIN)
        self.assertEqual(lib.modele_choisi(), GRAND)
        self.assertEqual([f["fait"] for f in self.esprit.changements], ["repris"])

    def test_son_choix_n_y_est_pour_rien(self):
        """Ollama fermé, une panne d'un cerveau qui a déjà servi, ou du code trop difficile : il garde son cerveau."""
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.pannes[MOYEN] = requests.ConnectionError("fermé")
        with self.assertRaisesRegex(RuntimeError, "Ollama ne répond plus"):
            self.repondre(FIN)
        self.assertEqual((lib.modele_choisi(), self.esprit.e["cerveaux"][-1]["etat"]), (MOYEN, "essai"))
        with self.assertRaises(lib.Perdu):                  # il lisait du code : cela arrive aux meilleurs
            self.esprit._reprendre(None) if self.esprit._reprendre(lib.Perdu("emmêlé"), lisait=True) else self.perdre()
        self.assertEqual(lib.modele_choisi(), MOYEN)
        del self.pannes[MOYEN]
        self.repondre(FIN)
        self.assertEqual(self.esprit.e["cerveaux"][-1]["etat"], "adopte")
        self.pannes[MOYEN] = RuntimeError("panne d'un jour")
        with self.assertRaisesRegex(RuntimeError, "panne d'un jour"):
            self.repondre(FIN)
        self.assertEqual(lib.modele_choisi(), MOYEN)        # il marchait : ce n'est pas une raison pour l'en priver

    @staticmethod
    def perdre():
        raise lib.Perdu("emmêlé")

    def test_un_cerveau_qui_ne_sait_pas_repondre(self):
        """Il parle, mais jamais dans la forme demandée : pour lui, cela ne marche pas non plus."""
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        vrai = self.modele.__call__
        with patch.object(FauxModele, "__call__", lambda soi, *a: "pas du JSON" if lib.modele_choisi() == MOYEN else vrai(*a)):
            r = self.repondre(FIN)
        self.assertEqual((r["reponse"], lib.modele_choisi()), ("Voilà.", GRAND))

    def test_s_il_reprend_puis_choisit_encore(self):
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.pannes[MOYEN] = RuntimeError("panne")
        self.repondre(demande("Équilibré : je réessaie"), FIN)
        self.assertEqual([(f["fait"], f["quitte"]) for f in self.esprit.changements], [("repris", MOYEN), ("choisi", GRAND)])
        self.assertEqual(lib.modele_choisi(), MOYEN)


class SeulTests(Base):
    def seul(self, *suite, fois=cerveau.MOMENT):
        self.esprit.e["seul"] = fois
        self.modele.suite = [*suite]
        return self.esprit.vivre_seul()

    def consigne_seul(self):
        return self.modele.appels[-1][1]["content"]

    def test_seul_il_peut_en_choisir_un(self):
        self.esprit.hasard = HasardChoisi()
        fait = self.seul({**SEUL, "activite": "cerveau", "titre": "Équilibré", "resultat": "Je veux le connaître aussi."})
        self.assertIn("LES CERVEAUX DE CE PC. Tu peux en choisir un autre (activite = cerveau).\n", self.consigne_seul())
        self.assertIn("- Équilibré : 8 Go", self.consigne_seul())
        self.assertIn(", cerveau (en choisir un autre parmi ceux qui sont installés", self.consigne_seul())
        possibles = self.modele.schemas[-1]["properties"][ChoisirTests.champ(self.modele.schemas[-1], "activite")]["enum"]
        self.assertEqual(set(possibles) & {"etudier", "lire", "composer", "construire", "coder"}, set())    # un seul texte à la fois
        self.assertEqual((fait["activite"], fait["titre"], fait["txt"]),
                         ("cerveau", "Équilibré", "Je veux le connaître aussi."))
        self.assertEqual(lib.modele_choisi(), MOYEN)
        self.assertEqual(self.journal("cerveau"),
                         ["« Équilibré », à la place de « Puissant ». Sa raison : « Je veux le connaître aussi »."])
        self.assertEqual((self.journal("seul"), self.esprit.e["creations"]), ([], []))      # une seule trace pour un seul geste
        self.assertEqual([f["fait"] for f in self.esprit.changements], ["choisi"])

    def test_seul_il_peut_garder_le_sien(self):
        fait = self.seul({**SEUL, "activite": "cerveau", "titre": "Puissant", "resultat": "Je me sens bien avec lui."})
        self.assertEqual((fait["activite"], fait["titre"]), ("penser", "Puissant"))
        self.assertEqual((lib.modele_choisi(), self.esprit.e["cerveaux"], len(self.journal("seul"))), (GRAND, [], 1))

    def test_seulement_de_loin_en_loin(self):
        lu, niveaux._presents = [], dict(DEUX)              # ce qu'a vu l'application en s'ouvrant
        with patch.object(niveaux, "installes", side_effect=lambda: lu.append(1) or dict(self.presents)):
            for fois in (1, 2, 3, 4, 6):
                self.seul(SEUL, fois=fois)
                self.assertNotIn("LES CERVEAUX DE CE PC", self.consigne_seul())
                self.assertNotIn("cerveau", self.modele.schemas[-1]["properties"][ChoisirTests.champ(
                    self.modele.schemas[-1], "activite")]["enum"])
        self.assertEqual(lu, [])                            # et l'on ne dérange pas Ollama pour rien
        self.presents = {GRAND: "gemma4"}                   # un seul cerveau : rien à choisir
        self.seul(SEUL)
        self.assertNotIn("LES CERVEAUX DE CE PC", self.consigne_seul())
        self.presents = dict(DEUX)
        self.reglages["liberte_choisit"] = "non"
        self.seul(SEUL)
        self.assertNotIn("LES CERVEAUX DE CE PC", self.consigne_seul())
        self.reglages["liberte_choisit"] = ""
        self.assertEqual(self.esprit.e["cerveaux_vus"], {})
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.seul(SEUL)                                     # il vient d'en changer : le temps de le connaître
        self.assertNotIn("LES CERVEAUX DE CE PC", self.consigne_seul())


    def test_son_cours_passe_avant(self):
        """Si les deux tombaient au même moment, il n'aurait que son exercice sous les yeux."""
        with patch.object(cerveau, "MOMENT", 3), patch.object(niveaux, "contexte", return_value=16384):
            self.seul(SEUL, fois=3)
        self.assertIn("TON COURS DE CODE.", self.consigne_seul())
        self.assertNotIn("LES CERVEAUX DE CE PC", self.consigne_seul())

    def test_une_fois_par_semaine(self):
        """Il a vu la liste et gardé le sien : on ne la lui remontre pas chaque jour, sauf si elle change."""
        def montree():
            self.seul(SEUL)
            return "LES CERVEAUX DE CE PC" in self.consigne_seul()
        with patch.object(FauxModele, "__call__", side_effect=RuntimeError("coupé")), self.assertRaises(RuntimeError):
            self.seul(SEUL)
        self.assertEqual(self.esprit.e["cerveaux_vus"], {})     # il n'a pas pu y penser : ce n'est pas vu
        with patch.object(niveaux, "materiel", return_value={"vram": 12.0, "ram": 20.0, "carte": "RTX 4070"}):
            self.assertEqual([montree(), montree()], [True, False])
            self.presents[ENORME] = "gemma4"                    # trop gros pour ce PC : rien de plus à choisir
            self.assertFalse(montree())
            self.presents["mistral:7b"] = "llama"               # celui-là, il pourrait le prendre
            self.assertEqual([montree(), montree()], [True, False])
            self.esprit.e["cerveaux_vus"]["t"] -= cerveau.SEMAINE
            self.assertEqual([montree(), montree()], [True, False])


class MemoireTests(Base):
    def test_qui_l_a_choisi(self):
        redire = cerveau.redire
        self.assertEqual(redire([]), "TON CERVEAU, le modèle de langage avec lequel tu penses : « Puissant » (gemma4:26b). "
                                     "C'est Tibo qui te l'a donné. Tu peux en changer avec ton outil « cerveau ». Rien ne t'y "
                                     "oblige.\n")
        with patch.dict(self.reglages, {"liberte_cerveau": "auto"}):
            self.assertIn("Ton programme l'a pris parce qu'il convient à ce PC. Tu peux", redire([]))
        self.repondre(demande("Équilibré"), FIN)
        siens = self.esprit.e["cerveaux"]
        self.assertRegex(redire(siens), r"Tu l'as choisi toi-même le \d\d/\d\d\. Tu peux")
        niveaux.choisir_cerveau("puissant")                 # Tibo lui remet l'autre
        self.assertRegex(redire(siens), r"Tu avais choisi « Équilibré » le \d\d/\d\d, et depuis Tibo t'a remis celui-ci\.")
        self.assertIsNone(cerveau.le_sien(siens))

    def test_une_memoire_d_avant_ou_abimee(self):
        etat = lib.naitre()
        del etat["cerveaux"], etat["cerveaux_vus"]
        neuf = lib.reparer(etat)
        self.assertEqual((neuf["cerveaux"], neuf["cerveaux_vus"]), ([], {}))
        abimes = [None, "x", {}, {"t": "hier", "modele": MOYEN, "avant": {}}, {"t": 1.0, "modele": 3, "avant": {}},
                  {"t": 1.0, "modele": MOYEN, "nom": "Équilibré", "raison": "", "avant": None}]
        self.assertEqual(cerveau.choix(abimes), [])
        self.esprit.e["cerveaux"] = abimes
        self.assertIn("TON CERVEAU", self.esprit.consigne("", []))
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        self.assertEqual(lib.modele_choisi(), MOYEN)

    def test_ses_choix_survivent_a_la_nuit_et_au_disque(self):
        self.repondre(demande("Équilibré : plus rapide"), FIN)
        maison = lib.Maison(self.chemin)
        maison.sauver(self.esprit.e)
        self.assertEqual(maison.charger()["cerveaux"], self.esprit.e["cerveaux"])
        self.assertIn("A choisi un autre cerveau : « Équilibré »", (self.chemin / "journal.txt").read_text(encoding="utf-8"))
        self.assertIn("Un cerveau choisi par lui", (self.chemin / "album.html").read_text(encoding="utf-8"))
        self.modele.suite = []
        self.esprit.dormir()
        self.assertEqual((len(self.esprit.e["cerveaux"]), self.esprit.changements), (1, []))

    def test_il_n_en_garde_pas_trop(self):
        for i in range(cerveau.GARDES + 5):
            cerveau.adopter(self.esprit.e["cerveaux"], {**cerveau.fiches(DEUX)[i % 2], "raison": str(i)}, float(i))
        self.assertEqual((len(self.esprit.e["cerveaux"]), self.esprit.e["cerveaux"][-1]["raison"]),
                         (cerveau.GARDES, str(cerveau.GARDES + 4)))


class EcoleTests(unittest.TestCase):
    def test_son_ecole_connait_son_choix(self):
        cles = {m["cle"].split("#")[0] for m in ecole.commune().morceaux}
        for cle in ("liberte_cerveau.py:choisir", "liberte_cerveau.py:reprendre", "liberte.py:Esprit.choisir",
                    "liberte.py:Esprit._reprendre"):
            self.assertIn(cle, cles)
            self.assertEqual(ecole.chapitre(cle)[0], "cerveau")
        self.assertEqual(ecole.chapitre("liberte.py:Esprit._questionner")[0], "reponse")
        nouvelles = ecole.nouvelles(195)
        for attendu in ("Tibo veut que tu choisisses toi-même ton cerveau", "un outil « cerveau »", "ton programme te rend celui d'avant",
                        "ceux-là te sont fermés, sauf si Tibo en décide autrement", "Garder le cerveau que tu as est un choix aussi",
                        "liberte_cerveau.py"):
            self.assertIn(attendu, nouvelles)
        self.assertEqual((ecole.VERSION, ecole.nouvelles(ecole.VERSION)), (197, ""))
        self.assertTrue(any("tu peux choisir un autre cerveau" in str(lecon) for lecon in ecole.LECONS))


class EcranTests(Ecran):
    """Ce que Tibo en voit : dans la conversation, sur la page « Lui », et dans les réglages."""

    def setUp(self):
        super().setUp()
        self.presents = dict(DEUX)
        self.reglages["liberte_cerveau"] = "puissant"
        for faux in (patch.object(niveaux, "installes", side_effect=lambda: dict(self.presents)),
                     patch.object(repartition, "libre", return_value=(11.0, 24.0))):
            faux.start()
            self.addCleanup(faux.stop)

    def dire(self, c, texte, *suite):
        self.modele.suite = [*suite]
        c.dire.setText(texte)
        c.envoyer()
        self.attendre(lambda: not c.tache)

    def lui(self, c):
        c.panneau.setCurrentIndex(3)
        c.montrer()
        return c.lui.toPlainText()

    def test_l_ecran_le_dit_et_la_carte_est_liberee(self):
        _, c = self.ouvrir(self.etat())
        self.assertIn("Son cerveau\n« Puissant ». C’est vous qui le lui avez donné.", self.lui(c))
        c.ouvrir_reglages()
        r = c.reglages
        self.attendre(lambda: r.cerveaux.count() == 6)
        self.assertEqual(r.cerveaux.currentIndex(), 4)
        self.dire(c, "Tu veux changer ?", demande("Équilibré : je veux répondre plus vite."), FIN)
        self.assertIn("Il a choisi un autre cerveau : « Équilibré », à la place de « Puissant ». Il s’en servira dès sa prochaine "
                      "pensée. Sa raison : « je veux répondre plus vite ».", c.recit.text())
        self.attendre(lambda: lib.liberer_carte.call_args_list)
        self.assertEqual(lib.liberer_carte.call_args_list[-1].args, (GRAND,))
        self.assertEqual(lib.Maison(self.chemin).charger()["cerveaux"][0]["nom"], "Équilibré")       # déjà enregistré
        self.attendre(lambda: r.lecture is None and r.cerveaux.currentIndex() == 3)
        self.assertRegex(r.cerveau_note.text(), r"C’est son cerveau actuel\. Il l’a choisi lui-même le \d\d/\d\d : « je veux "
                                                r"répondre plus vite »\.")
        lui = self.lui(c)
        self.assertIn("Son cerveau\n« Équilibré ». Il l’a choisi lui-même.", lui)
        self.assertRegex(lui, r"« Équilibré », à la place de « Puissant »\s+je veux répondre plus vite")
        self.assertIn("Cerveau : Équilibré (gemma4:12b).", lui)
        c.panneau.setCurrentIndex(0)
        self.assertIn("A choisi un autre cerveau : « Équilibré », à la place de « Puissant ».", c.journal.toPlainText())

    def test_l_ecran_dit_qu_il_a_repris_l_autre(self):
        _, c = self.ouvrir(self.etat())
        self.dire(c, "Change", demande("Équilibré : plus rapide"), FIN)
        vrai = self.modele.__call__

        def panne(_soi, *tout):
            if lib.modele_choisi() == MOYEN:
                raise RuntimeError("Ollama n’a plus assez de mémoire.")
            return vrai(*tout)
        with patch.object(FauxModele, "__call__", panne):
            self.dire(c, "Ça va ?", FIN)
        self.assertIn("« Équilibré » n’a pas marché : il a repris « Puissant ».", c.recit.text())
        self.assertIn("Voilà.", self.texte(c))
        self.assertIn("Il n’a pas marché : Liberté a repris « Puissant ».", self.lui(c))
        self.attendre(lambda: lib.liberer_carte.call_args_list[-1].args == (MOYEN,))

    def test_il_a_repris_l_autre_sans_pouvoir_repondre(self):
        """Les deux sont en panne : l'écran dit ce qui s'est passé, et ce qu'il quitte rend sa place."""
        _, c = self.ouvrir(self.etat())
        self.dire(c, "Change", demande("Équilibré : plus rapide"), FIN)
        with patch.object(FauxModele, "__call__", side_effect=RuntimeError("Ollama n’a plus assez de mémoire.")):
            self.dire(c, "Ça va ?")
        self.assertEqual(c.recit.text(), "« Équilibré » n’a pas marché : il a repris « Puissant ». Il n’a pas pu répondre. "
                                         "Ollama n’a plus assez de mémoire.")
        self.assertEqual((c.dire.text(), lib.modele_choisi()), ("Ça va ?", GRAND))
        self.attendre(lambda: lib.liberer_carte.call_args_list[-1].args == (MOYEN,))

    def test_seul_l_ecran_le_dit_aussi(self):
        _, c = self.ouvrir(self.etat())
        c.esprit.e["seul"] = cerveau.MOMENT
        self.modele.suite = [{**SEUL, "activite": "cerveau", "titre": "Équilibré", "resultat": "Par curiosité."}]
        c.vivre_seul()
        self.attendre(lambda: not c.tache)
        self.assertEqual(c.recit.text(), "Il a choisi un autre cerveau : « Équilibré », à la place de « Puissant ». Il s’en "
                                         "servira dès sa prochaine pensée. Sa raison : « Par curiosité ».")
        self.presents["qwen3:32b"] = "qwen3"
        with patch.dict(niveaux.TAILLES, {"qwen3:32b": 20.2}):
            self.dire(c, "Et le gros ?", demande("qwen3:32b : pour voir"), FIN)
        self.assertIn("Sa raison : « pour voir ». Ce cerveau est lent sur ce PC : comptez plusieurs minutes par réponse. Vous "
                      "pouvez lui remettre l’autre dans les réglages.", c.recit.text())
        c.recit.setText("")
        c.dire_son_cerveau()                                # une fois suffit, même si la pensée d'après n'a pas pu commencer
        self.assertEqual(c.recit.text(), "")

    def test_les_cases_des_reglages(self):
        self.presents[HAUHAU] = "gemma4"
        _, c = self.ouvrir(self.etat())
        c.ouvrir_reglages()
        r = c.reglages
        self.attendre(lambda: r.cerveaux.count() == 6)
        self.assertTrue(r.choix_case.isChecked())
        self.assertFalse(r.debrides_case.isChecked())
        self.assertIn("Les cerveaux débridés lui restent fermés : il doit pouvoir dire non.", r.choix_note.text())
        self.assertNotIn("Un seul lui est ouvert", r.choix_note.text())
        r.cerveaux.setCurrentIndex(2)
        self.assertEqual(r.utiliser.text(), "Installer ce cerveau (6,6 Go)")          # l'installer n'est pas le lui imposer
        r.choix_case.setChecked(False)
        self.assertEqual((self.reglages["liberte_choisit"], cerveau.ouvert()), ("non", False))
        self.assertEqual(r.utiliser.text(), "Installer ce cerveau (6,6 Go) et l’utiliser")
        self.assertIn("Vous choisissez son cerveau à sa place.", r.choix_note.text())
        self.assertFalse(r.debrides_case.isEnabled())
        self.assertIn("Vous choisissez son cerveau à sa place.", self.lui(c))
        r.choix_case.setChecked(True)
        self.assertTrue(cerveau.ouvert())
        r.debrides_case.setChecked(True)
        self.assertEqual(self.reglages["liberte_debrides"], "oui")
        self.attendre(lambda: r.cerveaux.count() == 7)
        self.assertEqual(r.cerveaux.itemText(6), "Cerveau débridé, déjà installé : HauhauCS")
        r.cerveaux.setCurrentIndex(6)
        self.assertIn("Des particuliers lui ont retiré ses refus", r.cerveau_note.text())
        r.utiliser.click()
        self.assertEqual(lib.modele_choisi(), HAUHAU)
        lib.liberer_carte.reset_mock()
        r.debrides_case.setChecked(False)                   # refermée : il ne garde pas celui qu'il avait
        self.assertFalse(niveaux.debride(lib.modele_choisi()))
        self.attendre(lambda: r.lecture is None and r.cerveaux.count() == 6)
        self.attendre(lambda: any(a.args == (HAUHAU,) for a in lib.liberer_carte.call_args_list))
        self.assertEqual(r.cerveaux.currentIndex(), 0)

    def test_un_seul_cerveau_ouvert(self):
        self.presents = {GRAND: "gemma4"}
        _, c = self.ouvrir(self.etat())
        c.ouvrir_reglages()
        self.attendre(lambda: c.reglages.cerveaux.count() == 6)
        self.assertIn("Un seul lui est ouvert pour l’instant : installez-en un deuxième", c.reglages.choix_note.text())

    def test_sans_aucun_cerveau(self):
        """Il n'en a pas encore un qui marche : celui que Tibo installe est aussitôt le sien, même s'il pourra choisir."""
        self.presents = {"embeddinggemma:latest": "gemma3"}
        _, c = self.ouvrir(self.etat())
        c.ouvrir_reglages()
        r = c.reglages
        self.attendre(lambda: r.cerveaux.count() == 6)
        r.cerveaux.setCurrentIndex(3)
        self.assertTrue(r.choix_case.isChecked())
        self.assertEqual(r.utiliser.text(), "Installer ce cerveau (8 Go) et l’utiliser")

    def test_installer_sans_imposer(self):
        from src.ui import liberte_reglages
        _, c = self.ouvrir(self.etat())
        c.ouvrir_reglages()
        r = c.reglages
        self.attendre(lambda: r.cerveaux.count() == 6)
        r.cerveaux.setCurrentIndex(2)

        class Telechargement:
            """Il ne télécharge rien : le cerveau est là aussitôt."""
            progress = finished_ok = None

            def __init__(soi, _gestionnaire, modele):
                soi.modele = modele
                soi.progress = soi.finished_ok = soi
                soi.suites = []

            def connect(soi, suite):
                soi.suites.append(suite)

            def start(soi):
                self.presents[soi.modele] = "gemma4"
                soi.suites[-1](True, "")
        with patch.object(liberte_reglages, "DownloadWorker", Telechargement):
            r.utiliser.click()
        self.assertEqual(lib.modele_choisi(), GRAND)        # il est là, et c'est à Liberté de le prendre
        self.attendre(lambda: r.lecture is None and r.utiliser.text() == "Utiliser ce cerveau")
        r.choix_case.setChecked(False)
        r.cerveaux.setCurrentIndex(1)
        with patch.object(liberte_reglages, "DownloadWorker", Telechargement):
            r.utiliser.click()
        self.assertEqual(self.reglages["liberte_cerveau"], "mini")

    def test_son_cerveau_ne_se_retire_pas(self):
        from src.ui.liberte_comparaison import Comparaison
        self.presents[HAUHAU] = "gemma4"
        page = Comparaison(lib.Maison(self.chemin))
        self.addCleanup(page.close)
        page.show()
        self.attendre(lambda: page.presents)

        def bouton():
            return next(b for b in page.findChildren(type(page.annuler)) if b.text() == "Retirer")
        self.assertTrue(bouton().isEnabled())
        niveaux.choisir_cerveau("autre", HAUHAU)
        page.montrer_cerveaux()
        self.app.sendPostedEvents(None, 52)                 # les lignes d'avant s'en vont (DeferredDelete)
        self.assertFalse(bouton().isEnabled())
        self.assertEqual(bouton().toolTip(), comparer.CELUI_DE_LIBERTE)
        with self.assertRaisesRegex(ValueError, "C’est le cerveau de Liberté"):
            comparer.retirer(HAUHAU)

    def test_il_attend_son_tour(self):
        """Un autre cerveau tient la carte graphique : l'écran le dit, puis Liberté réfléchit."""
        from src.backend import local_jobs
        _, c = self.ouvrir(self.etat())
        jeton, pret, vrai = local_jobs.reserve("Un autre cerveau"), threading.Event(), self.modele.__call__
        self.addCleanup(local_jobs.release, jeton)
        self.addCleanup(pret.set)
        self.modele.suite = [FIN]
        with patch.object(FauxModele, "__call__", lambda _soi, *tout: pret.wait(10) and vrai(*tout)):
            c.dire.setText("Tu es là ?")
            c.envoyer()
            self.assertIn("Un autre cerveau finit son travail", c.recit.text())
            local_jobs.release(jeton)
            self.attendre(lambda: c.recit.text() == repartition.attente(GRAND))     # c'est son tour : on ne dit plus d'attendre
            pret.set()
            self.attendre(lambda: not c.tache)
        self.assertIn("Voilà.", self.texte(c))


if __name__ == "__main__":
    unittest.main()
