"""Géométrie de la cible.

Repère : millimètres depuis le centre, x vers la droite, y vers le haut.
C'est le repère que la future détection par caméras devra utiliser.
"""
import math

ORDRE = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]
R_BULL50, R_BULL25 = 6.35, 15.9
R_TRIPLE = (99.0, 107.0)
R_DOUBLE = (162.0, 170.0)


class Touche:
    """Une case touchée : numéro (0 = hors cible, 25 = bull) et multiplicateur."""
    __slots__ = ("n", "m")

    def __init__(self, n, m):
        self.n, self.m = n, m

    @property
    def points(self):
        return self.n * self.m

    @property
    def code(self):
        if self.n == 0:
            return "0"
        if self.n == 25:
            return "50" if self.m == 2 else "25"
        return "SDT"[self.m - 1] + str(self.n)


RATE = Touche(0, 0)


def places(n, m):
    """Trois endroits dans la case, pour dessiner des fléchettes saisies au tableau sans les superposer."""
    if n == 25:
        r, angles = (3.5, (0, 120, 240)) if m == 2 else (11.0, (0, 120, 240))
    else:
        r = {1: 134.0, 2: 166.0, 3: 103.0}[m]
        centre = ORDRE.index(n) * 18
        angles = (centre, centre - 6, centre + 6)
    return [(round(r * math.sin(math.radians(a)), 2), round(r * math.cos(math.radians(a)), 2)) for a in angles]


def touche_depuis_position(x, y):
    r = math.hypot(x, y)
    if r <= R_BULL50:
        return Touche(25, 2)
    if r <= R_BULL25:
        return Touche(25, 1)
    if r > R_DOUBLE[1]:
        return Touche(0, 0)
    angle = math.degrees(math.atan2(x, y)) % 360
    n = ORDRE[int(((angle + 9) % 360) // 18)]
    if R_TRIPLE[0] <= r <= R_TRIPLE[1]:
        return Touche(n, 3)
    if r >= R_DOUBLE[0]:
        return Touche(n, 2)
    return Touche(n, 1)
