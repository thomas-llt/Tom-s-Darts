"""Statistiques des joueurs, gardées d'une partie à l'autre.

Chaque partie terminée est une ligne de parties.jsonl, avec toutes ses fléchettes :
une nouvelle statistique pourra donc aussi être calculée sur les anciennes parties.
Ce fichier reste sur l'ordinateur.
"""
import json
import os
import time

from moteur import JEUX

FICHIER = "parties.jsonl"
SANS_GAGNANT = {"entrainement"}
# Jeux où le score final se compare d'une partie à l'autre, à réglages égaux.
RECORDS = {"shanghai": "tours", "moitie": "depart", "plushaut": "tours"}
PALIERS = (180, 140, 100, 60)


def resumer(partie):
    """Ce que l'on garde d'une partie, ou None si elle ne compte pas."""
    m = partie.moteur
    if partie.jeu not in SANS_GAGNANT and m.statut != "fini":
        return None                                   # partie abandonnée
    fleches = [e for e in partie.journal if e["type"] == "flechette"]
    volees, k = [], 0
    for joueur, volee, depasse in m.volees():
        l = []
        for d in volee:
            e, k = fleches[k], k + 1
            if not d["ignoree"]:
                l.append({"n": d["t"].n, "m": d["t"].m, "x": e["x"], "y": e["y"], "s": e.get("source")})
        if l:
            volees.append({"j": joueur, "p": sum(d["points"] for d in volee), "d": depasse, "f": l})
    if not volees:
        return None
    return {"id": partie.id, "date": partie.date, "jeu": partie.jeu, "options": partie.options,
            "joueurs": [{"id": j["id"], "nom": j["nom"], "score": m.principal(i)} for i, j in enumerate(partie.joueurs)],
            "gagnants": m.gagnants, "volees": volees}


class Historique:
    def __init__(self, dossier):
        self.chemin = dossier / FICHIER
        self.parties = {}
        try:
            lignes = self.chemin.read_text("utf-8").splitlines()
        except (OSError, ValueError):
            lignes = []
        for l in lignes:
            try:
                p = json.loads(l)
                calculer([p])                         # une ligne abîmée ne doit pas tout bloquer
                self.parties[p["id"]] = p
            except (ValueError, KeyError, TypeError, IndexError, AttributeError):
                print("Une partie illisible est ignorée dans les statistiques.")

    def ajouter(self, partie):
        p = resumer(partie)
        if not p or p["id"] in self.parties:
            return
        self.parties[p["id"]] = p
        try:
            # Le retour à la ligne est devant : une ligne coupée par une panne n'abîme pas la suivante.
            with open(self.chemin, "a", encoding="utf-8") as f:
                f.write("\n" + json.dumps(p, ensure_ascii=False, separators=(",", ":")))
        except OSError as err:
            print("Statistiques non enregistrées :", err)

    def effacer(self):
        """Remise à zéro. L'ancien fichier est mis de côté, pas détruit."""
        if self.chemin.exists():
            os.replace(self.chemin, self.chemin.with_name(time.strftime("parties-avant-%Y%m%d-%H%M%S.jsonl")))
        self.parties = {}

    def ancien_id(self, nom, pris):
        """Un prénom supprimé puis recréé retrouve ses statistiques."""
        for p in reversed(self.parties.values()):
            for j in p["joueurs"]:
                if j["nom"].lower() == nom.lower() and j["id"] not in pris:
                    return j["id"]
        return None

    def calculer(self, en_cours=None):
        """La partie affichée compte dès sa victoire, et ne compte plus si on l'annule."""
        l = dict(self.parties)
        p = resumer(en_cours) if en_cours and en_cours.moteur.statut == "fini" else None
        if p:
            l[p["id"]] = p
        return calculer(l.values())


def _vide():
    return {"parties": 0, "aPlusieurs": 0, "victoires": 0, "flechettes": 0, "derniere": "",
            "jeux": {}, "duels": {}, "courbe": [], "zones": {}, "triples": 0, "doublesTouches": 0,
            "x01": {"parties": 0, "points": 0, "flechettes": 0, "meilleure": 0, "fin": 0, "essais": 0, "doubles": 0,
                    "paliers": {str(p): 0 for p in PALIERS}, "rapides": {}}}


