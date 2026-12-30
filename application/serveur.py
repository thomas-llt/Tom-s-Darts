"""Point de départ : lance l'application et ouvre l'écran de partie."""
import argparse
import io
import json
import os
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI / "lib"))

import segno  # noqa: E402
from application import Application, Erreur, donnees_fixes  # noqa: E402
from commentateur import Commentateur, prononciation  # noqa: E402
from donnees import dossier_par_defaut, reprendre_anciennes  # noqa: E402
from miseajour import MiseAJour  # noqa: E402
from nom_local import NOM, NomLocal  # noqa: E402
from version import VERSION  # noqa: E402

WEB = ICI / "web"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".png": "image/png", ".webp": "image/webp", ".mp3": "audio/mpeg", ".svg": "image/svg+xml",
         ".webmanifest": "application/manifest+json"}
SANS_CONSOLE = sys.stdout is None      # lancée par le raccourci, avec pythonw
PAGES = {"/": "mobile.html", "/ecran": "ecran.html"}


def adresses_locales():
    """Adresses de cet ordinateur sur le réseau, la plus probable en premier."""
    trouvees = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))      # n'envoie rien, choisit juste la carte réseau
            trouvees.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        trouvees += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return [a for a in dict.fromkeys(trouvees) if not a.startswith(("127.", "169.254."))]


