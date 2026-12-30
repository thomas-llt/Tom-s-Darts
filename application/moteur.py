"""Règles des jeux.

Une partie = des options, des joueurs et un journal d'événements. À chaque
changement (annulation, correction d'une pointe) le journal est rejoué depuis
le début : les scores sont donc toujours cohérents.
"""
import random
import time
import uuid
from functools import lru_cache

from cible import RATE, Touche, touche_depuis_position

INFINI = 0


def choix(cle, nom, defaut, *valeurs, oui=None, pas=False):
    """Un réglage. `oui` = (valeur, phrase) le montre en interrupteur, `pas` en - / +."""
    return {"cle": cle, "nom": nom, "defaut": defaut, "oui": oui and {"v": oui[0], "nom": oui[1]}, "pas": pas,
            "valeurs": [{"v": v, "nom": n} for v, n in valeurs]}


def pluriel(n, mot):
    return f"{n} {mot}{'s' if n > 1 else ''}"


# --------------------------------------------------------------------------
class Jeu:
    id = nom = resume = ""
    min_joueurs = 1
    avec_points = True       # le total de la volée a un sens
    avec_moyenne = False     # la moyenne par volée a un sens
    options = []
    regles = []

    def __init__(self, joueurs, options):
        self.joueurs = joueurs
        self.opt = options
        self.nb = len(joueurs)
        self.courant = 0
        self.tour = 1
        self.volee = []          # touches de la volée en cours
        self.passees = []        # volées terminées, pour les statistiques
        self.nb_volees = 0       # sert à ignorer les doubles appuis
        self.statut = "jeu"      # jeu | retrait | fini
        self.depasse = False
        self.gagnants = []
        self.effets = []
        self.marques = [0] * self.nb       # points lancés, pour la moyenne
        self.lancees = [0] * self.nb
        self.meilleure = [0] * self.nb
        self.total_volee = 0
        self.derniere_phrase = -99         # numéro de la volée qui a eu droit à une petite phrase
        self.preparer()
        self.debut_volee()

    # À redéfinir selon le jeu
    def preparer(self): pass
    def debut_volee(self): pass
    def compter(self, t): return t.points
    def fin_volee(self): pass
    def principal(self, i): return ""
    def detail(self, i): return ""
    def consigne(self): return ""
    def cibles(self): return []
    def unite(self): return ""
    def annonce_tour(self): return ""
    def voix_tour(self): return []
    def tours_max(self): return INFINI
    def classement_final(self): return []
    def extra(self): return {}
    def progres(self, i): return None       # de 0 à 1, pour la barre du face-à-face

    # Déroulement
    def effet(self, son, dire="", voix=()):
        """`voix` : extraits du commentateur (voir commentateur.py) ; `dire` sert quand il en manque un."""
        self.effets.append({"son": son, "dire": dire, "voix": list(voix)})

    def nom_de(self, i):
        return self.joueurs[i]["nom"]

    def lancer(self, t):
        if self.statut != "jeu":
            self.volee.append({"t": t, "points": 0, "ignoree": True})
            return
        i = self.courant
        self.lancees[i] += 1
        d = {"t": t, "points": 0, "ignoree": False}
        self.volee.append(d)
        d["points"] = self.compter(t)
        self.total_volee += d["points"]
        if self.statut == "fini":
            return
        if not self.depasse:
            self.effet("rate" if t.n == 0 else "bull" if t.n == 25 else
                       ("simple", "double", "triple")[t.m - 1])
        if self.depasse or len(self.volee) >= 3:
            self.clore()

    def clore(self):
        """La volée est terminée : il reste à retirer les fléchettes."""
        self.statut = "retrait"
        self.fin_volee()
        i = self.courant
        self.marques[i] += self.total_volee
        self.meilleure[i] = max(self.meilleure[i], self.total_volee)
        if self.statut == "fini":
            return
        if self.dernier_du_tour() and self.tours_max() and self.tour >= self.tours_max():
            self.finir(self.classement_final())
        elif self.depasse:
            self.effet("depasse", "Dépassé !", ["depasse"])
        else:
            self.effet("volee", self.annonce_volee(), self.voix_volee())

    def annonce_volee(self):
        return str(self.total_volee) if self.total_volee else "Zéro"

    def voix_volee(self):
        """Le total annoncé par le commentateur, qui s'emballe à partir de 100."""
        if not self.annonce_volee():
            return []
        return [f"v{self.total_volee}"] + (["bravo"] if self.total_volee >= 100 else self.petite_phrase())

    def petite_phrase(self):
        """Un mot d'humeur, rare : pas plus d'un tous les deux tours de table, et jamais avant quatre volées."""
        k = len(self.passees)
        if k - self.derniere_phrase < max(4, 2 * self.nb):
            return []
        avant = 0                            # volées faibles du joueur, d'affilée, avant celle-ci
        if self.avec_moyenne:
            for i, volee, depasse in reversed(self.passees):
                if i != self.courant:
                    continue
                if depasse or sum(d["points"] for d in volee) >= 30:
                    break
                avant += 1
        genre = ("rien" if len(self.volee) == 3 and all(d["t"].n == 0 for d in self.volee) else
                 "repart" if self.total_volee >= 60 and avant >= 3 else
                 "beau" if self.total_volee >= 60 else
                 "petit" if self.avec_moyenne and self.total_volee < 30 and avant >= 2 else "")
        if not genre:
            return []
        self.derniere_phrase = k
        return [genre]

    def suivant(self):
        if self.statut == "fini":
            return
        if self.statut == "jeu":
            self.clore()                     # volée écourtée
            if self.statut == "fini":
                return
        self.passees.append((self.courant, self.volee, self.depasse))
        ancien = self.courant
        self.courant = self.prochain()
        if self.courant <= ancien:
            self.tour += 1
        self.nb_volees += 1
        self.volee, self.total_volee, self.depasse = [], 0, False
        self.statut = "jeu"
        self.debut_volee()
        nom = self.nom_de(self.courant)
        suite = self.annonce_tour()
        self.effet("suivant", f"{nom}, {suite}" if suite else f"{nom}, à toi", [f"atoi:{nom}", *self.voix_tour()])

    def volees(self):
        """Toutes les volées : (joueur, touches, dépassée)."""
        return self.passees + [(self.courant, self.volee, self.depasse)]

    def prochain(self):
        return (self.courant + 1) % self.nb

    def dernier_du_tour(self):
        return self.prochain() <= self.courant

    def finir(self, gagnants):
        self.statut = "fini"
        self.gagnants = gagnants
        noms = " et ".join(self.nom_de(i) for i in gagnants)
        self.effet("victoire", f"Victoire de {noms} !" if len(gagnants) == 1
                   else f"Égalité entre {noms} !", [f"victoire:{noms}"] if len(gagnants) == 1 else ["egalite"])

    def finir_maintenant(self, gagnants):
        """Victoire en pleine volée."""
        i = self.courant
        self.finir(gagnants)
        pts = sum(d["points"] for d in self.volee)
        self.marques[i] += pts
        self.meilleure[i] = max(self.meilleure[i], pts)

    def meilleurs(self, valeurs, mini=False):
        ref = min(valeurs) if mini else max(valeurs)
        return [i for i, v in enumerate(valeurs) if v == ref]

    def moyenne(self, i):
        pts = self.marques[i]
        if i == self.courant and self.statut == "jeu":
            pts += self.total_volee          # volée en cours, pas encore ajoutée
        return round(pts * 3 / self.lancees[i], 1) if self.lancees[i] else 0

    def nombre_de(self, i, m):
        """Doubles (m = 2) ou triples (m = 3) touchés par ce joueur."""
        return sum(d["t"].m == m and not d["ignoree"] for k, volee, _ in self.volees() if k == i for d in volee)

    def vue(self):
        tm = self.tours_max()
        return {
            "jeu": self.id, "nom": self.titre(), "statut": self.statut, "tour": self.tour,
            "toursMax": tm, "courant": self.courant, "volee": self.nb_volees,
            "depasse": self.depasse, "gagnants": self.gagnants,
            "consigne": self.consigne() if self.statut == "jeu" else "",
            "cibles": self.cibles() if self.statut == "jeu" else [],
            "avecPoints": self.avec_points, "avecMoyenne": self.avec_moyenne,
            "unite": self.unite(), "total": self.total_volee,
            "flechettes": [{"code": d["t"].code, "points": d["points"], "m": d["t"].m,
                            "ignoree": d["ignoree"]} for d in self.volee],
            "joueurs": [{"id": j["id"], "nom": j["nom"], "couleur": j["couleur"],
                         "principal": self.principal(i), "detail": self.detail(i),
                         "moyenne": self.moyenne(i), "meilleure": self.meilleure[i],
                         "lancees": self.lancees[i], "progres": self.progres(i),
                         "doubles": self.nombre_de(i, 2), "triples": self.nombre_de(i, 3)}
                        for i, j in enumerate(self.joueurs)],
            "extra": self.extra(),
        }

    def titre(self):
        return self.nom


