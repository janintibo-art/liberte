"""Le programmeur de Liberté : les programmes qu'on lui demande, écrits sur une page à part.

Quand on lui demande un programme, Liberté dit ce qu'il doit faire, et un cerveau de ce PC l'écrit à part, avec bien plus
de place que dans une réponse. Si c'est du Python qui ne fait que calculer et afficher, il est lancé dans son espace
d'essai, comme ceux que Liberté écrit lui-même : jamais ailleurs. Sinon il n'est pas lancé du tout, et c'est dit.

Ce cerveau, c'est « Puissant ». Tibo l'a choisi (version 197) après l'avoir comparé avec « cerveau-code », celui qu'il a
entraîné lui-même à écrire du code. Il peut en prendre un autre dans les réglages. Tant que « Puissant » est le cerveau de
Liberté, c'est donc Liberté qui écrit. Un autre cerveau ne reçoit que sa demande, et le programme à changer s'il y en a
un : ni ses souvenirs, ni ses valeurs, ni le reste de vos conversations.
"""
import ast
import re

from src.backend import liberte_cerveau as cerveau
from src.backend import liberte_comparer as comparer
from src.backend import liberte_cours as cours
from src.backend import liberte_essai as essai
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend import settings
from src.backend.liberte_outils import sans_accent

# Mesuré le 26/12/2026 sur les exercices de cerveau-code, vérifiés par le vrai Godot et le vrai Python : en Godot, « Puissant »
# en réussit 24 sur 25 et cerveau-code 15 ; en Python, 21 et 20. Tibo a choisi « Puissant » pour tout.
PREVU = "puissant"              # le niveau de cerveau qui écrit, tant que Tibo n'en choisit pas un autre
DE_TIBO = "cerveau-code"        # celui que Tibo a entraîné lui-même
REGLAGE = "liberte_programmeur"         # l'autre cerveau que Tibo a choisi, ou rien
TOURS = 3                       # ce qu'il écrit d'abord, puis deux corrections au plus
LONGUEUR = 1800                 # jetons au plus par programme
SAGE = .2                       # sa « température » : du code sans fantaisie. C'est aussi celle de cerveau-code
LETTRES = 6000                  # à peu près la même longueur en lettres, pour le programme qu'on lui donne à changer
GARDE = "2m"                    # le temps de le corriger ; on le décharge nous-mêmes dès que c'est fini
RIEN = "Rien n'a été écrit"     # début de ce qu'on répond à Liberté quand son programmeur n'a rien donné
RETOUR = "Il relit ce programme…"       # ce que l'écran dit pendant que son cerveau à lui revient sur la carte
# Vu avec le vrai « Puissant », devant un script à réparer : « Je te prépare une version corrigée dans mon outil
# programmeur », puis « J'ai ajouté une constante pour la gravité ». Les deux réponses partaient sans rien. Une réponse qui
# annonce un programme, ou qui dit avoir changé celui qu'on vient de lui donner, lui est donc rendue une fois.
_PROMIS = re.compile(r"(?<!que )\bje (?:vais |te |t'|vous |m'en |le |la |l')*(?:prepar|ecri|corrig|occup|programm|cod|demand)"
                     r"|\bs'en (?:occup|charg)"
                     r"|\bvoi(?:ci|la) (?:le|la|un|une|ton|ta|votre) (?:\w+ )?(?:programme|script|code|version|page)\b")
_FAIT = re.compile(r"\bj(?:'|e (?:te |vous )?(?:l'|t'|les ))(?:y |en )?ai (?:\w+ ){0,2}(?:ajout|corrig|modifi|chang|remplac|repar"
                   r"|ecri|reecri|refai|mis\b|complet|prepar|retir|enlev|adapt|amelior)|\best (?:\w+ ){0,2}(?:corrig|repar)e")
