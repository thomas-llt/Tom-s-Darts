# Tom's Darts

Score de fléchettes automatique pour une vraie cible : un écran de partie sur l'ordinateur, une télécommande sur l'iPhone ou l'iPad, huit jeux, le tout en français et sans internet pendant la partie.

**En bêta.** La détection par caméras et le bandeau LED ne sont pas encore branchés : on place les fléchettes au doigt, et les LED sont simulées à l'écran.

## Installer

Télécharge le dernier `Toms-Darts-beta-….exe` dans [Releases](../../releases) et ouvre-le. Si Windows affiche un avertissement : *Informations complémentaires*, puis *Exécuter quand même*. Au premier lancement, autorise les réseaux privés dans le pare-feu, sinon le téléphone ne pourra pas se connecter.

## Développer

```
python application/serveur.py          # lance l'application (Python 3.13, rien à installer)
python -m unittest discover -s tests   # tests
python outils/construire.py            # fabrique l'installateur (il faut NSIS)
```

| Dossier | Contenu |
| --- | --- |
| `application/moteur.py` | Règles des jeux. Une partie est un journal rejoué, d'où l'annulation et la correction. |
| `application/serveur.py`, `application.py` | Serveur local et état partagé entre les écrans |
| `application/statistiques.py` | Parties terminées, gardées dans `parties.jsonl` avec toutes leurs fléchettes, et calcul des statistiques |
| `application/web/` | Écran de partie (`ecran.*`) et télécommande (`mobile.*`) |
| `application/leds.py` | Bandeau LED : ajouter une sortie à `SORTIES` |

Les caméras enverront leurs fléchettes à `POST /api/capteur` : `{"type": "flechette", "x": 0, "y": 103, "confiance": 0.9}`, en millimètres depuis le centre, y vers le haut, puis `{"type": "retrait"}`.

## Publier une version

Changer `NUMERO` dans `application/version.py`, décrire les nouveautés dans `Nouveautes.txt`, envoyer sur `main`. GitHub teste, fabrique l'installateur et publie. Les applications installées proposent alors la mise à jour.

Bêta `0.x` à chaque ajout, `0.x.y` pour une correction. La `1.0` sortira quand Thomas la validera.
