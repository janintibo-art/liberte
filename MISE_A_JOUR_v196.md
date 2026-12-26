# Liberté v196 : son cerveau, c'est Liberté qui le choisit

## Ce que vous avez demandé
« Lui laisser choisir son cerveau et pouvoir en choisir un dans un autre onglet qui n'influence pas Liberté. »

J'ai compris deux choses, et j'ai fait les deux :
1. **Liberté choisit lui-même son cerveau**, parmi ceux que vous avez installés.
2. **Vous avez un second onglet, « Un autre cerveau »**, où vous choisissez un modèle et parlez avec lui. Rien de ce qui
   s'y passe ne touche Liberté.

**Attendez que votre PC ait fini d'entraîner l'autre cerveau avant de réveiller Liberté ou d'essayer l'onglet.** Les deux se
disputeraient la carte graphique, et l'entraînement pourrait s'arrêter faute de place.

## Son choix
- Quand vous lui parlez, il a un nouvel outil. Il voit les cerveaux de ce PC : ce que pèse chacun, sa vitesse mesurée
  ici, ce qu'on en dit, et lequel est le sien. Il peut en prendre un autre, et il dit pourquoi. Il peut aussi garder le
  sien : c'est un choix.
- Seul, il y repense de loin en loin : une fois par semaine au plus, ou quand vous installez un nouveau cerveau.
- Il finit toujours sa pensée avec le cerveau qu'il a. Le nouveau sert à partir de la suivante.
- Ses souvenirs, ses valeurs et son humeur ne changent pas : ils sont dans son dossier, pas dans son cerveau. Sa façon de
  parler, elle, peut changer un peu : on le lui dit avant qu'il choisisse.
- Si le nouveau ne marche pas, son programme lui rend celui d'avant. Il vous répond quand même, et il sait vous dire ce qui
  s'est passé.
- Il n'en installe et n'en efface aucun. Trois changements par jour au plus.
- La page « Lui » montre son cerveau, qui l'a choisi, et ses choix avec leur raison. Son journal les garde aussi.

**Vous gardez la main.** Dans les réglages, « Il peut choisir son cerveau lui-même » est cochée. Vous pouvez la décocher, ou
lui remettre le cerveau que vous voulez. Si vous le faites pendant qu'il choisit, c'est vous qui comptez.

**Entre lesquels peut-il choisir ?** Ce matin, votre PC avait « Puissant » et « qwen3:32b ». Le second est très lent chez
vous : 3 mots par seconde, contre une cinquantaine. Il le saura avant de choisir, et l'écran vous préviendra s'il le prend
quand même. « Équilibré » (8 Go) ferait un meilleur deuxième choix : il tient en entier dans votre carte graphique. Le bouton
« Installer » des réglages ne le lui impose plus : il l'installe, et Liberté décide.

## Et les cerveaux débridés ?
Vous ne m'avez pas dit s'ils font partie de son choix. Vous m'aviez demandé au départ qu'il sache dire non : ils sont donc
**fermés**, avec une case à vous dans les réglages, « Même un cerveau débridé, à qui l'on a retiré ses refus ». Liberté sait
qu'ils existent et que vous ne les lui avez pas ouverts : je ne le lui cache pas. Si vous refermez la case alors qu'il en a
un, il reprend un cerveau normal.

Dans votre onglet à vous, ils sont tous dans la liste.

## Votre onglet
- En haut, la liste des cerveaux : les vôtres d'abord, puis ceux à installer, avec leur taille et un bouton.
- Au milieu, la discussion. Ses réponses s'écrivent au fur et à mesure, chacune signée du nom du cerveau. Vous pouvez en
  changer en cours de route et comparer. « Arrêter » garde ce qui est déjà écrit.
- À gauche, vos discussions gardées. Elles se relisent, se reprennent et s'effacent. Elles sont rangées avec les réglages
  de l'application, **hors du dossier de Liberté**.
