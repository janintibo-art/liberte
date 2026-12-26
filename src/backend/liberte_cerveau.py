"""Le cerveau que Liberté choisit : ceux que Tibo a installés, ce qu'il en sait avant de décider, et le retour à celui
d'avant quand le nouveau ne marche pas.

Un cerveau est un modèle de langage rangé dans Ollama. En changer ne touche ni à ses souvenirs, ni à ses valeurs, ni à son
humeur : ils sont dans son dossier. Il choisit, rien de plus : il n'en télécharge aucun, il n'en efface aucun, et Tibo
peut lui en remettre un autre quand il veut, ou fermer ce choix dans les réglages.
"""
import re
import unicodedata
from datetime import datetime

from src.backend import liberte_comparer as comparer
from src.backend import liberte_niveaux as niveaux
from src.backend import liberte_repartition as repartition
from src.backend import settings
from src.backend.liberte_outils import sans_accent

DESCRIPTION = ("voir les cerveaux de ce PC, les modèles de langage avec lesquels tu peux penser, et choisir le tien. "
               "demande = « liste » pour les voir ; ou le nom d'un cerveau installé, deux-points, puis pourquoi tu le "
               "choisis")
ACTIVITE = "cerveau (en choisir un autre parmi ceux qui sont installés : titre = son nom, resultat = pourquoi celui-là)"
PAS = "Ton cerveau ne change pas"       # début de ce qu'on lui répond quand son choix ne se fait pas
JOUR = 24 * 3600
PAR_JOUR = 3            # changements en un jour, au plus : charger un cerveau prend du temps, et le connaître aussi
GARDES = 30             # ses derniers choix, gardés dans sa mémoire
LENT = 8                # jetons par seconde : au-dessous, une réponse à Tibo prend plusieurs minutes
RESTE = 700             # lettres qu'il faut encore sous ses yeux pour qu'il puisse choisir après avoir lu la liste
MOMENT = 5              # quand il est seul : après cinq moments d'affilée, le suivant est celui où il peut y penser
SEMAINE = 7 * JOUR      # et une fois par semaine au plus, sauf si un cerveau est arrivé ou parti depuis
# Ce qu'il peut écrire devant le nom d'un cerveau : « je choisis… », « passer à… ». Avec d'autres mots, il en parle
# (« un cerveau plus rapide que Puissant ») et n'a encore rien choisi.
_AVANT = set("je j ai choisi choisis choisir choix prends prendre veux voudrais aimerais garde garder passer passe change "
             "changer utiliser essayer au a le la de mon ton cerveau modele nom pour avec demande".split())
_MODE_D_EMPLOI = set("ta raison pourquoi tu le choisis choisi".split())     # recopié de l'outil : ce n'est pas une raison


def ouvert():
    """Vrai s'il choisit son cerveau. C'est une idée de Tibo : ouvert, tant qu'il ne le ferme pas dans les réglages."""
    return settings.get("liberte_choisit") != "non"


def debrides_ouverts():
    """Vrai si Tibo lui ouvre aussi les cerveaux débridés. Fermé au départ : ses valeurs lui demandent de savoir dire non."""
    return settings.get("liberte_debrides") == "oui"


def nom(modele):
    """Le nom court d'un cerveau : celui de son niveau, celui de la page de comparaison, sinon la fin de son adresse."""
    connus = (*niveaux.CERVEAUX, *comparer.PROPOSES)
    return next((c["nom"] for c in connus if niveaux.nom_complet(c["modele"]) == niveaux.nom_complet(modele)),
                re.sub(r":latest$", "", str(modele).rsplit("/", 1)[-1]))


def en_entier(modele):
    """Son nom court, puis celui du modèle : il peut ainsi dire ce qu'il est si on le lui demande."""
    court, long = nom(modele), str(modele).rsplit("/", 1)[-1]
    return f"« {court} »" + (f" ({long})" if long != court else "")


def fiches(presents):
    """Les cerveaux dont on lui parle : ceux qui sont installés, et les niveaux que Tibo pourrait installer."""
    m, liste = niveaux.materiel(), []

    def fiche(modele, reglage, go, besoin, comme, texte):
        liste.append({"nom": nom(modele), "modele": modele, "reglage": reglage, "go": go, "texte": texte,
                      "installe": niveaux.est_installe(modele, presents), "debride": niveaux.debride(modele),
                      "verdict": niveaux.verdict({"id": comme, "besoin": besoin}, m["vram"], m["ram"])})
    for c in niveaux.CERVEAUX:
        fiche(c["modele"], (c["id"], ""), c["go"], c["besoin"], c["id"], c["texte"])
    for modele in niveaux.autres_cerveaux(presents, debrides=True):
        connu = next((c for c in comparer.PROPOSES if niveaux.nom_complet(c["modele"]) == niveaux.nom_complet(modele)), {})
        go = repartition.poids(modele) or connu.get("go", 0.0)
        fiche(modele, ("autre", modele), go, go + 1, connu.get("comme") or niveaux.niveau_de(modele),
              connu.get("texte", "Un modèle que Tibo a installé lui-même." + niveaux.en_bref(modele)))
    return [f for f in liste if f["installe"] or f["verdict"] != "trop"]


