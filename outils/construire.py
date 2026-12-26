"""Fabrique l'installateur Windows. Utilisation : python outils/construire.py

Il faut makensis (NSIS 3). Fonctionne sous Linux comme sous Windows.
"""
import hashlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "application"))
from version import NUMERO, VERSION  # noqa: E402

PYTHON = "3.13.17"
EMPREINTE = "dce409744b088f94c6e37ba41f8100c384c27e029e843237364c602d30d475e5"
SUPERFLU = ("Lib/test", "Lib/idlelib", "Lib/turtledemo", "Lib/tkinter", "Lib/site-packages", "Lib/ensurepip",
            "libs", "include", "tcl", "Tools")


def python_portable(dest, cache):
    paquet = cache / f"python-{PYTHON}.nupkg"
    if not paquet.exists():
        url = f"https://api.nuget.org/v3-flatcontainer/python/{PYTHON}/python.{PYTHON}.nupkg"
        urllib.request.urlretrieve(url, paquet)
    if hashlib.sha256(paquet.read_bytes()).hexdigest() != EMPREINTE:
        paquet.unlink()
        sys.exit("Le Python téléchargé n'est pas celui attendu.")
    with zipfile.ZipFile(paquet) as z:
        for n in z.namelist():
            court = n.removeprefix("tools/")
            if court != n and not court.startswith(tuple(s + "/" for s in SUPERFLU)) and not n.endswith((".pdb", "/")):
                f = dest / court
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(z.read(n))


def notes():
    """Le passage de Nouveautes.txt qui parle de cette version."""
    texte = (RACINE / "Nouveautes.txt").read_text("utf-8")
    debut = texte.index(f"\n{VERSION}, ") + 1
    fin = texte.find("\nbêta ", debut)
    return "\n".join(l.strip() if l.startswith("  -") else l.rstrip().replace("    ", "  ", 1)
                     for l in texte[debut:fin if fin > 0 else None].splitlines()[1:]).strip()


def main():
    sortie, etape = RACINE / "sortie", RACINE / "sortie" / "contenu"
    shutil.rmtree(etape, ignore_errors=True)
    etape.mkdir(parents=True)
    python_portable(etape / "python", sortie)
    shutil.copytree(RACINE / "application", etape / "application", ignore=shutil.ignore_patterns("__pycache__"))
    # Accents et fins de ligne lisibles par le Bloc-notes.
    (etape / "Nouveautes.txt").write_bytes((RACINE / "Nouveautes.txt").read_text("utf-8").replace("\n", "\r\n").encode("utf-8-sig"))
    (sortie / "notes.txt").write_text(notes() + "\n", "utf-8")
    exe = sortie / f"Toms-Darts-beta-{NUMERO}.exe"
    numero4 = ".".join((NUMERO.split(".") + ["0"] * 4)[:4])
    subprocess.run(["makensis", "-V2", f"-DNUMERO={NUMERO}", f"-DNUMERO4={numero4}", f"-DCONTENU={etape}", f"-DEXE={exe}",
                    str(RACINE / "installateur" / "installateur.nsi")], check=True)
    print(exe, f"{exe.stat().st_size / 1e6:.1f} Mo")


if __name__ == "__main__":
    main()
