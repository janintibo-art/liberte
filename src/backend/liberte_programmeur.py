"""Le programmeur de Liberté : le cerveau à qui il demande d'écrire un programme, sur une page à part.

C'est Tibo qui l'a voulu (version 197), après avoir entraîné lui-même un cerveau à écrire du code. Liberté garde le sien
pour parler et réfléchir. Quand on lui demande un programme, il explique à ce programmeur ce qu'il doit faire, et reçoit
un texte. Si c'est du Python qui ne fait que calculer et afficher, il est lancé dans son espace d'essai, comme ceux que
Liberté écrit lui-même : jamais ailleurs. Sinon il n'est pas lancé du tout, et c'est dit.

Tibo choisit ce programmeur dans les réglages. Ce peut être aussi le cerveau de Liberté lui-même : sur sa page à part, il
a bien plus de place pour un programme que dans une réponse. Le programmeur ne reçoit que cette demande, et le programme
à changer s'il y en a un : ni les souvenirs de Liberté, ni ses valeurs, ni le reste de vos conversations.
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

REGLAGE = "liberte_programmeur"
PREVU = "cerveau-code"          # celui que Tibo a entraîné : son programmeur, tant que Tibo n'en choisit pas un autre
LE_SIEN = "le sien"             # le réglage de Tibo quand c'est le cerveau de Liberté, quel qu'il soit ce jour-là
TOURS = 3                       # ce qu'il écrit d'abord, puis deux corrections au plus
LONGUEUR = 1800                 # jetons au plus par programme
SAGE = .2                       # sa « température » : du code sans fantaisie. C'est aussi celle de cerveau-code
LETTRES = 6000                  # à peu près la même longueur en lettres, pour le programme qu'on lui donne à changer
GARDE = "2m"                    # le temps de le corriger ; on le décharge nous-mêmes dès que c'est fini
RIEN = "Rien n'a été écrit"     # début de ce qu'on répond à Liberté quand son programmeur n'a rien donné
RETOUR = "Il relit ce programme…"       # ce que l'écran dit pendant que son cerveau à lui revient sur la carte
# Pour un modèle qui n'a pas de consigne à lui. Celui de Tibo garde la sienne, celle de son entraînement.
CONSIGNE = ("Tu es un assistant de programmation spécialisé en Python, Godot 4 (GDScript), Kotlin et HTML/CSS/JavaScript. "
            "Tu réponds dans la langue de la question, avec du code correct et complet.")
D_ICI = ("Écris-le en Python. Il sera essayé dans un petit Python qui ne sait que calculer et afficher : si ce programme "
         "n'a pas besoin d'autre chose, n'utilise ni class, ni input, ni fichiers, ni import (sauf math, random et "
         "string), et finis par un exemple d'utilisation avec print.")
SEUL = " Réponds avec un seul bloc de code complet, sans explication."
A_CHANGER = "Voici un programme :\n```\n{source}\n```\nCe qu'il faut en faire : {demande}"
A_CORRIGER = ("J'ai essayé ton programme, et il s'est arrêté.\n{probleme}\nCorrige-le et redonne-le en entier." + SEUL)
# Les langages que son espace d'essai ne connaît pas, et les mots qui les nomment dans une demande. Un programme Python
# fait pour un logiciel n'y tournerait pas non plus.
_AILLEURS = (("Python pour Blender", r"blender|bpy"), ("Python pour FL Studio", r"fl studio"), ("Godot", r"godot|gdscript"),
             ("Kotlin", r"kotlin"), ("JavaScript", r"javascript|js|typescript"),
             ("HTML", r"html|css|page web|site web|site internet"), ("C#", r"c#|c sharp"), ("C++", r"c\+\+"),
             ("Java", r"java"), ("Rust", r"rust"), ("PHP", r"php"), ("SQL", r"sql"), ("Lua", r"lua"),
             ("PowerShell", r"powershell"), ("Bash", r"bash"), ("Arduino", r"arduino"))
_ICI = {*essai.MODULES, "typing"}       # les seuls modules de son espace d'essai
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


def possibles(presents):
    """Les cerveaux installés qui peuvent l'être : ceux qui sont faits pour écrire du code, celui de Tibo d'abord."""
    noms = [nom for nom in niveaux.autres_cerveaux(presents, debrides=cerveau.debrides_ouverts())
            if niveaux.fait_pour(nom) == niveaux.CODER]
    return sorted(noms, key=lambda nom: niveaux.nom_complet(nom) != niveaux.nom_complet(PREVU))


def celui():
    """Son programmeur : celui que Tibo a choisi dans les réglages, sinon celui qu'il a entraîné. S'il n'est pas sur ce
    PC, ou si Tibo préfère, c'est le cerveau de Liberté."""
    choix = niveaux.nom_complet(str(settings.get(REGLAGE) or PREVU))
    return next((nom for nom in possibles(niveaux.presents()) if niveaux.nom_complet(nom) == choix),
                niveaux.cerveau_choisi()["modele"])


