"""Où sont rangées les données, et reprise de celles des anciennes versions."""
import os
import shutil
from pathlib import Path

FICHIERS = ("reglages.json", "partie.json", "corrections.jsonl")


def dossier_par_defaut(ici):
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "TomsDarts"
    return ici.parent / "donnees"


def reprendre_anciennes(cible, racines=None):
    """Au premier lancement, récupère les données d'une version livrée en zip."""
    if (cible / "reglages.json").exists():
        return None
    if racines is None:
        if os.name != "nt":
            return None
        maison = Path.home()
        racines = [maison / n for n in ("Desktop", "Bureau", "Downloads", "Documents")]
        racines += [maison / "OneDrive" / n for n in ("Desktop", "Bureau", "Documents")]
    trouves = []
    for r in racines:
        for motif in ("*/donnees/reglages.json", "*/*/donnees/reglages.json", "donnees/reglages.json"):
            try:
                # On ne prend que nos dossiers, reconnus au serveur livré à côté.
                trouves += [f.parent for f in r.glob(motif)
                            if (f.parent.parent / "application" / "serveur.py").is_file()]
            except OSError:
                continue
    if not trouves:
        return None
    ancien = max(trouves, key=lambda d: (d / "reglages.json").stat().st_mtime)
    cible.mkdir(parents=True, exist_ok=True)
    for n in FICHIERS:
        if (ancien / n).is_file():
            shutil.copy2(ancien / n, cible / n)
    return ancien