# --------------------------------------------------------------------------
FINALES_DOUBLES = [20, 16, 18, 12, 10, 8, 14, 6, 4, 2, 19, 17, 15, 13, 11, 9, 7, 5, 3, 1]
TOUTES = ([Touche(n, 1) for n in range(20, 0, -1)] + [Touche(25, 1)]
          + [Touche(n, 3) for n in range(20, 0, -1)]
          + [Touche(n, 2) for n in range(20, 0, -1)] + [Touche(25, 2)])

PAR_POINTS = {}
for _t in TOUTES:
    PAR_POINTS.setdefault(_t.points, []).append(_t)


def _effort(t):
    if t.n == 25:
        return 5 if t.m == 2 else 3
    return {1: 1, 3: 3, 2: 3.4}[t.m] + (20 - t.n) * 0.02


@lru_cache(maxsize=4096)
def finition(reste, flechettes, sortie):
    """Meilleure façon de finir, ou () si c'est impossible."""
    if reste <= 0 or reste > 60 * flechettes:
        return ()
    if sortie == "double":
        fins = [(Touche(n, 2), 3 + k * 0.1) for k, n in enumerate(FINALES_DOUBLES)]
        fins.append((Touche(25, 2), 5.5))
    else:
        fins = [(t, _effort(t)) for t in TOUTES]
    for nb in range(1, flechettes + 1):
        meilleur = None
        for fin, cout in fins:
            r = reste - fin.points
            if nb == 1:
                suites = [()] if r == 0 else []
            elif nb == 2:
                suites = [(a,) for a in PAR_POINTS.get(r, ())]
            else:
                suites = [(a, b) for a in TOUTES for b in PAR_POINTS.get(r - a.points, ())]
            for s in suites:
                c = cout + sum(_effort(t) for t in s)
                if meilleur is None or c < meilleur[0]:
                    meilleur = (c, s + (fin,))
        if meilleur:
            return tuple((t.n, t.m, t.code) for t in meilleur[1])
    return ()