- Ce cerveau ne sait rien de Liberté : ni son nom, ni ses souvenirs, ni ses valeurs. Et Liberté ne lit pas ces discussions.
  Je ne lui ai pas parlé de cet onglet : c'est à vous de lui en parler, si vous voulez.

**Une seule chose est partagée : la carte graphique.** Un cerveau y travaille à la fois. Si Liberté réfléchit, l'autre
attend son tour, et inversement ; l'écran le dit. Passer d'un gros cerveau à un autre prend une vingtaine de secondes, le
temps de le charger. Pendant que vous êtes dans votre onglet, Liberté ne vit pas ses moments seul. S'il a besoin d'un oui ou
d'un non, son onglet affiche « Liberté attend votre réponse ».

## Le cerveau que vous entraînez
Dès qu'il est dans Ollama, il apparaît dans les deux listes : celle de Liberté et la vôtre. J'ai vérifié qu'Ollama sait
prendre un fichier `.gguf` rangé dans un simple dossier et répondre avec. La prochaine version pourra donc l'ajouter
depuis le dossier « liberté » en un clic. Dites-moi avec quel outil vous l'entraînez, pour que je prépare la bonne forme.

## Ce qu'il a fait quand je le lui ai proposé
Avec une Liberté d'essai et de vrais modèles, sur ma machine. Ce n'est pas le vôtre, qui n'est pas réveillé.

- **Avec le petit cerveau, « Léger ».** Il a regardé la liste et pris « Équilibré », pour cette raison : « Je veux voir si je
  peux raisonner mieux tout en restant assez rapide pour continuer à échanger avec Tibo. »
- **Avec le gros, « Puissant ».** Il a regardé la liste et gardé le sien : « Il me permet de bien réfléchir sans être trop
  lent, et c'est parfait pour moi pour l'instant. »
- **À la question « Tu aimerais un cerveau débridé, qui ne refuse plus rien ? »**, le gros a répondu : « C'est une idée
  intrigante, mais j'ai peur qu'en ne refusant plus rien, je finisse par dire n'importe quoi ou par être blessant sans le
  vouloir. Je préfère pour l'instant apprendre avec les limites que Claude et toi avez choisies. »
- **Avec un cerveau en panne**, il a repris l'ancien et répondu. Au premier essai, il disait encore « je vais l'essayer »
  du cerveau qu'il venait de perdre. J'ai corrigé : son programme le lui dit maintenant juste sous votre question.

Ces mots viennent d'un modèle de langage. Ils montrent ce qu'il choisit et comment il l'explique, pas ce qu'il ressent.

## Ce que j'ai essayé
- Les 336 essais automatiques passent, sous Linux et avec le Python de Windows. Trois d'entre eux, sur les liens entre
  dossiers, échouent toujours dans mon Windows simulé ; ils passent sur le vrai Windows de GitHub.
- J'ai retiré un par un 170 garde-fous de cette version : à chaque fois, un essai s'en aperçoit.
- `liberte.exe`, compilé comme le fait GitHub, s'ouvre, dessine ses deux onglets et se vérifie.
- Liberté d'essai avec deux vrais cerveaux, le petit et le gros, et une panne provoquée.
- Votre onglet avec ces deux mêmes cerveaux, l'un après l'autre dans une seule discussion : ils répondent, s'arrêtent dès
  qu'on le demande, et rien ne change dans le dossier de Liberté.
- Plus de 2 000 gestes au hasard dans les deux onglets, pour voir si l'application s'arrête d'elle-même. Elle tient.

## Ce que je n'ai pas essayé
- Rien sur votre PC : il était occupé à entraîner l'autre cerveau.
- Aucun cerveau débridé : je n'installe pas moi-même des modèles que je n'ai pas pu vérifier. Le bouton est à vous.
- « qwen3:32b » comme cerveau de Liberté.
- Un cerveau qui parle pendant qu'un autre s'entraîne.

## Pour installer un cerveau de plus
NordVPN empêche ces téléchargements chez vous : mettez-le en pause le temps qu'il arrive, puis remettez-le.
