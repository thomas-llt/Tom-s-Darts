"""Bandeau LED.

L'application décide de ce que le bandeau doit montrer ; chaque sortie
l'affiche à sa façon. Pour l'instant seule la simulation à l'écran existe.
Pour le vrai bandeau : écrire une classe avec une méthode `appliquer(etat)`
et l'ajouter à SORTIES. Elle est appelée dans un fil séparé, elle peut donc
prendre son temps ou échouer sans gêner la partie.

etat = {"effet": "fixe" | "tourne" | "pulse", "couleur": "#rrggbb", "luminosite": 0-100}
"""
import queue
import threading

SITUATIONS = {
    "choix": ("Choix du jeu", "tourne", "#1f6bff"),
    "jeu": ("Partie en cours", "fixe", "#ffffff"),
    "depasse": ("Score dépassé", "fixe", "#ff1e1e"),
    "victoire": ("Victoire", "pulse", "#12d64a"),
}
SORTIES = []


def situation(partie):
    if partie is None:
        return "choix"
    if partie.moteur.statut == "fini":
        return "victoire"
    return "depasse" if partie.moteur.depasse else "jeu"


def etat(nom, config):
    return {"situation": nom, "effet": SITUATIONS[nom][1],
            "couleur": config["leds"][nom], "luminosite": config["luminosite"]}


class Diffuseur:
    def __init__(self):
        self.dernier = None
        self.file = queue.Queue()
        if SORTIES:
            threading.Thread(target=self._boucle, daemon=True).start()

    def envoyer(self, e):
        if SORTIES and e != self.dernier:
            self.file.put(e)
        self.dernier = e

    def _boucle(self):
        while True:
            e = self.file.get()
            for s in SORTIES:
                try:
                    s.appliquer(e)
                except Exception as err:
                    print("Bandeau LED :", err)