class X01(Jeu):
    id = "x01"
    avec_moyenne = True
    nom = "301 / 501"
    resume = "Descendre à zéro, pile"
    options = [
        choix("depart", "Points de départ", 301, (170, "170"), (301, "301"), (501, "501"), (701, "701")),
        choix("entree", "Entrée", "simple", ("simple", "Simple"), ("double", "Double"),
              oui=("double", "Double pour commencer")),
        choix("sortie", "Sortie", "double", ("simple", "Simple"), ("double", "Double"),
              oui=("double", "Double pour finir")),
        choix("tours", "Volées max", 0, (10, "10"), (15, "15"), (20, "20"), (0, "∞"), pas=True),
    ]
    regles = [
        ("Objectif", "Tout le monde part du même total. Le premier arrivé à zéro gagne."),
        ("La volée", "Trois fléchettes par tour. Leurs points sont retirés de ton total."),
        ("Entrée", "Simple : tu comptes tout de suite. Double : rien ne compte avant ton premier double."),
        ("Sortie", "Simple : toute case peut finir. Double : la dernière fléchette doit être un double ou le 50."),
        ("Dépassement", "Trop de points ? La volée est annulée et tu reviens au total précédent."),
        ("Coup de pouce", "Quand tu peux finir, le chemin s'affiche et la case à viser clignote."),
    ]

    def titre(self):
        return str(self.opt["depart"])

    def preparer(self):
        self.reste = [self.opt["depart"]] * self.nb
        self.entre = [self.opt["entree"] == "simple"] * self.nb

    def debut_volee(self):
        i = self.courant
        self.avant = (self.reste[i], self.entre[i])

    def compter(self, t):
        i = self.courant
        if not self.entre[i]:
            if t.m != 2:
                return 0
            self.entre[i] = True
        r = self.reste[i] - t.points
        en_double = self.opt["sortie"] == "double"
        if r < 0 or (en_double and (r == 1 or (r == 0 and t.m != 2))):
            self.reste[i], self.entre[i] = self.avant
            self.depasse = True
            for d in self.volee:
                d["points"] = 0
            self.total_volee = 0
            return 0
        self.reste[i] = r
        if r == 0:
            self.volee[-1]["points"] = t.points
            self.finir_maintenant([i])
        return t.points

    def chemin(self):
        i = self.courant
        if self.statut != "jeu" or not self.entre[i]:
            return ()
        return finition(self.reste[i], 3 - len(self.volee), self.opt["sortie"])

    def consigne(self):
        if not self.entre[self.courant]:
            return "Il te faut un double pour commencer"
        return ""

    def cibles(self):
        if not self.entre[self.courant]:
            return [[n, 2] for n in range(1, 21)] + [[25, 2]]
        c = self.chemin()
        return [[c[0][0], c[0][1]]] if c else []

    def annonce_tour(self):
        r = self.reste[self.courant]
        return f"reste {r}" if r <= 170 else ""

    def voix_tour(self):
        r = self.reste[self.courant]
        return [f"r{r}"] if r <= 170 else []

    def principal(self, i): return self.reste[i]
    def unite(self): return "points restants"
    def progres(self, i): return 1 - self.reste[i] / self.opt["depart"]
    def detail(self, i): return "" if self.entre[i] else "Attend un double"
    def tours_max(self): return self.opt["tours"]
    def classement_final(self): return self.meilleurs(self.reste, mini=True)
    def extra(self): return {"chemin": [c[2] for c in self.chemin()]}


