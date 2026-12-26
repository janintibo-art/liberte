"""Le partage de son cerveau entre les deux mémoires du PC : celle de la carte graphique, et la mémoire vive.

Un modèle est fait de couches, posées l'une sur l'autre. Sur la carte graphique, elles vont très vite. Quand la carte
est pleine, Ollama met le reste dans la mémoire vive, où c'est le processeur qui travaille. C'est ce qui permet à
Liberté d'avoir un cerveau plus gros que la carte.
"""
import json
import time

import requests

from src.backend import liberte_niveaux as niveaux
from src.backend import settings

GIO = 2 ** 30 / 1e9     # Windows compte la mémoire par paquets de 1024, Ollama la taille des modèles par 1000
# Mesuré sur le PC de Tibo le 26/12 (RTX 4070 de 12 Go, 32 Go de mémoire vive, cerveaux de 19 et 20 Go).
AUTOUR = 3.0            # Go pris en plus de son poids : sa place de travail, ses calculs en cours, ce qui est en double
SUR_LA_CARTE = 1.5      # Go pris sur la carte en plus des couches qu'on y met
MARGE = .2              # Go qui restent sur la carte quand Ollama la remplit
WINDOWS = 1.5           # Go de la carte que Windows et les programmes ouverts gardent pour eux
TOLERE = 2.0            # Go manquants que Windows peut encore trouver en rangeant ce qui dort dans la mémoire vive
REPOS = 1.0             # secondes laissées à la carte pour rendre sa place quand un modèle vient d'être déchargé
_rapide = ("Ollama remplit la carte d’abord et met le reste en mémoire vive. C’est le plus rapide, mais il ne reste "
           "presque rien sur la carte : pour jouer ou créer en 3D pendant que Liberté est réveillé, choisissez plutôt une "
           "des lignes suivantes.")
_a_cote = "Pour garder de la place à un jeu, à la réalité virtuelle ou à un logiciel de 3D. Il ira moins vite."
# Ce que Tibo peut choisir. « id » : rien, le nombre de Go à laisser libres sur la carte, ou « vive ».
PARTAGES = (
    {"id": "", "nom": "Automatique : la carte d’abord, le reste en mémoire vive", "texte": _rapide},
    {"id": "2", "nom": "Laisser 2 Go libres sur la carte graphique", "texte": _a_cote},
    {"id": "4", "nom": "Laisser 4 Go libres sur la carte graphique", "texte": _a_cote},
    {"id": "6", "nom": "Laisser 6 Go libres sur la carte graphique", "texte": _a_cote},
    {"id": "vive", "nom": "Tout en mémoire vive : la carte graphique reste libre",
     "texte": "Le processeur fait tout le travail, la carte graphique ne sert pas. C’est le plus lent."},
)
# Ce que dit Ollama quand une des deux mémoires est pleine.
_PLEIN = ("out of memory", "out of device memory", "malloc failed", "to allocate", "allocation failed",
          "not enough memory", "insufficient memory", "failed to reserve", "more system memory")
MUET = "Ollama ne répond plus sur ce PC. Ouvrez-le depuis le menu Démarrer, puis réessayez."
_couches = {}           # le nombre de couches de chaque modèle, tel qu'Ollama le dit
_renonce = set()        # les partages que la carte n'a pas pu tenir : (modèle, choix)
_servi = {}             # le dernier cerveau qui a répondu, et quand : {"cle", "t"}
_avant = {}             # ce qui était libre juste avant de charger un cerveau : {"modele", "libres"}


class SansPlace(RuntimeError):
    """Son cerveau ne tiendrait pas dans ce qui reste de mémoire : on le dit avant de bloquer le PC."""


def environ(combien):
    """Une quantité de mémoire, dite comme Windows la montre : 10.7 -> « 10 Go »."""
    return f"{round(combien / GIO)} Go"


def partage():
    """Le choix de Tibo, tel qu'il est écrit dans ses réglages ; « » (automatique) s'il n'a rien choisi."""
    choix = str(settings.get("liberte_partage") or "")
    return choix if any(p["id"] == choix for p in PARTAGES) else ""


def choisir(choix):
    """Tibo change le partage : on oublie ce que la carte n'avait pas pu tenir, un jeu a pu être fermé depuis."""
    settings.set("liberte_partage", choix)
    for oubli in (_renonce, _servi, _avant, niveaux.MESURE):
        oubli.clear()


def poids(modele):
    """Ce que pèse ce modèle en Go : ce qu'en dit Ollama s'il est installé, sinon ce qu'annonce son niveau, sinon 0."""
    annonce = next((c["go"] for c in niveaux.CERVEAUX if c["modele"] == modele), 0.0)
    return niveaux.TAILLES.get(niveaux.nom_complet(modele)) or annonce


