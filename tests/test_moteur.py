import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "application"))
from cible import ORDRE, touche_depuis_position  # noqa: E402
from moteur import JEUX, Partie, finition  # noqa: E402


def pos(n, m):
    if n == 25:
        return (0, 0) if m == 2 else (0, 11)
    r, a = {1: 130, 2: 166, 3: 103}[m], math.radians(ORDRE.index(n) * 18)
    return r * math.sin(a), r * math.cos(a)


def joueurs(k):
    return [{"id": str(i), "nom": f"J{i}", "couleur": "#fff"} for i in range(k)]


def jouer(p, *coups):
    for c in coups:
        p.suivant() if c == ">" else p.flechette(*pos(*c), "test")
    return p.moteur


class Cible(unittest.TestCase):
    def test_toutes_les_cases(self):
        for n in range(1, 21):
            for m in (1, 2, 3):
                t = touche_depuis_position(*pos(n, m))
                self.assertEqual((t.n, t.m), (n, m))


class Regles(unittest.TestCase):
    def test_finitions(self):
        sans = [r for r in range(2, 171) if not finition(r, 3, "double")]
        self.assertEqual(sans, [159, 162, 163, 165, 166, 168, 169])
        for r in range(2, 171):
            c = finition(r, 3, "double")
            if c:
                self.assertEqual((sum(n * m for n, m, _ in c), c[-1][1]), (r, 2))

    def test_301_depassement_puis_correction(self):
        p = Partie("x01", joueurs(2), {"depart": 170, "sortie": "double"})
        m = jouer(p, (20, 3), (20, 3), (20, 3))
        self.assertTrue(m.depasse)
        self.assertEqual(m.reste[0], 170)
        p.corriger(2, 0, 0)
        self.assertEqual((p.moteur.statut, p.moteur.gagnants, p.moteur.moyenne(0)), ("fini", [0], 170))
        p.annuler()
        self.assertEqual(p.moteur.reste[0], 50)

    def test_301_entree_double(self):
        self.assertEqual(jouer(Partie("x01", joueurs(1), {"entree": "double"}), (20, 3), (20, 2), (5, 1)).reste, [256])

    def test_face_a_face(self):
        """Ce que montrent les panneaux du grand écran."""
        p = Partie("x01", joueurs(2), {"depart": 170, "sortie": "double"})
        jouer(p, (20, 3), (5, 2), (15, 1), ">", (20, 3))
        a, b = p.vue()["joueurs"]
        self.assertEqual((a["doubles"], a["triples"], a["progres"]), (1, 1, 0.5))
        self.assertEqual((b["doubles"], b["triples"]), (0, 1))
        p.annuler()
        self.assertEqual(p.vue()["joueurs"][1]["triples"], 0)
        for jeu in JEUX:
            for j in Partie(jeu, joueurs(2), {}).vue()["joueurs"]:
                self.assertTrue(j["progres"] is None or 0 <= j["progres"] <= 1)

    def test_301_volees_max(self):
        p = Partie("x01", joueurs(2), {"tours": 10})
        self.assertEqual(jouer(p, ">", (20, 1), ">", *[">"] * 18).gagnants, [1])

    def test_cricket(self):
        self.assertEqual(jouer(Partie("cricket", joueurs(2), {}), (20, 3), (20, 3), (1, 1)).score, [60, 0])
        self.assertEqual(jouer(Partie("cricket", joueurs(2), {"points": "contre"}), (20, 3), (20, 3)).score, [0, 60])

    def test_killer(self):
        p = Partie("killer", joueurs(3), {}, numeros=[1, 2, 3])
        m = jouer(p, (1, 2), (2, 2), (2, 2), ">", (2, 2), ">", ">", (2, 2), ">")
        self.assertEqual((m.vies, m.courant), ([3, 0, 3], 2))

    def test_autres(self):
        self.assertEqual(jouer(Partie("horloge", joueurs(1), {"avance": "plus"}), (1, 3), (4, 2), (6, 1)).vise, [7])
        self.assertEqual(jouer(Partie("shanghai", joueurs(2), {}), (1, 1), (1, 3), (1, 2)).gagnants, [0])
        self.assertEqual(jouer(Partie("moitie", joueurs(1), {}), (1, 1), (1, 1), (1, 1)).score, [20])

    def test_parties_au_hasard(self):
        """Rejouer le journal redonne toujours exactement le même état."""
        h = random.Random(1)
        for _ in range(120):
            jeu = h.choice(list(JEUX))
            opts = {o["cle"]: h.choice(o["valeurs"])["v"] for o in JEUX[jeu].options}
            p = Partie(jeu, joueurs(h.randint(JEUX[jeu].min_joueurs, 5)), opts)
            for _ in range(200):
                r = h.random()
                if p.moteur.statut == "fini":
                    break
                if p.moteur.statut == "retrait" and r < .8 or r < .05:
                    p.suivant()
                elif r < .1:
                    p.annuler()
                elif r < .15 and p.index_volee():
                    p.corriger(h.randrange(len(p.index_volee())), h.uniform(-180, 180), h.uniform(-180, 180))
                else:
                    p.flechette(h.gauss(0, 80), h.gauss(0, 80), "test")
                self.assertEqual(p.vue(), Partie(**p.sauver()).vue())


if __name__ == "__main__":
    unittest.main()