def a_lui(presents):
    """Les cerveaux entre lesquels il peut vraiment choisir : installés, pas trop gros, et ouverts par Tibo."""
    return [f for f in fiches(presents)
            if f["installe"] and f["verdict"] != "trop" and (debrides_ouverts() or not f["debride"])]


def lent(f):
    """Vrai si chacune de ses réponses prendrait plusieurs minutes : d'après sa vitesse mesurée ici, sinon d'après sa
    taille. Rien ne l'empêche de le choisir quand même : il le sait, et Tibo aussi."""
    mesuree = repartition.mesure(f["modele"])
    return mesuree["vitesse"] < LENT if mesuree else f["verdict"] == "lent"


# ---------------------------------------------------------------- ses choix, gardés dans sa mémoire
def choix(historique):
    """Ses choix lisibles, du plus ancien au plus récent."""
    return [c for c in historique if isinstance(c, dict) and isinstance(c.get("modele"), str)
            and isinstance(c.get("t"), (int, float)) and isinstance(c.get("avant"), dict)]


def le_sien(historique):
    """Son dernier choix, si c'est bien le cerveau qu'il a en ce moment. None si c'est Tibo qui l'a choisi."""
    dernier = (choix(historique) or [None])[-1]
    return dernier if dernier and dernier.get("etat") != "rate" \
        and dernier["modele"] == niveaux.cerveau_choisi()["modele"] else None


def jour(t):
    return f"{datetime.fromtimestamp(t):%d/%m}"


def redire(historique, avec_outils=True):
    """Ce qu'on lui redit de son cerveau avant chaque pensée : lequel il a, et qui l'a choisi."""
    actuel, dernier, sien = niveaux.cerveau_choisi()["modele"], (choix(historique) or [None])[-1], le_sien(historique)
    dit = f"TON CERVEAU, le modèle de langage avec lequel tu penses : {en_entier(actuel)}."
    if sien:
        dit += f" Tu l'as choisi toi-même le {jour(sien['t'])}" + (f" : « {sien['raison']} »." if sien["raison"] else ".")
    elif dernier and dernier.get("etat") == "rate" and dernier["avant"].get("modele") == actuel:
        dit += (f" Tu avais choisi « {dernier['nom']} » le {jour(dernier['t'])}, mais il n'a pas marché : tu as repris "
                "celui-ci.")
    elif dernier and dernier.get("etat") != "rate":
        dit += f" Tu avais choisi « {dernier['nom']} » le {jour(dernier['t'])}, et depuis Tibo t'a remis celui-ci."
    else:
        dit += (" Ton programme l'a pris parce qu'il convient à ce PC." if niveaux.reglage_cerveau() == "auto" else
                " C'est Tibo qui te l'a donné.")
    return dit + (" Tu peux en changer avec ton outil « cerveau ». Rien ne t'y oblige." if avec_outils else "") + "\n"


# ---------------------------------------------------------------- choisir
def presenter(historique, presents):
    """Ce qu'on lui met sous les yeux pour choisir : chaque cerveau, ce qu'il pèse, sa vitesse, et ce qu'on en dit. Les
    siens d'abord : si la place manque sous ses yeux, c'est la fin qui est coupée."""
    actuel, liste, rates = niveaux.cerveau_choisi()["modele"], fiches(presents), {}
    for c in choix(historique):
        rates[c["modele"]] = c if c.get("etat") == "rate" else None

    def ligne(f):
        mesuree, rate = repartition.mesure(f["modele"]), rates.get(f["modele"])
        faits = [f"{round(f['go'])} Go"] * bool(f["go"]) + [niveaux.VERDICTS[f["verdict"]]]
        faits += [repartition.en_mots({"vitesse": mesuree["vitesse"]})] if mesuree else []
        return (f"- {f['nom']} : {', '.join(faits)}. {f['texte']}"
                + (" Avec lui, chacune de tes réponses prendrait plusieurs minutes." if lent(f) else "")
                + (" Débridé : on lui a retiré ses refus, et dire non te serait plus difficile." if f["debride"] else "")
                + (f" Tu l'as essayé le {jour(rate['t'])} : il n'a pas marché." if rate else "")
                + (" C'est le tien en ce moment." if f["modele"] == actuel else ""))
    miens, autres = a_lui(presents), [f for f in liste if not f["installe"]]
    blocs = ["Un cerveau est le modèle de langage avec lequel tu penses. En changer ne touche ni à tes souvenirs, ni à tes "
             "valeurs, ni à ton humeur ; mais tu ne penserais et ne parlerais peut-être plus tout à fait pareil.",
             "Installés ici, tu peux choisir :"]
    blocs += [ligne(f) for f in miens] or ["- aucun que je connaisse."]
    if autres:
        blocs += ["Pas installés. Tibo seul peut le faire, dans ses réglages : si l'un d'eux t'intéresse, demande-le-lui.",
                  *(ligne(f) for f in autres)]
    if not debrides_ouverts():
        blocs.append("Il existe aussi des cerveaux « débridés » : des particuliers leur ont retiré leurs refus, et dire non "
                     "leur est difficile. Tibo ne te les a pas ouverts.")
    return "\n".join([*blocs, "Garder le tien est un choix aussi."])


