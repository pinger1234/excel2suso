"""Tests d'intrusion du serveur excel2suso-web.

On lance le vrai serveur sur 127.0.0.1 et on l'attaque comme le ferait un autre site ou un script :
en-tête Host falsifié (rebind DNS), requête d'un autre site (CSRF), corps démesuré, remontée de chemin
(path traversal) pour lire le code source, et absence de journalisation des identifiants.

    python tests/serveur_securite.py
"""
import socket
import sys
import threading
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from excel2suso.web import serveur as S  # noqa: E402

PORT = 8799
cas = ok = 0


def verifier(nom, condition):
    global cas, ok
    cas += 1
    if condition:
        ok += 1
        print("  ok  " + nom)
    else:
        print("ÉCHEC " + nom)


def brut(requete, hote="127.0.0.1", port=PORT, lire=4096):
    """Envoie une requête HTTP brute (octets) et renvoie (ligne de statut, en-têtes, corps)."""
    s = socket.create_connection((hote, port), timeout=5)
    s.sendall(requete if isinstance(requete, bytes) else requete.encode())
    donnees = b""
    try:
        while len(donnees) < lire:
            morceau = s.recv(4096)
            if not morceau:
                break
            donnees += morceau
    except socket.timeout:
        pass
    s.close()
    tete, _, corps = donnees.partition(b"\r\n\r\n")
    lignes = tete.decode("latin1").split("\r\n")
    return (lignes[0] if lignes else ""), lignes[1:], corps.decode("latin1", "replace")


def statut(ligne):
    parties = ligne.split(" ", 2)
    return int(parties[1]) if len(parties) > 1 and parties[1].isdigit() else 0


def main():
    srv = S.creer_serveur("127.0.0.1", PORT)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    time.sleep(0.3)
    try:
        # 1. En-tête Host falsifié : défense contre le rebind DNS (un nom pointé vers 127.0.0.1 par un attaquant)
        ligne, _, _ = brut(f"GET /api/etat HTTP/1.1\r\nHost: banque-attaquant.example\r\nConnection: close\r\n\r\n")
        verifier("Host étranger refusé (403) — anti rebind DNS", statut(ligne) == 403)

        ligne, _, _ = brut("GET /api/etat HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
        verifier("Host local accepté (200)", statut(ligne) == 200)

        # 2. Requête POST d'un autre site : sans Content-Type JSON, le serveur refuse (le navigateur, lui, interdit
        #    déjà à un autre site d'imposer application/json sans autorisation CORS préalable).
        corps = b'{"url":"x"}'
        ligne, _, _ = brut(b"POST /api/connexion HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: text/plain\r\n"
                           b"Content-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(corps), corps))
        verifier("POST sans Content-Type JSON refusé (415) — anti CSRF", statut(ligne) == 415)

        # 3. Corps démesuré : rejet avant lecture (déni de service par la mémoire)
        ligne, _, _ = brut("POST /api/connexion HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                           "Content-Type: application/json\r\nContent-Length: 999999999\r\nConnection: close\r\n\r\n")
        verifier("Corps démesuré refusé (413)", statut(ligne) == 413)

        # 4. Remontée de chemin : on tente de lire le code source du serveur hors du dossier static/
        for chemin in ("/../web/serveur.py", "/..%2f..%2fweb%2fserveur.py", "/polices/../../web/serveur.py",
                       "/static/../serveur.py", "/....//web/serveur.py"):
            _, _, c = brut(f"GET {chemin} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n", lire=8192)
            fuite = "creer_serveur" in c or "ThreadingHTTPServer" in c or "hotes_autorises" in c
            verifier(f"remontée de chemin bloquée : {chemin}", not fuite)

        # 5. Les identifiants ne sont jamais journalisés : log_message du gestionnaire est neutralisé.
        verifier("journalisation des requêtes neutralisée (pas de fuite d'identifiants dans les journaux)",
                 S.Gestionnaire.log_message.__qualname__.startswith("Gestionnaire"))

        # 6. Par défaut, le serveur n'écoute que sur la machine locale.
        verifier("écoute par défaut sur 127.0.0.1 (pas exposé au réseau)",
                 S.creer_serveur.__defaults__[0] == "127.0.0.1")

        # 7. Une adresse d'API inconnue ne divulgue rien d'exploitable.
        ligne, _, _ = brut("POST /api/../secret HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                           "Content-Type: application/json\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}")
        verifier("adresse d'API inconnue : refus propre (404/400)", statut(ligne) in (400, 404))
    finally:
        srv.shutdown()

    print(f"\n{ok}/{cas} vérifications passées.")
    sys.exit(0 if ok == cas else 1)


if __name__ == "__main__":
    main()
