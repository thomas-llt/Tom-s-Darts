"""Voix du commentateur.

Les nombres et les phrases courantes sont des extraits prêts à l'emploi, fabriqués
et relus par outils/voix.py (web/voix/*.mp3). Les phrases avec un prénom sont
fabriquées ici, sur l'ordinateur, puis gardées dans les données. Le modèle de voix
(Supertonic 3, licence OpenRAIL-M) est téléchargé une seule fois au premier lancement.
Tant qu'il manque un extrait, le navigateur utilise la voix de l'ordinateur.
"""
import hashlib
import os
import random
import re
import shutil
import tarfile
import threading
import time
import urllib.request
import wave
from pathlib import Path

NOM = "sherpa-onnx-supertonic-3-tts-int8-2026-05-11"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{NOM}.tar.bz2"
EMPREINTE = "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427"
LOCUTEUR = 5
FICHIERS = ("duration_predictor.int8.onnx", "text_encoder.int8.onnx", "vector_estimator.int8.onnx",
            "vocoder.int8.onnx", "tts.json", "unicode_indexer.bin", "voice.bin")
# Prénoms dont la voix prononce à tort la dernière lettre. Le reste se corrige dans la fiche du joueur.
PRENOMS = {"thomas": "Toma", "denis": "Deni", "alexis": "Alexi"}
PHRASES = {"atoi": "À toi de jouer, {} !", "victoire": "Victoire pour {} !", "debut": "C'est {} qui commence !"}


class Voix:
    def __init__(self, dossier):
        import sherpa_onnx as s
        self.s = s
        m = s.OfflineTtsSupertonicModelConfig(*(str(Path(dossier) / f) for f in FICHIERS))
        self.tts = s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(supertonic=m, num_threads=2)))

    def brute(self, texte, vitesse=1.05):
        import numpy as np
        g = self.s.GenerationConfig()
        g.sid, g.speed, g.num_steps, g.extra = LOCUTEUR, vitesse, 16, {"lang": "fr"}
        a = self.tts.generate(texte, g)
        return np.array(a.samples, np.float64), a.sample_rate

    def dire(self, texte):
        x, sr = self.brute(texte, .92)      # un peu plus lent, pour bien entendre le prénom
        return entrain(x, sr), sr


