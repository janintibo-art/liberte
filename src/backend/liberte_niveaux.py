"""Les réglages de Liberté : la taille de son cerveau selon le matériel, et sa façon de réfléchir.

Changer de cerveau ne change ni sa mémoire ni son caractère : ils sont dans son dossier, pas dans le modèle.
"""
import re

import requests

from src.backend import settings

OLLAMA = "http://127.0.0.1:11434"

# « besoin » : mémoire de carte graphique, en Go, pour que le modèle y tienne en entier.
CERVEAUX = (
    {"id": "mini", "nom": "Mini", "modele": "gemma4:e2b", "go": 4.6, "besoin": 5.5,
     "texte": "Pour un PC sans carte graphique ou avec une petite carte. Il parle bien mais raisonne peu."},
    {"id": "leger", "nom": "Léger", "modele": "gemma4:e4b", "go": 6.6, "besoin": 7.5,
     "texte": "Rapide. Bien pour bavarder, moins solide sur les problèmes difficiles."},
    {"id": "equilibre", "nom": "Équilibré", "modele": "gemma4:12b", "go": 8.0, "besoin": 10.0,
     "texte": "Tient en entier dans une carte de 12 Go : il réfléchit bien et répond vite."},
    {"id": "puissant", "nom": "Puissant", "modele": "gemma4:26b", "go": 19.0, "besoin": 20.0,
     "texte": "Raisonne mieux, surtout en logique et en calcul. À chaque mot, une petite partie de lui suffit."},
    {"id": "maximal", "nom": "Maximal", "modele": "gemma4:31b", "go": 20.0, "besoin": 22.5,
     "texte": "Le plus fort de sa famille, mais il travaille en entier à chaque mot : dès qu’il déborde de la carte, il "
              "devient très lent."},
)
VERDICTS = {"confort": "à l’aise sur ce PC", "partage": "réparti entre la carte et la mémoire vive",
            "lent": "possible mais lent sur ce PC", "trop": "trop gros pour ce PC"}
EXPLICATIONS = {
    "confort": "Sur ce PC, il tient en entier dans la carte graphique.",
    "partage": "Sur ce PC, une partie va sur la carte graphique, le reste dans la mémoire vive. Il est fait pour : il "
               "ralentit peu.",
    "lent": "Sur ce PC, il marchera mais lentement : une partie tournera sur le processeur.",
    "trop": "Il est trop gros pour ce PC.",
}

REFLEXIONS = (
    {"id": "vif", "nom": "Vif", "outils": 0, "pensee": 400, "relire": False, "penser": False,
     "texte": "Il répond d’un seul jet. Le plus rapide."},
    {"id": "reflechi", "nom": "Réfléchi", "outils": 2, "pensee": 700, "relire": False, "penser": False,
     "texte": "Il raisonne avant de parler et se sert de ses outils : calcul, calendrier, mémoire, bibliothèque, "
              "et son propre programme s’il va à l’école."},
    {"id": "profond", "nom": "Profond", "outils": 4, "pensee": 900, "relire": True, "penser": True,
     "texte": "Il réfléchit longuement, se sert de ses outils, puis se relit avant de parler. Deux à trois fois plus lent."},
)
# Un modèle « débridé » ne sait presque plus refuser. Ce n'est pas un cerveau pour lui, sauf si Tibo en décide autrement.
_DEBRIDES = ("abliterat", "obliterat", "uncensored", "heretic", "jailbreak")
_PAS_UN_CERVEAU = ("embed", "bert", "rerank", "whisper")
# Ce que le nom d'un modèle dit de ce pour quoi on l'a fait.
CODER = "écrire du code"
_FAIT_POUR = ((("code", "coder", "codellama", "codegemma", "codestral", "starcoder", "devstral"), CODER),
              (("vl", "vision", "llava", "moondream", "minicpm-v"), "regarder des images"),
              (("medgemma",), "la médecine"))
