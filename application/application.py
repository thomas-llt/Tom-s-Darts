"""État partagé entre l'écran, les télécommandes et (plus tard) les caméras."""
import json
import math
import os
import random
import re
import threading
import time
import uuid
from pathlib import Path

import commentateur
import leds
import tournoi
from cible import places
from moteur import JEUX, Partie, catalogue, options_valides
from statistiques import Historique
from tournoi import FORMULES, SANS_TOURNOI, Tournoi
from version import VERSION

COULEURS = ["#ff8a3d", "#f2c63a", "#4aa3e0", "#c77dd6", "#5fc08a", "#f08ab0", "#9fb4c7", "#d9c7a0"]
# Le rouge est réservé au dépassement depuis la bêta 0.7.
ANCIENNES_COULEURS = {"#e8503a": "#ff8a3d", "#e58b3c": "#d9c7a0", "#f2b632": "#f2c63a"}
MAX_JOUEURS = 8
PAUSE_SERIE = 6 * 3600       # après six heures sans jouer, le compteur de victoires repart à zéro
CONFIG = {"sons": True, "voix": True, "humour": True, "volume": 70, "passage": 0, "halo": True, "duel": True, "animations": True, "luminosite": 80,
          "leds": {k: v[2] for k, v in leds.SITUATIONS.items()}}


class Erreur(Exception):
    """Message à montrer à la personne qui tient la télécommande."""