# --------------------------------------------------------------------------
class Cricket(Jeu):
    id = "cricket"
    nom = "Cricket"
    resume = "Fermer du 15 au 20, et le bull"
    CASES = [20, 19, 18, 17, 16, 15, 25]
    options = [
        choix("points", "Points", "pour", ("pour", "Pour soi"), ("contre", "Aux autres"), ("sans", "Sans")),
        choix("tours", "Volées max", 0, (15, "15"), (20, "20"), (0, "∞"), pas=True),
    ]
    regles = [
        ("Objectif", "Fermer les cases 15, 16, 17, 18, 19, 20 et le bull avant les autres."),
        ("Fermer", "Il faut trois touches. Un double en vaut deux, un triple en vaut trois."),
        ("Marquer", "Une case fermée chez toi rapporte des points tant qu'un adversaire ne l'a pas fermée."),
        ("Le bull", "L'anneau 25 compte une touche, le centre 50 en compte deux."),
        ("Gagner", "Tout fermer et avoir au moins autant de points que les autres."),
        ("Variante", "Points « aux autres » : tu charges les autres et le plus petit score gagne."),
    ]

    def preparer(self):
        self.t = [{n: 0 for n in self.CASES} for _ in range(self.nb)]
        self.score = [0] * self.nb

    def compter(self, t):
        i = self.courant
        if t.n not in self.t[i]:
            return 0
        avant = self.t[i][t.n]
        self.t[i][t.n] = min(3, avant + t.m)
        surplus = max(0, avant + t.m - 3)
        gain = 0
        ouverts = [j for j in range(self.nb) if j != i and self.t[j][t.n] < 3]
        if surplus and ouverts:
            if self.opt["points"] == "pour":
                gain = surplus * t.n
                self.score[i] += gain
            elif self.opt["points"] == "contre":
                gain = surplus * t.n
                for j in ouverts:
                    self.score[j] += gain
        if all(v == 3 for v in self.t[i].values()):
            autres = [s for j, s in enumerate(self.score) if j != i]
            m = self.opt["points"]
            if (not autres or m == "sans" or (m == "pour" and self.score[i] >= max(autres))
                    or (m == "contre" and self.score[i] <= min(autres))):
                self.volee[-1]["points"] = gain
                self.finir_maintenant([i])
        return gain

    def annonce_volee(self):
        return str(self.total_volee) if self.total_volee else ""

    def cibles(self):
        return [[n, m] for n in self.CASES if self.t[self.courant][n] < 3
                for m in ((1, 2) if n == 25 else (1, 2, 3))]

    def fermees(self, i):
        return sum(v == 3 for v in self.t[i].values())

    def principal(self, i):
        return self.fermees(i) if self.opt["points"] == "sans" else self.score[i]

    def unite(self):
        return "cases fermées" if self.opt["points"] == "sans" else "points"

    def detail(self, i): return pluriel(self.fermees(i), "fermée") + " sur 7"
    def tours_max(self): return self.opt["tours"]

    def classement_final(self):
        if self.opt["points"] == "contre":
            v = [(-self.score[i], self.fermees(i)) for i in range(self.nb)]
        elif self.opt["points"] == "sans":
            v = [sum(self.t[i].values()) for i in range(self.nb)]
        else:
            v = [(self.score[i], self.fermees(i)) for i in range(self.nb)]
        return self.meilleurs(v)

    def extra(self):
        return {"cases": self.CASES, "touches": [[t[n] for n in self.CASES] for t in self.t]}


