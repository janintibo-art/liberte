"""« liberte.exe --verifier » : l'application se vérifie elle-même sur ce PC, sans réveiller Liberté.

Rien n'est écrit dans son dossier, sa mémoire n'est pas lue, son cerveau ne reçoit aucune question. Tout ce qui
s'essaie (sa fenêtre, la garde de son dossier, son espace d'essai) se fait dans un dossier temporaire, effacé
ensuite. Le rapport est écrit dans ~/.liberte/verification.txt, ou dans le fichier donné après « --verifier ».
L'application rend 0 si tout ce qui est vérifié est bon, 1 sinon.
"""
import platform
import sys
import tempfile
import traceback
from datetime import datetime
from pathlib import Path

RAPPORT = "verification.txt"
_app = None             # gardée ici : sans personne pour la tenir, elle disparaîtrait avant la fenêtre suivante


def _programme():
    """Son programme est-il lisible ici ? Sans lui, son école serait vide."""
    from src.backend import liberte_ecole as ecole
    sources = ecole.lire_sources()
    absents = [nom for nom, _, _ in ecole.FICHIERS if nom not in sources]
    if absents:
        return False, "fichiers absents : " + ", ".join(absents)
    return True, f"version {ecole.VERSION}, {len(sources)} fichiers, {len(ecole.Ecole(sources).morceaux)} morceaux à étudier"


def _images():
    from src.ui.liberte_fenetre import ressource
    absentes = [nom for nom in ("liberte.png", "liberte.ico") if not ressource(nom).is_file()]
    return not absentes, ("absentes : " + ", ".join(absentes)) if absentes else str(ressource("liberte.png").parent)


def _application():
    global _app
    from PyQt6.QtWidgets import QApplication
    from src.ui import style
    _app = QApplication.instance() or QApplication(sys.argv[:1])
    style.apply_theme("sombre", 12)
    _app.setStyleSheet(style.build_stylesheet())
    return _app


def _fenetre(dossier):
    """Sa fenêtre et l'autre onglet se construisent et se dessinent, dans un dossier d'essai : Liberté n'y est pas réveillé."""
    app = _application()
    from src.backend import liberte as lib
    from src.ui.liberte_fenetre import Fenetre
    fenetre = Fenetre(lib.Maison(Path(dossier) / "fenetre"))
    try:
        for onglet in reversed(range(fenetre.onglets.count())):
            fenetre.onglets.setCurrentIndex(onglet)
            dessin = fenetre.grab()
            if dessin.isNull() or dessin.width() < 400:
                return False, f"l'onglet « {fenetre.onglets.tabText(onglet)} » ne se dessine pas"
        return True, (f"dessinée en {dessin.width()} x {dessin.height()}, {fenetre.onglets.count()} onglets, écran "
                      f"« {app.platformName()} »")
    finally:
        fenetre.conversation.shutdown()
        fenetre.autre.arreter()
        fenetre.deleteLater()


def _reglages(dossier):
    """Ses réglages et la page où Tibo compare des cerveaux se dessinent. Fermés, ils ne demandent rien à Ollama."""
    _application()
    from src.backend import liberte as lib
    from src.ui.liberte_comparaison import Comparaison
    from src.ui.liberte_reglages import ReglagesLiberte
    maison, tailles = lib.Maison(Path(dossier) / "reglages"), []
    for page in (ReglagesLiberte(maison), Comparaison(maison)):
        dessin = page.grab()
        tailles.append(f"{dessin.width()} x {dessin.height()}")
        page.deleteLater()
        if dessin.isNull() or dessin.width() < 400:
            return False, f"« {page.windowTitle()} » ne se dessine pas"
    return True, "réglages " + tailles[0] + ", comparaison des cerveaux " + tailles[1]


def _garde(dossier):
    """Deux programmes ne le réveillent jamais en même temps : le second doit être refusé, puis accepté."""
    from src.backend import liberte as lib
    premier, second = lib.Maison(Path(dossier) / "garde"), lib.Maison(Path(dossier) / "garde")
    premier.reserver()
    try:
        try:
            second.reserver()
        except lib.Occupe:
            pass
        else:
            return False, "un second programme a pu prendre son dossier déjà gardé"
    finally:
        premier.rendre()
    second.reserver()
    second.rendre()
    return True, "le second programme est refusé, puis accepté quand le premier a fini"