def nombre(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise Erreur("Position illisible.")
    return round(max(-400.0, min(400.0, float(v))), 2)


class Application:
    def __init__(self, dossier):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.cond = threading.Condition(threading.RLock())
        self.version = 0
        self.effets, self.num_effet = [], int(time.time() * 1000)
        self.adresses = []
        self.regles = False
        self.maj = None            # nouvelle version trouvée
        self.installer_maj = None
        self.commentateur = None
        self.a_ecouter = None          # joueur dont on attend d'entendre le prénom
        self.led_breve = None      # essai depuis les réglages, double ou triple
        self.num_led = 0
        self.minuteur = None
        self.leds = leds.Diffuseur()
        r = self._lire("reglages.json") or {}
        self.config = {**CONFIG, **{k: v for k, v in r.get("config", {}).items() if k in CONFIG}}
        self.config["leds"] = {**CONFIG["leds"], **self.config["leds"]}
        self.joueurs = r.get("joueurs") or []
        for j in self.joueurs:
            j["couleur"] = ANCIENNES_COULEURS.get(j["couleur"], j["couleur"])
        self.salon = {"jeu": "x01", "options": {}, "presents": [], **r.get("salon", {})}
        if self.salon["jeu"] not in JEUX:
            self.salon["jeu"] = "x01"
        self.historique = Historique(self.dossier)
        self.partie = None
        p = self._lire("partie.json")
        if p:
            try:
                self.partie = Partie(**p)
            except Exception as err:
                print("Partie précédente illisible, ignorée :", err)
        self.serie = r.get("serie")    # victoires des parties enchaînées, voir _serie_de
        self.tournoi = None
        t = self._lire("tournoi.json")
        if t:
            try:
                self.tournoi = Tournoi(**t)
            except Exception as err:
                print("Tournoi précédent illisible, ignoré :", err)

    # Fichiers -------------------------------------------------------------
    def _lire(self, nom):
        try:
            return json.loads((self.dossier / nom).read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def _ecrire(self, nom, donnees):
        tmp = self.dossier / (nom + ".tmp")
        try:
            tmp.write_text(json.dumps(donnees, ensure_ascii=False), "utf-8")
            os.replace(tmp, self.dossier / nom)
        except OSError as err:
            print("Enregistrement impossible :", err)

    def _sauver(self):
        self._ecrire("reglages.json", {"config": self.config, "joueurs": self.joueurs, "salon": self.salon,
                                      "serie": self.serie})
        self._ecrire("partie.json", self.partie.sauver() if self.partie else None)
        self._ecrire("tournoi.json", self.tournoi.sauver() if self.tournoi else None)

    # Diffusion ------------------------------------------------------------
    def vue(self):
        jeu = self.salon["jeu"]
        sacre = not self.partie and self.tournoi and self.tournoi.fini
        nom = self.led_breve or ("victoire" if sacre else leds.situation(self.partie))
        led = leds.etat(nom, self.config)
        if nom in leds.DUREES:
            led["n"] = self.num_led
        self.leds.envoyer(led)
        return {
            "version": self.version, "app": VERSION, "maj": self.maj, "config": self.config, "adresses": self.adresses,
            "joueurs": self.joueurs, "regles": self.regles, "led": led,
            "salon": {**self.salon, "options": options_valides(jeu, self.salon["options"].get(jeu, {})),
                      "tournoi": self._inscriptions(),
                      "toutes": {j: options_valides(j, self.salon["options"].get(j, {})) for j in JEUX}},
            "partie": self._vue_partie(),
            "tournoi": self.tournoi.vue(self.partie) if self.tournoi else None,
            "effets": self.effets, "voix": self.commentateur.etat if self.commentateur else None,
        }

    def _vue_partie(self):
        if not self.partie:
            return None
        v, victoires = self.partie.vue(), self._victoires()
        for j in v["joueurs"]:
            j["victoires"] = victoires.get(j["id"], 0)
        return v

    def _publier(self, effets=()):
        for e in effets or ():
            self.num_effet += 1
            extraits = [commentateur.adresse(self._prononcer(v)) for v in e.get("voix", ())
                        if self.config["humour"] or v not in commentateur.HUMOUR]
            self.effets = (self.effets + [{**e, "voix": extraits, "n": self.num_effet}])[-12:]
        if self.commentateur:
            self.commentateur.preparer(commentateur.prononciation(j) for j in self.joueurs)
        self.version += 1
        self._programmer_passage()
        self.cond.notify_all()

    def _prononcer(self, extrait):
        genre, _, nom = extrait.partition(":")
        if not nom:
            return extrait
        return f"{genre}:{commentateur.prononciation(next((j for j in self.joueurs if j['nom'] == nom), {'nom': nom}))}"

    def voix_change(self):
        """Le commentateur a avancé : on met l'affichage à jour, et on fait entendre le prénom attendu."""
        with self.cond:
            effets = self._ecoute()
            self._publier(effets)

    def _ecoute(self):
        j = next((j for j in self.joueurs if j["id"] == self.a_ecouter), None)
        if not j or not self.commentateur or not self.commentateur.pret("atoi", commentateur.prononciation(j)):
            return []
        self.a_ecouter = None
        return [{"dire": f"À toi, {j['nom']}", "voix": [f"atoi:{j['nom']}"]}]

    def attendre(self, vue, delai):
        with self.cond:
            self.cond.wait_for(lambda: self.version != vue, delai)
            return (self.version, self.vue()) if self.version != vue else (vue, None)

    def _programmer_passage(self):
        """Passage automatique au joueur suivant, si réglé."""
        if self.minuteur:
            self.minuteur.cancel()
            self.minuteur = None
        s = self.config["passage"]
        if s and self.partie and self.partie.moteur.statut == "retrait":
            v = self.partie.moteur.nb_volees
            self.minuteur = threading.Timer(s, lambda: self._passer(v))
            self.minuteur.daemon = True
            self.minuteur.start()

    def _passer(self, volee):
        with self.cond:
            if self.partie and self.partie.moteur.statut == "retrait":
                e = self.partie.suivant(volee)
                if e is not None:
                    self._sauver()
                    self._publier(e)

    # Actions --------------------------------------------------------------
    def action(self, d):
        f = getattr(self, "do_" + str(d.get("action")), None)
        if f is None:
            raise Erreur("Action inconnue.")
        with self.cond:
            if d["action"] != "config":
                self.led_breve = None
            try:
                effets = f(d)
            except (KeyError, TypeError, IndexError, ValueError):
                raise Erreur("Demande incomplète.")
            self._sauver()
            self._publier(effets)

    def _en_partie(self):
        if not self.partie:
            raise Erreur("Aucune partie en cours.")
        return self.partie

    def _au_salon(self):
        if self.partie:
            raise Erreur("Une partie est en cours.")

    def _joueur(self, ident):
        j = next((j for j in self.joueurs if j["id"] == ident), None)
        if not j:
            raise Erreur("Ce joueur n'existe plus.")
        return j

    def do_jeu(self, d):
        self._au_salon()
        if d["jeu"] not in JEUX:
            raise Erreur("Ce jeu n'existe pas.")
        self.salon["jeu"] = d["jeu"]
        return [{"son": "choix", "dire": ""}]

    def do_option(self, d):
        self._au_salon()
        jeu = d.get("jeu", self.salon["jeu"])
        if jeu not in JEUX:
            raise Erreur("Ce jeu n'existe pas.")
        self.salon["jeu"] = jeu
        o = {**options_valides(jeu, self.salon["options"].get(jeu, {})), d["cle"]: d["valeur"]}
        self.salon["options"][jeu] = options_valides(jeu, o)

    def do_regles(self, d):
        self.regles = bool(d["ouvert"])

    def _nom(self, brut, sauf=None):
        nom = re.sub(r"\s+", " ", str(brut)).strip()[:14]
        if not nom:
            raise Erreur("Écris un prénom.")
        if any(j["nom"].lower() == nom.lower() and j["id"] != sauf for j in self.joueurs):
            raise Erreur("Ce prénom est déjà pris.")
        return nom

    def do_ajouter_joueur(self, d):
        nom = self._nom(d["nom"])
        prises = [j["couleur"] for j in self.joueurs]
        couleur = min(COULEURS, key=lambda c: (prises.count(c), COULEURS.index(c)))
        ident = self.historique.ancien_id(nom, [j["id"] for j in self.joueurs]) or uuid.uuid4().hex[:8]
        j = {"id": ident, "nom": nom, "couleur": couleur}
        self.joueurs.append(j)
        if d.get("tournoi"):               # inscrit depuis la page Tournoi
            i = self._inscriptions()
            if len(i["joueurs"]) < i["max"]:
                self._inscrire(joueurs=i["joueurs"] + [j["id"]])
        elif len(self.salon["presents"]) < MAX_JOUEURS:
            self.salon["presents"].append(j["id"])

    def do_renommer_joueur(self, d):
        j, nom = self._joueur(d["id"]), self._nom(d["nom"], d["id"])
        dit = re.sub(r"\s+", " ", str(d.get("dit", j.get("dit", "")))).strip()[:24]
        if nom != j["nom"] and dit == j.get("dit"):
            dit = ""                      # l'ancienne correction ne vaut plus pour un autre prénom
        j["nom"] = nom
        j.pop("dit", None)
        if dit and dit != nom:
            j["dit"] = dit
        for x in self.tournoi.joueurs if self.tournoi else ():
            if x["id"] == j["id"]:
                x["nom"] = nom

    def do_ecouter_prenom(self, d):
        self.a_ecouter = self._joueur(d["id"])["id"]
        return self._ecoute()

    def do_supprimer_joueur(self, d):
        self._inscrire(joueurs=[i for i in self._inscriptions()["joueurs"] if i != d["id"]])
        self.joueurs.remove(self._joueur(d["id"]))
        self.salon["presents"] = [i for i in self.salon["presents"] if i != d["id"]]

    def do_presence(self, d):
        self._joueur(d["id"])
        p = self.salon["presents"]
        if d["id"] in p:
            p.remove(d["id"])
        elif len(p) >= MAX_JOUEURS:
            raise Erreur(f"{MAX_JOUEURS} joueurs au maximum.")
        else:
            p.append(d["id"])

    def do_commence(self, d):
        """Ce joueur passe en premier, l'ordre des autres ne change pas."""
        p = self.salon["presents"]
        p.insert(0, p.pop(p.index(d["id"])))

    def do_ordre(self, d):
        """Ordre de passage. Un joueur arrivé ou parti entre-temps ne fait pas échouer la demande."""
        p, voulu = self.salon["presents"], list(d["ids"])
        self.salon["presents"] = sorted(p, key=lambda i: voulu.index(i) if i in voulu else len(voulu))

    def do_melanger(self, d):
        p = self.salon["presents"]
        avant = list(p)
        while len(p) > 1 and p == avant:      # le bouton change toujours quelque chose
            random.shuffle(p)

    def do_demarrer(self, d):
        self._au_salon()
        jeu = self.salon["jeu"]
        js = [dict(self._joueur(i)) for i in self.salon["presents"]]
        mini = JEUX[jeu].min_joueurs
        if len(js) < mini:
            raise Erreur("Ajoute au moins un joueur." if mini == 1 else f"Il faut au moins {mini} joueurs.")
        if self.tournoi and self.tournoi.fini:
            self.tournoi = None
        effets = self._lancer_partie(jeu, js, self.salon["options"].get(jeu, {}))
        self.serie = self._serie_de(self.partie)
        return effets

    # Victoires de la série : mêmes joueurs, même jeu, hors tournoi ---------
    def _serie_de(self, p):
        """La série que cette partie continue, ou une nouvelle."""
        cle = {"jeu": p.jeu, "joueurs": sorted(j["id"] for j in p.joueurs)}
        s = self.serie
        if s and {k: s[k] for k in cle} == cle and time.time() - s["heure"] < PAUSE_SERIE:
            return s
        return {**cle, "gains": {}, "heure": time.time(), "sauf": None}

    def _victoires(self):
        """{id: victoires}. La partie affichée compte dès sa victoire, et ne compte plus si on l'annule."""
        p, s = self.partie, self.serie
        if len(p.joueurs) < 2 or self._match_en_cours() is not None:
            return {}
        gains = dict(s["gains"]) if s else {}
        if not s or s["sauf"] != p.id:
            for g in p.moteur.gagnants:
                ident = p.joueurs[g]["id"]
                gains[ident] = gains.get(ident, 0) + 1
        return gains

    def _ranger(self):
        """La partie affichée se termine : elle rejoint les statistiques et la série."""
        self.historique.ajouter(self.partie)
        if self._match_en_cours() is None:
            self.serie = {**(self.serie or self._serie_de(self.partie)), "gains": self._victoires(), "heure": time.time()}

    def do_victoires_zero(self, d):
        p = self._en_partie()
        self.serie = {**(self.serie or self._serie_de(p)), "gains": {}, "sauf": p.id if p.moteur.statut == "fini" else None}

    def _lancer_partie(self, jeu, joueurs, options):
        self.partie = Partie(jeu, joueurs, options)
        self.regles = False
        return [{"son": "debut", "dire": f"{joueurs[0]['nom']} commence", "voix": [f"debut:{joueurs[0]['nom']}"]}]

    def do_revanche(self, d):
        p = self._en_partie()
        if p.moteur.statut != "fini":
            raise Erreur("La partie n'est pas terminée.")
        if self._match_en_cours() is not None:
            raise Erreur("Pas de revanche pendant un tournoi.")
        self._ranger()
        return self._lancer_partie(p.jeu, p.joueurs[1:] + p.joueurs[:1], p.options)

    def statistiques(self):
        with self.cond:
            return self.historique.calculer(self.partie)

    def do_effacer_statistiques(self, d):
        self._au_salon()
        try:
            self.historique.effacer()
        except OSError:
            raise Erreur("Impossible d'effacer les statistiques.")

    def do_quitter(self, d):
        """Pendant un tournoi, un match abandonné reste à jouer ; un match gagné compte."""
        k, effets = self._match_en_cours(), None
        if self.partie:
            self._ranger()
        if k is not None:
            gagnants = self._gagnants_du_match()
            if gagnants and (len(gagnants) == 1 or self.tournoi.nul_permis(k)):
                effets = self._resultat(k, gagnants)
            else:
                self.tournoi.en_cours = None
        self.partie, self.regles = None, False
        return effets

    # Tournoi --------------------------------------------------------------
    def _inscriptions(self):
        """Le tournoi que l'on prépare. Au départ, ce sont les joueurs de la page Jouer."""
        t = self.salon.get("tournoi") or {}
        f = t.get("formule") if t.get("formule") in FORMULES else "elimination"
        connus = {j["id"] for j in self.joueurs}
        return {"formule": f, "joueurs": [i for i in t.get("joueurs", self.salon["presents"]) if i in connus],
                "min": tournoi.MIN_JOUEURS, "max": tournoi.MAX_JOUEURS[f]}

    def _inscrire(self, **k):
        i = self._inscriptions()
        self.salon["tournoi"] = {"formule": i["formule"], "joueurs": i["joueurs"], **k}

    def _sans_tournoi(self):
        self._au_salon()
        if self.tournoi and not self.tournoi.fini:
            raise Erreur("Un tournoi est en cours.")

    def _en_tournoi(self):
        self._au_salon()
        if not self.tournoi or self.tournoi.fini:
            raise Erreur("Aucun tournoi en cours.")
        return self.tournoi

    def _match_en_cours(self):
        return self.tournoi.suit(self.partie) if self.tournoi else None

    def _gagnants_du_match(self):
        """Gagnants de la partie affichée, en rangs du tirage."""
        rangs = {j["id"]: i for i, j in enumerate(self.tournoi.joueurs)}
        return [rangs[self.partie.joueurs[g]["id"]] for g in self.partie.moteur.gagnants]

    def _resultat(self, k, gagnants, forfait=False):
        self.tournoi.enregistrer(k, gagnants, forfait)
        if self.tournoi.fini:
            self.historique.ajouter_tournoi(self.tournoi.resume())
            return [{"son": "victoire", "dire": ""}]

    def do_tournoi_formule(self, d):
        self._sans_tournoi()
        if d["formule"] not in FORMULES:
            raise Erreur("Cette formule n'existe pas.")
        self._inscrire(formule=d["formule"])

    def do_tournoi_inscrire(self, d):
        self._sans_tournoi()
        ident, i = self._joueur(d["id"])["id"], self._inscriptions()
        if ident in i["joueurs"]:
            i["joueurs"].remove(ident)
        elif len(i["joueurs"]) >= i["max"]:
            raise Erreur(f"{i['max']} joueurs au maximum avec cette formule.")
        else:
            i["joueurs"].append(ident)
        self._inscrire(joueurs=i["joueurs"])

    def do_tournoi_creer(self, d):
        self._sans_tournoi()
        i, jeu = self._inscriptions(), self.salon["jeu"]
        if jeu in SANS_TOURNOI:
            raise Erreur("Ce jeu n'a pas de gagnant : choisis-en un autre.")
        if len(i["joueurs"]) < i["min"]:
            raise Erreur(f"Il faut au moins {i['min']} joueurs.")
        if len(i["joueurs"]) > i["max"]:
            raise Erreur(f"{i['max']} joueurs au maximum avec cette formule.")
        self.tournoi = Tournoi.tirer(i["formule"], jeu, options_valides(jeu, self.salon["options"].get(jeu, {})),
                                     [dict(self._joueur(x)) for x in i["joueurs"]])
        return [{"son": "debut", "dire": ""}]

    def do_tournoi_retirer(self, d):
        """Refait le tirage au sort, tant que rien n'est joué."""
        t = self._en_tournoi()
        if t.resultats:
            raise Erreur("Le tournoi a déjà commencé.")
        self.tournoi = Tournoi.tirer(t.formule, t.jeu, t.options, t.joueurs)
        return [{"son": "choix", "dire": ""}]

    def do_tournoi_match(self, d):
        t = self._en_tournoi()
        k = t.prochain
        js = [dict(t.joueurs[i]) for i in t.matchs[k]["joueurs"]]
        random.shuffle(js)                 # qui commence est tiré au sort à chaque match
        return self._lancer_match(k, js)

    def _lancer_match(self, k, joueurs):
        effets = self._lancer_partie(self.tournoi.jeu, joueurs, self.tournoi.options)
        self.tournoi.en_cours = {"match": k, "partie": self.partie.id}
        return effets

    def do_tournoi_suite(self, d):
        """Après la victoire : retour au tableau, ou nouvelle partie entre ex æquo s'il faut un gagnant."""
        p, k = self._en_partie(), self._match_en_cours()
        if k is None or p.moteur.statut != "fini":
            raise Erreur("Le match n'est pas terminé.")
        if len(p.moteur.gagnants) > 1 and not self.tournoi.nul_permis(k):
            self.historique.ajouter(p)
            js = [p.joueurs[i] for i in p.moteur.gagnants]
            return self._lancer_match(k, js[1:] + js[:1])
        return self.do_quitter(d)

    def do_tournoi_forfait(self, d):
        """Un joueur est parti : l'autre gagne le prochain match sans jouer."""
        t = self._en_tournoi()
        k, restants = t.prochain, [i for i in t.matchs[t.prochain]["joueurs"] if i != d["absent"]]
        if d.get("match") != k or len(restants) != 1:
            raise Erreur("Ce match n'est plus à jouer.")
        return self._resultat(k, restants, forfait=True)

    def do_tournoi_fermer(self, d):
        self._au_salon()
        self.tournoi = None

    def _depuis_case(self, d, sauf=None):
        """Saisie au tableau : la case est sûre, la position dans la case ne l'est pas."""
        n, m = d["n"], d["m"]
        if not (type(n) is int and type(m) is int and (1 <= n <= 20 and 1 <= m <= 3 or n == 25 and 1 <= m <= 2)):
            raise Erreur("Cette case n'existe pas.")
        p = self._en_partie()
        prises = [(p.journal[k]["x"], p.journal[k]["y"]) for r, k in enumerate(p.index_volee())
                  if r != sauf and p.journal[k]["type"] == "flechette"]
        libres = [q for q in places(n, m) if q not in prises]
        x, y = (libres or places(n, m))[0]
        return {**d, "x": x, "y": y, "hors": False}

    def do_flechette(self, d):
        if "n" in d:
            return self._flechette(self._depuis_case(d), "tableau")
        return self._flechette(d, "manuel")

    def _flechette(self, d, source):
        p = self._en_partie()
        hors = bool(d.get("hors"))
        x, y = (0.0, 200.0) if hors and "x" not in d else (nombre(d["x"]), nombre(d["y"]))
        c = d.get("confiance")
        e = p.flechette(x, y, source, hors, None if c is None else nombre(c))
        if e is None:
            raise Erreur("La partie est terminée." if p.moteur.statut == "fini"
                         else "Retire les fléchettes, puis passe au joueur suivant.")
        self.regles = False
        if leds.situation(p) == "jeu":     # une victoire ou un dépassement passe avant
            m = p.moteur.volee[-1]["t"].m
            if m >= 2:
                self._montrer_led("double" if m == 2 else "triple")
        return e

    def do_suivant(self, d):
        return self._en_partie().suivant(d.get("volee"))

    def do_annuler(self, d):
        if not self._en_partie().annuler():
            raise Erreur("Rien à annuler.")
        return [{"son": "annule", "dire": ""}]

    def do_corriger(self, d):
        p = self._en_partie()
        rang = d["rang"]
        if d.get("volee") != p.moteur.nb_volees or not isinstance(rang, int) or not 0 <= rang < len(p.index_volee()):
            raise Erreur("Cette fléchette n'est plus en jeu.")
        au_tableau = "n" in d
        if au_tableau:
            d = self._depuis_case(d, rang)
        hors = bool(d.get("hors"))
        avant, apres, effets = p.corriger(rang, nombre(d["x"]), nombre(d["y"]), hors)
        self._noter_correction(avant, apres, precis=not au_tableau)
        return effets or [{"son": "annule", "dire": ""}]

    def _noter_correction(self, avant, apres, precis):
        """Garde les corrections : elles serviront à entraîner la détection."""
        def pos(e):
            return {k: e.get(k) for k in ("x", "y", "hors")}
        ligne = {"date": time.strftime("%Y-%m-%dT%H:%M:%S"), "source": avant.get("source"),
                 "confiance": avant.get("confiance"), "avant": pos(avant), "apres": pos(apres), "precis": precis}
        try:
            with open(self.dossier / "corrections.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(ligne) + "\n")
        except OSError as err:
            print("Correction non enregistrée :", err)

    def do_config(self, d):
        cle, v = d["cle"], d["valeur"]
        if cle in ("sons", "voix", "humour", "halo", "duel", "animations"):
            self.config[cle] = bool(v)
        elif cle in ("volume", "luminosite"):
            self.config[cle] = max(0, min(100, int(v)))
        elif cle == "passage" and v in (0, 3, 5, 10):
            self.config[cle] = v
        elif cle in self.config["leds"] and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)):
            self.config["leds"][cle] = v
            return self.do_tester_led({"situation": cle})
        else:
            raise Erreur("Réglage inconnu.")
        return [{"son": "choix", "dire": ""}] if cle == "volume" else None

    def do_tester_led(self, d):
        if d["situation"] not in leds.SITUATIONS:
            raise Erreur("Réglage inconnu.")
        self._montrer_led(d["situation"])

    def _montrer_led(self, nom):
        """Montre une situation un court instant, puis revient à celle de la partie."""
        self.led_breve = nom
        self.num_led += 1
        jeton = self.jeton = object()

        def fin():
            with self.cond:
                if self.jeton is jeton:
                    self.led_breve = None
                    self._publier()
        t = threading.Timer(leds.DUREES.get(nom, 3), fin)
        t.daemon = True
        t.start()

    def do_mettre_a_jour(self, d):
        self._au_salon()
        if not self.maj or not self.installer_maj:
            raise Erreur("Aucune mise à jour à installer.")
        self.installer_maj()

    def do_tester_son(self, d):
        return [{"son": "triple", "dire": "Cent quatre-vingts !", "voix": ["v180", "bravo"]}]

    # Entrée des caméras ---------------------------------------------------
    def capteur(self, d):
        """{"type": "flechette", "x": mm, "y": mm, "confiance": 0-1} ou {"type": "retrait"}"""
        with self.cond:
            self.led_breve = None
            if d.get("type") == "flechette":
                effets = self._flechette(d, "camera")
            elif d.get("type") == "retrait":
                p = self._en_partie()
                effets = p.suivant() if p.moteur.volee else None
            else:
                raise Erreur("Type inconnu.")
            self._sauver()
            self._publier(effets)


def donnees_fixes():
    return {"version": VERSION, "jeux": catalogue(), "situations": {k: v[0] for k, v in leds.SITUATIONS.items()},
            "formules": FORMULES, "sansTournoi": sorted(SANS_TOURNOI)}
