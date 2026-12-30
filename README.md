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
| `application/tournoi.py` | Tournois : tirage, tableau, classement et prochain match, déduits des résultats |
| `application/web/` | Écran de partie (`ecran.*`) et télécommande (`mobile.*`) |
| `application/web/animations/` | Images des animations de triple et de victoire, calculées en 3D par `outils/images_animations.py` |
| `application/commentateur.py` | Voix du commentateur : prénoms fabriqués sur l'ordinateur, nombres dans `web/voix/` (faits et relus par `outils/voix.py`) |
| `application/leds.py` | Bandeau LED : ajouter une sortie à `SORTIES` |

Les caméras enverront leurs fléchettes à `POST /api/capteur` : `{"type": "flechette", "x": 0, "y": 103, "confiance": 0.9}`, en millimètres depuis le centre, y vers le haut, puis `{"type": "retrait"}`.

## Publier une version

Changer `NUMERO` dans `application/version.py`, décrire les nouveautés dans `Nouveautes.txt`, envoyer sur `main`. GitHub teste, fabrique l'installateur et publie. Les applications installées proposent alors la mise à jour.

Bêta `0.x` à chaque ajout, `0.x.y` pour une correction. La `1.0` sortira quand Thomas la validera.

## Voix du commentateur

C'est une voix de synthèse : [Supertonic 3](https://huggingface.co/Supertone/supertonic-3), de Supertone Inc., licence [OpenRAIL-M](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE), qui interdit notamment de s'en servir pour tromper, harceler ou imiter quelqu'un. Le modèle n'est pas dans ce dépôt : l'application le télécharge depuis [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache 2.0) au premier lancement. L'intonation est retouchée avec [WORLD](https://github.com/mmorise/World) (BSD).