def _x01(x, partie, volees, gagne):
    depart, sortie = partie["options"]["depart"], partie["options"]["sortie"]
    reste, entre = depart, partie["options"]["entree"] == "simple"
    points = nb = 0
    for v in volees:
        avant = reste, entre
        nb += len(v["f"])
        points += v["p"]
        x["meilleure"] = max(x["meilleure"], v["p"])
        palier = next((p for p in PALIERS if v["p"] >= p), None)
        if palier:
            x["paliers"][str(palier)] += 1
        for k, f in enumerate(v["f"]):
            pts = f["n"] * f["m"]
            if entre and sortie == "double":
                fini = f["m"] == 2 and pts == reste
                # À 50, on ne vise le centre à coup sûr qu'avec la dernière fléchette.
                if fini or (reste <= 40 and reste % 2 == 0) or (reste == 50 and k == 2):
                    x["essais"] += 1
                    x["doubles"] += fini
            if not entre and f["m"] != 2:
                continue
            entre = True
            reste -= pts
        if v["d"]:
            reste, entre = avant
        elif reste == 0:
            x["fin"] = max(x["fin"], v["p"])
    x["parties"] += 1
    x["points"] += points
    x["flechettes"] += nb
    if gagne and reste == 0:
        x["rapides"][str(depart)] = min(x["rapides"].get(str(depart), nb), nb)
    return round(points * 3 / nb, 1)


def calculer(parties):
    """{id du joueur: ses statistiques}"""
    tous = {}
    for p in sorted(parties, key=lambda p: p["date"]):
        jeu, js = p["jeu"], p["joueurs"]
        if jeu not in JEUX:
            continue
        for i, j in enumerate(js):
            volees = [v for v in p["volees"] if v["j"] == i]
            if not volees:
                continue
            s = tous.setdefault(j["id"], _vide())
            gagne = i in p["gagnants"]
            nb = sum(len(v["f"]) for v in volees)
            s["flechettes"] += nb
            s["derniere"] = p["date"]
            for f in (f for v in volees for f in v["f"]):
                s["zones"][str(f["n"])] = s["zones"].get(str(f["n"]), 0) + 1
                s["triples"] += f["m"] == 3
                s["doublesTouches"] += f["m"] == 2
            g = s["jeux"].setdefault(jeu, {"parties": 0, "aPlusieurs": 0, "victoires": 0, "records": {}})
            g["parties"] += 1
            if jeu == "x01":
                s["courbe"].append({"date": p["date"], "v": _x01(s["x01"], p, volees, gagne)})
            if jeu in RECORDS:
                cle = str(p["options"][RECORDS[jeu]])
                g["records"][cle] = max(g["records"].get(cle, 0), j["score"])
            if jeu == "horloge" and gagne:
                g["records"]["min"] = min(g["records"].get("min", nb), nb)
            if jeu == "entrainement":
                g["points"] = g.get("points", 0) + sum(v["p"] for v in volees)
                g["flechettes"] = g.get("flechettes", 0) + nb
                continue                              # ni victoire ni défaite
            s["parties"] += 1
            if len(js) < 2:
                continue                              # seul, on ne gagne contre personne
            for c in (s, g):
                c["aPlusieurs"] += 1
                c["victoires"] += gagne
            for k, a in enumerate(js):
                if k != i:
                    d = s["duels"].setdefault(a["id"], {"parties": 0, "moi": 0, "lui": 0})
                    d["parties"] += 1
                    d["moi"] += gagne
                    d["lui"] += k in p["gagnants"]
    for s in tous.values():
        x = s["x01"]
        x["moyenne"] = round(x["points"] * 3 / x["flechettes"], 1) if x["flechettes"] else None
        x["record"] = max((c["v"] for c in s["courbe"]), default=None)
        s["courbe"] = s["courbe"][-20:]
    return tous
