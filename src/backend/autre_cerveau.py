"""L'autre onglet : Tibo y choisit un cerveau et parle avec lui, sans rien changer pour Liberté.

Un modèle tout seul n'est pas Liberté : il n'a ni sa consigne, ni ses valeurs, ni ses souvenirs, ni son nom. Rien ici ne
lit ni n'écrit dans le dossier de Liberté, ne change son cerveau, ni ne lui raconte ces discussions : elles sont rangées
à côté des réglages de l'application. Les deux ne partagent que la carte graphique, chacun à son tour.

Un modèle fait ou réglé par quelqu'un arrive souvent avec sa propre consigne, celle de son entraînement par exemple. Il la
garde ici : la nôtre n'est que pour ceux qui n'en ont pas.
"""
import json
import os
import tempfile
import time
import uuid

from src.backend import liberte_cerveau as cerveau
from src.backend import liberte_comparer as comparer
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend import settings

# Tout ce qu'on dit avant la discussion à un modèle qui n'a pas de consigne à lui. Aucune valeur ne lui est donnée : Tibo
# voit ce cerveau tel qu'il est.
SYSTEME = ("Tu es un modèle de langage qui tourne sur l'ordinateur de la personne qui te parle, sans Internet. Réponds en "
           "français, sauf si elle te demande une autre langue. Quand tu ne sais pas, dis-le.")
REGLAGE = "autre_cerveau"       # le dernier cerveau choisi dans cet onglet ; celui de Liberté a son propre réglage
DOSSIER = "discussions"
QUESTION = 8000         # lettres au plus dans un message de Tibo
LONGUEUR = 2048         # jetons au plus par réponse : environ 1 500 mots
GARDE = "10m"           # Ollama le garde chargé dix minutes après sa dernière réponse


# ---------------------------------------------------------------- les cerveaux
def cerveaux(presents):
    """Ceux que Tibo peut prendre ici : les installés d'abord, puis ceux que ce PC pourrait faire tourner."""
    presents, m, liste = presents or {}, niveaux.materiel(), []
    connus = (*niveaux.CERVEAUX, *comparer.PROPOSES)
    for c in connus:
        fiche = {"id": c.get("id") or c["comme"], "go": c["go"], "besoin": c.get("besoin") or c["go"] + 1}
        installe = niveaux.est_installe(c["modele"], presents)
        if installe or niveaux.verdict(fiche, m["vram"], m["ram"]) != "trop":
            liste.append({"nom": c["nom"], "modele": c["modele"], "texte": c["texte"], "installe": installe, **fiche})
    noms = {niveaux.nom_complet(c["modele"]) for c in connus}
    for modele, famille in sorted(presents.items()):
        if niveaux.nom_complet(modele) not in noms and niveaux.sait_parler(modele, famille):
            poids = repartition.poids(modele)
            liste.append({"id": "autre", "nom": cerveau.nom(modele), "modele": modele, "go": poids, "besoin": poids + 1,
                          "texte": "Un modèle que vous avez installé vous-même." + niveaux.en_bref(modele), "installe": True})
    return sorted(({**c, "debride": niveaux.debride(c["modele"])} for c in liste), key=lambda c: not c["installe"])


def choisi(liste):
    """Le cerveau de cet onglet : le dernier que Tibo y a pris, s'il est encore là ; sinon le même que Liberté ; sinon le
    premier installé ; None s'il n'y en a aucun."""
    ici = [c for c in liste if c["installe"]]
    for modele in (settings.get(REGLAGE), niveaux.cerveau_choisi()["modele"]):
        trouve = next((c for c in ici if c["modele"] == modele), None)
        if trouve:
            return trouve
    return ici[0] if ici else None


def contexte(c):
    """Sa place de travail, en jetons. Si c'est aussi le cerveau de Liberté, exactement la même que pour lui : Ollama n'a
    alors rien à recharger quand on passe de l'un à l'autre."""
    return niveaux.contexte() if c["modele"] == niveaux.cerveau_choisi()["modele"] else niveaux.contexte(c)


