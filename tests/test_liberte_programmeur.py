"""Le programmeur de Liberté : un cerveau qui écrit, sur une page à part, les programmes qu'on lui demande (v197)."""
import html
import json
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.backend import liberte as lib
from src.backend import liberte_comparer as comparer
from src.backend import liberte_cours as cours
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_programmeur as programmeur
from src.backend import liberte_repartition as repartition
from test_liberte import demande_outil, reponse_finale
from test_liberte_comparer import Comparer
from test_liberte_connaitre import CODE, CONSIGNE, FICHES, TIBO
from test_liberte_cours import CoursTests as Cours
from test_liberte_fenetre import Ecran
from test_liberte_repartition import GRAND

BON = "def double(n):\n    return n * 2\n\nprint(double(4))"
FAUX = BON.replace("n * 2", "m * 2")
JOUEUR = "extends CharacterBody2D\n\n@export var speed := 200.0\n\nfunc _physics_process(_delta):\n\tmove_and_slide()"
FENETRE = "import tkinter\nfenetre = tkinter.Tk()\nfenetre.mainloop()"


def en_bloc(source, langage="python"):
    return f"Voici :\n```{langage}\n{source}\n```\nBonne chance !"


class Suite(dict):
    """Ce que chaque modèle répond, une réponse après l'autre ; la dernière se répète."""

    def get(self, modele, defaut=None):
        reste = self[modele]
        return [reste.pop(0) if len(reste) > 1 else reste[0]]