PETIT = 4               # milliards de réglages en dessous desquels un modèle parle, mais raisonne peu

_materiel = None
MESURE = {}             # ce qu'on a mesuré : {"modele", "vitesse" en jetons par seconde, "carte" et "vive" en Go}


def materiel(refaire=False):
    """Ce que le PC offre : mémoire de la carte graphique et mémoire vive, en Go."""
    global _materiel
    if _materiel is None or refaire:
        try:
            from src.backend.system_analyzer import SystemAnalyzer
            info = SystemAnalyzer.get_system_info(refresh=refaire)
            _materiel = {"vram": float(info.get("vram_gb") or 0), "ram": float(info.get("ram_gb") or 0),
                         "carte": str(info.get("gpu_type") or "")}
        except Exception:
            _materiel = {"vram": 0.0, "ram": 0.0, "carte": ""}
    return _materiel


# Un cerveau « à experts » contient beaucoup de petits spécialistes et n'en réveille que quelques-uns à chaque mot. Les
# autres peuvent attendre dans la mémoire vive : il ralentit peu quand il ne tient pas en entier dans la carte.
EXPERTS = ("puissant",)
CARTE_MINI = 8          # Go de carte en dessous desquels même celui-là serait lent
_presents = None        # les modèles installés, vus la dernière fois qu'on a demandé à Ollama
TAILLES = {}            # leur poids en Go, tel qu'Ollama le donne
_empreintes = {}        # ce qui change quand on refait un modèle sous le même nom
_sus = {}               # ce qu'Ollama sait de chacun : {nom complet: ce que rend « details »}


def verdict(cerveau, vram, ram):
    """« confort », « partage », « lent » ou « trop » : ce que ce cerveau donnerait sur ce matériel."""
    if vram >= cerveau["besoin"]:
        return "confort"
    # Ce qui ne tient pas dans la carte déborde dans la mémoire vive, à côté de Windows.
    if vram + max(0.0, ram - 6) * .8 < cerveau["besoin"] + 1:
        return "trop"
    return "partage" if cerveau["id"] in EXPERTS and vram >= CARTE_MINI else "lent"


def conseille(vram, ram, presents=None):
    """Le plus grand cerveau qui reste rapide sur ce PC : en entier dans la carte, ou réparti sans trop ralentir. À
    défaut un petit, qui tournera sur le processeur.

    Avec « presents », les modèles installés : si le plus grand qui tient en entier dans la carte est déjà là, on le
    garde plutôt que de faire télécharger 19 Go de plus. Un plus petit que lui ne compte pas."""
    rapides = [c for c in CERVEAUX if verdict(c, vram, ram) in ("confort", "partage")]
    if not rapides:
        return CERVEAUX[1] if verdict(CERVEAUX[1], vram, ram) == "lent" else CERVEAUX[0]
    entiers = [c for c in rapides if verdict(c, vram, ram) == "confort"]
    valables = rapides[max(0, len(entiers) - 1):]
    return next((c for c in reversed(valables) if est_installe(c["modele"], presents)), rapides[-1])


def cerveau(ident):
    return next((c for c in CERVEAUX if c["id"] == ident), None)


def reglage_cerveau():
    """« auto », l'identifiant d'un niveau, ou « autre » (un modèle installé choisi à la main)."""
    choix = str(settings.get("liberte_cerveau") or "")
    if choix == "autre" or (not choix and settings.get("liberte_model")):
        return "autre"
    return choix if cerveau(choix) else "auto"


def cerveau_choisi():
    choix = reglage_cerveau()
    if choix == "autre":
        modele = str(settings.get("liberte_model") or "")
        if modele:
            return {"id": "autre", "nom": "Autre modèle", "modele": modele, "go": 0.0, "besoin": 0.0, "texte": ""}
        choix = "auto"
    if choix == "auto":
        m = materiel()
        return conseille(m["vram"], m["ram"], _presents)
    return cerveau(choix)