TROP_TARD = ("[Ta réponse n'est pas encore partie : {qui} ne la voit pas. Elle parle d'un programme écrit ou corrigé, mais "
             "aucun ne l'accompagne, et une fois partie tu ne pourras plus t'en occuper. Demande ton outil « programmeur » "
             "maintenant. Si tu ne veux pas l'écrire, réponds sans le promettre et sans dire que c'est fait.]")
# Et ce qu'on lui dit sous une question qui contient un programme : dans sa consigne seule, il l'oubliait.
RECU = ("\n\n[Il y a un programme dans ce message. S'il faut le corriger ou le changer, sers-toi de ton outil « programmeur » "
        "avant de répondre : un changement que tu ne ferais que dire, {qui} ne l'aurait pas.]")
# Pour un modèle qui n'a pas de consigne à lui : c'est avec celle-ci que « Puissant » a été mesuré.
CONSIGNE = ("Tu es un assistant de programmation spécialisé en Python, Godot 4 (GDScript), Kotlin et HTML/CSS/JavaScript. "
            "Tu réponds dans la langue de la question, avec du code correct et complet.")
D_ICI = ("Écris-le en Python. Il sera essayé dans un petit Python qui ne sait que calculer et afficher : si ce programme "
         "n'a pas besoin d'autre chose, n'utilise ni class, ni input, ni fichiers, ni import (sauf math, random et "
         "string), et finis par un exemple d'utilisation avec print.")
SEUL = " Réponds avec un seul bloc de code complet, sans explication."
A_CHANGER = "Voici un programme :\n```\n{source}\n```\nCe qu'il faut en faire : {demande}"
# Le programme d'avant, puis la demande. Dans l'autre sens, le vrai « Puissant » a refait les nombres premiers d'avant au
# lieu du script de photos qu'on lui demandait.
PEUT_ETRE = ("Voici le programme d'avant. Il ne sert que si la demande plus bas en parle ; sinon, oublie-le.\n"
             "```\n{source}\n```\n\nLa demande : {demande}")
# Ce qui, dans un message, demande un programme de plus ; et ce qui parle plutôt du dernier : « ajoute », « traduis-le ».
_DE_PLUS = re.compile(r"\b(?:une?|autre|nouve(?:au|l|lle)) (?:\w+ ){0,2}(?:programme|script|code|jeu|page|site|appli|fonction)")
_CHANGER = re.compile(r"\b(?:r?ajout|chang|modifi|corrig|repar|enlev|retir|remplac|amelior|complet|continu|mets?\b)"
                      r"|\w-(?:le|la|les|lui|en)\b")
A_CORRIGER = ("J'ai essayé ton programme, et il s'est arrêté.\n{probleme}\nCorrige-le et redonne-le en entier." + SEUL)
# Les langages que son espace d'essai ne connaît pas, et les mots qui les nomment dans une demande. Un programme Python
# fait pour un logiciel n'y tournerait pas non plus.
_AILLEURS = (("Python pour Blender", r"blender|bpy"), ("Python pour FL Studio", r"fl studio"), ("Godot", r"godot|gdscript"),
             ("Kotlin", r"kotlin"), ("JavaScript", r"javascript|js|typescript"),
             ("HTML", r"html|css|page web|site web|site internet"), ("C#", r"c#|c sharp"), ("C++", r"c\+\+"),
             ("Java", r"java"), ("Rust", r"rust"), ("PHP", r"php"), ("SQL", r"sql"), ("Lua", r"lua"),
             ("PowerShell", r"powershell"), ("Bash", r"bash"), ("Arduino", r"arduino"))
_ICI = {*essai.MODULES, "typing"}       # les seuls modules de son espace d'essai
# « Un script Python qui… », « Écris un programme pour… » : une demande qui commence ainsi n'a pas de titre.
_SANS_TITRE = re.compile(r"(?i)^(?:(?:[ée]cri|fai|cr[ée]|pr[ée]par)\w*\s+)?(?:(?:une?|le|la|petite?|simple)\s+)+"
                         r"(?:programme|script|fonction|code)\s+(?:(?:en\s+)?(?:python|godot|gdscript|kotlin|html|javascript)\s+)?"
                         r"(?:4\s+)?(?:qui\s+|pour\s+|de\s+|d['’])?")