class EcrireTests(Comparer):
    """Ce qui part vers le programmeur, et ce qu'on fait de ce qu'il rend, avec un faux Ollama."""

    def setUp(self):
        super().setUp()
        s = self.serveur
        s.modeles = {GRAND: 18.7, CODE: 4.7, TIBO: 18.7, "qwen2.5-coder:1.5b": 1.0}
        s.fiches.update(FICHES)
        self.reglages["liberte_cerveau"] = "puissant"
        niveaux.installes()

    def ecrire(self, *reponses, demande="Double : une fonction qui double un nombre.", modele=CODE, **suite):
        self.serveur.recus.clear()
        self.serveur.dit = Suite({modele: list(reponses)})
        return programmeur.ecrire(modele, demande, **suite)

    def partis(self):
        return [corps["messages"] for corps in self.envoyes()]

    def test_il_ne_recoit_que_la_demande(self):
        rendu = self.ecrire(en_bloc(BON))
        self.assertEqual(rendu, {"source": BON, "langage": "Python", "pas_essaye": "", "probleme": "", "vu": "8",
                                 "bilan": "il a tourné jusqu'au bout.", "corrections": 0, "coupe": False})
        (messages,), corps = self.partis(), self.envoyes()[-1]
        self.assertEqual([m["role"] for m in messages], ["user"])       # sa propre consigne est dans Ollama : elle y reste
        self.assertTrue(messages[0]["content"].startswith("Double : une fonction qui double un nombre.\n\nÉcris-le en Python, pour un PC sous Windows."))
        self.assertTrue(messages[0]["content"].endswith("Réponds avec un seul bloc de code complet, sans explication."))
        self.assertNotRegex(json.dumps(corps, ensure_ascii=False), "Liberté|Tibo|Claude")
        self.assertEqual((corps["think"], corps["options"]["num_predict"]), (False, programmeur.LONGUEUR))
        self.assertEqual(corps["options"]["temperature"], .2)           # celle de son Modelfile
        self.assertEqual(self.serveur.annonce, {})                      # parti aussitôt : la carte est libre pour Liberté

    def test_celui_qui_n_a_pas_de_consigne_en_recoit_une(self):
        self.ecrire(en_bloc(BON), modele="qwen2.5-coder:1.5b")
        self.assertEqual([(m["role"], m["content"][:36]) for m in self.partis()[0]][0],
                         ("system", "Tu es un assistant de programmation "))
        self.assertEqual(len(self.partis()[0]), 2)

    def test_il_corrige_ses_erreurs(self):
        rendu = self.ecrire(en_bloc(FAUX), en_bloc(BON))
        self.assertEqual((rendu["source"], rendu["corrections"], rendu["vu"]), (BON, 1, "8"))
        avant, apres = self.partis()
        self.assertEqual(apres[:len(avant)], avant)                     # il a sous les yeux la demande et son programme
        self.assertEqual([m["role"] for m in apres[len(avant):]], ["assistant", "user"])
        self.assertIn(FAUX, apres[-2]["content"])
        self.assertIn("NameError: name 'm' is not defined", apres[-1]["content"])
        # Trois fois faux : on s'arrête là, et on garde le dernier avec ce qui n'allait pas.
        rendu = self.ecrire(*(en_bloc(FAUX + f"\n# essai {n}") for n in range(9)))
        self.assertEqual((len(self.partis()), rendu["corrections"], rendu["source"][-7:]), (3, 2, "essai 2"))
        self.assertIn("NameError", rendu["probleme"])
        self.assertEqual(rendu["bilan"], "il s'est arrêté (NameError, ligne 2).")
        # Il redonne le même, ou s'excuse sans rien écrire : le lui redire ne servirait à rien.
        for deuxieme in (en_bloc(FAUX), "Je ne vois pas l'erreur."):
            rendu = self.ecrire(en_bloc(FAUX), deuxieme)
            self.assertEqual((len(self.partis()), rendu["source"], rendu["corrections"]), (2, FAUX, 0))

    def test_ce_que_son_espace_ne_sait_pas_lancer_n_est_pas_lance(self):
        with patch.object(programmeur.essai, "essayer", side_effect=AssertionError("rien ne doit être lancé")):
            rendu = self.ecrire(en_bloc(JOUEUR, "gdscript"), demande="Joueur : un script qui bouge.", dans="Godot")
            self.assertEqual((rendu["source"], rendu["langage"]), (JOUEUR, "Godot"))        # ses tabulations avec
            self.assertEqual(rendu["pas_essaye"], "l'espace d'essai ne connaît que Python, et ce programme est en Godot")
            self.assertIn("Langage : Godot.", self.partis()[0][0]["content"])
            self.assertNotIn("Python", self.partis()[0][0]["content"])
            rendu = self.ecrire(en_bloc(FENETRE), demande="Une fenêtre en Python.")
            self.assertEqual(rendu["pas_essaye"], "ce programme a besoin de « tkinter », que l'espace d'essai n'a pas")
            self.assertEqual((len(self.partis()), rendu["bilan"], rendu["probleme"]), (1, "", ""))      # rien à corriger

    def test_un_programme_a_changer(self):
        rendu = self.ecrire(en_bloc(JOUEUR, "gdscript"), demande="ajoute un saut", source=JOUEUR, dans="Godot")
        self.assertEqual(rendu["langage"], "Godot")
        recu = self.partis()[0][0]["content"]
        self.assertTrue(recu.startswith(f"Voici un programme :\n```\n{JOUEUR}\n```\nCe qu'il faut en faire : ajoute un saut"))

    def test_sa_consigne_est_connue_avant_de_lui_parler(self):
        self.assertEqual(niveaux.details(CODE), {})
        self.ecrire(en_bloc(BON))
        self.assertEqual(niveaux.details(CODE)["consigne"], CONSIGNE)
        self.ecrire(en_bloc(BON))
        self.assertEqual(self.envoyes("/api/show"), [])                 # demandé une seule fois

    def test_quand_il_ne_marche_pas(self):
        self.serveur.pannes[CODE] = "llama runner process has terminated"
        with self.assertRaises(RuntimeError):
            self.ecrire(en_bloc(BON))
        self.serveur.pannes.clear()
        rendu = self.ecrire("Je préfère ne pas écrire ce programme.")
        self.assertEqual((rendu["source"], self.serveur.annonce), ("", {}))
        self.serveur.raison = "length"
        self.assertTrue(self.ecrire(en_bloc(BON))["coupe"])
        # Il s'arrête pendant une correction : ce qu'il avait écrit n'est pas perdu.
        vrai, appels = comparer.parler, []

        def parler(*tout):
            appels.append(1)
            if len(appels) > 1:
                raise RuntimeError("Ollama s'est arrêté.")
            return vrai(*tout)
        with patch.object(comparer, "parler", parler):
            rendu = self.ecrire(en_bloc(FAUX))
        self.assertEqual((len(appels), rendu["source"], rendu["corrections"]), (2, FAUX, 0))

    def test_tibo_arrete_tout(self):
        with self.assertRaises(InterruptedError):
            self.ecrire(en_bloc(BON), arret=lambda: True)
        self.assertEqual(self.serveur.annonce, {})
        # Il clique pendant que le programme tourne : on ne redemande rien, et ce qui est écrit reste.
        clics, vrai = [], programmeur.essai.essayer
        with patch.object(programmeur.essai, "essayer", lambda source, arret: (clics.append(1), vrai(source))[1]):
            rendu = self.ecrire(en_bloc(FAUX), arret=lambda: bool(clics))
        self.assertEqual((len(self.partis()), rendu["source"]), (1, FAUX))

    def test_le_cerveau_de_liberte_ne_bouge_pas(self):
        """Quand c'est lui qui écrit, il garde sa place : ni déchargé, ni rechargé avec une autre place de travail."""
        with patch.object(repartition, "faire_de_la_place") as place:
            self.serveur.annonce = {GRAND: (1.3, .3)}
            rendu = self.ecrire(en_bloc(BON), modele=GRAND)
        self.assertEqual((rendu["source"], place.called), (BON, False))
        self.assertEqual(self.envoyes()[-1]["options"]["num_ctx"], niveaux.contexte())
        self.assertEqual([m["role"] for m in self.partis()[0]], ["system", "user"])

    def test_qui_il_est(self):
        self.serveur.modeles = {"a-coder:7b": 4.0, **self.serveur.modeles}
        presents = niveaux.installes()
        self.assertEqual(programmeur.possibles(presents), [GRAND, CODE, "a-coder:7b", "qwen2.5-coder:1.5b"])
        self.assertEqual((programmeur.celui(), programmeur.lui_meme(GRAND)), (GRAND, True))
        for nom, dit in ((CODE, True), ("a-coder:7b", False)):          # celui que Tibo a choisi
            self.reglages[programmeur.REGLAGE] = nom
            self.assertEqual((programmeur.celui(), "que Tibo a entraîné lui-même" in programmeur.description()), (nom, dit))
        self.reglages[programmeur.REGLAGE] = "un-coder-effacé:7b"
        self.assertEqual(programmeur.celui(), GRAND)
        # Liberté a pris un autre cerveau : c'est toujours « Puissant » qui écrit. S'il n'est pas sur ce PC, c'est Liberté.
        self.reglages["liberte_cerveau"] = "leger"
        self.assertEqual((programmeur.celui(), programmeur.lui_meme(GRAND)), (GRAND, False))
        self.assertIn("faire écrire un programme par « Puissant », un autre cerveau de ce PC. Sers-t'en", programmeur.description())
        self.serveur.modeles.pop(GRAND)
        self.assertEqual(programmeur.possibles(niveaux.installes())[:2], [niveaux.cerveau("leger")["modele"], CODE])
        self.reglages.update(liberte_cerveau="autre", liberte_model=CODE)
        self.assertEqual(programmeur.possibles(niveaux.presents()), [CODE, "a-coder:7b", "qwen2.5-coder:1.5b"])     # une seule fois
        self.serveur.modeles["un-coder-abliterated:7b"] = 4.0
        self.assertNotIn("un-coder-abliterated:7b", programmeur.possibles(niveaux.installes()))
        self.reglages["liberte_debrides"] = "oui"
        self.assertIn("un-coder-abliterated:7b", programmeur.possibles(niveaux.installes()))


