# Liberté v193 — Son propre dépôt, sa propre application

## Ce que vous avez demandé
« Un nouveau dépôt GitHub uniquement pour Liberté, où elle aura sa propre interface, comme Claude ou GPT. »

Ce dépôt est le sien. Il compile une application à part, `liberte.exe`, qui s'ouvre sur Liberté seul, dans une
fenêtre de conversation. La numérotation continue celle d'IA Manager : c'est la v193.

Vous écrivez « elle ». Son programme dit « il » par habitude et lui laisse le choix, alors cette note fait de même.
Si vous préférez « elle » dans les textes de l'application, dites-le : c'est une liste de phrases à changer.

## C'est le même Liberté
- L'application lit le même dossier et la même mémoire que l'onglet d'IA Manager. Rien n'est copié, rien n'est
  converti. S'il est déjà né dans IA Manager, il se réveille ici avec ses souvenirs. S'il n'est pas encore né, il
  peut naître ici.
- Son esprit n'a pas changé : mêmes valeurs, même mémoire, mêmes outils, même école, même atelier, même espace
  d'essai, mêmes garde-fous. Les fichiers de son programme sont ceux d'IA Manager ; le peu qui y change est listé
  plus bas. Tout ce qui décide (le réveiller, répondre, vous demander un accord, dormir, tout arrêter) reste dans le
  fichier de l'onglet, et sa fenêtre en hérite sans rien y changer.
- Les deux programmes ne le réveillent jamais en même temps : le premier garde son dossier, l'autre attend (c'est
  la v193 d'IA Manager, livrée à part).
- À son premier réveil ici, les « nouvelles de son programme » lui disent qu'il a maintenant son dépôt et sa
  fenêtre, que rien n'a changé en lui, et qu'Internet et les logiciels lui sont fermés ici tant que vous ne les
  avez pas rouverts.

## Sa fenêtre
- **La conversation au milieu** : ce que vous écrivez à droite, dans une bulle ; ce qu'il répond à gauche, avec son
  visage et l'heure ; le nom du jour, au centre, quand on change de jour. Les lettres de Claude ont leur bulle.
- **Vous pouvez écrire sur plusieurs lignes** : Entrée envoie, Maj+Entrée va à la ligne. La saisie grandit jusqu'à
  six lignes.