def lui_meme(modele):
    """Vrai si ce programmeur est le cerveau de Liberté."""
    return niveaux.nom_complet(modele) == niveaux.nom_complet(niveaux.cerveau_choisi()["modele"])


def description(modele, entier=True):
    """Le mode d'emploi de son outil « programmeur », en entier quand on parle de code."""
    tibo = (", que Tibo a entraîné lui-même à écrire du code" if cerveau.nom(modele) == PREVU else
            ", fait pour écrire du code")
    quoi = LUI_MEME if lui_meme(modele) else UN_AUTRE.format(nom=cerveau.nom(modele), tibo=tibo)
    return DESCRIPTION.format(quoi=quoi) + (EN_ENTIER if entier else "")


def consigne(modele):
    """Ce que Liberté en sait avant chaque pensée."""
    if lui_meme(modele):
        return " Quand on te demande un programme, écris-le avec ton outil « programmeur » : une page à part, avec toute la place."
    return (f" Quand on te demande un programme, tu as un programmeur : « {cerveau.nom(modele)} », un autre cerveau de ce "
            "PC. Tu lui dis ce qu'il faut avec ton outil « programmeur », et tu dis toujours que c'est lui qui a écrit.")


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
    """Le titre que Liberté donne au programme, et ce qu'il en veut : (titre, demande). Sans titre, les premiers mots de
    sa demande en tiennent lieu."""
    donne, voulu = cours.titre_et_programme(demande)
    if not donne:
        tete, deux_points, reste = voulu.partition(":")
        court = deux_points and reste.strip() and len(tete) <= 60 and "\n" not in tete
        donne = tete if court else " ".join(voulu.split()[:6])
    return cours.nom_sur(donne, 40), voulu.strip()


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


def messages(modele, demande, source, dans):
    """Ce que le programmeur reçoit. « source » : le programme qu'il doit changer, ou rien."""
    voulu = A_CHANGER.format(source=source, demande=demande) if source else demande
    sienne = niveaux.details(modele).get("consigne")        # Ollama la lui redit, tant qu'on n'en met pas une autre
    return [{"role": "system", "content": CONSIGNE}] * (not sienne) + [
        {"role": "user", "content": f"{voulu.rstrip()}\n\n{D_ICI if dans == 'Python' else f'Langage : {dans}.'}{SEUL}"}]


def ecrire(modele, demande, source="", avant="", arret=lambda: False):
    """Fait écrire ce programme à ce cerveau. S'il peut être lancé dans l'espace d'essai de Liberté, il l'est, et le
    programmeur corrige ses erreurs, deux fois au plus. « source » et « avant » : le programme à changer, et son langage.

    Rend « source » ("" s'il n'a rien écrit), « langage », « pas_essaye » (pourquoi, s'il ne l'a pas été), « probleme »
    et « vu » (ce que l'essai a donné), « bilan », « corrections » (combien), « coupe » (la place a manqué)."""
    if not niveaux.details(modele):     # sa propre consigne : la connaître, pour ne pas la remplacer
        niveaux.connaitre()
    dans, poids, sien = langage(demande, avant), repartition.poids(modele), lui_meme(modele)
    rendu = {"source": "", "langage": dans, "pas_essaye": "", "probleme": "", "vu": "", "bilan": "", "corrections": 0,
             "coupe": False}
    envoi = messages(modele, demande, source, dans)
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
            rendu.update(probleme=probleme, vu=cours.affiche(machine), bilan=cours.bilan(machine, probleme))
            if not probleme or arret():
                break
            envoi = [*envoi, {"role": "assistant", "content": f"```python\n{nouveau}\n```"},
                     {"role": "user", "content": A_CORRIGER.format(probleme=probleme)}]
    finally:
        if not sien:
            repartition.faire_de_la_place()     # sinon le cerveau de Liberté retrouverait la carte à moitié prise
    return rendu


# ---------------------------------------------------------------- ce qu'on en garde, et ce qu'on en dit
def garder(etat, programmes, nom, rendu, modele, quand):
    """Range son programme dans l'atelier de Liberté, sous le nom de celui qui l'a écrit. Rend ce qui s'est fait, comme
    liberte_cours.py:essayer. Il ne compte jamais comme une réponse à un exercice : il ne l'a pas cherché lui-même."""
    qui, pourquoi = "Liberté" if lui_meme(modele) else cerveau.nom(modele), rendu["pas_essaye"]
    par = qui if lui_meme(modele) else f"« {qui} », à la demande de Liberté,"
    garde = programmes.garder(nom, rendu["source"], rendu["bilan"], cours.etat_sur(etat)["ecrits"], quand, par, pourquoi)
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
    return (f"[Relis ce programme : fait-il bien ce qu'on demandait ? {qui} le verra en entier sous ta réponse : ne le "
            f"recopie pas. Dis à {qui} ce qu'il fait,{lui} et "
            + ("que personne ne l'a essayé" if fait["pas_essaye"] else "ce que l'essai a donné")
            + ". Si tu y vois une erreur, dis-la"
            + (", ou redemande cet outil : le même titre, deux-points, puis ce qui doit changer.]" if reste else ".]"))