def nombre_de_couches(modele):
    """Demandé une fois à Ollama ; 0 s'il ne sait pas."""
    if not _couches.get(modele):
        try:
            with requests.Session() as session:
                session.trust_env = False
                infos = session.post(niveaux.OLLAMA + "/api/show", json={"model": modele}, timeout=5).json()["model_info"]
                _couches[modele] = int(infos.get(f"{infos.get('general.architecture')}.block_count") or 0)
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
            return 0
    return _couches[modele]


def couches(modele):
    """Combien de ses couches mettre sur la carte pour y laisser la place choisie par Tibo. None : Ollama s'en occupe.

    Le compte part de la carte entière, pas de ce qui est libre à l'instant : sinon il changerait d'une pensée à
    l'autre, et Ollama rechargerait son cerveau à chaque fois."""
    choix, carte = partage(), niveaux.materiel()["vram"] * GIO
    if not choix or not carte:
        return None
    if choix == "vive":
        return 0
    toutes, total = nombre_de_couches(modele), poids(modele)
    if not toutes or not total:
        return None
    nombre = int(max(0.0, carte - float(choix) * GIO - SUR_LA_CARTE) / (total / toutes))
    return None if nombre > toutes else nombre      # il y tient en entier : rien à partager


def options(modele):
    """Ce qu'on demande à Ollama pour ce partage. En automatique, rien : il choisit mieux que nous, car il met d'abord
    en mémoire vive ce qui sert le moins, les experts endormis d'un cerveau « à experts »."""
    nombre = None if (modele, partage()) in _renonce else couches(modele)
    return {} if nombre is None else {"num_gpu": nombre}


def renoncer(modele):
    """La carte était déjà trop prise pour ce partage : jusqu'à la fermeture de l'application, Ollama partage seul."""
    _renonce.add((modele, partage()))


def deborde(texte):
    """Vrai si Ollama dit qu'une des deux mémoires est pleine."""
    return any(mot in str(texte).lower() for mot in _PLEIN)


def panne(code, texte):
    """Ce que le moteur a répondu, dit clairement quand c'est une question de place ou un cerveau absent."""
    if deborde(texte):
        return ("Son cerveau ne tient pas en ce moment : la carte graphique et la mémoire vive sont trop prises. Fermez "
                "un jeu ou un logiciel gourmand, ou choisissez un cerveau plus petit dans les réglages.")
    if code == 404:
        return "Son cerveau n’est pas dans Ollama : installez-le, ou choisissez-en un autre dans les réglages."
    return f"Le moteur local a répondu {code} : {str(texte)[:200]}"


def libre():
    """Ce qui est libre en ce moment, d'après la carte et d'après Windows : (Go sur la carte graphique, Go en mémoire
    vive). Une carte qui ne le dit pas compte comme libre."""
    from src.backend.system_analyzer import SystemAnalyzer
    carte, vive = SystemAnalyzer.libre()
    return (niveaux.materiel()["vram"] if carte is None else carte) * GIO, vive * GIO


def places(charges, libres):
    """Où sont les modèles chargés : {nom: (Go sur la carte graphique, Go en mémoire vive)}.

    Ollama se trompe pour certains : quand un modèle en a un petit qui l'aide à aller plus vite, il ne compte que le
    petit. Ce qu'il annonce est alors plus léger que le modèle lui-même : on le recalcule, en partant de ce qui manque
    sur la carte."""
    ou, prise = {}, max(0.0, niveaux.materiel()["vram"] * GIO - libres[0])
    for nom, (carte, vive) in charges.items():
        total, tout = poids(nom), carte + vive
        if tout < .9 * total:
            tout = total + min(AUTOUR, total / 4)
            carte = prise - WINDOWS
        carte = min(tout, prise, max(0.0, carte))       # jamais plus sur la carte que ce qui y est pris
        ou[nom] = (carte, tout - carte)
    return ou


def libre_sans(charges, libres):
    """Ce qui serait libre une fois ces modèles déchargés : Ollama les retire pour faire de la place au suivant."""
    ou = places(charges, libres).values()
    return (min(niveaux.materiel()["vram"] * GIO, libres[0] + sum(carte for carte, _ in ou)),
            libres[1] + sum(vive for _, vive in ou))


def prevoir(total, libres):
    """Comment un cerveau de ce poids (en Go) se partagerait : {"carte", "vive", "manque"}, en Go."""
    choix = partage()
    tout, carte = total + AUTOUR, max(0.0, libres[0] - MARGE)
    if choix == "vive":
        tout, carte = total, 0.0        # tout seul en mémoire vive, il n'a presque rien en double
    elif choix:
        carte = min(carte, max(0.0, (niveaux.materiel()["vram"] - float(choix)) * GIO))
    carte = min(tout, carte)
    return {"carte": carte, "vive": tout - carte, "manque": max(0.0, tout - carte - libres[1])}


