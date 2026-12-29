"""Tournois : tirage, tableau, classement et enchaînement des matchs."""
import random
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "application"))
from application import Application, Erreur  # noqa: E402
from tournoi import Tournoi  # noqa: E402


def tournoi(formule, n):
    return Tournoi(formule, "x01", {}, [{"id": str(i), "nom": f"J{i}", "couleur": "#fff"} for i in range(n)])


class Regles(unittest.TestCase):
    def test_elimination(self):
        hasard = random.Random(1)
        for n in range(3, 17):
            t, joues = tournoi("elimination", n), 0
            while not t.fini:
                m = t.matchs[t.prochain]
                self.assertEqual(len(set(m["joueurs"]) - {None}), 2)
                t.enregistrer(t.prochain, [hasard.choice(m["joueurs"])])
                joues += 1
            self.assertEqual(joues, n - 1)
            rangs = [c["rang"] for c in t.classement]
            self.assertEqual(sorted(c["joueur"] for c in t.classement), list(range(n)))
            self.assertEqual((rangs[:3], t.classement[0]["joueur"]), ([1, 2, 3], t.champion))
            self.assertEqual(t.matchs[-1]["tour"], "Finale")

    def test_championnat(self):
        for n in range(3, 9):
            t = tournoi("championnat", n)
            self.assertEqual(len(t.matchs), n * (n - 1) // 2)
            self.assertEqual(len({frozenset(m["joueurs"]) for m in t.matchs}), len(t.matchs))
            while not t.fini:                                # le plus petit numéro gagne toujours
                t.enregistrer(t.prochain, [min(t.matchs[t.prochain]["joueurs"])])
            self.assertEqual([c["joueur"] for c in t.classement], list(range(n)))
            self.assertEqual([c["rang"] for c in t.classement], list(range(1, n + 1)))

    def test_personne_ne_joue_deux_fois_par_tour(self):
        t = tournoi("championnat", 7)
        for tour in {m["tour"] for m in t.matchs}:
            c = Counter(j for m in t.matchs if m["tour"] == tour for j in m["joueurs"])
            self.assertEqual(set(c.values()), {1})

    def test_barrage_a_trois(self):
        t = tournoi("championnat", 3)
        for _ in range(3):                                   # 0 bat 1, 1 bat 2, 2 bat 0
            j = set(t.matchs[t.prochain]["joueurs"])
            t.enregistrer(t.prochain, [{(0, 1): 0, (1, 2): 1, (0, 2): 2}[tuple(sorted(j))]])
        self.assertFalse(t.fini)
        self.assertEqual((t.matchs[-1]["tour"], sorted(t.matchs[-1]["joueurs"])), ("Barrage", [0, 1, 2]))
        self.assertFalse(t.nul_permis(t.prochain))
        t.enregistrer(t.prochain, [2])
        self.assertEqual((t.fini, t.champion), (True, 2))
        self.assertEqual([c["rang"] for c in t.classement], [1, 2, 2])

    def test_duel_departage(self):
        t = tournoi("championnat", 4)
        bat = {(0, 1): 1, (0, 2): 0, (0, 3): 0, (1, 2): 1, (1, 3): 3, (2, 3): 2}      # 0 et 1 à égalité, 1 a battu 0
        while not t.fini:
            t.enregistrer(t.prochain, [bat[tuple(sorted(t.matchs[t.prochain]["joueurs"]))]])
        self.assertEqual((t.champion, len(t.matchs)), (1, 6))


class Deroulement(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dossier = Path(t.name)
        self.app = Application(self.dossier)

    def faire(self, action, **d):
        self.app.action({"action": action, **d})

    def creer(self, n, formule="elimination", jeu="x01", **options):
        for i in range(n):
            self.faire("ajouter_joueur", nom=f"J{i}", tournoi=True)
        self.faire("tournoi_formule", formule=formule)
        self.faire("jeu", jeu=jeu)
        for k, v in options.items():
            self.faire("option", cle=k, valeur=v)
        self.faire("tournoi_creer")

    def gagner(self):
        """Le premier qui lance finit 170 d'une volée."""
        for n, m in ((20, 3), (20, 3), (25, 2)):
            self.faire("flechette", n=n, m=m)
        return self.app.partie.joueurs[0]["id"]

    def test_tournoi_complet(self):
        self.creer(5, depart=170)
        self.faire("tournoi_retirer")
        self.faire("tournoi_match")
        self.assertEqual(len(self.app.partie.joueurs), 2)
        self.gagner()
        with self.assertRaises(Erreur):
            self.faire("revanche")
        self.faire("annuler")                                # la victoire n'est pas encore inscrite
        with self.assertRaises(Erreur):
            self.faire("tournoi_suite")
        self.faire("quitter")                                # match abandonné : il reste à jouer
        self.assertEqual(self.app.tournoi.resultats, {})
        for reste in (3, 2, 1, 0):
            self.faire("tournoi_match")
            gagnant = self.gagner()
            self.app = Application(self.dossier)             # redémarrage en plein match
            self.assertIsNotNone(self.app.vue()["tournoi"]["enCours"])
            self.faire("tournoi_suite")
            self.assertIsNone(self.app.partie)
            self.assertEqual(sum(not m["gagnants"] for m in self.app.tournoi.matchs), reste)
        self.assertTrue(self.app.tournoi.fini)
        self.assertEqual(self.app.vue()["led"]["situation"], "victoire")
        self.assertEqual(self.app.tournoi.joueurs[self.app.tournoi.champion]["id"], gagnant)
        self.app = Application(self.dossier)
        s = self.app.statistiques()
        self.assertEqual(s[gagnant]["tournois"], {"joues": 1, "gagnes": 1})
        self.assertEqual(sum(x["tournois"]["gagnes"] for x in s.values()), 1)
        self.assertEqual(sum(x["parties"] for x in s.values()), 4)       # l'adversaire n'a jamais lancé
        self.faire("effacer_statistiques")
        self.assertEqual(Application(self.dossier).statistiques(), {})
        self.faire("tournoi_fermer")
        self.assertIsNone(self.app.vue()["tournoi"])

    def nul(self):
        while self.app.partie.moteur.statut != "fini":
            self.faire("flechette", hors=True)
            if self.app.partie.moteur.statut == "retrait":
                self.faire("suivant")

    def test_egalite(self):
        self.creer(3, jeu="plushaut", tours=5)
        self.faire("tournoi_match")
        self.nul()
        self.assertTrue(self.app.vue()["tournoi"]["departage"])
        avant = [j["id"] for j in self.app.partie.joueurs]
        self.faire("tournoi_suite")
        self.assertEqual([j["id"] for j in self.app.partie.joueurs], avant[::-1])
        self.assertEqual((self.app.partie.moteur.statut, self.app.tournoi.resultats), ("jeu", {}))
        self.nul()
        self.faire("quitter")                                # nul abandonné : toujours à jouer
        self.assertEqual(self.app.tournoi.resultats, {})
        self.faire("tournoi_fermer")
        self.faire("tournoi_formule", formule="championnat")
        self.faire("tournoi_creer")
        self.faire("tournoi_match")
        self.nul()
        self.faire("tournoi_suite")
        self.assertIsNone(self.app.partie)
        self.assertEqual([c["points"] for c in self.app.tournoi.classement], [1, 1, 0])

    def test_forfait_et_partie_libre(self):
        self.creer(4, depart=170)
        t = self.app.tournoi
        a, b = t.matchs[0]["joueurs"]
        self.faire("tournoi_forfait", match=0, absent=a)
        self.assertEqual((t.matchs[0]["gagnants"], t.matchs[0]["forfait"]), ([b], True))
        with self.assertRaises(Erreur):
            self.faire("tournoi_forfait", match=0, absent=b)
        for j in self.app.joueurs[:2]:
            self.faire("presence", id=j["id"])
        self.faire("demarrer")                               # une partie simple au milieu du tournoi
        self.assertIsNone(self.app.vue()["tournoi"]["enCours"])
        self.gagner()
        self.faire("revanche")
        self.faire("quitter")
        self.assertEqual(len(t.resultats), 1)

    def test_inscriptions(self):
        self.creer(3)
        with self.assertRaises(Erreur):
            self.faire("tournoi_creer")
        ident = self.app.tournoi.joueurs[0]["id"]
        self.faire("renommer_joueur", id=ident, nom="Zoé")
        self.assertEqual(self.app.tournoi.joueurs[0]["nom"], "Zoé")
        self.faire("supprimer_joueur", id=ident)             # le tournoi garde ses joueurs
        self.faire("tournoi_match")
        self.faire("quitter")
        self.faire("tournoi_fermer")
        with self.assertRaises(Erreur):
            self.faire("tournoi_creer")                      # plus que deux
        for i in range(12):
            self.faire("ajouter_joueur", nom=f"K{i}", tournoi=True)
        self.assertEqual(self.app.salon["presents"], [])
        self.faire("tournoi_formule", formule="championnat")
        with self.assertRaises(Erreur):
            self.faire("tournoi_creer")                      # 14, trop pour « tous contre tous »
        self.faire("tournoi_formule", formule="elimination")
        self.faire("jeu", jeu="entrainement")
        with self.assertRaises(Erreur):
            self.faire("tournoi_creer")


if __name__ == "__main__":
    unittest.main()