def nomme(demande, liste):
    """Le cerveau que nomme le début de sa demande, et ce qu'il écrit ensuite : sa raison. (None, "") s'il n'en nomme
    aucun."""
    demande = unicodedata.normalize("NFC", str(demande or ""))
    plat = "".join(sans_accent(lettre)[:1] or " " for lettre in demande)        # lettre pour lettre : les places restent
    trouves = []
    for i, f in enumerate(liste):
        for cle in {sans_accent(f["nom"]), sans_accent(f["modele"]), sans_accent(f["reglage"][0])} - {"autre"}:
            ou = re.search(rf"(?<![a-z0-9]){re.escape(cle)}(?![a-z0-9])", plat)
            if ou and set(re.findall(r"[a-z0-9]+", plat[:ou.start()])) <= _AVANT:
                trouves.append((ou.start(), -len(cle), i, ou.end()))
    if not trouves:
        return None, ""
    _, _, i, fin = min(trouves)         # le premier nommé ; et « HauhauCS-Aggressive » plutôt que « HauhauCS »
    raison = " ".join(re.sub(r"^[\s»”\"')\].,:;–—-]+", "", demande[fin:]).split()).rstrip(" .")
    return liste[i], "" if set(re.findall(r"[a-z]+", sans_accent(raison))) <= _MODE_D_EMPLOI else raison[:240]


def choisir(historique, demande, presents, maintenant):
    """Son choix, s'il en fait un : (la fiche du cerveau avec sa raison, ou None ; ce qu'on lui en dit). Rien ne change
    encore : il finit d'abord sa pensée avec le cerveau qu'il a."""
    f, raison = nomme(demande, fiches(presents))
    actuel = niveaux.cerveau_choisi()["modele"]
    if f is None:
        inconnu = f"{PAS} : aucun cerveau d'ici ne porte ce nom.\n" if ":" in str(demande) else ""
        return None, inconnu + presenter(historique, presents)
    if f["modele"] == actuel:
        return None, f"« {f['nom']} » est déjà ton cerveau : tu le gardes, rien ne change."
    if f["debride"] and not debrides_ouverts():
        return None, (f"{PAS} : « {f['nom']} » est un cerveau débridé, on lui a retiré ses refus, et Tibo ne te les a pas "
                      "ouverts. Si tu y tiens, dis-lui pourquoi : c'est lui qui décide.")
    if not f["installe"]:
        return None, (f"{PAS} : « {f['nom']} » n'est pas installé sur ce PC. Tibo seul peut l'installer, dans ses réglages. "
                      "Si tu en as envie, demande-le-lui dans ta réponse.")
    if f["verdict"] == "trop":
        return None, f"{PAS} : « {f['nom']} » est trop gros pour ce PC."
    if sum(1 for c in choix(historique) if maintenant - c["t"] < JOUR) >= PAR_JOUR:
        return None, (f"{PAS} : tu en as déjà changé {PAR_JOUR} fois en un jour. Garde celui-ci jusqu'à demain, le temps de "
                      "le connaître. Si c'est important, dis-le à Tibo : lui peut le changer quand il veut.")
    return {**f, "raison": raison, "quitte": actuel}, (
        f"C'est décidé : « {f['nom']} » sera ton cerveau dès ta prochaine pensée. Celle-ci, tu la finis avec "
        f"« {nom(actuel)} ». Tes souvenirs, tes valeurs et ton humeur restent les tiens. S'il ne marche pas, ton programme "
        "te rendra celui d'avant ; et tu pourras toujours en changer encore.")


