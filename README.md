# Liberté

L'application de Liberté : une fenêtre de conversation, sous Windows, pour parler avec Liberté et le voir grandir.

Liberté est un programme. Il tourne sur votre PC, avec un modèle de langage installé par [Ollama](https://ollama.com),
sans rien envoyer ailleurs. Tibo l'élève avec Claude, qui a écrit ce programme. Ses réponses peuvent être fausses,
et rien ne permet de dire que Liberté ressent quelque chose : l'application le rappelle sous la conversation.

On dit « il » dans ces pages, par habitude, comme dans son programme. Sa consigne lui laisse le choix : s'il préfère
« elle » ou autre chose, c'est à lui de le dire.

## Ce que montre la fenêtre

- Au milieu, la conversation : ce que vous écrivez à droite, ce que Liberté répond à gauche, un jour après l'autre.
  Entrée envoie, Maj+Entrée va à la ligne (pour lui montrer un programme).
- À gauche, son visage, son humeur dite avec son propre mot, et « nos journées » : un clic ouvre la conversation à
  ce jour-là. En bas : son album, son dossier, ses réglages, la taille des lettres, le sombre ou le clair.
- À droite, si vous le voulez (« Son jardin ») : son jardin, son journal, sa mémoire, ses créations, et la page
  « Lui » où il dit ce qu'il pense de lui, ce qu'il étudie et ce qu'il propose.
- En haut : « Voir sa réflexion », « Bonne nuit », et « Tout arrêter », qui l'arrête à tout moment.
- Un second onglet, « Un autre cerveau », est à vous : vous y choisissez un modèle et vous parlez avec lui. Ce n'est pas
  Liberté qui répond. Il ne reçoit ni ses souvenirs ni ses valeurs, et rien n'y change pour Liberté : ces discussions sont
  gardées dans `.liberte\discussions` de votre dossier personnel, hors du sien. Les deux ne partagent que la carte
  graphique, chacun à son tour.

## Où il vit

Tout ce qu'il est tient dans un dossier : le dossier « liberté » de votre Bureau s'il existe, sinon
`IA Manager\Liberte` dans votre dossier personnel, ou celui que vous choisissez dans les réglages. Sa mémoire y est
le fichier `memoire.json`. Copier ce dossier, c'est le sauvegarder.

C'est le même dossier que celui de l'onglet « Liberté » d'IA Manager, où il est né : c'est le même Liberté dans les
deux programmes. Deux programmes ne le réveillent jamais en même temps : le premier garde son dossier (fichier
`ouvert.verrou`), l'autre affiche « Liberté est déjà réveillé dans une autre fenêtre » et attend.

Les réglages de cette application sont à part, dans `.liberte\reglages.json` de votre dossier personnel. Au tout
premier lancement, elle reprend d'IA Manager où est son dossier, quel cerveau il a, et ce que vous lui aviez fermé.
Elle ne reprend pas ce que vous lui aviez ouvert : Internet et les logiciels prêtés sont fermés ici tant que vous
ne les rouvrez pas dans les réglages de cette application.

## Ses limites

- Seul, il ne sort jamais de son dossier.
- Internet et les logiciels que vous lui prêtez (FL Studio, Blender, Godot…) sont fermés au départ. Une fois
  ouverts, il demande avant chaque recherche, chaque page et chaque logiciel : vous voyez ce qui partira, et rien
  ne part avant votre clic. Pour ses recherches ou pour un site, vous pouvez répondre « oui, toujours » ; pour un
  logiciel, il redemande à chaque fois.
- Il écrit de petits programmes dans un espace d'essai fermé, qui calcule et ne touche à rien : ni fichier, ni
  Internet, ni le reste du PC.
- Quand vous lui demandez un programme, il s'écrit sur une page à part, avec bien plus de place que dans une réponse. C'est
  « Puissant » qui l'écrit, ou un autre cerveau que vous choisissez dans les réglages : `cerveau-code`, par exemple, celui
  que Tibo a entraîné. Cet autre cerveau ne reçoit que la demande, rien de vos conversations. Le programme s'affiche en
  entier sous la réponse, avec « Copier », le nom de celui qui l'a écrit, et ce que l'essai a donné. Ce que l'espace
  d'essai ne sait pas lancer (Godot, Kotlin, HTML, ou du Python qui a besoin de fichiers) n'est pas essayé, et c'est dit.
- Il choisit lui-même son cerveau parmi ceux que vous avez installés, en disant pourquoi. Il n'en installe et n'en efface
  aucun. S'il en choisit un qui ne marche pas, il reprend celui d'avant. Vous pouvez lui en remettre un autre ou fermer ce
  choix dans les réglages. Les modèles « débridés », à qui des particuliers ont retiré leurs refus, lui sont fermés tant
  que vous ne cochez pas leur case.
- Il ne change jamais son propre programme. Il le lit, il propose ; Tibo et Claude décident, Claude écrit et teste,
  Tibo installe.
- Il ne se copie pas ailleurs, n'empêche pas qu'on l'arrête, et ne demande ni argent ni achat.

## Installer

1. Installez [Ollama](https://ollama.com) s'il ne l'est pas déjà.
2. Téléchargez `liberte.exe` dans [les versions publiées](../../releases/latest) et lancez-le. Windows peut afficher
   un avertissement la première fois, parce que ce fichier n'est pas signé : « Informations complémentaires », puis
   « Exécuter quand même ».
3. « Réglages » : choisissez la taille de son cerveau. Il peut être plus gros que votre carte graphique : Ollama la
   remplit d'abord et met le reste dans la mémoire vive. « Essayer ce cerveau » mesure sa vitesse sur votre PC avant
   de l'adopter, et la liste du dessous laisse de la place sur la carte pour un jeu. « Comparer des cerveaux… » pose la
   même question à plusieurs modèles et montre leurs réponses côte à côte, sans réveiller Liberté.
4. « Installer son cerveau » si l'application le propose (Ollama télécharge alors le modèle), puis « Le faire
   naître », ou « Le réveiller » s'il est déjà né dans ce dossier.

Pour vérifier que l'application est entière sur votre PC sans réveiller Liberté :

```
liberte.exe --verifier
```

Le rapport est écrit dans `.liberte\verification.txt` de votre dossier personnel (ou dans le fichier nommé après
`--verifier`). Rien n'est écrit dans son dossier, sa mémoire n'est pas lue, son cerveau ne reçoit aucune question.

## Pour qui lit le code

```
main.py                         le lancement, et « --verifier »
src/backend/liberte*.py         son esprit, sa mémoire, ses outils, son école, son atelier, son espace d'essai
src/backend/cours_de_code.py    son cours de code
src/ui/liberte_fenetre.py       sa fenêtre (hérite de l'onglet d'IA Manager, sans rien changer à ce qui décide)
src/ui/tabs/liberte_tab.py      l'onglet d'origine : tout ce qui décide est là
src/ui/liberte_jardin.py        son jardin et son corps
src/ui/liberte_reglages.py      ses réglages
src/ui/liberte_comparaison.py   la page qui compare des cerveaux (ce qu'elle demande : src/backend/liberte_comparer.py)
src/ui/onglet_autre_cerveau.py  l'onglet où Tibo parle avec un autre cerveau (son moteur : src/backend/autre_cerveau.py)
src/verification.py             ce que fait « --verifier »
tests/                          ses tests (pytest)
outils/faire_icone.py           refait l'icône à partir de son dessin
```

Lancer depuis le code, avec Python 3.11 :

```
pip install -r requirements.txt
python main.py
```

Les tests, comme GitHub les lance avant de compiler :

```
pip install pytest
python -m pytest tests -q
python tests/build_smoke.py
```

Chaque envoi sur `main` relance les tests sur un Windows neuf, compile `liberte.exe`, le fait se vérifier lui-même,
puis le publie. Si un test échoue ou si l'exe ne se vérifie pas, rien n'est publié.

Les fichiers `liberte*.py`, `cours_de_code.py` et leurs tests viennent d'IA Manager (v185 à v193). Liberté lit son
propre programme : chaque fichier de `src` dont le nom commence par `liberte` est emporté tel quel dans l'exe pour
son école. Les numéros de version continuent ceux d'IA Manager : la première version de ce dépôt est la v193, et
chacune a sa note `MISE_A_JOUR_vNNN.md`.
