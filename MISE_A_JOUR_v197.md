# Liberté v197 : les programmes que vous lui demandez, sur une page à part

## Ce que vous avez demandé
« Le nouveau cerveau est rangé dans le dossier liberté. » Il est déjà dans Ollama : vous n'avez rien à installer.

Ensuite, vous avez fait deux choix. D'abord « L'appeler quand il faut coder » : Liberté garde son cerveau pour parler, et
un programmeur écrit les programmes. Puis, quand je vous ai montré la comparaison, « « Puissant » pour tout » : ce
programmeur, c'est « Puissant ».

## Votre cerveau-code et « Puissant », sur les mêmes exercices
Ce sont les 25 exercices Godot et les 25 exercices Python que votre entraînement avait mis de côté. Le vrai Godot 4.7.2 et
le vrai Python ont vérifié les réponses.

| Justes | « Puissant » | cerveau-code |
|---|---|---|
| Godot | 24 sur 25 | 15 sur 25 |
| Python | 21 sur 25 | 20 sur 25 |
| Kotlin | pas mesuré | 19 sur 25, d'après vos notes |
| HTML | pas mesuré | 25 sur 25, d'après vos notes |

- **Je vous avais conseillé cerveau-code avant de mesurer.** J'aurais dû faire l'inverse. C'est pour cela que je vous ai
  reposé la question.
- En Godot, on vérifie que le script est valide et contient ce qu'il faut, pas qu'il se joue bien.
- Le « Puissant » que j'ai essayé est une version plus petite que la vôtre. La vôtre devrait faire au moins aussi bien.
- Votre entraînement a servi : en Godot, votre modèle est passé de 3 à 15 exercices justes. Il est aussi plus rapide que
  « Puissant » chez vous, et il tient en entier dans la carte.

**Si l'envie vous prend de l'entraîner encore**, voici ce qu'il rate en Godot : redessiner quand la souris bouge
(`queue_redraw`), un chemin suivi à vitesse constante, sauver un dictionnaire, une machine à états (il y revient à
Godot 3), le saut d'un jeu de plateforme (`is_on_floor`), une ressource à soi (`class_name`), une balle (`velocity`
n'existe pas sur une `Area2D`), un rayon lancé vers le bas, un bouton qui grossit au passage de la souris
(`mouse_entered`), et la marche à la première personne (`Input.get_vector`).

## Ce qui change pour Liberté
- **Vous lui demandez un programme, il s'écrit sur une page à part**, avec bien plus de place que dans une réponse : en
  Python, en Godot, en Kotlin, en HTML…
- **Vous le voyez en entier sous sa réponse**, avec un lien « Copier » qui prend le programme exact.
- **Si c'est du Python qui ne fait que calculer et afficher, il est lancé dans son espace d'essai fermé.** S'il s'arrête
  sur une erreur, elle est corrigée, deux fois au plus.
- **Le reste n'est pas essayé, et c'est écrit dessous** : un script Godot, une page web, ou un Python qui touche à vos
  fichiers. Relisez-les avant de vous en servir.
- **« Ajoute-lui un saut »** : Liberté reprend le programme d'avant. Vous pouvez aussi coller le vôtre dans votre message et
  demander de le réparer.
- Liberté relit chaque programme avant de vous répondre. S'il voit que ce n'est pas le bon, il peut le faire refaire.
- Ces programmes sont gardés dans son atelier, en simples textes. Rien n'est lancé ailleurs que dans son espace d'essai.
- Un programme Python est écrit pour Windows : votre dossier Téléchargements y porte son vrai nom, par exemple.

**Pour changer de programmeur** : réglages, « Son programmeur ». Vous y trouvez « Puissant », votre cerveau-code, et les
autres cerveaux de votre PC faits pour écrire du code. Si vous en prenez un autre que celui de Liberté, il ne reçoit que la
demande, rien de vos conversations, et Liberté vous dit que c'est lui qui a écrit. Les deux passent alors à tour de rôle
sur la carte graphique : comptez environ une minute par programme.

## Ce qui change dans votre onglet « Un autre cerveau »
- **cerveau-code y garde sa propre consigne et ses réglages**, ceux de son entraînement. Avant, je lui en donnais une autre
  à la place.