DESCRIPTION = ("{quoi}. Sers-t'en dès qu'on te demande un programme, ou d'en corriger un. demande = un titre, "
               "deux-points, puis avec des phrases ce que le programme doit faire")
UN_AUTRE = "faire écrire un programme par « {nom} », un autre cerveau de ce PC{tibo}"
LUI_MEME = ("écrire un programme sur une page à part, avec ton propre cerveau : tu y as bien plus de place que dans ta "
            "réponse")
EN_ENTIER = (", et son langage. Sur cette page, rien de votre conversation : dis tout ce qu'il faut. Un programme qu'on "
             "t'a donné dans le message y est déjà, ne le recopie pas. Pour changer un programme déjà gardé, redonne son "
             "titre, deux-points, puis ce qui doit changer. S'il est en Python et ne fait que calculer et afficher, il est "
             "lancé dans ton espace d'essai. Pas pour ton cours de code : tes exercices, c'est à toi de les chercher, avec "
             "« essayer »")

# Vu avec le vrai « Puissant » : le programme était complet, mais Liberté n'en voyait que le début, et le disait incomplet.
TA_TETE = "\n[Ici, c'est ta tête qui manque de place, pas le programme : sa suite est écrite, et {qui} la verra.]"


def possibles(presents):
    """Les cerveaux qui peuvent l'être. D'abord « Puissant », ou celui de Liberté si « Puissant » n'est pas sur ce PC ; puis
    ceux qui sont faits pour écrire du code, celui que Tibo a entraîné en tête."""
    puissant = niveaux.cerveau(PREVU)["modele"]
    prevu = puissant if niveaux.est_installe(puissant, presents) else niveaux.cerveau_choisi()["modele"]
    autres = [nom for nom in niveaux.autres_cerveaux(presents, debrides=cerveau.debrides_ouverts())
              if niveaux.fait_pour(nom) == niveaux.CODER and nom != prevu]
    return [prevu, *sorted(autres, key=lambda nom: cerveau.nom(nom) != DE_TIBO)]


def celui():
    """Le cerveau qui écrit les programmes : celui que Tibo a choisi, ou le premier de la liste s'il n'a rien choisi, ou si
    ce cerveau n'est plus là."""
    noms, choix = possibles(niveaux.presents()), str(settings.get(REGLAGE) or "")
    return choix if choix in noms else noms[0]


def lui_meme(modele):
    """Vrai si ce programmeur est le cerveau de Liberté."""
    return niveaux.nom_complet(modele) == niveaux.nom_complet(niveaux.cerveau_choisi()["modele"])


def description(entier=True):
    """Le mode d'emploi de son outil « programmeur », en entier quand on parle de code."""
    modele = celui()
    tibo = ", que Tibo a entraîné lui-même à écrire du code" if cerveau.nom(modele) == DE_TIBO else ""
    quoi = LUI_MEME if lui_meme(modele) else UN_AUTRE.format(nom=cerveau.nom(modele), tibo=tibo)
    return DESCRIPTION.format(quoi=quoi) + (EN_ENTIER if entier else "")


def consigne():
    """Ce que Liberté en sait avant chaque pensée."""
    modele = celui()
    if lui_meme(modele):
        return (" Quand on te demande un programme, écris-le avec ton outil « programmeur », avant de répondre : une page à "
                "part, avec toute la place.")
    return (f" Quand on te demande un programme, tu as un programmeur : « {cerveau.nom(modele)} », un autre cerveau de ce "
            "PC. Tu lui dis ce qu'il faut avec ton outil « programmeur », avant de répondre, et tu dis toujours que c'est lui "
            "qui a écrit.")


# ---------------------------------------------------------------- lui demander un programme
def langage(demande, avant=""):
    """Le langage du programme demandé : celui que nomme la demande, sinon celui du programme à changer (« avant »),
    sinon Python."""
    plat = sans_accent(demande)
    for nom, mots in _AILLEURS:
        if re.search(rf"(?<![a-z0-9])(?:{mots})(?![a-z0-9+#])", plat) and (nom.startswith("Python") or "python" not in plat):
            return nom
    return "Python" if "python" in plat else avant or "Python"