# --------------------------------------------------------------------------
class Horloge(Jeu):
    id = "horloge"
    avec_points = False
    nom = "Tour de l'horloge"
    resume = "Toucher 1, puis 2, puis 3… jusqu'à 20"
    options = [
        choix("avance", "Doubles et triples", "un", ("un", "Avancent de 1"), ("plus", "Avancent de 2 ou 3"),
              oui=("plus", "Doubles et triples avancent plus")),
        choix("bull", "Finir au bull", "non", ("non", "Non"), ("oui", "Oui"), oui=("oui", "Finir au bull")),
    ]
    regles = [
        ("Objectif", "Toucher tous les numéros dans l'ordre, de 1 à 20."),
        ("Avancer", "Touche ton numéro, n'importe où dans la case, pour passer au suivant."),
        ("Raté", "Une fléchette dans une autre case ne fait rien perdre."),
        ("Doubles et triples", "En option, un double fait avancer de deux numéros et un triple de trois."),
        ("Le bull", "En option, il faut finir par le bull, 25 ou 50."),
        ("Gagner", "Le premier qui termine la série gagne."),
    ]

    def preparer(self):
        self.vise = [1] * self.nb

    def compter(self, t):
        i = self.courant
        v = self.vise[i]
        if t.n != (25 if v == 21 else v):
            return 0
        if v == 21:
            self.vise[i] = 22
        else:
            self.vise[i] = min(21, v + (t.m if self.opt["avance"] == "plus" else 1))
        if self.vise[i] == 22 or (self.vise[i] == 21 and self.opt["bull"] == "non"):
            self.vise[i] = 22
            self.finir_maintenant([i])
        return self.vise[i] - v if self.vise[i] < 22 else 1

    def nom_vise(self, i):
        v = self.vise[i]
        return "Fini" if v == 22 else "Bull" if v == 21 else v

    def annonce_volee(self): return ""
    def annonce_tour(self): return f"vise le {self.nom_vise(self.courant)}"

    def voix_tour(self):
        v = self.vise[self.courant]
        return ["cbull" if v == 21 else f"c{v}"]

    def consigne(self): return f"Vise le {self.nom_vise(self.courant)}"
    def principal(self, i): return self.nom_vise(i)
    def unite(self): return "numéro à viser"
    def progres(self, i): return min(1, (self.vise[i] - 1) / (21 if self.opt["bull"] == "oui" else 20))

    def cibles(self):
        v = self.vise[self.courant]
        return [[25, 1], [25, 2]] if v == 21 else [[v, 1], [v, 2], [v, 3]]


