"""Cherche une nouvelle version sur GitHub et l'installe sur demande."""
import hashlib
import json
import os
import subprocess
import threading
import time
import urllib.request

from version import DEPOT, NUMERO, ordre

ADRESSE = f"https://api.github.com/repos/{DEPOT}/releases?per_page=10"
PAUSE = 6 * 3600
AU_PLUS = 60      # GitHub limite les demandes : pas plus d'une par minute


def choisir(versions, actuel):
    """La plus récente version plus haute que l'actuelle, ou None."""
    mieux = None
    for v in versions:
        try:
            n = v["tag_name"].removeprefix("beta-").removeprefix("v")
            if v.get("draft") or ordre(n) <= ordre(mieux["numero"] if mieux else actuel):
                continue
            f = next(a for a in v["assets"] if a["name"].endswith(".exe"))
            if not str(f.get("digest") or "").startswith("sha256:"):
                continue
            mieux = {"numero": n, "nom": v.get("name") or n, "notes": (v.get("body") or "").strip()[:1500],
                     "url": f["browser_download_url"], "empreinte": f["digest"][7:]}
        except (KeyError, ValueError, StopIteration):
            continue
    return mieux


class MiseAJour:
    def __init__(self, app, dossier, adresse=ADRESSE):
        self.app, self.dossier, self.adresse = app, dossier, adresse
        self.trouvee = None
        self.reveil, self.derniere = threading.Event(), None

    def surveiller(self):
        while True:
            self.derniere = time.monotonic()
            self.chercher()
            self.reveil.wait(PAUSE)
            self.reveil.clear()

    def demander(self):
        """L'écran vient d'être rouvert : on regarde tout de suite."""
        if self.derniere is not None and time.monotonic() - self.derniere > AU_PLUS:
            self.reveil.set()

    def _ouvrir(self, url):
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "toms-darts"}), timeout=20)

    def chercher(self):
        try:
            with self._ouvrir(self.adresse) as r:
                self.trouvee = choisir(json.load(r), NUMERO)
        except (OSError, ValueError):       # pas d'internet : on joue normalement
            return
        if self.app.maj and self.app.maj["etat"] == "encours":
            return
        t = self.trouvee
        self._dire({"nom": t["nom"], "notes": t["notes"], "etat": "disponible"} if t else None)

    def _dire(self, maj):
        with self.app.cond:
            if maj != self.app.maj:
                self.app.maj = maj
                self.app._publier()

    def installer(self):
        with self.app.cond:
            if not self.trouvee or self.app.maj["etat"] == "encours":
                return
            self._dire({**self.app.maj, "etat": "encours"})
        threading.Thread(target=self._installer, daemon=True).start()

    def _installer(self):
        t, fichier = self.trouvee, self.dossier / "mise-a-jour.exe"
        try:
            h = hashlib.sha256()
            with self._ouvrir(t["url"]) as r, open(fichier, "wb") as f:
                while bloc := r.read(1 << 16):
                    h.update(bloc)
                    f.write(bloc)
            if h.hexdigest() != t["empreinte"]:
                fichier.unlink()
                raise OSError("fichier abîmé pendant le téléchargement")
            self.lancer(fichier)
        except OSError as err:
            print("Mise à jour impossible :", err)
            self._dire({**self.app.maj, "etat": "echec"})

    def lancer(self, fichier):
        if os.name != "nt":
            raise OSError("installation prévue pour Windows")
        # L'installateur arrête l'application, la remplace, puis la relance.
        subprocess.Popen([str(fichier), "/S", "/RELANCER"], cwd=str(self.dossier), close_fds=True,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
