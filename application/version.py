"""Numéro de version, affiché partout. La règle est dans Nouveautes.txt."""
NUMERO = "0.12.2"
VERSION = f"bêta {NUMERO}"
DEPOT = "thomas-llt/Tom-s-Darts"


def ordre(numero):
    """« 0.10.1 » devient (0, 10, 1), pour comparer deux versions."""
    return tuple(int(x) for x in numero.split("."))
