"""Statistiques gardées d'une partie à l'autre."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "application"))
from application import Application, Erreur  # noqa: E402


class Statistiques(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dossier = Path(t.name)
        self.app = Application(self.dossier)

    def faire(self, action, **d):
        self.app.action({"action": action, **d})

    def debut(self, *noms, jeu="x01", **options):
        for n in noms:
            self.faire("ajouter_joueur", nom=n)
        self.faire("jeu", jeu=jeu)
        for k, v in options.items():
            self.faire("option", cle=k, valeur=v)
        self.faire("demarrer")

    def volee(self, *cases):
        for n, m in cases:
            self.faire("flechette", **({"n": n, "m": m} if n else {"hors": True}))
        if self.app.partie.moteur.statut != "fini":
            self.faire("suivant")

    def stats(self, nom):
        return self.app.statistiques().get(next(j["id"] for j in self.app.joueurs if j["nom"] == nom))

    def gagner_170(self):
        """Zoé : 100 (sur 170), dépasse, rate un double, puis finit à 70. Léo : 60 à chaque volée."""
        self.volee((20, 3), (20, 1), (20, 1))            # reste 70
        self.volee((20, 1), (20, 1), (20, 1))
        self.volee((20, 3), (20, 3))                     # dépassé, reste 70
        self.volee((20, 1), (20, 1), (20, 1))
        self.volee((10, 3), (0, 0), (20, 2))             # reste 40, raté, puis double 20

    def test_x01(self):
        self.debut("Zoé", "Léo", depart=170)
        self.gagner_170()
        z, l = self.stats("Zoé"), self.stats("Léo")      # compte dès la victoire
        x = z["x01"]
        self.assertEqual((z["parties"], z["victoires"], l["victoires"]), (1, 1, 0))
        self.assertEqual((x["points"], x["flechettes"], x["moyenne"]), (170, 8, 63.8))
        self.assertEqual((x["essais"], x["doubles"], x["fin"], x["meilleure"]), (3, 1, 70, 100))       # visés à 10, 40 et 40
        self.assertEqual(x["paliers"], {"180": 0, "140": 0, "100": 1, "60": 1})
        self.assertEqual(z["zones"], {"20": 6, "0": 1, "10": 1})
        self.assertEqual((z["triples"], z["doublesTouches"]), (3 + 1, 1))
        self.assertEqual(x["rapides"], {"170": 8})
        self.assertEqual(list(l["duels"].values()), [{"parties": 1, "moi": 0, "lui": 1}])

    def test_annuler_puis_garder(self):
        self.debut("Zoé", "Léo", depart=170)
        self.gagner_170()
        self.faire("annuler")
        self.assertIsNone(self.stats("Zoé"))             # la victoire annulée ne compte plus
        self.faire("flechette", n=20, m=2)
        self.app = Application(self.dossier)             # l'application redémarre
        self.assertEqual(self.stats("Zoé")["victoires"], 1)
        self.faire("revanche")
        self.assertEqual(self.stats("Zoé")["victoires"], 1)
        self.faire("quitter")                            # revanche abandonnée : ne compte pas
        self.app = Application(self.dossier)
        self.assertEqual(self.stats("Zoé")["parties"], 1)
        ligne = self.app.historique.parties.popitem()[1]["volees"][0]["f"][0]
        self.assertEqual((ligne["n"], ligne["m"], ligne["s"]), (20, 3, "tableau"))

    def test_seul_et_entrainement(self):
        self.debut("Zoé", depart=170)
        self.volee((20, 3), (20, 3), (25, 2))
        self.faire("quitter")
        z = self.stats("Zoé")
        self.assertEqual((z["parties"], z["aPlusieurs"], z["victoires"]), (1, 0, 0))
        self.debut(jeu="entrainement")
        self.volee((20, 1), (20, 1), (20, 1))
        self.faire("quitter")
        z = self.stats("Zoé")
        self.assertEqual((z["parties"], z["flechettes"], z["jeux"]["entrainement"]["points"]), (1, 6, 60))
        self.debut(jeu="entrainement")
        self.faire("quitter")                            # aucune fléchette
        self.assertEqual(self.stats("Zoé")["jeux"]["entrainement"]["parties"], 1)

    def test_tous_les_jeux(self):
        import random
        from moteur import JEUX
        hasard = random.Random(4)
        self.faire("ajouter_joueur", nom="Zoé")
        self.faire("ajouter_joueur", nom="Léo")
        for jeu in JEUX:
            self.debut(jeu=jeu, **({"tours": 10} if jeu in ("x01",) else {}))
            for _ in range(4000):
                if self.app.partie.moteur.statut == "fini" or (jeu == "entrainement" and self.app.partie.moteur.tour > 3):
                    break
                c = self.app.partie.moteur.cibles()
                n, m = hasard.choice(c) if c and hasard.random() < .6 else (hasard.randint(1, 20), 1)
                self.volee((n, m)) if hasard.random() < .1 else self.faire("flechette", n=n, m=m)
                if self.app.partie.moteur.statut == "retrait":
                    self.faire("suivant")
            avant = self.app.partie.moteur.lancees
            self.faire("quitter")
            p = list(self.app.historique.parties.values())[-1]
            self.assertEqual(p["jeu"], jeu)
            self.assertEqual([sum(len(v["f"]) for v in p["volees"] if v["j"] == i) for i in (0, 1)], avant)
        avant = self.app.statistiques()
        self.assertEqual(Application(self.dossier).statistiques(), avant)

    def test_joueur_recree_et_remise_a_zero(self):
        self.debut("Zoé", depart=170)
        self.volee((20, 3), (20, 3), (25, 2))
        with self.assertRaises(Erreur):
            self.faire("effacer_statistiques")
        self.faire("quitter")
        ident = self.app.joueurs[0]["id"]
        self.faire("supprimer_joueur", id=ident)
        self.faire("ajouter_joueur", nom="zoé")
        self.assertEqual(self.app.joueurs[0]["id"], ident)
        self.faire("effacer_statistiques")
        self.assertEqual(self.app.statistiques(), {})
        self.assertEqual(len(list(self.dossier.glob("parties-avant-*.jsonl"))), 1)

    def test_ligne_abimee(self):
        self.debut("Zoé", depart=170)
        self.volee((20, 3), (20, 3), (25, 2))
        self.faire("quitter")
        with open(self.dossier / "parties.jsonl", "a") as f:
            f.write('\n{"id": "x", "da')
        self.app = Application(self.dossier)
        self.faire("demarrer")
        self.volee((20, 3), (20, 3), (25, 2))
        self.faire("quitter")
        self.app = Application(self.dossier)
        self.assertEqual(self.stats("Zoé")["parties"], 2)

    def gains(self):
        return {j["nom"]: j["victoires"] for j in self.app.vue()["partie"]["joueurs"]}

    def gagner(self):
        """Le joueur dont c'est le tour gagne un 170."""
        self.volee((20, 3), (20, 3), (25, 2))

    def test_victoires_a_la_suite(self):
        self.debut("Zoé", "Léo", depart=170)
        self.assertEqual(self.gains(), {"Zoé": 0, "Léo": 0})
        self.gagner()
        self.assertEqual(self.gains(), {"Zoé": 1, "Léo": 0})     # dès la victoire
        self.faire("annuler")
        self.assertEqual(self.gains(), {"Zoé": 0, "Léo": 0})
        self.faire("flechette", n=25, m=2)
        self.faire("revanche")
        self.gagner()                                            # Léo a commencé
        self.app = Application(self.dossier)
        self.assertEqual(self.gains(), {"Zoé": 1, "Léo": 1})
        self.faire("quitter")
        self.faire("melanger")                                   # l'ordre ne change pas la série
        self.faire("demarrer")
        self.faire("quitter")                                    # partie abandonnée
        self.faire("demarrer")
        self.assertEqual(self.gains(), {"Zoé": 1, "Léo": 1})

    def test_victoires_repartent_a_zero(self):
        self.debut("Zoé", "Léo", depart=170)
        self.gagner()
        self.faire("victoires_zero")
        self.assertEqual(self.gains(), {"Zoé": 0, "Léo": 0})
        self.faire("revanche")
        self.assertEqual(self.gains(), {"Zoé": 0, "Léo": 0})
        self.gagner()
        self.assertEqual(self.gains(), {"Zoé": 0, "Léo": 1})
        self.faire("quitter")
        self.app.serie["heure"] -= 7 * 3600                      # le lendemain
        self.faire("demarrer")
        self.assertEqual(self.gains(), {"Zoé": 0, "Léo": 0})
        self.gagner()
        self.faire("quitter")
        self.faire("ajouter_joueur", nom="Ana")
        self.faire("demarrer")
        self.assertEqual(set(self.gains().values()), {0})
        self.gagner()
        self.faire("quitter")
        self.faire("jeu", jeu="plushaut")
        self.faire("demarrer")
        self.assertEqual(set(self.gains().values()), {0})

    def test_victoires_seul_ou_en_tournoi(self):
        self.debut("Zoé", depart=170)
        self.gagner()
        self.assertEqual(self.gains(), {"Zoé": 0})
        self.faire("quitter")
        self.faire("ajouter_joueur", nom="Léo")
        self.faire("demarrer")
        self.gagner()
        self.faire("quitter")
        self.faire("ajouter_joueur", nom="Ana", tournoi=True)
        self.faire("tournoi_creer")
        self.faire("tournoi_match")
        self.gagner()
        self.assertEqual(set(self.gains().values()), {0})
        self.faire("tournoi_suite")
        self.app.salon["presents"] = [j["id"] for j in self.app.joueurs[:2]]
        self.faire("demarrer")                                   # le tournoi n'a rien changé à la série
        self.assertEqual(self.gains(), {"Zoé": 1, "Léo": 0})


if __name__ == "__main__":
    unittest.main()