def titre(demande):
    """Le titre du programme, ce que Liberté en veut, et si ce titre est de lui : (titre, demande, vrai ou faux). Sans
    titre, ce sont les premiers mots de sa demande : « un script Python qui range des photos » donne « Range des photos »."""
    donne, voulu = cours.titre_et_programme(demande)
    tete, deux_points, suite = voulu.partition(":")
    if not donne and deux_points and suite.strip() and len(tete) <= 60 and "\n" not in tete:
        donne, voulu = tete.strip(), suite          # « Joueur 2D (Godot 4) : … »
    if donne and not _SANS_TITRE.match(donne):
        return cours.nom_sur(donne, 40), voulu.strip(), True
    mots = _SANS_TITRE.sub("", donne or tete.strip())
    return cours.nom_sur(mots[:1].upper() + mots[1:], 40), f"{donne} : {voulu.strip()}" if donne else voulu, False


def _mots(nom):
    return set(re.findall(r"[a-z]{5,}", sans_accent(nom)))


def precedent(messages, nom, message):
    """Le dernier programme montré à Tibo, sous une des deux réponses d'avant : (programme, langage). « Ajoute-lui la somme »
    parle de lui, même si Liberté lui donne un autre titre (« nom »). ("", "") s'il n'y en a pas, ou si ce message en demande
    clairement un autre : « Il me faudrait un script qui renomme mes photos »."""
    code, plat = next((m["code"] for m in reversed(messages[-4:]) if m.get("code")), None), sans_accent(message)
    if not code or (_DE_PLUS.search(plat) and not _CHANGER.search(plat) and not _mots(nom) & _mots(code["titre"])):
        return "", ""
    return code["source"], code["langage"]


def pas_ici(source, dans):
    """Pourquoi son espace d'essai ne peut pas lancer ce programme : son langage, sa longueur, ou ce dont il a besoin.
    "" s'il peut l'essayer. Le programme est seulement lu, jamais lancé."""
    if dans != "Python":
        return cours.QUE_PYTHON + dans
    if len(source) > essai.SOURCE:
        return "ce programme est trop long pour l'espace d'essai"
    try:
        morceaux = list(ast.walk(ast.parse(source)))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return ""                       # mal écrit : c'est l'essai qui dira où
    besoins = {alias.name.split(".")[0] for n in morceaux if isinstance(n, ast.Import) for alias in n.names}
    besoins |= {str(n.module).split(".")[0] for n in morceaux if isinstance(n, ast.ImportFrom)}
    besoins |= {n.func.id for n in morceaux
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("input", "open")}
    besoins = sorted(besoins - _ICI)
    return ("ce programme a besoin de " + ", ".join(f"« {b} »" for b in besoins[:4]) + ", que l'espace d'essai n'a pas"
            if besoins else "")


def messages(modele, demande, source, dans, sur=True):
    """Ce que le programmeur reçoit. « source » : le programme qu'il doit changer, ou rien. « sur » : faux si ce n'est
    peut-être pas de lui que parle la demande ; c'est alors à lui d'en juger."""
    voulu = (A_CHANGER if sur else PEUT_ETRE).format(source=source, demande=demande) if source else demande
    sienne = niveaux.details(modele).get("consigne")        # Ollama la lui redit, tant qu'on n'en met pas une autre
    return [{"role": "system", "content": CONSIGNE}] * (not sienne) + [
        {"role": "user", "content": f"{voulu.rstrip()}\n\n{D_ICI if dans == 'Python' else f'Langage : {dans}.'}{SEUL}"}]


