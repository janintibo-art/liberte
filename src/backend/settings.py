"""Les réglages de l'application de Liberté, gardés dans ~/.liberte/reglages.json (hors de son dossier : c'est là
qu'est noté où se trouve son dossier).

Au tout premier lancement, si IA Manager est installé sur ce PC, une partie des réglages de Liberté y est reprise,
une seule fois : où est son dossier, quel cerveau, quelle façon de réfléchir, et ce que Tibo lui avait fermé. C'est
le même Liberté qui se réveille ici. Ce que Tibo lui avait OUVERT hors de son dossier (Internet, les logiciels
prêtés, les « oui, toujours ») n'est pas repris : un accord donné dans un programme ne vaut pas pour un autre, et
Tibo le redonne ici s'il le veut. Rien d'autre n'est lu dans les réglages d'IA Manager (ni clé, ni jeton), et rien
n'y est écrit."""

import json
import os
import tempfile
from pathlib import Path
from threading import RLock
from typing import Any, Dict

CONFIG_DIR = Path.home() / ".liberte"
SETTINGS_FILE = CONFIG_DIR / "reglages.json"
ANCIENS = Path.home() / ".ia_manager" / "config" / "settings.json"      # ceux d'IA Manager, où il habitait d'abord

_LOCK = RLock()
_CACHE = None
_CACHE_MTIME = None

DEFAULTS: Dict[str, Any] = {
    "theme": "sombre",
    "font_size": 12,
    "panneau": True,            # son jardin et ses carnets, à droite de la conversation
    "offline_mode": False,
    "brave_key": "",
    "searxng_url": "",
}


# Ce qui est repris d'IA Manager au premier lancement. Les quatre derniers ne servent qu'à fermer (« non ») : son
# école, le dossier qu'il crée, son atelier, son espace d'essai. Internet et les logiciels prêtés n'y sont pas.
HERITES = ("liberte_dir", "liberte_cerveau", "liberte_model", "liberte_contexte", "liberte_embed", "liberte_reflexion",
           "liberte_ecole", "liberte_rangement", "liberte_atelier", "liberte_essai")


def herites() -> Dict[str, Any]:
    """Ses réglages dans IA Manager, s'il y habitait : seulement ceux de HERITES."""
    try:
        anciens = json.loads(ANCIENS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(anciens, dict):
        return {}
    return {cle: anciens[cle] for cle in HERITES if cle in anciens}


def load() -> Dict[str, Any]:
    global _CACHE, _CACHE_MTIME
    with _LOCK:
        try:
            mtime = SETTINGS_FILE.stat().st_mtime_ns if SETTINGS_FILE.exists() else None
            if _CACHE is not None and mtime == _CACHE_MTIME:
                return dict(_CACHE)
            data = dict(DEFAULTS)
            if SETTINGS_FILE.exists():
                data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
            else:
                data.update(herites())
            _CACHE, _CACHE_MTIME = data, mtime
            return dict(data)
        except Exception:
            return dict(_CACHE or DEFAULTS)


def get(key: str) -> Any:
    return load().get(key, DEFAULTS.get(key))


def set(key: str, value: Any) -> None:  # noqa: A001 - nom volontairement simple
    with _LOCK:
        data = load()
        data[key] = value
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix="reglages_", suffix=".tmp", dir=CONFIG_DIR)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, SETTINGS_FILE)
            global _CACHE, _CACHE_MTIME
            _CACHE = dict(data)
            _CACHE_MTIME = SETTINGS_FILE.stat().st_mtime_ns
        finally:
            if os.path.exists(name):
                os.unlink(name)