def est_charge(modele):
    """Vrai s'il vient de servir : Ollama garde un cerveau dix minutes après sa dernière réponse."""
    return _servi.get("cle") == (modele, partage()) and time.monotonic() - _servi["t"] < 540


def attente(modele):
    """Ce qu'on affiche quand on lui parle : un gros cerveau met du temps à se charger, autant le dire."""
    if est_charge(modele):
        return "Il réfléchit…"
    reveil = (mesure(modele) or {}).get("reveil") or 0
    return "Son cerveau se charge" + (f" (environ {round(reveil)} s)" if reveil >= 2 else "") + ", puis il réfléchira…"


def verifier_place(modele):
    """Avant de charger un gros cerveau : a-t-il la place ? Sinon Windows écrirait la mémoire sur le disque, et tout le
    PC ramerait. Lève SansPlace. Un cerveau déjà chargé, ou dont on ne connaît pas le poids, passe."""
    if est_charge(modele):
        return
    total, charges = poids(modele), niveaux.charges()
    if total and niveaux.nom_complet(modele) not in charges:
        libres = libre()
        if charges and prevoir(total, libres)["manque"] > TOLERE:
            faire_de_la_place()             # un autre modèle occupe la place : il part, puis on regarde de nouveau
            charges, libres = niveaux.charges(), libre()
        if prevoir(total, libres)["manque"] > TOLERE:
            raise SansPlace(
                f"Son cerveau demande environ {environ(total + AUTOUR)}, et il n’a pas la place en ce moment : il reste "
                f"{environ(libres[0])} sur la carte graphique et {environ(libres[1])} en mémoire vive. Fermez un jeu ou "
                "un logiciel gourmand, ou choisissez un cerveau plus petit dans les réglages.")
        _avant.clear()
        if not any(poids(autre) > 1 for autre in charges):      # sinon la différence mesurerait aussi l'autre
            _avant.update(modele=modele, libres=libres)


def place_prise(modele):
    """Ce que ce cerveau a pris dans chaque mémoire : ce qui était libre avant de le charger, moins ce qui l'est à
    présent. {"carte", "vive"} en Go, ou {} si on ne l'a pas vu se charger ou si la carte ne le dit pas."""
    if _avant.get("modele") != modele:
        return {}
    carte, vive = (max(0.0, avant - apres) for avant, apres in zip(_avant["libres"], libre()))
    if carte < .5 and niveaux.materiel()["vram"] and partage() != "vive":
        return {}
    entier = carte >= poids(modele)         # il tient sur la carte : le peu de mémoire vive est pour Ollama lui-même
    return {"carte": carte, "vive": 0.0 if entier else vive}


def noter_reponse(modele, reveil=0):
    """Il vient de répondre : il est donc chargé. S'il a fallu le charger, on garde en combien de secondes, et comment
    il s'est partagé."""
    _servi.update(cle=(modele, partage()), t=time.monotonic())
    if niveaux.MESURE.get("modele") != modele:
        return
    if reveil >= 1:
        niveaux.MESURE["reveil"] = reveil
    if "carte" not in niveaux.MESURE:
        niveaux.MESURE.update(place_prise(modele))


def oublier():
    """Son cerveau vient d'être déchargé : la prochaine fois, on regardera de nouveau s'il a la place."""
    _servi.clear()


# ---------------------------------------------------------------- essayer un cerveau avant de l'adopter
def faire_de_la_place(patience=10.0):
    """Demande à Ollama de décharger tous ses modèles, et attend un peu qu'ils soient partis."""
    limite, presents = time.monotonic() + patience, niveaux.charges()
    while presents and time.monotonic() < limite:
        try:
            with requests.Session() as session:
                session.trust_env = False
                for nom in presents:
                    session.post(niveaux.OLLAMA + "/api/generate", json={"model": nom, "keep_alive": 0}, timeout=30)
        except requests.RequestException:
            return
        time.sleep(REPOS)
        presents = niveaux.charges()


def essayer(modele, should_stop=lambda: False):
    """Charge ce cerveau, lui fait lire quelques pages et écrire quelques phrases, puis rend sa vitesse et son partage.

    Ce n'est pas Liberté qui répond : ni sa consigne ni sa mémoire ne partent vers ce modèle, et ce qu'il écrit est
    jeté."""
    from src.backend import liberte_ecole as ecole
    pages = "\n\n".join(texte for _, _, texte in ecole.LECONS)[:9000]
    niveau = next((c for c in niveaux.CERVEAUX if c["modele"] == modele), None)
    # La première ligne change à chaque essai : sinon Ollama se souviendrait des pages, et ne les relirait pas.
    corps = {"model": modele, "stream": True, "think": False, "keep_alive": "2m",
             "messages": [{"role": "user", "content": f"Essai de {time.time():.3f}.\n\n{pages}\n\nRésume ces pages en "
                                                      "dix phrases."}]}
    reglages = {"num_ctx": niveaux.contexte(niveau), "num_predict": 160, "temperature": .7}
    faire_de_la_place()                 # lui compris, s'il était chargé : on mesure aussi son réveil
    oublier()
    return garder(modele, interroger(corps, reglages, should_stop))