def entrain(x, sr, haut=1.08, ampleur=1.35):
    """Voix un peu plus haute et mélodie plus marquée, puis silences coupés et volume égalisé."""
    import numpy as np
    import pyworld as pw
    x = np.concatenate([np.zeros(sr // 20), x, np.zeros(sr // 20)])
    f, t = pw.harvest(x, sr)
    spectre, souffle = pw.cheaptrick(x, f, t, sr), pw.d4c(x, f, t, sr)
    v = f > 0
    if v.any():
        m = np.median(f[v])
        f = f.copy()
        f[v] = m * haut * (f[v] / m) ** ampleur
        x = pw.synthesize(f, spectre, souffle, sr)
    fort = np.flatnonzero(np.abs(x) > .008)
    if len(fort):
        x = x[max(0, fort[0] - sr // 40):fort[-1] + sr // 12]
        actif = x[np.abs(x) > .02]
        x = x * .16 / max(1e-3, np.sqrt((actif ** 2).mean()) if len(actif) else 1)
    x = np.tanh(x)                       # pas de saturation sèche sur les pointes
    bord = min(len(x), sr // 100)
    x[-bord:] *= np.linspace(1, 0, bord)
    return x


def ecrire(chemin, x, sr):
    tmp = Path(str(chemin) + ".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32000).astype("<i2").tobytes())
    os.replace(tmp, chemin)


def prononciation(joueur):
    """Ce que dit la voix : la correction saisie, sinon celle connue, sinon le prénom."""
    return joueur.get("dit") or PRENOMS.get(joueur["nom"].lower(), joueur["nom"])


# Petites phrases choisies à l'oreille ; leurs extraits ne se refabriquent pas avec outils/voix.py.
HUMOUR = ("beau", "petit", "rien", "repart")
VARIANTES = {"bravo": 4, "depasse": 2, "beau": 5, "petit": 8, "rien": 4, "repart": 3}
_derniere = {}


def cle(genre, nom):
    return f"{genre}-{hashlib.sha256(nom.encode()).hexdigest()[:12]}"


def adresse(extrait):
    """« v60 » ou « atoi:Léa » devient l'adresse du fichier pour le navigateur."""
    genre, _, nom = extrait.partition(":")
    if nom:
        return f"/prenom/{cle(genre, nom)}.wav"
    if genre in VARIANTES:
        # Jamais deux fois la même phrase de suite.
        n = random.choice([k for k in range(1, VARIANTES[genre] + 1) if k != _derniere.get(genre)])
        _derniere[genre] = n
        genre = f"{genre}{n}"
    return f"/voix/{genre}.mp3"


class Commentateur:
    """Prépare en arrière-plan les phrases avec les prénoms, une fois pour toutes."""

    def __init__(self, dossier, url=URL, changement=lambda: None):
        self.dossier, self.url = Path(dossier), url
        self.prenoms = self.dossier / "prenoms"
        self.reveil, self.noms = threading.Event(), []
        self.etat, self.changement = None, changement      # ce que les réglages affichent

    def demarrer(self):
        threading.Thread(target=self._boucle, daemon=True).start()

    def preparer(self, noms):
        noms = list(noms)
        if noms != self.noms:
            self.noms = noms
            self.reveil.set()

    def chemin(self, fichier):
        if not re.fullmatch(r"[a-z]+-[0-9a-f]{12}\.wav", fichier):
            return None
        c = self.prenoms / fichier
        return c if c.is_file() else None

    def pret(self, genre, nom):
        return (self.prenoms / f"{cle(genre, nom)}.wav").is_file()

    def _dire(self, etat):
        if etat != self.etat:
            self.etat = etat
            self.changement()

    def _manquants(self):
        return [(g, n) for n in self.noms for g in PHRASES if not self.pret(g, n)]

    def _boucle(self):
        while True:
            self.reveil.wait()
            self.reveil.clear()
            if not self._manquants():
                continue
            try:
                self._fabriquer()
            except Exception as err:       # pas d'internet, bibliothèque absente : voix de l'ordinateur
                print("Voix du commentateur indisponible :", err)
                self._dire("La voix du commentateur n’a pas pu être préparée. Nouvel essai dans dix minutes.")
                self.reveil.wait(600)
                self.reveil.set()

    def _fabriquer(self):
        self.prenoms.mkdir(parents=True, exist_ok=True)
        self.installer()
        voix = Voix(self.dossier / NOM)      # libérée ensuite : elle prend de la mémoire
        while m := self._manquants():
            genre, nom = m[0]
            self._dire(f"Le commentateur apprend le prénom {nom}.")
            # Trois prises, on garde celle de durée moyenne : une prise ratée est trop courte ou trop longue.
            prises = sorted((voix.dire(PHRASES[genre].format(nom)) for _ in range(3)), key=lambda p: len(p[0]))
            ecrire(self.prenoms / f"{cle(genre, nom)}.wav", *prises[1])
        self._dire(None)

    def installer(self):
        if (self.dossier / NOM / "complet").is_file():
            return
        paquet, etape = self.dossier / "modele.tar.bz2", self.dossier / "etape"
        h = hashlib.sha256()
        req = urllib.request.Request(self.url, headers={"User-Agent": "toms-darts"})
        with urllib.request.urlopen(req, timeout=30) as r, open(paquet, "wb") as f:
            total, lu = int(r.headers.get("Content-Length") or 0), 0
            while bloc := r.read(1 << 18):
                h.update(bloc)
                f.write(bloc)
                lu += len(bloc)
                if total:
                    self._dire(f"Téléchargement de la voix du commentateur, une seule fois : {lu * 10 // total * 10} %")
        if h.hexdigest() != EMPREINTE:
            paquet.unlink()
            raise OSError("modèle de voix abîmé pendant le téléchargement")
        self._dire("Installation de la voix du commentateur.")
        shutil.rmtree(etape, ignore_errors=True)
        with tarfile.open(paquet) as t:
            t.extractall(etape, filter="data")
        shutil.rmtree(self.dossier / NOM, ignore_errors=True)
        os.replace(etape / NOM, self.dossier / NOM)
        (self.dossier / NOM / "complet").write_text(time.strftime("%Y-%m-%d"))
        paquet.unlink()
        shutil.rmtree(etape, ignore_errors=True)