def _essai():
    """Son espace d'essai calcule, et refuse ce qui sort de lui."""
    from src.backend import liberte_essai as essai
    machine, arret = essai.essayer("total = 0\nfor i in range(1, 8):\n    total += i * 6\nprint(total)")
    valeur, _ = machine.calculer("total")
    if arret or valeur != 168:
        return False, f"le calcul a donné {valeur!r} {arret}"
    refus = essai.essayer("import os")[1]
    if not refus:
        return False, "« import os » n'a pas été refusé"
    return True, "il calcule, et refuse « import os »"


def _ici():
    """Ce que l'application trouve sur ce PC. Rien n'est ouvert : on regarde seulement ce qui existe."""
    from src.backend import liberte as lib
    from src.backend import liberte_niveaux as niveaux
    from src.backend import settings
    lignes = []
    dossier = lib.dossier()
    lignes.append(f"Son dossier : {dossier} ({'il existe' if dossier.is_dir() else 'pas encore créé'})")
    lignes.append("Sa mémoire : " + ("un fichier memoire.json est là (non lu)" if (dossier / "memoire.json").is_file()
                                     else "pas encore de memoire.json : il n'est pas encore né dans ce dossier"))
    lignes.append(f"Ses réglages : {settings.SETTINGS_FILE} ({'présents' if settings.SETTINGS_FILE.is_file() else 'pas encore écrits'})")
    lignes.append("Ceux d'IA Manager : " + ("présents" if settings.ANCIENS.is_file() else "absents"))
    pc = niveaux.materiel()
    lignes.append(f"Ce PC : carte « {pc['carte'] or 'inconnue'} », {pc['vram']:.1f} Go de mémoire graphique, "
                  f"{pc['ram']:.1f} Go de mémoire vive")
    etat = lib.etat_cerveau()
    dit = {"pret": "prêt", "absent": "Ollama répond, mais ce modèle n'est pas installé",
           "eteint": "Ollama ne répond pas (il n'est pas ouvert, ou pas installé)"}
    lignes.append(f"Son cerveau : « {lib.modele_choisi()} », {dit.get(etat, etat)}")
    if pc["vram"] and etat != "eteint":
        from src.backend import liberte_repartition as repartition
        libres = repartition.libre_sans(niveaux.charges(), repartition.libre())
        prevu = repartition.prevoir(repartition.poids(lib.modele_choisi()), libres)
        lignes.append("Libre pour lui en ce moment : {} sur la carte graphique, {} en mémoire vive".format(
            *map(repartition.environ, libres)))
        lignes.append("Ce cerveau y prendrait environ {} et {}".format(
            *map(repartition.environ, (prevu["carte"], prevu["vive"]))) + (
            f" : il manquerait {repartition.environ(prevu['manque'])}" if prevu["manque"] > repartition.TOLERE else ""))
    return lignes


def lancer(sortie=None):
    """Fait toutes les vérifications, écrit le rapport, et rend 0 si tout est bon."""
    from src.backend import settings
    rapport = Path(sortie) if sortie else settings.CONFIG_DIR / RAPPORT
    lignes = [f"Vérification de l'application de Liberté, le {datetime.now():%d/%m/%Y à %H:%M}",
              f"Python {platform.python_version()}, {platform.system()} {platform.release()}, "
              + ("application installée (exe)" if getattr(sys, "frozen", False) else "lancée depuis son code"), ""]
    bon = True
    with tempfile.TemporaryDirectory(prefix="liberte_verification_") as dossier:
        for titre, essai in (("Son programme est lisible", _programme), ("Ses images sont là", _images),
                             ("Sa fenêtre se dessine", lambda: _fenetre(dossier)),
                             ("Ses réglages se dessinent", lambda: _reglages(dossier)),
                             ("Son dossier est gardé", lambda: _garde(dossier)),
                             ("Son espace d'essai calcule", _essai)):
            try:
                reussi, detail = essai()
            except Exception:
                reussi, detail = False, traceback.format_exc()
            bon = bon and reussi
            lignes.append(f"[{'OK' if reussi else 'ÉCHEC'}] {titre} : {detail}")
    lignes.append("")
    try:
        lignes += _ici()
    except Exception:
        lignes.append("Ce PC n'a pas pu être regardé :\n" + traceback.format_exc())
    lignes += ["", "TOUT EST BON" if bon else "AU MOINS UNE VÉRIFICATION A ÉCHOUÉ"]
    texte = "\n".join(lignes) + "\n"
    try:
        rapport.parent.mkdir(parents=True, exist_ok=True)
        rapport.write_text(texte, encoding="utf-8")
    except OSError:
        bon = False
    try:
        print(texte)            # l'exe n'a pas de console : là, rien ne s'affiche, le rapport est dans le fichier
    except (OSError, UnicodeError):
        pass
    return 0 if bon else 1