class LireTests(unittest.TestCase):
    """Ce qu'on comprend d'une demande, et d'un programme, sans rien lancer."""

    def test_le_langage(self):
        for demande, avant, attendu in (
                ("Un programme qui compte", "", "Python"), ("Un script Godot 4 pour une plateforme", "", "Godot"),
                ("un script GDScript", "", "Godot"), ("Une page web avec un bouton", "", "HTML"), ("en C# pour Unity", "", "C#"),
                ("en C++", "", "C++"), ("une appli Kotlin", "", "Kotlin"), ("du JavaScript", "", "JavaScript"), ("en Java", "", "Java"),
                ("un script Python qui écrit du HTML", "", "Python"), ("un script Python pour Blender", "", "Python pour Blender"),
                ("ajoute un saut", "Godot", "Godot"), ("traduis-le en Kotlin", "Godot", "Kotlin"), ("réécris-le en python", "Godot", "Python"),
                ("la javanaise", "", "Python"), ("change la rustine", "", "Python"),
                ("Un jeu où le roi salua son peuple", "", "Python")):
            self.assertEqual(programmeur.langage(demande, avant), attendu, demande)

    def test_le_titre(self):
        for demande, titre in (("Nombres premiers : de 2 à 30", "Nombres premiers"), ("Titre : Le saut : ajoute un saut", "Le saut"),
                               ("Joueur 2D (Godot 4) : un personnage qui saute", "Joueur 2D (Godot 4)"),
                               ("Script de renommage : un script Python qui renomme", "Script de renommage")):
            self.assertEqual(programmeur.titre(demande)[::2], (titre, True))
        self.assertEqual(programmeur.titre("Le saut : ajoute un\nsaut")[1], "ajoute un\nsaut")
        # Sans titre : ses premiers mots, sans « un script Python qui ».
        deux = "Un programme en deux temps :\nd'abord il trie, ensuite il affiche"
        self.assertEqual(programmeur.titre(deux)[1:], (deux.replace(" :\n", " : "), False))
        for demande, titre in (("Écris un programme qui affiche les nombres premiers", "Affiche les nombres premiers"),
                               ("un script Python qui parcourt un dossier, lit chaque image, et la renomme",
                                "Parcourt un dossier, lit chaque image"),
                               ("Un programme qui dit bonjour à tout le monde : en Python", "Dit bonjour à tout le monde"),
                               ("un petit script Godot 4 pour une porte", "Une porte"), ("Une fonction d'addition", "Addition"),
                               ("un programme", "Un programme"), ("codez-moi une horloge", "Codez-moi une horloge"), ("", "")):
            self.assertEqual(programmeur.titre(demande)[::2], (titre, False))

    def test_ce_qui_ne_se_lance_pas_ici(self):
        self.assertEqual(programmeur.pas_ici(BON, "Python"), "")
        self.assertEqual(programmeur.pas_ici("import math, random\nfrom typing import List\nprint(math.pi)", "Python"), "")
        self.assertEqual(programmeur.pas_ici("def f(:", "Python"), "")          # mal écrit : l'essai le dira
        for source, besoin in (("import os.path\nimport shutil", "« os », « shutil »"), ("from PyQt6.QtGui import QFont", "« PyQt6 »"),
                               ("age = input('Ton âge ?')", "« input »"), ("print(open('a.txt').read())", "« open »")):
            self.assertEqual(programmeur.pas_ici(source, "Python"), f"ce programme a besoin de {besoin}, que l'espace d'essai n'a pas")
        self.assertIn("trop long", programmeur.pas_ici("a = 1\n" * 1000, "Python"))
        self.assertIn("est en Kotlin", programmeur.pas_ici("fun main() {}", "Kotlin"))

    def test_le_programme_d_une_reponse(self):
        seul = cours.programme_seul
        self.assertEqual(seul(en_bloc(BON)), BON)
        self.assertEqual(seul(BON), BON)                                        # sans barrières, mais rien que du code
        self.assertEqual([seul(texte) for texte in ("Voilà", "Je ne peux pas.", "", "```\n\n```")], [""] * 4)
        self.assertEqual(seul(en_bloc(BON) + "\nIl affiche :\n```\n8 : le double\n```"), BON)       # pas ce qu'il affiche
        self.assertEqual(seul(en_bloc(JOUEUR, "gdscript"), "Godot"), JOUEUR)
        self.assertEqual(seul(JOUEUR, "Godot"), "")
        self.assertEqual(seul("```html\r\n<p>a</p>\r\n```\n```css\np {}\n```", "HTML"), "<p>a</p>\n\np {}")
        self.assertEqual(seul("```kotlin\nval a = 1\u0000\n```", "Kotlin"), "val a = 1")

    def test_un_programme_recu_dans_un_message(self):
        kotlin = 'fun main() {\n    val noms = listOf("a", "b")\n    println(noms)\n}'
        page = "<!DOCTYPE html>\n<html>\n<body>\n<p>Bonjour</p>\n</body>\n</html>"
        for message, source, langage in (
                (f"Mon script ne marche pas, corrige-le.\n{JOUEUR}\nMerci (vraiment)", JOUEUR, "Godot"),
                (f"Regarde :\n```gdscript\n{JOUEUR}\n```\nIl tombe.", JOUEUR, "Godot"), (f"Traduis :\n{kotlin}", kotlin, "Kotlin"),
                (f"{page}\nmets le fond en bleu", page, "HTML"), (f"voici\n{BON}", BON, "Python"),
                ("const a = 3;\nlet b = 4;\nconsole.log(a + b);", "const a = 3;\nlet b = 4;\nconsole.log(a + b);", "JavaScript")):
            self.assertEqual(cours.programme_recu(message), (source, langage), message)
        for message in ("Bonjour.\nJ'ai passé une bonne journée (vraiment).\nEt toi ?\nTu as fait quoi ?", "x = 3\ny = 4", "", None,
                        "Pour ce soir :\n- du pain\n- du lait\n- des œufs", "```\na = 1\n```",
                        "x = 3 me paraît faux.\nJe crois que c'est plutôt 4.\nTu en penses quoi ?\ny = 5"):
            self.assertEqual(cours.programme_recu(message), ("", ""), message)