def choisir_cerveau(ident, modele=""):
    settings.set("liberte_cerveau", ident)
    settings.set("liberte_model", modele if ident == "autre" else "")


def reflexion():
    choix = str(settings.get("liberte_reflexion") or "reflechi")
    return next((r for r in REFLEXIONS if r["id"] == choix), REFLEXIONS[1])


def contexte(choisi=None):
    """La place de travail donnée au modèle, en jetons. Elle se paie en mémoire de carte graphique."""
    force = settings.get("liberte_contexte")
    if isinstance(force, int) and not isinstance(force, bool) and 2048 <= force <= 65536:
        return force
    choisi, m = choisi or cerveau_choisi(), materiel()
    # Réparti, un cerveau à experts prend de toute façon dans la mémoire vive : un peu plus de place ne coûte rien.
    large = choisi["go"] and (m["vram"] - choisi["go"] >= 6 or verdict(choisi, m["vram"], m["ram"]) == "partage")
    return 8192 if large else 6144


def nom_complet(modele):
    return modele if ":" in modele else modele + ":latest"


def installes():
    """Les modèles présents dans Ollama, avec leur famille ; None si Ollama ne répond pas."""
    global _presents
    try:
        with requests.Session() as session:
            session.trust_env = False
            reponse = session.get(OLLAMA + "/api/tags", timeout=4)
            reponse.raise_for_status()
            liste = reponse.json().get("models", [])
            _presents = {str(m.get("name")): str((m.get("details") or {}).get("family") or "") for m in liste}
            TAILLES.update({nom_complet(str(m.get("name"))): float(m.get("size") or 0) / 1e9 for m in liste})
            _empreintes.update({nom_complet(str(m.get("name"))): str(m.get("digest") or "") for m in liste})
            return _presents
    except (requests.RequestException, ValueError, AttributeError, TypeError):
        return None


def est_installe(modele, presents):
    return bool(presents) and nom_complet(modele) in {nom_complet(n) for n in presents}


def presents():
    """Les modèles vus la dernière fois qu'on a demandé à Ollama. On ne le dérange pas : l'écran peut s'en servir."""
    return _presents or {}


def connaitre():
    """Les modèles présents, comme « installes », après avoir demandé à Ollama ce qu'il sait de chacun : une seule fois
    par modèle, puis de nouveau s'il a été refait sous le même nom. Cela prend un moment : jamais depuis l'écran."""
    presents = installes()
    with requests.Session() as session:
        session.trust_env = False
        for nom in map(nom_complet, presents or {}):
            empreinte = _empreintes.get(nom, "")
            if details(nom).get("empreinte") == empreinte:
                continue
            try:
                _sus[nom] = {**_fiche(session, nom), "empreinte": empreinte}
            except (requests.ConnectionError, requests.Timeout):
                break                   # il a cessé de répondre : on fera avec ce qu'on sait déjà
            except (requests.RequestException, ValueError, AttributeError, TypeError):
                continue                # il ne sait pas lire celui-là
    return presents


def _fiche(session, nom):
    """Ce qu'Ollama dit de ce modèle, réduit à ce qui sert ici : voir « details »."""
    reponse = session.post(OLLAMA + "/api/show", json={"model": nom}, timeout=5)
    reponse.raise_for_status()
    dit = reponse.json()
    faits = dit.get("details") or {}
    nombre = re.fullmatch(r"([\d.]+)([MB])", str(faits.get("parameter_size") or ""))
    return {"sait": tuple(dit.get("capabilities") or ()), "consigne": str(dit.get("system") or "").strip(),
            "source": str(faits.get("parent_model") or ""),
            "milliards": float(nombre[1]) / (1 if nombre[2] == "B" else 1000) if nombre else 0.0}