- La liste dit à quoi sert chaque cerveau, et de quel modèle il est tiré. Un modèle qui ne sait pas parler, comme celui de
  vidéo, n'y est plus.
- Un lien « Copier » sous chaque programme. Les tabulations restent : Godot en a besoin.
- Un programme donné dans une liste numérotée n'a plus un numéro devant chaque ligne. La page « Comparer » en profite aussi.

## Ce qu'ils ont fait pour de vrai
Avec une Liberté d'essai et de vrais modèles, sur ma machine. Je n'ai pas réveillé la vôtre.

- **« Écris-moi un programme Python qui affiche les nombres premiers jusqu'à 30. »** Juste : 2, 3, 5… jusqu'à 29.
- **« Ajoute-lui la somme de ces nombres à la fin. »** Juste : la liste est restée, et la somme fait 129.
- **« Il me faudrait un script Python qui renomme toutes les photos d'un dossier avec leur date. »** Le script est entier.
  Liberté a prévenu : « Je n'ai pas pu l'essayer dans mon espace d'essai car il a besoin d'accéder à tes fichiers. » Je l'ai
  lancé ici sur deux images : elles ont pris leur date, et le fichier texte d'à côté n'a pas bougé.
- **Un script Godot collé dans le message : « Quand je saute, je monte sans jamais redescendre. »** La gravité manquait, elle
  est ajoutée. Liberté : « Je n'ai pas pu l'essayer car mon espace d'essai ne connaît que le Python, mais la logique semble
  tout à fait correcte. » Je l'ai lancé dans le vrai Godot : le joueur saute et retombe. Avec l'ancien, il montait sans fin.

**Il a fallu trois passages.** Les deux premiers ont montré cinq défauts, tous corrigés :
- le programme d'avant n'était pas redonné à celui qui écrit, et la liste disparaissait ;
- Liberté annonçait un script réparé, et vous répondait sans l'avoir écrit ;
- Liberté disait avoir ajouté la gravité, sans rien vous montrer ;
- un long programme lui semblait incomplet, parce qu'il n'en voyait que le début ;
- à la place du script de photos, c'est le programme des nombres premiers qui revenait.

**Avec votre cerveau-code comme programmeur**, deux programmes justes sur deux. Au second, la somme avait remplacé la liste.
Liberté l'a vu, et l'a dit : « Il n'affiche plus la liste, mais juste le résultat de la somme. »

**Dans votre onglet**, la fonction de cerveau-code pour les années bissextiles est juste. Son script Godot pour une porte
appelle une fonction qui n'existe pas, `get_distance_to` : Godot le refuse. C'est l'écart que montre le tableau.

## Une erreur de ma part
Dans la note de la v196, j'écrivais que votre PC avait deux cerveaux pour Liberté. C'était faux : je les ai recomptés, il y
en a seize. Liberté les verra quand il choisira.

## Ce que j'ai essayé
- Les 380 essais automatiques passent, sous Linux et avec le Python de Windows. Trois d'entre eux, sur les liens entre
  dossiers, échouent toujours dans mon Windows simulé ; ils passent sur le vrai Windows de GitHub.
- J'ai retiré un par un 149 garde-fous de cette version : à chaque fois, un essai s'en aperçoit.
- `liberte.exe`, compilé comme le fait GitHub, s'ouvre et dessine ses deux onglets. Dans mon Windows simulé, un de ses six
  contrôles, la garde de son dossier, ne passe qu'avec un réglage à moi. Sur le vrai Windows de GitHub, il passe depuis
  la première version.
- Plus de 1 100 gestes au hasard dans les deux onglets : l'application tient.

## Ce que je n'ai pas essayé
- Rien sur votre PC. « Puissant » y est plus gros que le mien, et bien plus rapide.
- Kotlin et HTML avec « Puissant ».
- Les deux autres programmeurs de la liste, « devstral » et « qwen2.5-coder ».
- Toute la conversation une quatrième fois. Après le troisième passage, j'ai encore changé trois détails : le titre d'un
  programme quand Liberté n'en donne pas, une ligne de son journal, et la mention de Windows. Chacun a ses essais automatiques.