class LiberteTests(Cours):
    """Liberté demande un programme : ce qu'il en sait, ce qu'il en garde, et ce que Tibo en voit."""

    def setUp(self):
        super().setUp()
        self.reglages["liberte_cerveau"] = "puissant"
        self.recus, self.reponses = [], [en_bloc(BON)]
        for faux in (patch.object(niveaux, "_presents", {GRAND: "gemma4", CODE: "qwen2"}),
                     patch.object(niveaux, "_sus", {CODE: {"sait": ("completion",), "consigne": CONSIGNE}, GRAND: {"sait": ("completion",)}}),
                     patch.object(repartition, "faire_de_la_place"), patch.object(comparer, "parler", self.parle)):
            faux.start()
            self.addCleanup(faux.stop)

    def parle(self, modele, messages, reglages, recevoir=None, arret=lambda: False, garde=""):
        self.recus.append((modele, messages[-1]["content"]))
        dit = self.reponses.pop(0) if len(self.reponses) > 1 else self.reponses[0]
        if isinstance(dit, Exception):
            raise dit
        return {"texte": dit, "coupee": False}

    def demander(self, texte="Fais-moi un programme qui double un nombre.", demande="Double : une fonction qui double un nombre.", *suite):
        return self.parler(texte, *(suite or (demande_outil("programmeur", demande), reponse_finale("C'est fait."))))

    def test_du_debut_a_la_fin(self):
        vues, self.reponses, self.reglages[programmeur.REGLAGE] = [], [en_bloc(FAUX), en_bloc(BON)], CODE
        self.modele.suite = [demande_outil("programmeur", "Double : une fonction qui double un nombre."), reponse_finale("C'est fait.")]
        r = self.esprit.repondre("Fais-moi un programme qui double un nombre.", suivi=vues.append)
        # ce qu'il en sait avant : le mode d'emploi en entier, et sa consigne
        self.assertIn("programmeur", self.outils_proposes(0))
        self.assertIn("- programmeur : " + programmeur.description() + "\n", self.modele.consignes[0])
        self.assertIn("faire écrire un programme par « cerveau-code », un autre cerveau de ce PC, que Tibo a entraîné lui-même à "
                      "écrire du code. Sers-t'en", self.modele.consignes[0])
        self.assertIn("tu as un programmeur : « cerveau-code »", self.modele.consignes[0])
        self.assertIn("tu dis toujours que c'est lui qui a écrit.", self.modele.consignes[0])
        # ce qu'il reçoit ensuite : l'essai d'abord, puis le programme, puis ce qu'on attend de lui
        recu = self.recu(1)
        self.assertIn("« cerveau-code » a écrit « Double », en Python. Lancé dans ton espace d'essai, il tourne jusqu'au bout "
                      "après 1 correction et affiche :\n8\nLE PROGRAMME :\n" + BON, recu)
        self.assertIn("Tibo le verra en entier sous ta réponse : ne le recopie pas.", recu)
        self.assertIn("que « cerveau-code » l'a écrit, et ce que l'essai a donné", recu)
        self.assertEqual(vues[:2], [lib.VERBES["programmeur"], programmeur.RETOUR])
        # ce qui en reste : le fichier, le journal, ce que l'écran en dit, et le programme sous sa réponse
        (fiche,) = self.programmes.liste()
        texte = fiche["chemin"].read_text(encoding="utf-8")
        self.assertRegex(texte, r"^# « Double », un programme écrit par « cerveau-code », à la demande de Liberté, le \d\d/\d\d/\d{4}\.\n"
                                r"# À l'essai, dans son espace d'essai : il a tourné jusqu'au bout\.\n")
        self.assertEqual((self.programmes.relire(fiche), self.programmes.langage(fiche)), (BON, "Python"))
        self.assertIn("« Double », écrit par « cerveau-code » à sa demande : il a tourné jusqu'au bout.",
                      [j["txt"] for j in self.esprit.e["journal"] if j["genre"] == "programme"])
        self.assertEqual(r["rangement"], [{"fait": "coder", "nom": "Double", "reussi": True, "exercice": "", "auteur": "cerveau-code",
                                           "pas_essaye": ""}])
        self.assertEqual(self.esprit.e["messages"][-1]["code"], {
            "titre": "Double", "langage": "Python", "auteur": "cerveau-code", "source": BON, "vu": "8",
            "bilan": "il a tourné jusqu'au bout.", "pas_essaye": "", "coupe": False})
        self.assertEqual(self.etat["reussis"], {})                      # ce n'est pas lui qui a cherché

    def test_il_change_un_programme_deja_garde(self):
        self.reponses, self.reglages[programmeur.REGLAGE] = [en_bloc(JOUEUR, "gdscript")], CODE
        self.demander("Fais-moi un joueur dans Godot.", "Joueur : un script Godot 4 qui bouge.")
        recu = self.recu(1)
        self.assertIn("en Godot. Personne ne l'a essayé : l'espace d'essai ne connaît que Python, et ce programme est en Godot.", recu)
        self.assertIn("Dis à Tibo ce qu'il fait, que « cerveau-code » l'a écrit, et que personne ne l'a essayé.]", recu)
        # S'il voit que ce n'est pas le bon, il peut le faire refaire, tant qu'il lui reste de quoi demander un outil.
        self.assertIn("fait-il bien ce que Tibo demandait ? S'il fait autre chose, ou si tu y vois une erreur, redemande cet outil", recu)
        self.assertRegex(programmeur.et_ensuite(self.esprit.code, "Tibo", False),
                         r"demandait \? Si tu y vois une erreur, dis-la\. Tibo le verra")
        self.assertEqual(self.esprit.faits[-1]["reussi"], False)
        j = self.esprit.e["journal"][-1]        # son journal ne dit pas « a essayé » d'un programme que personne n'a lancé
        self.assertTrue((lib.GENRES[j["genre"]] + j["txt"]).startswith("A préparé un programme : « Joueur », écrit par « cerveau-code » "
                                                                       "à sa demande : pas essayé, l'espace"), j)
        self.demander("Ajoute-lui un saut.", "Joueur : ajoute un saut avec la barre d'espace.")
        avant = [m["content"] for m in self.modele.appels[-1] if m["role"] == "assistant"][0]
        self.assertTrue(avant.endswith("\n[Sous cette réponse, le programme « Joueur », en Godot.]"), avant)
        self.assertIn(programmeur.EN_ENTIER, self.modele.consignes[-2])     # « ajoute-lui un saut » : on parle encore de code
        self.assertTrue(self.recus[-1][1].startswith(       # le programme seul, sans les deux lignes de son en-tête
            f"Voici un programme :\n```\n{JOUEUR}\n```\nCe qu'il faut en faire : ajoute un saut avec la barre d'espace.\n\n"
            "Langage : Godot."), self.recus[-1][1])
        self.assertEqual([p["titre"] for p in self.programmes.liste()], ["Joueur"])         # la même place, en mieux

    def test_il_change_le_dernier_sans_en_redonner_le_titre(self):
        """Vu avec le vrai « Puissant » : « modifier le programme précédent », sous un autre titre. Celui qui écrit doit
        l'avoir sous les yeux, et c'est à lui de voir si la demande en parle."""
        rapide = JOUEUR.replace("200.0", "350.0")
        self.reponses = [en_bloc(JOUEUR, "gdscript"), en_bloc(rapide, "gdscript")]
        self.demander("Fais-moi un joueur dans Godot.", "Joueur : un script Godot 4 qui bouge.")
        demande = "Joueur qui saute : modifier le programme précédent pour qu'il saute."
        self.demander("Ajoute-lui un saut.", demande)
        self.assertEqual(self.recus[-1][1], (
            "Voici le programme d'avant. Il ne sert que si la demande plus bas en parle ; sinon, oublie-le.\n"
            f"```\n{JOUEUR}\n```\n\nLa demande : {demande}\n\n"
            "Langage : Godot. Réponds avec un seul bloc de code complet, sans explication."))
        self.assertEqual({p["titre"] for p in self.programmes.liste()}, {"Joueur", "Joueur qui saute"})     # l'ancien reste
        self.demander("Encore plus haut.", "Grand saut : qu'il saute encore plus haut.")
        self.assertIn(f"```\n{rapide}\n```", self.recus[-1][1])        # le tout dernier, pas celui d'avant
        # Vu aussi : l'ancien était donné avec une demande qui n'en parlait pas, et c'est lui qui a été refait.
        self.reponses = [en_bloc(BON)]
        self.demander("Il me faudrait un petit programme qui compte les mots.", "Compteur : un programme Python qui compte les mots.")
        self.assertTrue(self.recus[-1][1].startswith("Compteur : un programme Python qui compte les mots.\n\nÉcris-le en Python, pour un PC sous Windows."))
        for message, demande in (("Maintenant, un jeu à deux.", "Compteur à deux : un jeu où l'on compte chacun son tour."),
                                 ("Fais-en une page web.", "Belle page : la même chose, en Python quand même."),
                                 ("Ajoute une fonction qui compte les lettres.", "Lettres : ajouter une fonction."),
                                 ("Et sans les petits mots ?", "Mots longs : ne pas compter les petits.")):
            self.demander(message, demande)
            self.assertTrue(self.recus[-1][1].startswith(f"Voici le programme d'avant. Il ne sert que si la demande plus bas en "
                                                         f"parle ; sinon, oublie-le.\n```\n{BON}\n```"), message)
        for merci in ("Merci !", "Bonne nuit."):                        # deux réponses plus loin, il n'est plus question de lui
            self.parler(merci, reponse_finale("À demain."))
        self.demander("Fais-moi un carré d'étoiles.", "Carré : un carré d'étoiles.")
        self.assertTrue(self.recus[-1][1].startswith("Carré : un carré d'étoiles.\n\nÉcris-le en Python, pour un PC sous Windows."), self.recus[-1][1])

    def test_sans_titre_il_ne_remplace_rien(self):
        """Vu avec le vrai « Puissant » : une demande sans titre. Deux programmes qui commencent par les mêmes mots ne sont
        pas le même."""
        debut = "un programme Python qui compte les mots et affiche le total "
        self.reponses = [en_bloc(BON), en_bloc(BON.replace("* 2", "* 3"))]
        for fin in ("dans l'ordre", "trois fois"):
            self.demander("Il me faudrait un programme qui compte les mots.", debut + fin)
            self.assertIn(f"{debut}{fin}\n\nÉcris-le", self.recus[-1][1])
        self.assertFalse(self.recus[-1][1].startswith("Voici un programme :"))
        titre = "Compte les mots et affiche le total"
        self.assertEqual({p["titre"]: self.programmes.relire(p) == BON for p in self.programmes.liste()},
                         {titre: True, titre + " 2": False})
        self.demander("Change le premier.", titre + " : compter aussi les lettres.")        # son titre suffit pour le retrouver
        self.assertTrue(self.recus[-1][1].startswith(f"Voici un programme :\n```\n{BON}\n```"))
        self.assertEqual(len(self.programmes.liste()), 2)

    def test_un_programme_dans_le_message_part_avec_la_demande(self):
        self.reponses = [en_bloc(JOUEUR, "gdscript")]
        self.demander(f"Mon joueur ne bouge pas, tu peux corriger ?\n{JOUEUR}", "Joueur : le faire bouger.")
        self.assertTrue(self.recus[-1][1].startswith(f"Voici un programme :\n```\n{JOUEUR}\n```\nCe qu'il faut en faire : le faire bouger."))
        self.assertIn("Langage : Godot.", self.recus[-1][1])
        # Le même titre qu'un programme déjà gardé : c'est celui du message qui compte.
        autre = JOUEUR.replace("200.0", "350.0")
        self.demander(f"Et celui-là ?\n{autre}", "Joueur : le faire bouger.")
        self.assertIn(autre, self.recus[-1][1])

    def test_quand_il_n_ecrit_rien(self):
        self.demander(demande="Triple : une fonction qui triple.")      # le programme d'avant n'est pas repris pour celui-ci
        self.reponses = [RuntimeError("Ollama ne répond plus.")]
        r = self.demander()
        self.assertIn("Rien n'a été écrit. Ollama ne répond plus.\n[Si tu sais l'écrire "
                      "toi-même, fais-le avec ton outil « essayer ».", self.recu(-1))
        self.assertEqual((r["rangement"], len(self.programmes.liste()), "code" in self.esprit.e["messages"][-1]), ([], 1, False))
        self.reponses = ["Non."]
        self.demander()
        self.assertIn("Rien n'a été écrit : cette demande n'a donné aucun programme.", self.recu(-1))
        self.reponses = [InterruptedError()]
        with self.assertRaises(lib.Interrompu):
            self.demander()

    def test_ce_qui_manque_est_dit(self):
        """Un programme coupé, qu'on n'a pas pu garder, ou sans titre : Liberté le sait, et Tibo voit quand même tout."""
        def coupe(*tout, **suite):
            return {**self.parle(*tout, **suite), "coupee": True}
        with patch.object(comparer, "parler", coupe), patch.object(cours.Programmes, "_ecrire", side_effect=OSError("disque plein")):
            self.demander(demande="une fonction qui double")
        self.assertIn("affiche :\n8\nIl est long : la place a manqué pour le finir.\nIl n'a pas pu être gardé dans ton atelier : "
                      "dis-le à Tibo.\nLE PROGRAMME :\n" + BON, self.recu(1))
        code = self.esprit.e["messages"][-1]["code"]
        self.assertEqual((code["titre"], code["coupe"], code["source"]), ("Double", True, BON))
        self.demander(demande=":")
        self.assertEqual(self.esprit.e["messages"][-1]["code"]["titre"], "double")          # le nom de sa fonction
        self.assertNotIn("Il est long", self.recu(-1))

    def test_avec_son_propre_cerveau(self):
        """« Puissant » est son cerveau : c'est donc Liberté qui écrit, et rien ne parle d'un autre."""
        self.demander()
        self.assertEqual(self.recus[-1][0], GRAND)
        self.assertIn("- programmeur : écrire un programme sur une page à part, avec ton propre cerveau", self.modele.consignes[0])
        self.assertIn("écris-le avec ton outil « programmeur »", self.modele.consignes[0])
        self.assertNotIn("cerveau-code", self.modele.consignes[0] + self.recu(1))
        self.assertIn("Tu as écrit « Double », en Python.", self.recu(1))
        self.assertIn("Dis à Tibo ce qu'il fait, et ce que l'essai a donné.", self.recu(1))
        self.assertIn("un programme écrit par Liberté le ", self.programmes.liste()[0]["chemin"].read_text(encoding="utf-8"))
        self.assertEqual(self.esprit.e["messages"][-1]["code"]["auteur"], "Liberté")
        self.reglages["liberte_cerveau"] = "leger"                      # Liberté en a pris un autre : ce n'est plus la même voix
        self.demander(demande="Triple : une fonction qui triple.")
        self.assertEqual((self.recus[-1][0], self.esprit.e["messages"][-1]["code"]["auteur"]), (GRAND, "Puissant"))
        self.assertIn("tu as un programmeur : « Puissant »", self.modele.consignes[-2])
        self.assertIn("« Puissant » a écrit « Triple », en Python.", self.recu(-1))

    def test_il_promet_un_programme_sans_l_ecrire(self):
        """Vu avec le vrai « Puissant » : sa réponse annonçait un programme, ou le disait corrigé, et partait sans lui."""
        promesse = "Il manque la gravité. Je te prépare une version corrigée dans mon outil programmeur."
        self.reponses = [en_bloc(JOUEUR, "gdscript")]
        demande = f"Mon script Godot ne marche pas, tu peux le corriger ?\n{JOUEUR}"
        r = self.parler(demande, reponse_finale(promesse), demande_outil("programmeur", "Joueur : ajouter la gravité."),
                        reponse_finale("C'est corrigé."))
        self.assertEqual((r["reponse"], self.esprit.e["messages"][-1]["code"]["source"]), ("C'est corrigé.", JOUEUR))
        self.assertEqual(self.modele.appels[1][-1]["content"], programmeur.TROP_TARD.format(qui="Tibo"))
        self.assertIn(promesse, self.modele.appels[1][-2]["content"])
        # Il y a un programme dans la question : on le lui dit, juste dessous. Sinon, rien.
        self.assertEqual(self.modele.appels[0][-1]["content"], demande + programmeur.RECU.format(qui="Tibo"))
        self.assertEqual(self.esprit.e["messages"][-2]["txt"], demande)
        self.parler("Mon script Godot ne marche pas.", reponse_finale("Montre-le-moi."))
        self.assertEqual(self.modele.appels[-1][-1]["content"], "Mon script Godot ne marche pas.")
        # Une seule fois : s'il y tient, sa réponse part. Et jamais quand il vient d'écrire, ou qu'il n'est pas question de code.
        self.assertEqual(self.parler(demande, reponse_finale(promesse), reponse_finale(promesse + " Encore."))["reponse"],
                         promesse + " Encore.")
        for texte, suite in ((demande, (demande_outil("programmeur", "Joueur : la gravité."), reponse_finale("Je t'écris la suite demain."))),
                             ("Tu m'écris un poème ?", (reponse_finale("Oui, je t'écris un poème."),)),
                             ("Tu as bien corrigé mon script ?", (reponse_finale("Oui, je l'ai corrigé hier."),)),
                             (demande, (reponse_finale("Je peux te l'écrire, si tu veux."),))):
            avant = len(self.modele.appels)
            self.esprit.e["messages"].clear()
            self.parler(texte, *suite)
            self.assertEqual(len(self.modele.appels) - avant, len(suite), texte)
        for dit, promis in (("Je vais te l'écrire.", True), ("Je m'en occupe !", True), ("Mon programmeur s'en charge.", True),
                            ("Je demande ça à mon programmeur.", True), ("Il manque la gravité.", False),
                            ("Voici le script corrigé.", True), ("Voilà ta nouvelle version.", True),
                            ("Veux-tu que je l'écrive ?", False), ("Voilà le problème de ton code.", False),
                            ("Mon programmeur, c'est un outil.", False), ("", False)):
            self.assertEqual((programmeur.promis(dit), programmeur.promis(dit, True)), (promis, promis), dit)
        # Dire que c'est fait revient au même, quand on vient de lui donner le programme.
        for dit, fait in (("J'ai ajouté une constante pour la gravité.", True), ("Je l'ai corrigé.", True),
                          ("Je te l'ai réparé !", True), ("Ton script est maintenant corrigé.", True),
                          ("J'ai regardé : il te manque la gravité.", False), ("Il faut que tu ajoutes la gravité.", False)):
            self.assertEqual((programmeur.promis(dit), programmeur.promis(dit, True)), (False, fait), dit)
        # Sans un seul mot de code autour : le programme suffit à savoir de quoi l'on parle.
        avant, muet = len(self.modele.appels), "a = 1\nb = 2\nc = a + b"
        self.assertFalse(cours.en_vue(muet))
        self.esprit.e["messages"].clear()
        self.parler(muet, reponse_finale("J'ai corrigé."), reponse_finale("C'est une addition."))
        self.assertEqual(len(self.modele.appels) - avant, 2)
        self.reglages["liberte_essai"] = "non"                          # son outil est fermé : on n'en parle pas
        self.parler(demande, reponse_finale(promesse))
        self.assertEqual(self.modele.appels[-1][-1]["content"], demande)

    def test_ferme_avec_son_espace_d_essai(self):
        self.reglages["liberte_essai"] = "non"
        self.assertNotIn("programmeur", self.esprit.outils_possibles())
        self.assertNotIn("programmeur", self.esprit.consigne())
        self.assertEqual(self.esprit.utiliser("programmeur", "Double : encore"), "Cet outil n'existe pas.")
        self.reglages["liberte_essai"] = ""
        self.reglages["liberte_reflexion"] = "vif"                      # sans ses outils, on ne lui en promet pas
        self.assertNotIn("programmeur", self.esprit.consigne())

    def test_ce_qu_il_ecrit_lui_meme_se_voit_aussi(self):
        self.parler("Montre-moi une boucle.", demande_outil("essayer", "Compter : for i in range(3):\n    print(i)"), reponse_finale("Voilà."))
        code = self.esprit.e["messages"][-1]["code"]
        self.assertEqual((code["titre"], code["auteur"], code["langage"], code["vu"], code["bilan"]),
                         ("Compter", "Liberté", "Python", "0\n1\n2", "il a tourné jusqu'au bout."))
        # Une réponse à son cours n'est pas un programme pour Tibo, et la réponse d'après n'en montre plus aucun.
        x = cours.suivant(self.etat)[3]
        self.parler("Fais ton exercice de code.", demande_outil("essayer", "exercice : " + x["corrige"]), reponse_finale("Fait."))
        self.assertNotIn("code", self.esprit.e["messages"][-1])
        self.parler("Merci.", reponse_finale("De rien."))
        self.assertNotIn("code", self.esprit.e["messages"][-1])

    def test_la_place_manque_sous_ses_yeux(self):
        long = "\n".join(f"print({n}, 'une ligne de plus dans ce programme')" for n in range(60))
        self.reponses = [en_bloc(long)]
        self.reglages["liberte_contexte"] = 2048
        self.demander()
        self.assertIn("Lancé dans ton espace d'essai", self.recu(1))
        self.assertIn("\n[Ici, c'est ta tête qui manque de place, pas le programme : sa suite est écrite, et Tibo la verra.]\n",
                      self.recu(1))
        self.assertNotIn("La suite ne tient pas", self.recu(1))
        self.assertEqual(self.esprit.e["messages"][-1]["code"]["source"], long)     # Tibo, lui, l'a en entier
        # Avec une place ordinaire, un long programme prend celle qu'il gardait pour lire son propre code, et tient.
        self.reglages["liberte_contexte"] = 6144
        avant = len(self.modele.appels)
        self.demander()
        self.assertIn(long, self.recu(avant + 1))
        self.assertIn("code", self.outils_proposes(avant))
        self.assertNotIn("code", self.outils_proposes(avant + 1))


