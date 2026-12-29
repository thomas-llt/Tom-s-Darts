"""Fabrique les extraits du commentateur : python outils/voix.py MODELES [morceau/total] [noms...]

À relancer seulement si on change la voix ou les phrases. MODELES est un dossier qui contient le
modèle de voix (voir application/commentateur.py) et deux modèles de relecture des releases
asr-models de k2-fsa/sherpa-onnx. Il faut ffmpeg et : pip install sherpa-onnx numpy pyworld-prebuilt

Chaque nombre est relu par les deux modèles, et doit être reconnu parmi tous les autres nombres.
"""
import difflib
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "application"))
from commentateur import NOM, Voix, ecrire, entrain  # noqa: E402

SORTIE = RACINE / "application" / "web" / "voix"
ESSAIS = 14
UNITES = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize "
          "dix-sept dix-huit dix-neuf vingt").split()
DIZAINES = {20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante"}


def mots(n):
    if n <= 20:
        return UNITES[n]
    if n < 80:
        d = 60 if n >= 60 else n // 10 * 10
        r = n - d
        return DIZAINES[d] + ("" if not r else (" et " if r in (1, 11) else "-") + mots(r))
    if n < 100:
        return "quatre-vingts" if n == 80 else "quatre-vingt-" + mots(n - 80)
    return "cent" + (" " + mots(n % 100) if n % 100 else "")


def phrases():
    # Un petit nombre tout seul est trop court pour être dit et relu correctement.
    p = {f"v{n}": ("{} !" if n >= 40 or not n else "{} points !" if n >= 20 else "Seulement {} !", n) for n in range(181)}
    p |= {f"r{n}": ("Il te reste {} !", n) for n in range(1, 171)}
    p |= {f"c{n}": ("Vise le numéro {} !", n) for n in range(1, 21)}
    p |= {k: (t, None) for k, t in {
        "cbull": "Vise le bull !", "cdouble": "Vise un double !", "ctriple": "Vise un triple !",
        "depasse1": "Oh non, c'est dépassé !", "depasse2": "Dépassé ! Quel dommage !",
        "divise": "Aïe, divisé par deux !", "egalite": "Et c'est une égalité !",
        "bravo1": "Quelle volée !", "bravo2": "C'est magnifique !", "bravo3": "C'est énorme !",
        "bravo4": "Superbe volée !", "parti": "C'est parti !"}.items()}
    return p


# La voix lit souvent le « x » de dix, six ou soixante comme dans « taxi » : on l'écrit comme il s'entend.
PRONONCER = {"soixante": "soissante", "dix-huit": "dizuite", "dix-neuf": "dizneuf", "dix-sept": "disse-sette",
             "dix": "disse", "six": "sisse", "deux": "deu",
             # Le « t » de huit s'entend, celui de quatre-vingt-un et quatre-vingt-onze non.
             "huit": "huite", "quatre-vingt-un": "quatre-vin-un", "quatre-vingt-onze": "quatre-vin-onze",
             "quatre-vingt-huit": "quatre-vin-huite"}
# v81, v91 et r81 sont montés à la main (« quatre-vingt » + « un point ») : ne pas les refabriquer.
# Nombres où Thomas préfère « cinq » écrit comme il s'entend.
CINQ = {35, 45, 54, 55, 57, 145, 151, 154, 155, 156, 157, 165}


def prononce(texte, n=None):
    table = PRONONCER | ({"cinquante": "sinkante", "cinq": "sinke"} if n in CINQ else {})
    # En une passe, les plus longs d'abord : « dix-huit » avant « huit ».
    motif = "|".join(sorted(table, key=len, reverse=True))
    return re.sub(motif, lambda m: table[m[0].lower()].capitalize() if m[0][0].isupper() else table[m[0]], texte, flags=re.I)


# Autre tournure pour les nombres que la voix dit mal avec la première.
SECOURS = {"v": ("Ça fait {} !", "Ça fait {} points !", "Total : {} points !", "Ça nous fait {} points !"), "r": ("Il reste {} !", "Encore {} points !", "Plus que {} !"),
           "c": ("Allez, vise le numéro {} !", "Maintenant, le numéro {} !")}


def lettres(t):
    """Ce qui s'entend, à peu près : sans accents, espaces, lettres doublées ni finales muettes."""
    t = re.sub(r"\d+", lambda m: f" {mots(int(m[0]))} " if int(m[0]) < 200 else m[0], t.lower()).replace("œ", "e")
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    t = re.sub(r"\bvingts\b", "vingt", t).replace("sept", "set")
    t = re.sub(r"\b(cent|sans?|cen)(?=[a-z ])", "san ", t + " ").replace("dix huit", "dizuit").replace("huit", "uit").replace("dizuite", "dizuit").replace(" ", "")   # « sans deux » s'entend comme « cent deux »
    return re.sub(r"(.)\1", r"\1", t)


def reconnu(lu, modele, n):
    lu = lettres(lu)
    if n is None:
        return difflib.SequenceMatcher(None, lu, lettres(modele)).ratio() > .85
    notes = sorted(((difflib.SequenceMatcher(None, lu, lettres(modele.format(mots(k))), False).ratio(), k)
                    for k in range(181)), reverse=True)
    return notes[0][1] == n and notes[0][0] >= .86 and notes[0][0] > notes[1][0]


def exact(lu, n):
    """Second avis, sans tolérance : « 100x60 » ou « 160 Dix » ne passent pas pour 170."""
    if not re.search(r"\d", lu) and lettres(mots(n) if n is not None else lu) in lettres(lu):
        return True
    return re.findall(r"\d+", lu) == [str(n)] and not re.search(r"\d[a-zA-Z]", lu)


def main():
    import numpy as np
    import sherpa_onnx as s
    modeles = Path(sys.argv[1])
    i, total = map(int, (sys.argv[2] if len(sys.argv) > 2 else "0/1").split("/"))
    voix = Voix(modeles / NOM)
    w, c = next(modeles.glob("*whisper-small")), next(modeles.glob("*nemo-fast-conformer-ctc-be-de-en-es-fr*20k"))
    relecteurs = [
        s.OfflineRecognizer.from_nemo_ctc(str(c / "model.onnx"), str(c / "tokens.txt"), num_threads=1),
        s.OfflineRecognizer.from_whisper(str(w / "small-encoder.int8.onnx"), str(w / "small-decoder.int8.onnx"),
                                         str(w / "small-tokens.txt"), language="fr", num_threads=1)]

    def lire(r, x, sr):
        f = r.create_stream()
        blanc = np.zeros(sr // 3)
        f.accept_waveform(sr, np.concatenate([blanc, x, blanc]).astype(np.float32))
        r.decode_stream(f)
        return f.result.text.strip()

    SORTIE.mkdir(parents=True, exist_ok=True)
    tout = phrases()
    a_faire = [(k, None) for k in (sys.argv[3:] or [k for k in list(tout)[i::total] if not (SORTIE / f"{k}.mp3").exists()])]
    for nom, modele in a_faire:
        n = tout[nom][1]
        modele = modele or tout[nom][0]
        texte = modele if n is None else modele.format(mots(n))
        texte = texte[0].upper() + texte[1:]
        texte = prononce(texte, n)
        bonnes, lus = [], []
        for _ in range(ESSAIS):
            brut, sr = voix.brute(texte)
            x = entrain(brut, sr)
            a = lire(relecteurs[0], x, sr)
            b = lire(relecteurs[1], x, sr) if reconnu(a, modele, n) else "?"
            lus.append(f"{a} / {b}")
            if b != "?" and reconnu(b, modele, n) and exact(b, n):
                bonnes.append(x)
            if len(bonnes) == 3:
                break
        if not bonnes:
            print("ÉCHEC", nom, texte, lus, flush=True)
            suite = (tout[nom][0], *SECOURS.get(nom[0], ()))
            if n is not None and modele != suite[-1]:
                a_faire.append((nom, suite[suite.index(modele) + 1]))
            continue
        x = sorted(bonnes, key=len)[len(bonnes) // 2]
        with tempfile.TemporaryDirectory() as t:
            ecrire(f"{t}/x.wav", x, sr)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{t}/x.wav", "-b:a", "64k", str(SORTIE / f"{nom}.mp3")], check=True)
        print("ok", nom, len(bonnes), "/", len(lus), flush=True)


if __name__ == "__main__":
    main()
