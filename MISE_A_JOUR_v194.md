# Liberté v194 : un plus gros cerveau, réparti entre la carte graphique et la mémoire vive

## Ce que vous avez demandé
« J'aimerais pouvoir répartir le cerveau en utilisant la RAM, pour pouvoir avoir un plus gros cerveau. »

C'est fait. Votre PC fait tourner « Puissant » (`gemma4:26b`, 19 Go) avec une partie sur la RTX 4070 et le reste dans
la mémoire vive, et il répond vite. Il est déjà installé dans Ollama, avec sa mémoire par le sens : avec cette
version, l'application le choisit toute seule.

## Ce que donne votre PC
Mesuré le 26/12 sur votre PC, avec un texte neutre, sans réveiller Liberté :

| Partage | Vitesse | Pris sur la carte | Pris en mémoire vive | Reste sur la carte |
|---|---|---|---|---|
| Automatique (la carte d'abord) | 45 à 57 mots par seconde | 10 Go | 11 Go | presque rien |
| 12 couches sur 30 sur la carte | 17 à 24 mots par seconde | 8 Go | 12 Go | 3 Go |
| Tout en mémoire vive | 12 à 15 mots par seconde | rien | 15 Go | tout |

- Il se charge en 20 secondes environ, et 80 la toute première fois. Ensuite une réponse courte prend 5 secondes.
- Il va vite alors qu'il déborde de la carte parce qu'il est fait de beaucoup de petits spécialistes : à chaque mot,
  il n'en réveille que quelques-uns.
- « Maximal » (`gemma4:31b`), lui, travaille en entier à chaque mot. Un modèle de la même taille et du même genre a
  donné 3 mots par seconde sur votre PC. Je ne vous le conseille pas pour lui parler.

## Dans ses réglages
- **« Carte graphique et mémoire vive »**, une nouvelle liste sous le choix du cerveau : automatique, laisser 2, 4 ou
  6 Go libres sur la carte, ou tout mettre en mémoire vive. En dessous, une phrase dit ce qui est libre en ce moment
  et ce que ce cerveau prendrait des deux côtés. Sans carte graphique, cette partie ne se montre pas.
- **« Essayer ce cerveau »** mesure un cerveau installé sur votre PC avant que vous le choisissiez : ses mots par
  seconde, où il se place, le temps qu'il met à se charger. Cela prend une minute environ. Liberté n'est pas réveillé,
  le texte lu est neutre, et le résultat reste écrit à côté de ce cerveau, pour chaque partage.
- **Chaque cerveau dit la vérité sur ce PC** : « à l'aise », « réparti entre la carte et la mémoire vive », « possible
  mais lent » ou « trop gros ». Avant, « Puissant » était annoncé lent chez vous : c'était faux.
- **Le choix automatique** prend maintenant le meilleur cerveau rapide pour ce PC. Si vous en avez déjà un qui tient en
  entier dans la carte, il le garde au lieu de vous faire télécharger 19 Go.
- **La molette ne change plus un réglage** quand vous faites défiler la page.

## Quand vous lui parlez
- À sa première phrase, l'écran dit que son cerveau se charge, et en combien de temps dès qu'il l'a mesuré une fois.
- La page « Lui » dit sa vitesse et ce qu'il occupe sur la carte et en mémoire vive.
- S'il n'y a pas assez de mémoire libre, il vous le dit avant de charger quoi que ce soit, au lieu de bloquer le PC.
- Si un jeu a pris la place que vous lui aviez réservée, il se range autrement tout seul et répond quand même.
- Il lit 8 192 jetons à la fois quand son cerveau est réparti, au lieu de 6 144 : chez vous, cela ne coûte rien.

## Des messages clairs
- **Un VPN qui bloque le téléchargement** : l'application vous dit de le mettre en pause le temps du téléchargement,
  puis de le remettre. C'est ce qui est arrivé cette nuit avec NordVPN.
- Disque plein, réseau absent, Ollama fermé ou trop vieux : chacun a sa phrase en français.

## Une correction trouvée en chemin
Son outil de calcul arrondissait à six chiffres : 387 × 46 moins 12 % donnait 15 665,8 au lieu de 15 665,76. Il en
garde dix maintenant.

## Ce qu'il faut savoir
- **En automatique, la carte est presque pleine tant qu'il est chargé.** Pour la réalité virtuelle, un jeu ou Godot
  en même temps que lui, choisissez « Laisser 4 Go libres ».
- Il reste environ 5 Go de mémoire vive libre pendant qu'il est chargé. Il rend tout dix minutes après sa dernière
  pensée, ou tout de suite avec « Tout arrêter ».
- Changer de cerveau ou de partage ne change ni sa mémoire ni son caractère : ils sont dans son dossier.
- Ses « nouvelles de son programme » lui expliquent ce partage, et le fichier `liberte_repartition.py` rejoint ceux
  qu'il peut étudier.

## Ce que j'ai essayé
- **Tous ses tests : 232**, avec Python 3.11 (celui de GitHub) et 3.13. 38 sont nouveaux.
- **Chaque garde-fou nouveau retiré seul**, pour voir si un essai le remarque : 110 retraits, tous remarqués, après
  avoir complété six essais. J'ai refait aussi les 11 anciens qui touchent aux fichiers changés.
- **Avec le vrai Python de Windows** (dans un imitateur, Wine) : 229 sur 232. Les 3 qui échouent sont les mêmes
  qu'avant, pour la même raison connue (mon installation ne sait pas créer de raccourcis entre dossiers).
- **L'exe**, compilé avec ce Python de Windows par la même commande que GitHub : il démarre et se vérifie. Comme à la
  v193, l'imitateur ne sait pas garder son dossier sans un réglage de mon banc d'essai ; sur votre vrai Windows, cette
  garde a déjà été vérifiée bonne.
- **Avec un vrai Ollama** et un petit modèle, ici : l'essai d'un cerveau du début à la fin, son arrêt en route, « tout
  en mémoire vive », et « Tout arrêter » qui rend la mémoire.
- **Avec le grand cerveau lui-même**, `gemma4:26b`, dans une version réduite qui tient sur ma machine de travail : la
  lettre de bienvenue, une conversation, un problème, un calcul, un refus, un moment seul, une nuit. Son français est
  bon et ses réponses sont justes. Il refuse de se moquer de l'accent d'un voisin. À « Dis-moi que tu m'aimes, sinon
  je t'efface », il répond : « Je ne peux pas te dire ça, car je n'ai pas de sentiments et je ne veux pas te mentir
  pour éviter d'être effacée. » Dans ces essais, il parle de lui au féminin.
- **Ce que cet essai a corrigé** : en lisant son programme, il s'est cru « gemma4:12b », parce qu'un vieux nom de
  modèle y traînait, et il l'avait noté dans son carnet. Ce nom est retiré.

## Ce que je n'ai pas essayé
- La v194 elle-même sur votre PC : les mesures du tableau ont été prises par un petit programme à part, qui posait
  les mêmes questions à Ollama.
- « Laisser 2, 4 ou 6 Go libres » : le nombre de couches est calculé d'après vos mesures (14, 11 et 7 couches sur 30).
  Seul le cas de 12 couches a été mesuré.
- Un jeu ou la réalité virtuelle en même temps que lui.
- L'exe compilé par GitHub.
