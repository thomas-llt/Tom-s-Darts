"""Tournois : une seule cible, donc un match à la fois.

On garde le tirage et le vainqueur de chaque match ; le tableau, le classement et
le prochain match s'en déduisent toujours. Les joueurs sont désignés par leur rang
dans le tirage.
"""
import random
import time
import uuid

FORMULES = {"elimination": "Élimination directe", "championnat": "Tous contre tous"}
MIN_JOUEURS = 3
MAX_JOUEURS = {"elimination": 16, "championnat": 8}      # à 8, « tous contre tous » fait déjà 28 matchs
SANS_TOURNOI = {"entrainement"}                          # aucun gagnant
NOMS_TOURS = {1: "Finale", 2: "Demi-finale", 4: "Quart de finale", 8: "Huitième de finale"}
POINTS_GAGNE, POINTS_NUL = 2, 1


def placement(taille):
    """Ordre des places du tableau : ceux qui passent un tour sont répartis partout."""
    l = [0]
    while len(l) < taille:
        n = 2 * len(l)
        l = [x for p in l for x in (p, n - 1 - p)]
    return l


class Tournoi:
    def __init__(self, formule, jeu, options, joueurs, resultats=None, en_cours=None, id=None, date=None):
        self.id = id or uuid.uuid4().hex
        self.date = date or time.strftime("%Y-%m-%dT%H:%M:%S")
        self.formule, self.jeu, self.options, self.joueurs = formule, jeu, options, joueurs
        self.resultats = resultats or {}          # {"n° du match": {"gagnants": [...], "forfait": bool}}
        self.en_cours = en_cours                  # {"match": n°, "partie": id de la partie}
        self.calculer()

    @classmethod
    def tirer(cls, formule, jeu, options, joueurs):
        return cls(formule, jeu, options, random.sample(joueurs, len(joueurs)))

    def sauver(self):
        return {k: getattr(self, k) for k in
                ("formule", "jeu", "options", "joueurs", "resultats", "en_cours", "id", "date")}

    # Matchs ---------------------------------------------------------------
    def calculer(self):
        self.matchs = []
        (self._tableau if self.formule == "elimination" else self._championnat)()
        self.prochain = next((k for k, m in enumerate(self.matchs)
                              if not m["gagnants"] and None not in m["joueurs"]), None)
        self.fini = self.prochain is None
        self.champion = self.matchs[-1]["gagnants"][0] if self.fini and self.formule == "elimination" else None
        self.classement = self._classer()
        if self.fini and self.champion is None:
            self.champion = self.classement[0]["joueur"]

    def _match(self, tour, joueurs, exempt=False):
        r = self.resultats.get(str(len(self.matchs)), {})
        self.matchs.append({"tour": tour, "joueurs": joueurs, "exempt": exempt, "forfait": r.get("forfait", False),
                            "gagnants": [j for j in joueurs if j is not None] if exempt else r.get("gagnants", [])})

    def _tableau(self):
        taille = 2
        while taille < len(self.joueurs):
            taille *= 2
        places = [p if p < len(self.joueurs) else None for p in placement(taille)]
        exempts = True                            # seul le premier tour peut avoir des places vides
        while len(places) > 1:
            debut = len(self.matchs)
            for a, b in zip(places[::2], places[1::2]):
                self._match(NOMS_TOURS[len(places) // 2], [a, b], exempts and b is None)
            places = [m["gagnants"][0] if m["gagnants"] else None for m in self.matchs[debut:]]
            exempts = False

    def _championnat(self):
        ronde = list(range(len(self.joueurs))) + [None] * (len(self.joueurs) % 2)
        n = len(ronde)
        for tour in range(1, n):
            for a, b in zip(ronde[:n // 2], ronde[:n // 2 - 1:-1]):
                if None not in (a, b):
                    self._match(f"Tour {tour}", [a, b])
            ronde.insert(1, ronde.pop())
        if all(m["gagnants"] for m in self.matchs):
            premiers = [c["joueur"] for c in self._classer() if c["rang"] == 1]
            if len(premiers) > 1:
                self._match("Barrage", premiers)

    def _classer(self):
        if self.formule == "elimination":
            return self._classer_tableau()
        joues = [m for m in self.matchs if m["gagnants"] and m["tour"] != "Barrage"]

        def points(i, parmi):
            return sum(0 if i not in m["gagnants"] else POINTS_GAGNE if len(m["gagnants"]) == 1 else POINTS_NUL
                       for m in joues if i in m["joueurs"] and set(m["joueurs"]) <= parmi)
        tous = set(range(len(self.joueurs)))
        pts = {i: points(i, tous) for i in tous}
        # À égalité de points, une fois tout joué : les matchs entre ex æquo départagent, puis le barrage.
        complet = len(joues) == len(tous) * (len(tous) - 1) // 2
        entre = {i: points(i, {k for k in tous if pts[k] == pts[i]}) if complet else 0 for i in tous}
        barrage = self.matchs[-1] if self.matchs and self.matchs[-1]["tour"] == "Barrage" else {"gagnants": []}
        note = {i: (pts[i], entre[i], i in barrage["gagnants"]) for i in tous}
        l = []
        for i in sorted(tous, key=lambda i: note[i], reverse=True):
            miens = [m for m in joues if i in m["joueurs"]]
            nuls = sum(i in m["gagnants"] and len(m["gagnants"]) > 1 for m in miens)
            gagnes = sum(m["gagnants"] == [i] for m in miens)
            l.append({"joueur": i, "rang": 1 + sum(note[k] > note[i] for k in tous), "points": pts[i],
                      "gagnes": gagnes, "nuls": nuls, "perdus": len(miens) - gagnes - nuls})
        return l

    def _classer_tableau(self):
        """Rang = nombre de joueurs encore en course après l'élimination, plus un."""
        l, restants = {}, len(self.joueurs)
        for tour in dict.fromkeys(m["tour"] for m in self.matchs):
            perdants = [j for m in self.matchs if m["tour"] == tour and m["gagnants"]
                        for j in m["joueurs"] if j is not None and j not in m["gagnants"]]
            restants -= len(perdants)
            l |= {j: restants + 1 for j in perdants}
        if self.fini:
            l[self.champion] = 1
        return [{"joueur": j, "rang": r} for j, r in sorted(l.items(), key=lambda x: x[1])]

    # Déroulement ----------------------------------------------------------
    def nul_permis(self, k):
        return self.formule == "championnat" and self.matchs[k]["tour"] != "Barrage"

    def enregistrer(self, k, gagnants, forfait=False):
        self.resultats[str(k)] = {"gagnants": gagnants, "forfait": forfait}
        self.en_cours = None
        self.calculer()

    def suit(self, partie):
        """Numéro du match que joue cette partie, ou None si elle est hors tournoi."""
        c = self.en_cours
        return c["match"] if partie and c and c["partie"] == partie.id else None

    def _ensuite(self, k):
        """Le match d'après, pour prévenir les joueurs. None = le gagnant du match k."""
        return next((m["joueurs"] for m in self.matchs[k + 1:] if not m["gagnants"]), None)

    def vue(self, partie=None):
        k = self.suit(partie)
        return {"id": self.id, "formule": self.formule, "nomFormule": FORMULES[self.formule], "jeu": self.jeu,
                "options": self.options, "joueurs": self.joueurs, "matchs": self.matchs, "prochain": self.prochain, "enCours": k,
                "ensuite": None if k is None else self._ensuite(k),
                "departage": k is not None and len(partie.moteur.gagnants) > 1 and not self.nul_permis(k),
                "classement": self.classement, "fini": self.fini, "champion": self.champion,
                "entame": bool(self.resultats)}

    def resume(self):
        """Ce que les statistiques gardent."""
        rangs = {c["joueur"]: c["rang"] for c in self.classement}
        return {"id": self.id, "date": self.date, "formule": self.formule, "jeu": self.jeu,
                "joueurs": [{"id": j["id"], "nom": j["nom"], "rang": rangs[i]} for i, j in enumerate(self.joueurs)]}
