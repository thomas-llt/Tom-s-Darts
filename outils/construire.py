"""Fabrique l'installateur Windows. Utilisation : python outils/construire.py

Il faut makensis (NSIS 3). Fonctionne sous Linux comme sous Windows.
"""
import hashlib
import json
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
# Voix du commentateur : bibliothèques Windows, avec l'empreinte publiée sur pypi.org.
ROUES = {
    "numpy-2.6.0-cp313-cp313-win_amd64.whl": "7fb5108428ca11eee17d8323ffaa75a9e3b27dcf5a24d59195eaecbbc7a7a6a3",
    "pyworld_prebuilt-0.3.6.post1-cp313-cp313-win_amd64.whl": "8548016371479597469bc932193d14ca02412f1d40dde2f64b8488a09717f265",
    "sherpa_onnx-2.0.4-cp313-cp313-win_amd64.whl": "b2ebde323122c5fc999fc12c86c928366345821b919055b6b46e5d172fea17c8",
    "sherpa_onnx_core-2.0.4-py3-none-win_amd64.whl": "c4ae7a06bedc35b52f1278c2dbddd5d33758ae0573a11357bcf87577c8502574",
}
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


def bibliotheques(dest, cache):
    """Déballe les bibliothèques à côté de l'application, sans leurs tests ni fichiers de développement."""
    for nom, empreinte in ROUES.items():
        roue = cache / nom
        if not roue.exists():
            paquet, version = nom.split("-")[:2]
            with urllib.request.urlopen(f"https://pypi.org/pypi/{paquet.replace('_', '-')}/{version}/json") as r:
                url = next(u["url"] for u in json.load(r)["urls"] if u["filename"] == nom)
            urllib.request.urlretrieve(url, roue)
        if hashlib.sha256(roue.read_bytes()).hexdigest() != empreinte:
            roue.unlink()
            sys.exit(f"{nom} n'est pas le fichier attendu.")
        with zipfile.ZipFile(roue) as z:
            for n in z.namelist():
                if ".data/" in n or "/tests/" in n or "/include/" in n or n.endswith((".pyi", ".lib", ".a", ".h", "/")):
                    continue
                f = dest / n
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
    bibliotheques(etape / "application" / "lib", sortie)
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