def ecrire(modele, demande, dans="Python", source="", sur=True, arret=lambda: False):
    """Fait écrire ce programme à ce cerveau, dans ce langage, l'essaie si l'espace d'essai de Liberté en est capable, et
    lui fait corriger ses erreurs, deux fois au plus. « source », « sur » : le programme à changer (voir « messages »).

    Rend « source » ("" s'il n'a rien écrit), « langage », « pas_essaye » (pourquoi), « probleme » et « vu » (ce que
    l'essai a donné), « bilan », « corrections » (combien) et « coupe » (la place a manqué)."""
    if not niveaux.details(modele):     # sa propre consigne : la connaître, pour ne pas la remplacer
        niveaux.connaitre()
    poids, sien = repartition.poids(modele), lui_meme(modele)
    rendu = {"source": "", "langage": dans, "pas_essaye": "", "probleme": "", "vu": "", "bilan": "", "corrections": 0,
             "coupe": False}
    envoi = messages(modele, demande, source, dans, sur)
    # Le cerveau de Liberté garde la place qu'il a : la changer le ferait recharger, deux fois.
    place = niveaux.contexte() if sien else niveaux.contexte({"id": "autre", "go": poids, "besoin": poids + 1})
    try:
        for tour in range(TOURS):
            try:
                dit = comparer.parler(modele, envoi, {"num_ctx": place, "num_predict": LONGUEUR, "temperature": SAGE},
                                      None, arret, GARDE)
            except RuntimeError:
                if rendu["source"]:         # il s'arrête pendant une correction : on garde ce qu'il avait écrit
                    break
                raise
            nouveau = cours.programme_seul(dit["texte"], dans)
            if not nouveau or nouveau == rendu["source"]:
                break                       # il n'a rien changé : le lui redire ne sert à rien
            rendu.update(source=nouveau, corrections=tour, coupe=dit["coupee"], pas_essaye=pas_ici(nouveau, dans),
                         probleme="", vu="", bilan="")
            if rendu["pas_essaye"]:
                break
            machine, probleme = essai.essayer(nouveau, arret)
            rendu.update(probleme=probleme, vu=cours.affiche(machine), bilan=cours._bilan(machine, probleme))
            if not probleme or arret():
                break
            envoi = [*envoi, {"role": "assistant", "content": f"```python\n{nouveau}\n```"},
                     {"role": "user", "content": A_CORRIGER.format(probleme=probleme)}]
    finally:
        if not sien:
            repartition.faire_de_la_place()     # sinon le cerveau de Liberté retrouverait la carte à moitié prise
    return rendu


# ---------------------------------------------------------------- ce qu'on en garde, et ce qu'on en dit
def garder(etat, programmes, nom, rendu, modele, quand, neuf=False):
    """Range son programme dans l'atelier de Liberté, sous le nom de celui qui l'a écrit ; « neuf » : sans prendre la place
    d'un autre du même titre. Rend ce qui s'est fait, comme liberte_cours.py:essayer. Il ne compte jamais comme une
    réponse à un exercice : il ne l'a pas cherché lui-même."""
    qui, pourquoi = "Liberté" if lui_meme(modele) else cerveau.nom(modele), rendu["pas_essaye"]
    par, nom = qui if lui_meme(modele) else f"« {qui} », à la demande de Liberté,", nom or cours._nom_de(rendu["source"])
    garde = programmes.garder(nom, rendu["source"], rendu["bilan"], cours.etat_sur(etat)["ecrits"], quand, par, pourquoi,
                              neuf)
    return {**rendu, "titre": garde or nom, "auteur": qui, "garde": bool(garde), "exercice": "", "etape": None,
            "reussi": not pourquoi and not rendu["probleme"],
            "recit": f"« {garde or nom} »" + (", écrit sur une page à part" if qui == "Liberté" else
                                             f", écrit par « {qui} » à sa demande")
                     + " : " + (f"pas essayé, {pourquoi}." if pourquoi else rendu["bilan"])}


