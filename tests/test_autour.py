"""Données, nom local, mise à jour et serveur."""
import hashlib
import json
import random
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "application"))
import commentateur  # noqa: E402
import nom_local  # noqa: E402
from application import Application, Erreur  # noqa: E402
from cible import places  # noqa: E402
from donnees import reprendre_anciennes  # noqa: E402
from miseajour import MiseAJour, choisir  # noqa: E402
from moteur import JEUX, Partie  # noqa: E402

OUVRE = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def version(n, **k):
    return {"tag_name": f"beta-{n}", "name": f"bêta {n}", "body": "Du neuf", "draft": False,
            "assets": [{"name": "a.exe", "browser_download_url": "http://x/a.exe", "digest": "sha256:ab"}], **k}


class Animations(unittest.TestCase):
    def test_une_image_par_triple(self):
        noms = {f.name for f in (RACINE / "application/web/animations").iterdir()}
        self.assertEqual(noms, {f"triple-{n}.webp" for n in range(1, 21)} | {"flechette.webp", "victoire.webp"})

    def test_reglage(self):
        with tempfile.TemporaryDirectory() as t:
            a = Application(t)
            self.assertTrue(a.vue()["config"]["animations"])
            a.action({"action": "config", "cle": "animations", "valeur": False})
            self.assertFalse(Application(t).vue()["config"]["animations"])


