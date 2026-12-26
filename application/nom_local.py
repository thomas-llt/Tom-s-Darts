"""Fait répondre l'ordinateur au nom « toms-darts.local » sur le wifi.

La box peut changer l'adresse IP du portable ; ce nom, lui, ne change pas.
C'est le système mDNS (Bonjour), que l'iPhone et l'iPad comprennent d'origine.
"""
import socket
import struct
import threading

NOM = "toms-darts.local"
GROUPE, PORT = "224.0.0.251", 5353
A, NSEC, TOUT, CLASSE_IN, SEUL = 1, 47, 255, 1, 0x8000


def coder_nom(nom):
    return b"".join(bytes([len(p)]) + p.encode() for p in nom.split(".")) + b"\0"


def lire_nom(d, i):
    morceaux, fin, sauts = [], None, 0
    while True:
        n = d[i]
        if n == 0:
            return ".".join(morceaux).lower(), fin or i + 1
        if n & 0xC0 == 0xC0:
            sauts += 1
            if sauts > 10:
                raise ValueError("nom en boucle")
            fin = fin or i + 2
            i = (n & 0x3F) << 8 | d[i + 1]
        else:
            morceaux.append(d[i + 1:i + 1 + n].decode("utf-8", "replace"))
            i += 1 + n


def questions(d):
    """Questions reçues : liste de (nom, type, réponse directe demandée)."""
    _, drapeaux, nb = struct.unpack("!HHH", d[:6])
    if drapeaux & 0x8000:
        return []
    i, r = 12, []
    for _ in range(nb):
        nom, i = lire_nom(d, i)
        t, c = struct.unpack("!HH", d[i:i + 4])
        i += 4
        r.append((nom, t, bool(c & SEUL)))
    return r


def reponse(ip, ident=0):
    nom = coder_nom(NOM)
    def fiche(t, contenu):
        return nom + struct.pack("!HHIH", t, CLASSE_IN | SEUL, 120, len(contenu)) + contenu
    # NSEC : « je n'ai qu'une adresse IPv4 », pour que l'iPhone n'attende pas une IPv6.
    return (struct.pack("!HHHHHH", ident, 0x8400, 0, 1, 0, 1)
            + fiche(A, socket.inet_aton(ip)) + fiche(NSEC, nom + b"\0\x01\x40"))


class NomLocal:
    def __init__(self):
        self.ips, self.prises, self.verrou = [], {}, threading.Lock()

    def changer(self, ips):
        """À appeler quand les adresses de l'ordinateur changent."""
        with self.verrou:
            for ip in set(self.prises) - set(ips):
                self.prises.pop(ip).close()
            for ip in ips:
                if ip not in self.prises:
                    try:
                        self.prises[ip] = self._ouvrir(ip)
                    except OSError as err:
                        print("Nom local indisponible sur", ip, ":", err)
                        continue
                    threading.Thread(target=self._ecouter, args=(ip, self.prises[ip]), daemon=True).start()

    def _ouvrir(self, ip):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if hasattr(socket, "SO_REUSEPORT"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            s.bind(("", PORT))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(GROUPE) + socket.inet_aton(ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            s.sendto(reponse(ip), (GROUPE, PORT))
        except OSError:
            s.close()
            raise
        return s

    def _ecouter(self, ip, s):
        while True:
            try:
                d, de = s.recvfrom(9000)
            except ConnectionResetError:      # propre à Windows, sans conséquence
                continue
            except OSError:
                return
            try:
                pour_nous = [q for q in questions(d) if q[0] == NOM and q[1] != 12]
                if not pour_nous:
                    continue
                if de[1] != PORT:             # simple client DNS : réponse directe, même identifiant
                    s.sendto(reponse(ip, struct.unpack("!H", d[:2])[0]), de)
                else:
                    if all(q[2] for q in pour_nous):
                        s.sendto(reponse(ip), de)
                    s.sendto(reponse(ip), (GROUPE, PORT))
            except (OSError, ValueError, IndexError, struct.error):
                continue