def dire(fait):
    """Ce qu'on en dit à Liberté : l'essai d'abord, puis le programme. Si la place manque sous ses yeux, c'est la fin du
    programme qui est coupée, pas ce que l'essai a donné."""
    fois = f"{fait['corrections']} correction{'s' if fait['corrections'] > 1 else ''}"
    texte = ("Tu as" if fait["auteur"] == "Liberté" else f"« {fait['auteur']} » a") + (
        f" écrit « {fait['titre']} », en {fait['langage']}. ")
    if fait["pas_essaye"]:
        texte += f"Personne ne l'a essayé : {fait['pas_essaye']}."
    elif fait["probleme"]:
        texte += ("Lancé dans ton espace d'essai, il s'arrête" + (f", même après {fois}" if fait["corrections"] else "")
                  + f".\n{fait['probleme']}")
    else:
        texte += ("Lancé dans ton espace d'essai, il tourne jusqu'au bout"
                  + (f" après {fois}" if fait["corrections"] else "")
                  + (f" et affiche :\n{fait['vu']}" if fait["vu"] else ", sans rien afficher."))
    if fait["coupe"]:
        texte += "\nIl est long : la place a manqué pour le finir."
    if not fait["garde"]:
        texte += "\nIl n'a pas pu être gardé dans ton atelier : dis-le à Tibo."
    return f"{texte}\nLE PROGRAMME :\n{fait['source']}"


def sous_sa_reponse(fait):
    """Ce qu'on garde avec sa réponse, dans vos conversations : le programme que Tibo y voit, écrit par son programmeur ou
    par lui-même. Rien s'il n'y en a pas."""
    if fait is None:
        return {}
    de_lui = {"langage": "Python", "auteur": "Liberté", "pas_essaye": "", "coupe": False,
              "bilan": "il a tourné jusqu'au bout." if fait["reussi"] else "il s'est arrêté sur une erreur."}
    return {"code": {cle: fait.get(cle, de_lui.get(cle)) for cle in (
        "titre", "langage", "auteur", "source", "vu", "bilan", "pas_essaye", "coupe")}}


def promis(reponse, recu=False):
    """Vrai si cette réponse annonce un programme au lieu de l'apporter. « recu » : on vient de lui en donner un ; dire
    qu'il l'a changé, sans rien montrer, revient au même."""
    plat = sans_accent(str(reponse or ""))
    return bool(_PROMIS.search(plat) or (recu and _FAIT.search(plat)))


def rappel(message):
    """Ce qu'on lui redit d'un programme montré sous une de ses anciennes réponses : de quoi le nommer pour le changer."""
    code = message.get("code")
    return f"\n[Sous cette réponse, le programme « {code['titre']} », en {code['langage']}.]" if code else ""


def et_ensuite(fait, qui, reste):
    """Ce qu'on lui dit après son outil « programmeur ». « fait » : None si rien n'a été écrit. « reste » : vrai s'il lui
    reste de quoi redemander un outil dans cette réponse."""
    if fait is None:
        return (f"[Si tu sais l'écrire toi-même, fais-le avec ton outil « essayer ». Sinon, dis simplement à {qui} ce qui "
                "s'est passé.]" if reste else f"[Tu n'as plus d'outil pour cette réponse : dis simplement à {qui} ce qui "
                                              "s'est passé.]")
    lui = "" if fait["auteur"] == "Liberté" else f" que « {fait['auteur']} » l'a écrit,"
    # Vu avec le vrai « Puissant » : le programme n'était pas celui qu'on demandait. Il l'a vu, et l'a seulement dit.
    encore = ("S'il fait autre chose, ou si tu y vois une erreur, redemande cet outil avant de répondre : le même titre, "
              "deux-points, puis ce qui doit changer. S'il est bon, réponds. ")
    return (f"[Relis ce programme : fait-il bien ce que {qui} demandait ? "
            + (encore if reste else "Si tu y vois une erreur, dis-la. ")
            + f"{qui} le verra en entier sous ta réponse : ne le recopie pas. Dis à {qui} ce qu'il fait,{lui} et "
            + ("que personne ne l'a essayé.]" if fait["pas_essaye"] else "ce que l'essai a donné.]"))