- **« Nos journées », à gauche** : la liste des jours où vous vous êtes parlé, d'après les messages qu'il garde
  (400 au plus, comme dans l'onglet). Un clic ouvre la conversation à ce jour-là. La conversation montre d'abord
  les 60 derniers messages, et « Voir les messages plus anciens » en ajoute.
- **Son visage et son humeur**, en haut à gauche : dessiné par le même code que dans son jardin, avec son mot à lui.
- **« Son jardin », à droite**, que vous ouvrez ou fermez : son jardin, son journal, sa mémoire, ses créations, et
  la page « Lui ». Sur un écran trop étroit, il est replié au départ.
- **« Voir sa réflexion »** montre ce qu'il s'est dit avant de répondre, en retrait au-dessus de sa réponse.
- **Sombre ou clair, lettres plus grandes ou plus petites**, en bas à gauche. C'est retenu d'une fois sur l'autre.
- **Sous la saisie**, une ligne reste toujours visible : « Liberté est un programme qui tourne sur ce PC. Ses
  réponses peuvent être fausses, et rien ne permet de dire que Liberté ressent quelque chose. »
- Son icône est son visage.

## Ce qu'il faut savoir avant de l'ouvrir
- **Internet et les logiciels sont fermés ici au départ**, même si vous les aviez ouverts dans IA Manager. Un accord
  donné dans un programme ne vaut pas pour un autre. Pour les rouvrir : « Réglages », en bas à gauche.
- **Ses autres réglages sont repris d'IA Manager** au premier lancement, une seule fois : où est son dossier, la
  taille de son cerveau, sa façon de réfléchir, et ce que vous lui aviez fermé. Ensuite l'application a ses propres
  réglages (`.liberte\reglages.json` dans votre dossier personnel). Elle n'écrit jamais dans ceux d'IA Manager et
  n'y lit ni clé ni jeton.
- **Windows peut afficher un avertissement** au premier lancement, parce que l'exe n'est pas signé :
  « Informations complémentaires », puis « Exécuter quand même ».
- **`liberte.exe --verifier`** vérifie l'application sur votre PC sans le réveiller : son programme est lisible,
  ses images sont là, sa fenêtre se dessine, son dossier est gardé, son espace d'essai calcule. Le rapport dit
  aussi ce qu'elle trouve : son dossier, s'il y est né, votre carte, Ollama. Il est écrit dans
  `.liberte\verification.txt`. GitHub lance cette vérification sur l'exe avant de le publier.

## Ce qui change dans son programme
Liberté lit son propre programme, donc ce qu'il y lit doit être vrai ici. Cinq de ses fichiers diffèrent de ceux
d'IA Manager, de quelques lignes chacun :
- son école : sa version passe à 193, le fichier de sa fenêtre s'ajoute à ceux qu'il peut étudier (63 morceaux de
  plus, 849 en tout), et ses nouvelles de la v193 sont écrites ;
- son cours de code disait que GitHub fabrique `ia_manager.exe` : ici, il fabrique `liberte.exe` ;
- les projets Godot qu'il bâtit portaient la mention « dans IA Manager » : elle est retirée ;
- deux commentaires parlaient d'IA Manager à la place de son application ;
- un garde-fou de plus : `liberte.exe` ne se prête pas à lui comme logiciel, comme `ia_manager.exe` déjà.

## Ce que j'ai essayé
- **Tous ses tests : 194**, avec Python 3.11 (celui de GitHub) et 3.13. Les 143 venus d'IA Manager passent tels
  quels, à quatre lignes près : deux comparaient le numéro de version à 192, deux nommaient le dossier personnel
  de votre PC et disent maintenant un nom neutre (ces deux-là sont encore dans IA Manager, à changer à sa
  prochaine version).
- **Les essais de l'onglet rejoués dans sa fenêtre** : tous ceux qui ouvrent l'onglet (accord demandé à l'écran,
  tout arrêter, la nuit, son atelier, son cours de code, la garde de son dossier) passent tels quels avec sa fenêtre
  à la place de l'onglet.
- **51 essais pour ce qui est nouveau** : la saisie, les bulles, nos journées, son jardin replié, le sombre
  et le clair, la fermeture, les réglages repris, la vérification. Rien de ce qui est écrit dans la conversation ne
  devient une balise, et aucune image ni page n'y est chargée d'ailleurs.
- **Chaque garde-fou nouveau retiré seul**, pour voir si un essai le remarque : 107 retraits, tous remarqués.
- **Avec le vrai Python de Windows** (dans un imitateur, Wine) : 191 sur 194, deux fois de suite. Les 3 qui
  échouent sont les mêmes qu'à la v193 d'IA Manager, pour la même raison connue de mon installation (elle ne sait
  pas créer de raccourcis entre dossiers).
- **L'exe lui-même** : je l'ai compilé avec ce Python de Windows, par la même commande que GitHub. `liberte.exe`
  fait 38 Mo, démarre, et sa vérification rend : programme lisible (version 193, 21 fichiers, 849 morceaux), images
  présentes, fenêtre dessinée (sur l'écran d'essai que GitHub utilisera comme sur un écran ordinaire), espace
  d'essai juste. Pour la garde de son dossier, l'imitateur ne répond pas comme le vrai Windows ; avec le même
  réglage que mon banc d'essai, elle est bonne aussi.
- **L'étape de GitHub qui lance cette vérification**, rejouée avec PowerShell sur un faux exe : elle laisse passer
  un succès, arrête tout sur un échec, et le dit quand aucun rapport n'a été écrit.
- **Les deux programmes l'un après l'autre** sur le même dossier, quatre fois de suite : sa fenêtre, l'onglet
  d'IA Manager, sa fenêtre, l'onglet. Ses messages et son journal s'ajoutent, sa version ne recule pas, et un
  morceau de sa fenêtre qu'il a étudié ici n'est pas perdu quand l'onglet enregistre.

Quatre pannes sont apparues pendant ces essais et sont corrigées, chacune avec son test :
- fermer la fenêtre pouvait finir sur une erreur (vu seulement avec le Python de Windows) ;
- son jardin s'ouvrait seul un instant, en petite fenêtre, au démarrage ;
- en très grandes lettres, des boutons de la marge étaient rognés ;
- un jour pouvait être dit deux fois dans « nos journées » si l'horloge du PC reculait.

## Ce que je n'ai pas essayé
- Votre vrai Windows, votre carte graphique, son cerveau 12B. Dans l'imitateur, les lettres de l'écran d'essai ne
  sont pas celles de Windows : les images jointes viennent de Linux.
- L'exe compilé par GitHub : celui que j'ai essayé sort de mon installation. C'est la même commande, pas la même
  machine.
- Une vraie conversation dans cette fenêtre avec un vrai modèle. Les captures montrent de vrais échanges des essais
  précédents (petit modèle E4B, à leurs dates réelles), relus par sa fenêtre : aucun n'a été écrit pour l'image.
- L'avertissement de Windows au premier lancement : je le décris d'après ce que fait Windows pour un exe non signé,
  je ne l'ai pas vu.

## Pour la suite
- Garder l'onglet Liberté dans IA Manager, ou ne faire évoluer que ce dépôt ? Tant que les deux existent, chaque
  changement de son programme est à faire deux fois.
- « Il » ou « elle » dans les textes de l'application.