class Donnees(unittest.TestCase):
    def test_reprise(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            for n, contenu in (("Toms-Darts/Toms-Darts", "bon"), ("AutreAppli", "intrus")):
                (t / n / "donnees").mkdir(parents=True)
                (t / n / "donnees" / "reglages.json").write_text(contenu)
            (t / "Toms-Darts/Toms-Darts/application").mkdir()
            (t / "Toms-Darts/Toms-Darts/application/serveur.py").touch()
            self.assertTrue(reprendre_anciennes(t / "neuf", [t]))
            self.assertEqual((t / "neuf/reglages.json").read_text(), "bon")
            self.assertIsNone(reprendre_anciennes(t / "neuf", [t]))      # jamais deux fois


class Tableau(unittest.TestCase):
    def test_cases(self):
        with tempfile.TemporaryDirectory() as t:
            app = Application(t)
            app.action({"action": "ajouter_joueur", "nom": "Zoé"})
            app.action({"action": "jeu", "jeu": "entrainement"})
            app.action({"action": "demarrer"})
            codes = lambda: [f["code"] for f in app.partie.vue()["flechettes"]]
            for n in [*range(1, 21), 25]:
                for m in (1, 2) if n == 25 else (1, 2, 3):
                    for _ in range(3):
                        app.action({"action": "flechette", "n": n, "m": m})
                    attendu = ("25", "50")[m - 1] if n == 25 else "SDT"[m - 1] + str(n)
                    self.assertEqual(codes(), [attendu] * 3)
                    self.assertEqual(len({(f["x"], f["y"]) for f in app.partie.vue()["flechettes"]}), 3)
                    app.action({"action": "suivant"})
            app.action({"action": "flechette", "n": 20, "m": 3})
            app.action({"action": "corriger", "rang": 0, "volee": app.partie.moteur.nb_volees, "n": 5, "m": 1})
            self.assertEqual(codes(), ["S5"])
            self.assertFalse(json.loads((Path(t) / "corrections.jsonl").read_text())["precis"])
            for n, m in ((25, 3), (0, 1), (21, 1), (5, 4), ("5", 1), (True, 1)):
                with self.assertRaises(Erreur):
                    app.action({"action": "flechette", "n": n, "m": m})


class LumieresBreves(unittest.TestCase):
    def test_double_triple(self):
        with tempfile.TemporaryDirectory() as t:
            app = Application(t)
            app.action({"action": "ajouter_joueur", "nom": "Zoé"})
            app.action({"action": "option", "jeu": "x01", "cle": "depart", "valeur": 170})
            app.action({"action": "demarrer"})
            led = lambda: app.vue()["led"]
            lance = lambda n, m: app.action({"action": "flechette", "n": n, "m": m})
            lance(20, 1)
            self.assertEqual(led()["situation"], "jeu")
            lance(20, 2)
            un = led()
            self.assertEqual((un["situation"], un["effet"]), ("double", "eclairs"))
            lance(25, 2)
            self.assertEqual(led()["situation"], "double")
            self.assertNotEqual(led()["n"], un["n"])
            time.sleep(1.2)
            self.assertEqual(led()["situation"], "jeu")
            app.action({"action": "suivant"})
            app.capteur({"type": "flechette", "x": 0, "y": 103})        # dépasse : 60 - 60 sans double
            self.assertEqual(led()["situation"], "depasse")
            app.action({"action": "annuler"})
            lance(5, 3)
            self.assertEqual(led()["effet"], "comete")
            app.action({"action": "config", "cle": "volume", "valeur": 50})
            self.assertEqual(led()["situation"], "triple")
            app.action({"action": "annuler"})
            self.assertEqual(led()["situation"], "jeu")
            lance(20, 1)
            lance(20, 2)
            self.assertEqual(led()["situation"], "victoire")


class OrdreDePassage(unittest.TestCase):
    def test_ordre(self):
        with tempfile.TemporaryDirectory() as t:
            app = Application(t)
            for n in "ABCD":
                app.action({"action": "ajouter_joueur", "nom": n})
            a, b, c, d = app.salon["presents"]
            app.action({"action": "ordre", "ids": [c, a, "parti", b]})      # D est arrivé entre-temps
            self.assertEqual(app.salon["presents"], [c, a, b, d])
            app.action({"action": "melanger"})
            self.assertNotEqual(app.salon["presents"], [c, a, b, d])
            self.assertEqual(sorted(app.salon["presents"]), sorted([a, b, c, d]))
            premier = app.salon["presents"][0]
            app.action({"action": "demarrer"})
            self.assertEqual(app.partie.joueurs[0]["id"], premier)


class VoixDuCommentateur(unittest.TestCase):
    def test_extraits_presents(self):
        """Tout ce que les huit jeux peuvent annoncer a son extrait, sauf les prénoms."""
        extraits = Path(__file__).parent.parent / "application" / "web"
        joueurs = [{"id": str(i), "nom": n, "couleur": "#fff"} for i, n in enumerate(("Léa", "Hugo", "Zoé"))]
        hasard, vus = random.Random(4), set()
        for jeu in JEUX:
            for _ in range(12):
                p = Partie(jeu, joueurs, {"depart": 301} if jeu == "x01" else {})
                for _ in range(400):
                    if p.moteur.statut == "fini":
                        break
                    if p.moteur.statut == "retrait":
                        effets = p.suivant()
                    else:
                        n = hasard.choice([20, 19, 5, 1, 25, *range(1, 21)])
                        x, y = places(n, hasard.randint(1, 2 if n == 25 else 3))[0]
                        effets = p.flechette(x, y, "manuel")
                    vus |= {v for e in effets for v in e["voix"]}
        vus |= {f"v{n}" for n in range(181)} | {f"r{n}" for n in range(2, 171)}
        self.assertTrue({"cbull", "cdouble", "ctriple", "divise", "depasse", "bravo"} <= vus)
        for v in vus:
            a = commentateur.adresse(v)
            if a.startswith("/voix/"):
                self.assertTrue((extraits / a[1:]).is_file(), a)
            else:
                self.assertRegex(a, r"^/prenom/(atoi|victoire|debut)-[0-9a-f]{12}\.wav$")
        for genre, n in commentateur.VARIANTES.items():
            for i in range(1, n + 1):
                self.assertTrue((extraits / "voix" / f"{genre}{i}.mp3").is_file())

    def test_petites_phrases_rares(self):
        """Trois volées faibles déclenchent un mot, puis plus rien avant deux tours de table."""
        joueurs = [{"id": str(i), "nom": n, "couleur": "#fff"} for i, n in enumerate(("Léa", "Hugo"))]
        p, quand = Partie("plushaut", joueurs, {}), []
        for volee in range(16):
            effets = []
            for _ in range(3):
                effets += p.flechette(*places(1, 1)[0], "manuel")
            quand += [volee for e in effets for v in e["voix"] if v in commentateur.HUMOUR]
            if p.moteur.statut == "fini":
                break
            p.suivant()
        self.assertTrue(quand)
        self.assertGreaterEqual(quand[0], 4)
        self.assertTrue(all(b - a >= 4 for a, b in zip(quand, quand[1:])), quand)

    def test_jamais_deux_fois_de_suite(self):
        l = [commentateur.adresse("petit") for _ in range(60)]
        self.assertTrue(all(a != b for a, b in zip(l, l[1:])))

    def test_chemin(self):
        with tempfile.TemporaryDirectory() as t:
            c = commentateur.Commentateur(t)
            c.prenoms.mkdir()
            nom = commentateur.cle("atoi", "Léa") + ".wav"
            self.assertIsNone(c.chemin(nom))
            (c.prenoms / nom).write_bytes(b"x")
            self.assertEqual(c.chemin(nom), c.prenoms / nom)
            self.assertIsNone(c.chemin("../" + nom))


class Prononciation(unittest.TestCase):
    def test_prenom(self):
        with tempfile.TemporaryDirectory() as t:
            app = Application(Path(t))
            for n in ("Thomas", "Léa"):
                app.do_ajouter_joueur({"nom": n})
            j = app.joueurs[1]
            app.commentateur = commentateur.Commentateur(Path(t) / "voix")
            app.commentateur.prenoms.mkdir(parents=True)
            self.assertEqual(app._prononcer("atoi:Thomas"), "atoi:Toma")     # S muet connu
            self.assertEqual(app._prononcer("atoi:Léa"), "atoi:Léa")
            self.assertEqual(app._prononcer("v60"), "v60")
            app.do_renommer_joueur({"id": j["id"], "nom": "Léa", "dit": " Léya "})
            self.assertEqual(app._prononcer("atoi:Léa"), "atoi:Léya")
            self.assertEqual(app.do_ecouter_prenom({"id": j["id"]}), [])      # pas encore fabriqué
            (app.commentateur.prenoms / (commentateur.cle("atoi", "Léya") + ".wav")).write_bytes(b"x")
            app.voix_change()
            self.assertEqual(app.effets[-1]["voix"], [commentateur.adresse("atoi:Léya")])
            app.do_renommer_joueur({"id": j["id"], "nom": "Zoé", "dit": "Léya"})
            self.assertNotIn("dit", j)                                          # autre prénom : correction oubliée


class NomLocal(unittest.TestCase):
    def test_question_et_reponse(self):
        q = struct.pack("!HHHHHH", 7, 0, 1, 0, 0, 0) + nom_local.coder_nom("Toms-Darts.local") + struct.pack("!HH", 1, 0x8001)
        self.assertEqual(nom_local.questions(q), [("toms-darts.local", 1, True)])
        r = nom_local.reponse("192.168.1.20", 7)
        self.assertIn(socket.inet_aton("192.168.1.20"), r)
        self.assertEqual(nom_local.questions(r), [])


class Versions(unittest.TestCase):
    def test_choix(self):
        l = [version("0.6"), version("0.10"), version("0.9"), version("0.99", draft=True), {"tag_name": "autre"},
             version("0.50", assets=[])]
        self.assertEqual(choisir(l, "0.5")["numero"], "0.10")
        self.assertIsNone(choisir(l, "0.10"))
        self.assertEqual(choisir([version("0.5.1")], "0.5")["numero"], "0.5.1")

    def test_telechargement(self):
        corps = b"installateur" * 1000

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                d = corps if self.path == "/a.exe" else json.dumps(self.server.liste).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(d)))
                self.end_headers()
                self.wfile.write(d)
        s = HTTPServer(("127.0.0.1", 0), H)
        url = f"http://127.0.0.1:{s.server_port}"
        threading.Thread(target=s.serve_forever, daemon=True).start()
        for empreinte, attendu in ((hashlib.sha256(corps).hexdigest(), "encours"), ("00", "echec")):
            s.liste = [version("9.0", assets=[{"name": "a.exe", "browser_download_url": url + "/a.exe",
                                              "digest": "sha256:" + empreinte}])]
            with tempfile.TemporaryDirectory() as t:
                app = Application(t)
                m = MiseAJour(app, Path(t), url)
                m._ouvrir = lambda u: OUVRE.open(u, timeout=5)
                lances = []
                m.lancer = lambda f: lances.append(f.read_bytes())
                m.chercher()
                self.assertEqual(app.maj["etat"], "disponible")
                app.maj = {**app.maj, "etat": "encours"}
                m._installer()
                self.assertEqual(app.maj["etat"], attendu)
                self.assertEqual(lances, [corps] if attendu == "encours" else [])
        s.shutdown()
        s.server_close()

    def test_pas_pendant_une_partie(self):
        with tempfile.TemporaryDirectory() as t:
            app = Application(t)
            app.action({"action": "ajouter_joueur", "nom": "Zoé"})
            app.action({"action": "demarrer"})
            with self.assertRaises(Erreur):
                app.action({"action": "mettre_a_jour"})