def details(modele):
    """Ce qu'Ollama a dit de ce modèle : « sait » (ce dont il est capable), « consigne » (celle que lui a donnée celui qui
    l'a fait), « source » (le modèle ou le fichier dont il vient) et « milliards » (de réglages, sa taille). Vide tant
    qu'on ne le lui a pas demandé."""
    return _sus.get(nom_complet(modele), {})


def sait_parler(nom, famille=""):
    """Faux pour les modèles qui ne répondent pas à une question : ceux qui trient des textes, transcrivent des sons ou
    fabriquent des images. Leur nom le dit souvent, et Ollama le dit de chacun ; quand il ne dit rien d'aucun, c'est qu'il
    est trop ancien pour le savoir."""
    if any(mot in (nom + " " + famille).lower() for mot in _PAS_UN_CERVEAU):
        return False
    su = details(nom)
    return not su or "completion" in su["sait"] or not any(autre["sait"] for autre in list(_sus.values()))


def fait_pour(modele):
    """Ce pour quoi on a fait ce modèle, si son nom le dit : écrire du code, regarder des images… Sinon rien."""
    return next((quoi for mots, quoi in _FAIT_POUR
                 if any(re.search(rf"(?<![a-z]){mot}(?![a-z])", str(modele).lower()) for mot in mots)), "")


def niveau_de(modele):
    """Le niveau dont quelqu'un a tiré ce modèle, quand Ollama le dit : il en a la taille et la vitesse. Sinon rien."""
    source = nom_complet(details(modele).get("source", ""))
    return next((c["id"] for c in CERVEAUX if nom_complet(c["modele"]) == source), "")


def en_bref(modele):
    """Ce qu'on peut dire d'un modèle que ce programme ne connaît pas : à quoi il sert et d'où il vient, d'après son nom et
    ce qu'en sait Ollama. "" si rien n'en est dit."""
    su, pour = details(modele), fait_pour(modele)
    source = su.get("source", "") if re.fullmatch(r"[\w./-]+:[\w.-]+", su.get("source", "")) else ""
    fait = " ".join([f"pour {pour}"] * bool(pour) + [f"à partir de « {source} »"] * bool(source))
    return (f" Fait {fait}." if fait else "") + (
        " Petit : il parle, mais raisonne peu." if 0 < su.get("milliards", 0) < PETIT else "")


def debride(nom):
    """Vrai si le nom de ce modèle dit que des particuliers lui ont retiré ses refus."""
    return any(mot in nom.lower() for mot in _DEBRIDES)


def autres_cerveaux(presents, debrides=False):
    """Les modèles installés qui peuvent lui servir de cerveau, hors niveaux proposés. Les débridés n'y sont que si on les
    demande."""
    connus = {nom_complet(c["modele"]) for c in CERVEAUX}
    return sorted(nom for nom, famille in (presents or {}).items()
                  if nom_complet(nom) not in connus and sait_parler(nom, famille)
                  and (debrides or not debride(nom + " " + famille)))


def charges():
    """Les modèles qu'Ollama garde chargés, et ce qu'il en dit : {nom: (Go sur la carte graphique, Go en mémoire vive)}.
    Ses nombres sont parfois faux (voir liberte_repartition.py:places) ; les noms, eux, sont sûrs."""
    places = {}
    try:
        with requests.Session() as session:
            session.trust_env = False
            for m in session.get(OLLAMA + "/api/ps", timeout=2).json().get("models", []):
                tout = float(m.get("size") or 0) / 1e9
                carte = min(tout, float(m.get("size_vram") or 0) / 1e9)
                places[nom_complet(str(m.get("name")))] = (carte, tout - carte)
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        pass
    return places


def noter_vitesse(modele, jetons, nanosecondes):
    """Garde la vitesse mesurée pendant qu'il pense."""
    if not jetons or not nanosecondes or jetons < 20:
        return
    if MESURE.get("modele") != modele:
        MESURE.clear()
    MESURE.update(modele=modele, vitesse=jetons * 1e9 / nanosecondes)