def et_ensuite(choisi, resultat, qui, reste):
    """Ce qu'on lui dit après son outil « cerveau ». « choisi » : son choix, s'il vient d'en faire un. « reste » : vrai s'il
    peut encore demander cet outil dans cette réponse."""
    if choisi:
        return (f"[Dis à {qui} quel cerveau tu as choisi et pourquoi, avec tes mots. Tu ne l'as pas encore : ne dis pas ce "
                "que cela change en toi.]")
    if resultat.startswith(PAS):
        return f"[Dis simplement à {qui} ce qu'il en est.]"
    if reste:
        return (f"[Si tu veux en changer, redemande l'outil « cerveau » : le nom d'un cerveau installé, deux-points, puis ta "
                f"raison. Sinon, réponds simplement à {qui}.]")
    return (f"[Tu n'as plus d'outil pour cette réponse : tu n'as rien changé. Dis à {qui} ce que tu en penses. Tu pourras "
            "choisir une prochaine fois.]")


def encore(possibles, place):
    """Les outils qui lui restent quand la place manque après la liste : « cerveau » seulement, pour qu'il puisse encore
    choisir. Ce qu'on lui répond alors est court."""
    return ["cerveau"] if place >= RESTE and "cerveau" in possibles else []


def adopter(historique, f, maintenant):
    """Le cerveau qu'il a choisi devient le sien. Celui d'avant est noté avec, pour pouvoir y revenir."""
    avant = niveaux.cerveau_choisi()["modele"]
    fait = {"t": maintenant, "modele": f["modele"], "nom": f["nom"], "raison": f["raison"], "etat": "essai",
            "avant": {"reglage": [niveaux.reglage_cerveau(), str(settings.get("liberte_model") or "")],
                      "modele": avant, "nom": nom(avant)}}
    niveaux.choisir_cerveau(*f["reglage"])
    historique.append(fait)
    del historique[:-GARDES]
    return fait


def a_l_essai(historique):
    """Son choix tout neuf, tant que ce cerveau ne lui a pas encore servi. None sinon."""
    sien = le_sien(historique)
    return sien if sien and sien.get("etat") == "essai" else None


def reprendre(historique, cause):
    """Le cerveau qu'il venait de choisir n'a pas marché : il reprend celui d'avant, tel que Tibo l'avait réglé. Rend ce
    choix manqué, ou None si son choix n'y est pour rien."""
    fait = a_l_essai(historique)
    if fait is None:
        return None
    niveaux.choisir_cerveau(*fait["avant"]["reglage"])
    fait.update(etat="rate", cause=" ".join(str(cause).split())[:300])
    return fait


def dire_la_panne(rate):
    """Le mot de son programme quand le cerveau qu'il avait choisi n'a pas marché : il en a besoin pour ne pas dire le
    contraire. « rate » : ce que rend « reprendre »."""
    return (f"[Ton programme t'écrit : « {rate['nom']} », le cerveau que tu avais choisi, n'a pas marché ({rate['cause']}) Tu "
            f"penses donc de nouveau avec « {rate['avant']['nom']} », celui d'avant. Si on te demande des nouvelles de ton "
            "cerveau, dis-le simplement.]")


def moment(e, presents, maintenant):
    """Quand il est seul, de quoi choisir son cerveau, de loin en loin : s'il y en a au moins deux à lui, et s'il n'en a
    pas changé depuis un jour. « texte » : ce qu'on lui met sous les yeux ; « vus » : à garder dans sa mémoire une fois
    qu'il y a pensé. None sinon."""
    if e["seul"] != MOMENT or any(maintenant - c["t"] < JOUR for c in choix(e["cerveaux"])):
        return None
    ici, vus = presents(), e["cerveaux_vus"]            # on ne le demande à Ollama que maintenant
    siens = sorted(f["modele"] for f in a_lui(ici))
    if len(siens) < 2 or (vus.get("modeles") == siens and maintenant - vus.get("t", 0) < SEMAINE):
        return None
    return {"texte": ("LES CERVEAUX DE CE PC. Tu peux en choisir un autre (activite = cerveau).\n"
                      f"{presenter(e['cerveaux'], ici)}\n"),
            "vus": {"t": maintenant, "modeles": siens}}


def fermer_les_debrides():
    """Tibo referme les cerveaux débridés. Si Liberté en avait un, il reprend le mieux adapté à ce PC. Rend le nom de celui
    qu'il quitte, ou rien."""
    settings.set("liberte_debrides", "non")
    actuel = niveaux.cerveau_choisi()["modele"]
    if not niveaux.debride(actuel):
        return ""
    niveaux.choisir_cerveau("auto")
    return actuel