class Serveur(unittest.TestCase):
    def test_vie_du_serveur(self):
        port = 18190
        with tempfile.TemporaryDirectory() as t:
            cmd = [sys.executable, str(RACINE / "application/serveur.py"), "--port", str(port)]
            p = subprocess.Popen(cmd + ["--sans-ecran", "--donnees", t], stdout=subprocess.DEVNULL)
            u = f"http://127.0.0.1:{port}"
            try:
                for _ in range(60):
                    try:
                        with OUVRE.open(u + "/api/bonjour", timeout=2) as r:
                            self.assertEqual(json.load(r)["application"], "flechettes")
                        break
                    except urllib.error.URLError:
                        time.sleep(.25)
                for chemin in ("/", "/ecran", "/appli-180.png", "/logo.png", "/qr.svg", "/api/fixe"):
                    OUVRE.open(u + chemin, timeout=5).close()
                for mauvais in ("/../version.py", "/%2e%2e/version.py", "/rien"):
                    with self.assertRaises(urllib.error.HTTPError) as e:
                        OUVRE.open(u + mauvais, timeout=5)
                    e.exception.close()
                subprocess.run(cmd + ["--arreter"], check=True, timeout=30)
                self.assertEqual(p.wait(10), 0)
            finally:
                p.kill()
                p.wait()


if __name__ == "__main__":
    unittest.main()