# --------------------------------------------------------------------------
class Killer(Jeu):
    id = "killer"
    avec_points = False
    nom = "Killer"
    resume = "Garder ses vies, prendre celles des autres"
    min_joueurs = 2
    options = [
        choix("vies", "Vies", 3, (3, "3"), (5, "5"), (7, "7"), pas=True),
        choix("zone", "Zone à toucher", "double", ("double", "Doubles"), ("tout", "Toute la case"),
              oui=("double", "Doubles seulement")),
    ]
    regles = [
        ("Objectif", "Être le dernier joueur encore en vie."),
        ("Ton numéro", "Un numéro différent est tiré au sort pour chaque joueur."),
        ("Devenir killer", "Touche d'abord ton propre numéro dans la zone choisie."),
        ("Attaquer", "Une fois killer, touche le numéro d'un adversaire pour lui prendre une vie."),
        ("Attention", "Un killer qui retouche son propre numéro perd une vie."),
        ("Éliminé", "À zéro vie, ton tour est passé."),
    ]

    def preparer(self):
        self.vies = [self.opt["vies"]] * self.nb
        self.killer = [False] * self.nb
        self.numeros = self.opt["_numeros"]

    def compter(self, t):
        i = self.courant
        if t.n not in self.numeros or (self.opt["zone"] == "double" and t.m != 2):
            return 0
        j = self.numeros.index(t.n)
        if not self.killer[i]:
            if j == i:
                self.killer[i] = True
            return 0
        if not self.vies[j]:
            return 0
        self.vies[j] -= 1
        vivants = [k for k in range(self.nb) if self.vies[k]]
        if len(vivants) == 1:
            self.volee[-1]["points"] = int(j != i)
            self.finir_maintenant(vivants)
        elif not self.vies[i]:
            self.clore_apres = True
        return int(j != i)

    clore_apres = False

    def lancer(self, t):
        super().lancer(t)
        if self.clore_apres:
            self.clore_apres = False
            if self.statut == "jeu":
                self.clore()

    def prochain(self):
        k = self.courant
        for _ in range(self.nb):
            k = (k + 1) % self.nb
            if self.vies[k]:
                return k
        return k

    def annonce_volee(self): return ""

    def consigne(self):
        i = self.courant
        d = "le double " if self.opt["zone"] == "double" else "le "
        if not self.killer[i]:
            return f"Touche {d}{self.numeros[i]} pour devenir killer"
        return "Attaque les numéros des autres"

    def cibles(self):
        i = self.courant
        ns = ([self.numeros[j] for j in range(self.nb) if j != i and self.vies[j]]
              if self.killer[i] else [self.numeros[i]])
        return [[n, m] for n in ns for m in ((2,) if self.opt["zone"] == "double" else (1, 2, 3))]

    def principal(self, i): return self.vies[i]
    def unite(self): return "vies"
    def progres(self, i): return self.vies[i] / self.opt["vies"]

    def detail(self, i):
        etat = "Éliminé" if not self.vies[i] else "Killer" if self.killer[i] else ""
        return f"Numéro {self.numeros[i]}" + (f" · {etat}" if etat else "")


# --------------------------------------------------------------------------
class Shanghai(Jeu):
    id = "shanghai"
    nom = "Shanghai"
    resume = "Un numéro par tour, le même pour tous"
    options = [choix("tours", "Nombre de tours", 7, (7, "7"), (10, "10"), (20, "20"), pas=True)]
    regles = [
        ("Objectif", "Avoir le plus de points à la fin du dernier tour."),
        ("Le numéro du tour", "Au tour 1 on vise le 1, au tour 2 le 2, et ainsi de suite."),
        ("Les points", "Seul le numéro du tour compte : simple, double ×2, triple ×3."),
        ("Le Shanghai", "Un simple, un double et un triple dans la même volée : victoire immédiate."),
        ("La longueur", "7, 10 ou 20 tours. Les derniers numéros valent plus cher."),
        ("Égalité", "À égalité de points, la victoire est partagée."),
    ]

    def preparer(self):
        self.score = [0] * self.nb

    def compter(self, t):
        if t.n != self.tour:
            return 0
        self.score[self.courant] += t.points
        if {d["t"].m for d in self.volee if d["t"].n == self.tour} == {1, 2, 3}:
            self.volee[-1]["points"] = t.points
            self.finir_maintenant([self.courant])
        return t.points

    def principal(self, i): return self.score[i]
    def unite(self): return "points"
    def consigne(self): return f"Vise le {self.tour}"
    def annonce_tour(self): return f"vise le {self.tour}"
    def voix_tour(self): return [f"c{self.tour}"]
    def cibles(self): return [[self.tour, m] for m in (1, 2, 3)]
    def tours_max(self): return self.opt["tours"]
    def classement_final(self): return self.meilleurs(self.score)