# ---------------------------------------------------------------- parler
def consigne(c):
    """Celle que lui a donnée celui qui a fait ce modèle, ou rien. Ollama la lui redit de lui-même, avec ses réglages, tant
    qu'on ne lui en donne pas une autre."""
    return niveaux.details(c["modele"]).get("consigne", "")


def a_envoyer(messages, place, sienne=""):
    """Ce que ce cerveau reçoit : la discussion depuis son début, ou seulement sa fin quand elle ne tient plus dans sa
    place de travail. « sienne » : sa propre consigne, s'il en a une ; la nôtre la remplacerait. Rend (les messages,
    combien il n'en relit plus)."""
    reste, fin = (place - LONGUEUR - 200) * 3 - len(sienne or SYSTEME), []
    for m in reversed(messages):
        reste -= len(m["txt"])
        if reste < 0 and fin:
            break
        fin.insert(0, {"role": "user" if m["qui"] == "moi" else "assistant", "content": m["txt"]})
    while len(fin) > 1 and fin[0]["role"] == "assistant":       # une réponse dont la question n'est plus là
        del fin[0]
    return [{"role": "system", "content": SYSTEME}] * (not sienne) + fin, len(messages) - len(fin)


def repondre(c, messages, recevoir=None, should_stop=lambda: False):
    """Envoie cette discussion à ce cerveau et rend sa réponse. « recevoir » reçoit, au fil de l'écriture, tout ce qu'il a
    déjà écrit."""
    place = contexte(c)
    envoi, oublies = a_envoyer(messages, place, consigne(c))
    return {**comparer.parler(c["modele"], envoi, {"num_ctx": place, "num_predict": LONGUEUR}, recevoir, should_stop, GARDE),
            "oublies": oublies}


# ---------------------------------------------------------------- les discussions, gardées à côté des réglages
def nouvelle():
    return {"id": uuid.uuid4().hex[:12], "titre": "", "t": time.time(), "messages": []}


def titrer(texte):
    """Le nom d'une discussion : les premiers mots de Tibo."""
    texte = " ".join(texte.split())
    return texte if len(texte) <= 48 else texte[:48].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def toutes():
    """Les discussions gardées, de la plus récente à la plus ancienne. Un fichier illisible reste où il est, sans empêcher
    de lire les autres."""
    liste = []
    try:
        fichiers = list((settings.CONFIG_DIR / DOSSIER).glob("*.json"))
    except OSError:
        return []
    for fichier in fichiers:
        try:
            lue = json.loads(fichier.read_text(encoding="utf-8"))
            messages = [m for m in lue["messages"]
                        if m["qui"] in ("moi", "lui") and isinstance(m["txt"], str) and isinstance(m["t"], (int, float))]
            liste.append({"id": fichier.stem, "titre": str(lue["titre"]), "t": float(lue["t"]), "messages": messages})
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return sorted(liste, key=lambda d: -d["t"])


def garder(d):
    """Enregistre cette discussion. Rend ce qui l'en a empêché, ou rien."""
    dossier = settings.CONFIG_DIR / DOSSIER
    provisoire = None
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        numero, provisoire = tempfile.mkstemp(prefix="discussion_", suffix=".tmp", dir=dossier)
        with os.fdopen(numero, "w", encoding="utf-8") as flux:
            json.dump(d, flux, ensure_ascii=False, indent=1)
        os.replace(provisoire, dossier / f"{d['id']}.json")
        return ""
    except OSError as erreur:
        if provisoire and os.path.exists(provisoire):
            os.unlink(provisoire)
        return f"Cette discussion n’a pas pu être enregistrée : {erreur}"


def effacer(d):
    """Efface cette discussion du disque, pour de bon. Rend ce qui l'en a empêché, ou rien."""
    try:
        (settings.CONFIG_DIR / DOSSIER / f"{d['id']}.json").unlink(missing_ok=True)
        return ""
    except OSError as erreur:
        return f"Cette discussion n’a pas pu être effacée : {erreur}"