def interroger(corps, reglages, should_stop, recevoir=None):
    """Pose une question à un modèle, avec le partage choisi par Tibo, et rend ce qu'Ollama a mesuré à la fin. Ce qu'il
    écrit part morceau par morceau vers « recevoir »."""
    modele = corps["model"]
    verifier_place(modele)
    try:
        fin = _mesurer({**corps, "options": {**reglages, **options(modele)}}, should_stop, recevoir)
        if fin is None:                 # la carte est déjà prise : Ollama partage à sa façon
            renoncer(modele)
            fin = _mesurer({**corps, "options": reglages}, should_stop, recevoir)
    except requests.RequestException as erreur:
        raise RuntimeError(MUET) from erreur
    return fin


def _mesurer(corps, should_stop, recevoir=None):
    """Pose la question et attend la fin de la réponse. None si la carte n'a pas pu tenir le partage demandé."""
    with requests.Session() as session:
        session.trust_env = False
        with session.post(niveaux.OLLAMA + "/api/chat", json=corps, stream=True, timeout=(5, 900)) as reponse:
            if reponse.status_code != 200:
                if "num_gpu" in corps["options"] and deborde(reponse.text):
                    return None
                raise RuntimeError(panne(reponse.status_code, reponse.text))
            for ligne in reponse.iter_lines():
                if should_stop():
                    raise InterruptedError("Essai arrêté.")
                donnees = json.loads(ligne) if ligne else {}
                if donnees.get("error"):
                    raise RuntimeError(panne("une erreur", donnees["error"]))
                if recevoir:
                    recevoir((donnees.get("message") or {}).get("content") or "")
                if donnees.get("done"):
                    return donnees
    raise RuntimeError("La réponse s’est interrompue avant la fin.")


def garder(modele, fin):
    """Range dans les réglages ce que cet essai a mesuré, pour le montrer encore la prochaine fois."""
    def debit(nombre, duree):
        return round(float(fin.get(nombre) or 0) * 1e9 / float(fin.get(duree) or 1e18), 1)
    fait = {"vitesse": debit("eval_count", "eval_duration"),
            "lecture": debit("prompt_eval_count", "prompt_eval_duration"),
            "reveil": round(float(fin.get("load_duration") or 0) / 1e9, 1),
            **{ou: round(combien, 1) for ou, combien in place_prise(modele).items()}, "quand": int(time.time())}
    essais = settings.get("liberte_essais_cerveau")
    settings.set("liberte_essais_cerveau", {**(essais if isinstance(essais, dict) else {}), _nom_essai(modele): fait})
    if niveaux.MESURE.get("modele") == modele:
        niveaux.MESURE.clear()          # l'essai est plus récent que sa dernière pensée
    return fait


def _nom_essai(modele):
    """Un essai ne vaut que pour le partage avec lequel il a été fait."""
    return f"{modele} {partage()}".strip()


def mesure(modele):
    """Ce qu'on sait de ce cerveau sur ce PC : ce qu'il vient de faire, sinon son dernier essai, sinon None."""
    if niveaux.MESURE.get("modele") == modele and niveaux.MESURE.get("vitesse"):
        return niveaux.MESURE
    essais = settings.get("liberte_essais_cerveau")
    fait = essais.get(_nom_essai(modele)) if isinstance(essais, dict) else None
    return fait if isinstance(fait, dict) and fait.get("vitesse") else None


def mots(mesuree):
    """Sa vitesse en mots par seconde : un mot français fait un peu plus d'un jeton."""
    return max(1, round(float(mesuree["vitesse"]) * .75))


def en_mots(mesuree):
    """« environ 25 mots par seconde, avec 10 Go sur la carte graphique et 9 Go dans la mémoire vive »."""
    nombre, carte, vive = mots(mesuree), mesuree.get("carte"), mesuree.get("vive")
    texte = f"environ {nombre} mot{'s' if nombre > 1 else ''} par seconde"
    if carte is None or vive is None:
        return texte
    if vive < .03 * (carte + vive):
        return texte + ", en entier dans la carte graphique"
    if carte < .03 * (carte + vive):
        return texte + ", en entier dans la mémoire vive"
    return texte + f", avec {environ(carte)} sur la carte graphique et {environ(vive)} dans la mémoire vive"