# --------------------------------------------------------------------------
class Moitie(Jeu):
    id = "moitie"
    nom = "La moitié"
    resume = "Rater sa cible coupe le score en deux"
    SERIE = [15, 16, "D", 17, 18, "T", 19, 20, "B"]
    options = [choix("depart", "Points de départ", 40, (20, "20"), (40, "40"), (60, "60"))]
    regles = [
        ("Objectif", "Avoir le plus de points après les neuf tours."),
        ("La cible du tour", "15, 16, un double, 17, 18, un triple, 19, 20, puis le bull."),
        ("Les points", "Chaque fléchette dans la cible du tour ajoute ses points."),
        ("La moitié", "Aucune fléchette dans la cible ? Ton score est divisé par deux."),
        ("Arrondi", "Si la moitié ne tombe pas juste, on arrondit au-dessus."),
        ("Égalité", "À égalité de points, la victoire est partagée."),
    ]

    def preparer(self):
        self.score = [self.opt["depart"]] * self.nb

    @property
    def but(self):
        return self.SERIE[min(self.tour, 9) - 1]

    def bonne(self, t):
        b = self.but
        return (t.m == 2 if b == "D" else t.m == 3 if b == "T" else
                t.n == 25 if b == "B" else t.n == b)

    def compter(self, t):
        if not self.bonne(t):
            return 0
        self.score[self.courant] += t.points
        return t.points

    def fin_volee(self):
        self.coupe = not any(self.bonne(d["t"]) for d in self.volee)
        if self.coupe:
            i = self.courant
            self.score[i] = (self.score[i] + 1) // 2

    def annonce_volee(self):
        return "Divisé par deux" if self.coupe else str(self.total_volee)

    def voix_volee(self):
        return ["divise"] if self.coupe else super().voix_volee()

    def voix_tour(self):
        return [{"D": "cdouble", "T": "ctriple", "B": "cbull"}.get(self.but, f"c{self.but}")]

    def nom_but(self):
        return {"D": "un double", "T": "un triple", "B": "le bull"}.get(self.but, f"le {self.but}")

    def principal(self, i): return self.score[i]
    def unite(self): return "points"
    def consigne(self): return f"Vise {self.nom_but()}"
    def annonce_tour(self): return f"vise {self.nom_but()}"

    def cibles(self):
        b = self.but
        if b == "D":
            return [[n, 2] for n in range(1, 21)] + [[25, 2]]
        if b == "T":
            return [[n, 3] for n in range(1, 21)]
        return [[25, 1], [25, 2]] if b == "B" else [[b, m] for m in (1, 2, 3)]

    def tours_max(self): return 9
    def classement_final(self): return self.meilleurs(self.score)


# --------------------------------------------------------------------------
class PlusHaut(Jeu):
    id = "plushaut"
    avec_moyenne = True
    nom = "Plus haut score"
    resume = "Marquer le plus de points possible"
    options = [choix("tours", "Nombre de tours", 7, (5, "5"), (7, "7"), (10, "10"), (15, "15"), pas=True)]
    regles = [
        ("Objectif", "Avoir le plus gros total à la fin du dernier tour."),
        ("La volée", "Trois fléchettes par tour, tous les points s'ajoutent."),
        ("Où viser", "Le triple 20 rapporte 60, plus que le centre qui en vaut 50."),
        ("Pour débuter", "Aucune case imposée : idéal pour une première partie."),
        ("Le maximum", "Trois triples 20 dans la volée font 180."),
        ("Égalité", "À égalité de points, la victoire est partagée."),
    ]

    def preparer(self):
        self.score = [0] * self.nb

    def compter(self, t):
        self.score[self.courant] += t.points
        return t.points

    def principal(self, i): return self.score[i]
    def unite(self): return "points"
    def tours_max(self): return self.opt["tours"]
    def classement_final(self): return self.meilleurs(self.score)