class Requete(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    app = None
    port = 8180

    def log_message(self, *a):
        pass

    def _repondre(self, code, corps, type_, cache="no-cache", ouvert=False):
        self.send_response(code)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", cache)
        if ouvert:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, code, d):
        self._repondre(code, json.dumps(d, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        chemin = self.path.split("?")[0]
        if chemin == "/api/flux":
            return self._flux()
        if chemin == "/api/fixe":
            return self._json(200, {**donnees_fixes(), "nomLocal": f"{NOM}:{self.port}"})
        if chemin == "/api/statistiques":
            return self._json(200, self.app.statistiques())
        if chemin == "/api/bonjour":
            # Lisible depuis l'adresse IP : la télécommande vérifie ainsi que le nom local répond.
            return self._repondre(200, json.dumps({"application": "flechettes", "nom": f"http://{NOM}:{self.port}"}).encode(),
                                  "application/json", "no-store", ouvert=True)
        if chemin == "/qr.svg":
            a = self.app.adresses
            b = io.BytesIO()
            segno.make(a[0] if a else "http://localhost", error="m").save(
                b, kind="svg", border=2, scale=8, dark="#121215", light="#f6f4f2", svgclass=None, omitsize=True)
            return self._repondre(200, b.getvalue(), "image/svg+xml")
        if chemin.startswith("/prenom/"):
            c = self.app.commentateur and self.app.commentateur.chemin(chemin[8:])
            return self._repondre(200, c.read_bytes(), "audio/wav", "max-age=31536000") if c else self._repondre(404, b"", "text/plain")
        f = (WEB / PAGES.get(chemin, chemin.lstrip("/"))).resolve()
        if WEB in f.parents and f.is_file() and f.suffix in TYPES:
            # Les images des animations ne changent pas : les garder évite un retard au moment du triple.
            garder = "max-age=86400" if f.suffix == ".webp" else "no-cache"
            return self._repondre(200, f.read_bytes(), TYPES[f.suffix], garder)
        self._repondre(404, "Page introuvable".encode(), "text/plain; charset=utf-8")

    def _flux(self):
        self.close_connection = True
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        ecran = self._ici() and "ecran" in self.path
        self.server.present(1, ecran)
        if ecran and self.server.a_l_ouverture:
            self.server.a_l_ouverture()
        try:
            v = None
            while True:
                v, vue = self.app.attendre(v, 10)
                self.wfile.write(f"data: {json.dumps(vue, ensure_ascii=False)}\n\n".encode() if vue else b": .\n\n")
                self.wfile.flush()
        finally:
            self.server.present(-1, ecran)

    def _ici(self):
        return self.client_address[0].startswith("127.")

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        # Le type JSON obligatoire empêche un site extérieur de piloter la partie.
        if n > 20000 or "application/json" not in (self.headers.get("Content-Type") or ""):
            self.close_connection = True
            return self._json(400, {"erreur": "Demande refusée."})
        try:
            d = json.loads(self.rfile.read(n))
            if not isinstance(d, dict):
                raise ValueError
            if self.path == "/api/action":
                self.app.action(d)
            elif self.path == "/api/capteur":
                self.app.capteur(d)
            elif self.path == "/api/arreter" and self._ici():
                self._json(200, {"ok": True})
                return threading.Thread(target=self.server.shutdown).start()
            else:
                return self._json(404, {"erreur": "Adresse inconnue."})
            self._json(200, {"ok": True})
        except Erreur as e:
            self._json(409, {"erreur": str(e)})
        except (ValueError, KeyError):
            self._json(400, {"erreur": "Demande illisible."})


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    a_l_ouverture = None       # appelée quand l'écran de partie s'ouvre
    # Sous Windows, cette option laisserait deux copies partager le même port.
    allow_reuse_address = os.name != "nt"

    def __init__(self, *a):
        self.verrou, self.presents, self.ecrans, self.vide_depuis = threading.Lock(), 0, 0, time.monotonic()
        super().__init__(*a)

    def present(self, n, ecran):
        with self.verrou:
            self.presents += n
            self.ecrans += n * ecran
            self.vide_depuis = time.monotonic()

    def inutilise(self, secondes):
        """Plus aucun écran ni téléphone depuis ce délai."""
        with self.verrou:
            return not self.presents and time.monotonic() - self.vide_depuis > secondes

    def server_bind(self):
        # Sans la recherche du nom de la machine, parfois très lente sous Windows.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):   # un téléphone qui se déconnecte n'est pas une panne
            super().handle_error(request, client_address)


def arreter(port):
    """Demande l'arrêt de l'application en cours et attend qu'elle soit partie."""
    ouvre = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        ouvre.open(urllib.request.Request(f"http://127.0.0.1:{port}/api/arreter", b"{}",
                                          {"Content-Type": "application/json"}), timeout=3).close()
    except (OSError, ValueError):
        return
    for _ in range(40):
        if not deja_lance(port):
            break
        time.sleep(.25)
    time.sleep(.5)      # le temps que Windows libère les fichiers


def prevenir(texte):
    """Lancée depuis le raccourci, l'application n'a pas de fenêtre pour écrire."""
    print(texte)
    if os.name == "nt" and SANS_CONSOLE:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texte, "Tom's Darts", 0x30)


def deja_lance(port):
    try:
        ouvre = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with ouvre.open(f"http://127.0.0.1:{port}/api/bonjour", timeout=2) as r:
            return json.load(r).get("application") == "flechettes"
    except (OSError, ValueError):
        return False


def ouvrir_ecran(url, donnees):
    """Ouvre l'écran dans sa propre fenêtre Edge, avec le son autorisé d'office."""
    if os.name == "nt":
        for base in ("ProgramFiles(x86)", "ProgramFiles"):
            edge = Path(os.environ.get(base, "C:/")) / "Microsoft/Edge/Application/msedge.exe"
            if edge.is_file():
                subprocess.Popen([str(edge), f"--app={url}", "--no-first-run",
                                  "--autoplay-policy=no-user-gesture-required",
                                  f"--user-data-dir={donnees / 'fenetre'}"])
                return
    webbrowser.open(url)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=8180)
    a.add_argument("--donnees", type=Path, default=None)
    a.add_argument("--sans-ecran", action="store_true")
    a.add_argument("--auto-arret", action="store_true", help="s'arrête quand plus personne ne l'utilise")
    a.add_argument("--apres-maj", action="store_true", help="rouvre l'écran seulement s'il n'est plus là")
    a.add_argument("--arreter", action="store_true", help="arrête l'application en cours")
    a = a.parse_args()
    if a.arreter:
        return arreter(a.port)
    a.donnees = (a.donnees or dossier_par_defaut(ICI)).resolve()
    a.donnees.mkdir(parents=True, exist_ok=True)
    if SANS_CONSOLE:
        sys.stdout = sys.stderr = open(a.donnees / "journal.txt", "w", encoding="utf-8", buffering=1)
    url = f"http://localhost:{a.port}/ecran"

    try:
        serveur = Serveur(("0.0.0.0", a.port), Requete)
    except OSError as err:
        if deja_lance(a.port):
            print("L'application tourne déjà, j'ouvre l'écran.")
            return ouvrir_ecran(url, a.donnees)
        prevenir(f"Impossible de démarrer : le port {a.port} est déjà utilisé par un autre programme.\n\n{err}")
        sys.exit(1)

    ancien = reprendre_anciennes(a.donnees)
    if ancien:
        print("Joueurs et réglages repris depuis", ancien)
    app = Requete.app = Application(a.donnees)
    Requete.port = a.port
    nom_local = NomLocal()
    maj = MiseAJour(app, a.donnees)
    app.installer_maj = maj.installer

    app.commentateur = Commentateur(a.donnees / "voix", changement=app.voix_change)
    app.commentateur.preparer(prononciation(j) for j in app.joueurs)
    app.commentateur.demarrer()

    def suivre_reseau():
        """Le portable peut changer de wifi : on garde l'adresse à jour."""
        while True:
            ips = adresses_locales()
            nom_local.changer(ips)
            l = [f"http://{x}:{a.port}" for x in ips]
            with app.cond:
                if l != app.adresses:
                    app.adresses = l
                    app._publier()
                    print("Sur le téléphone :", l[0] if l else "pas de réseau trouvé")
            pause.wait(15)
    pause = threading.Event()
    print(f"Tom's Darts {VERSION} est lancé.")
    print("Écran de partie  :", url)
    threading.Thread(target=suivre_reseau, daemon=True).start()
    serveur.a_l_ouverture = maj.demander
    threading.Thread(target=maj.surveiller, daemon=True).start()

    def ouvrir():
        if a.apres_maj:                      # la fenêtre d'avant se reconnecte d'elle-même
            for _ in range(20):
                if serveur.ecrans:
                    return
                time.sleep(.5)
        ouvrir_ecran(url, a.donnees)
    if not a.sans_ecran:
        threading.Thread(target=ouvrir, daemon=True).start()

    def veiller():
        while not serveur.inutilise(60):
            pause.wait(5)
        print("Plus personne ne joue, arrêt.")
        serveur.shutdown()
    if a.auto_arret:
        threading.Thread(target=veiller, daemon=True).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        print("Au revoir.")


if __name__ == "__main__":
    main()
