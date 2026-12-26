"""Vérification rapide avant de compiler : l'application se vérifie elle-même, depuis son code.

C'est la même vérification que « liberte.exe --verifier » (src/verification.py) : son programme est lisible, ses
images sont là, sa fenêtre se dessine, son dossier est gardé, son espace d'essai calcule. Tout se passe dans un
profil temporaire : rien n'est lu ni écrit chez Tibo.
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
profil = tempfile.TemporaryDirectory(prefix="liberte_fumee_", ignore_cleanup_errors=True)
os.environ["HOME"] = profil.name
os.environ["USERPROFILE"] = profil.name
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import verification  # noqa: E402


def main():
    code = verification.lancer(Path(profil.name) / "verification.txt")
    if code != 0:
        sys.exit(code)
    print("BUILD SMOKE TEST OK", flush=True)


if __name__ == "__main__":
    main()