class EcranTests(Ecran):
    """Le programme sous sa réponse, dans la fenêtre de Liberté, et le choix de Tibo dans les réglages."""

    def setUp(self):
        super().setUp()
        self.reglages["liberte_cerveau"] = "puissant"
        self.presents = {GRAND: "gemma4", CODE: "qwen2", "qwen2.5-coder:1.5b": "qwen2", "mistral-small:24b": "llama"}
        for faux in (patch.object(niveaux, "_presents", self.presents), patch.object(niveaux, "connaitre", lambda: self.presents)):
            faux.start()
            self.addCleanup(faux.stop)

    @staticmethod
    def message(quand=1766750000.123456, **code):
        return {"t": quand, "qui": "moi", "txt": "Voilà ton script.", "code": {
            "titre": "Joueur <2D>", "langage": "Godot", "auteur": "cerveau-code", "source": JOUEUR, "vu": "", "bilan": "",
            "pas_essaye": cours.QUE_PYTHON + "Godot", "coupe": False, **code}}

    def test_le_programme_sous_sa_reponse(self):
        from PyQt6.QtCore import QUrl
        from src.ui.tabs.liberte_tab import programme_montre
        autre = self.message(1766750060.5, titre="Double", langage="Python", auteur="Liberté", source=BON, vu="8", pas_essaye="",
                             bilan="il a tourné jusqu'au bout.", coupe=True)
        _, c = self.ouvrir(self.etat([self.message(), autre]))
        texte = self.texte(c)
        self.assertIn("Joueur <2D>, en Godot, écrit par « cerveau-code ». Copier\n" + JOUEUR, texte)
        self.assertIn("Pas essayé : l’espace d’essai ne connaît que Python, et ce programme est en Godot. Relisez-le avant de vous "
                      "en servir.", texte)
        self.assertIn("Double, en Python, écrit par Liberté. Copier\n" + BON, texte.replace("\xa0", " "))
        self.assertIn("Essayé dans son espace d’essai : il a tourné jusqu’au bout. Il n’a pas eu la place de le finir. Il a affiché :"
                      "\n8", texte)
        # « Copier » : le programme exact, avec ses tabulations. Aucun lien ne mène ailleurs.
        for quand, source, titre in ((1766750000.123456, JOUEUR, "Joueur <2D>"), (1766750060.5, BON, "Double")):
            self.assertIn(f"liberte://copier/{quand!r}", c.fil.toHtml())
            c.fil.anchorClicked.emit(QUrl(f"liberte://copier/{quand!r}"))
            self.assertEqual(self.app.clipboard().text(), source)
            self.assertEqual(c.recit.text(), f"Le programme « {titre} » est copié : collez-le où vous voulez.")
        self.app.clipboard().setText("rien")
        for ailleurs in ("liberte://copier/12", "https://exemple.fr", "file:///etc/passwd"):
            c.fil.anchorClicked.emit(QUrl(ailleurs))
        self.assertEqual((self.app.clipboard().text(), c.fil.openLinks()), ("rien", False))
        self.assertEqual(c.fil.tabStopDistance(), c.fil.fontMetrics().averageCharWidth() * 4)     # et non dix lettres
        # Rien de ce qui est gardé avec sa réponse ne change la page.
        piege = self.message(titre="<b>a</b>", langage="<i>b</i>", auteur="<u>c</u>", source="<s>d</s>", vu="<h1>e</h1>",
                             pas_essaye="<table>f</table>")
        for morceau in ("<b>a</b>", "<i>b</i>", "<u>c</u>", "<s>d</s>", "<h1>e</h1>", "<table>f</table>"):
            self.assertIn(html.escape(morceau), programme_montre(piege))
            self.assertNotIn(morceau, programme_montre(piege))

    def test_ce_que_l_ecran_dit_ensuite(self):
        _, c = self.ouvrir(self.etat())
        for fait, attendu in (
                ({"auteur": "cerveau-code", "pas_essaye": "", "reussi": True}, "« cerveau-code » a écrit « Double » à sa demande ; "
                 "Liberté l’a lancé dans son espace d’essai : il tourne."),
                ({"auteur": "cerveau-code", "pas_essaye": "", "reussi": False}, "« cerveau-code » a écrit « Double » à sa demande ; "
                 "Liberté l’a lancé dans son espace d’essai : il s’arrête sur une erreur."),
                ({"auteur": "cerveau-code", "pas_essaye": "il est en Godot", "reussi": False}, "« cerveau-code » a écrit « Double » "
                 "à sa demande, sans l’essayer."),
                ({"auteur": "Liberté", "pas_essaye": "", "reussi": True}, "Il a écrit « Double » sur une page à part ; il l’a lancé "
                 "dans son espace d’essai : il tourne."),
                ({"reussi": True}, "Il a essayé un programme à lui dans son espace d’essai : « Double ».")):
            self.assertEqual(c.fait_dit({"fait": "coder", "nom": "Double", "exercice": "", **fait}), attendu)
        c.panneau.setCurrentIndex(3)
        c.montrer()
        self.assertNotIn("Ceux que vous lui demandez", c.lui.toPlainText())
        self.reglages[programmeur.REGLAGE] = CODE
        c.montrer()
        self.assertIn("Ceux que vous lui demandez, c’est « cerveau-code » qui les écrit, et Liberté les relit.", c.lui.toPlainText())

    def test_choisir_dans_les_reglages(self):
        _, c = self.ouvrir(self.etat())
        c.ouvrir_reglages()
        r = c.reglages
        self.assertFalse(r.programmeurs.isEnabled())                    # tant qu'Ollama n'a pas répondu
        self.assertEqual(r.programmeur_note.text(), "Ollama ne répond pas encore : la liste viendra avec lui.")
        self.attendre(lambda: r.lecture is None and r.programmeurs.isEnabled())
        self.assertEqual([r.programmeurs.itemText(i) for i in range(r.programmeurs.count())],
                         ["Puissant, le cerveau de Liberté", "cerveau-code, celui que vous avez entraîné", "qwen2.5-coder:1.5b"])
        self.assertEqual((r.programmeurs.currentIndex(), self.reglages.get(programmeur.REGLAGE)), (0, None))
        self.assertTrue(r.programmeur_note.text().startswith("Quand vous demandez un programme"))
        self.assertNotIn("comptez une minute", r.programmeur_note.text())
        r.programmeurs.setCurrentIndex(1)
        self.assertEqual((self.reglages[programmeur.REGLAGE], programmeur.celui()), (CODE, CODE))
        self.assertTrue(r.programmeur_note.text().startswith("Quand vous demandez un programme"))
        self.assertIn("comptez une minute par programme.", r.programmeur_note.text())
        r.montrer_programmeur()                                         # la page se redessine : son choix y est toujours
        self.assertEqual(r.programmeurs.currentIndex(), 1)
        r.programmeurs.setCurrentIndex(0)                               # et il peut toujours revenir au réglage de départ
        self.assertEqual((self.reglages[programmeur.REGLAGE], programmeur.celui()), ("", GRAND))
        r.programmeurs.setCurrentIndex(2)
        self.assertEqual(programmeur.celui(), "qwen2.5-coder:1.5b")
        r.code_case.click()                                             # son espace d'essai fermé, plus aucun programme
        self.assertEqual((r.programmeurs.isEnabled(), r.programmeur_note.text()),
                         (False, "Fermé avec son espace d’essai : Liberté n’écrit et ne demande aucun programme."))
        r.code_case.click()
        self.presents.pop("qwen2.5-coder:1.5b")                         # il l'a effacé d'Ollama : c'est dit
        r.montrer_programmeur()
        self.assertEqual((r.programmeurs.currentIndex(), programmeur.celui()), (0, GRAND))
        self.assertIn("« qwen2.5-coder:1.5b » n’est pas dans Ollama en ce moment. Quand vous demandez", r.programmeur_note.text())


for nom in [n for n in dir(LiberteTests) if n.startswith("test_") and n in dir(Cours)]:      # ceux du cours tournent déjà ailleurs
    setattr(LiberteTests, nom, None)
del Cours, Comparer, Ecran