class Entrainement(PlusHaut):
    id = "entrainement"
    nom = "Entraînement"
    resume = "Lancer librement, suivre sa moyenne"
    options = []
    regles = [
        ("Objectif", "Aucun gagnant : on lance pour progresser."),
        ("La moyenne", "Elle est calculée pour trois fléchettes, mise à jour à chaque lancer."),
        ("La meilleure volée", "Ton plus gros total en trois fléchettes reste affiché."),
        ("À plusieurs", "Chacun son tour, chacun ses statistiques."),
        ("Corriger", "Touche une fléchette sur le téléphone pour déplacer sa pointe."),
        ("Terminer", "Quitte la partie depuis le téléphone quand tu veux."),
    ]

    def tours_max(self): return INFINI


JEUX = {j.id: j for j in (X01, Cricket, Horloge, Killer, Shanghai, Moitie, PlusHaut, Entrainement)}


def catalogue():
    return [{"id": j.id, "nom": j.nom, "resume": j.resume, "min": j.min_joueurs,
             "options": j.options, "regles": [{"titre": a, "texte": b} for a, b in j.regles]}
            for j in JEUX.values()]


def options_valides(jeu, options):
    """Complète avec les valeurs par défaut et écarte ce qui n'existe pas."""
    r = {}
    for o in JEUX[jeu].options:
        v = options.get(o["cle"])
        r[o["cle"]] = v if any(v == x["v"] for x in o["valeurs"]) else o["defaut"]
    return r


# --------------------------------------------------------------------------
class Partie:
    """Le journal d'une partie, rejouable à volonté."""

    def __init__(self, jeu, joueurs, options, journal=None, numeros=None, id=None, date=None):
        self.id = id or uuid.uuid4().hex
        self.date = date or time.strftime("%Y-%m-%dT%H:%M:%S")
        self.jeu, self.joueurs = jeu, joueurs
        self.options = options_valides(jeu, options)
        self.numeros = numeros or random.sample(range(1, 21), len(joueurs))
        self.journal = journal or []
        self.rejouer()

    def rejouer(self):
        self.moteur = JEUX[self.jeu](self.joueurs, {**self.options, "_numeros": self.numeros})
        for e in self.journal:
            self.moteur.effets = []
            self._appliquer(e)

    def _appliquer(self, e):
        if e["type"] == "flechette":
            self.moteur.lancer(RATE if e.get("hors") else touche_depuis_position(e["x"], e["y"]))
        else:
            self.moteur.suivant()

    def _ajouter(self, e):
        self.moteur.effets = []
        self.journal.append(e)
        self._appliquer(e)
        return self.moteur.effets

    def flechette(self, x, y, source, hors=False, confiance=None):
        if self.moteur.statut != "jeu":
            return None
        return self._ajouter({"type": "flechette", "x": x, "y": y, "hors": hors,
                              "source": source, "confiance": confiance})

    def suivant(self, volee=None):
        if self.moteur.statut == "fini" or volee not in (None, self.moteur.nb_volees):
            return None
        return self._ajouter({"type": "suivant"})

    def annuler(self):
        if not self.journal:
            return False
        self.journal.pop()
        self.rejouer()
        return True

    def index_volee(self):
        """Position dans le journal des fléchettes de la volée affichée."""
        debut = max((k for k, e in enumerate(self.journal) if e["type"] == "suivant"), default=-1)
        return list(range(debut + 1, len(self.journal)))

    def corriger(self, rang, x, y, hors=False):
        """Déplace une fléchette de la volée affichée. Renvoie (avant, après, effets)."""
        k = self.index_volee()[rang]
        avant = dict(self.journal[k])
        statut = self.moteur.statut, self.moteur.depasse
        apres = {**avant, "x": x, "y": y, "hors": hors, "corrigee": True}
        self.journal[k] = apres
        self.rejouer()
        change = (self.moteur.statut, self.moteur.depasse) != statut
        garder = [e for e in self.moteur.effets if e["son"] in ("victoire", "depasse")]
        return avant, apres, garder if change else []

    def vue(self):
        v = self.moteur.vue()
        for f, k in zip(v["flechettes"], self.index_volee()):
            e = self.journal[k]
            f.update(x=e["x"], y=e["y"], hors=bool(e.get("hors")), corrigee=bool(e.get("corrigee")))
        v["annulable"] = bool(self.journal)
        return v

    def sauver(self):
        return {"jeu": self.jeu, "joueurs": self.joueurs, "options": self.options,
                "journal": self.journal, "numeros": self.numeros, "id": self.id, "date": self.date}
