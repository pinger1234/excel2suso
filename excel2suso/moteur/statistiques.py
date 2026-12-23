"""Statistiques anonymes d'utilisation : quelles fonctions d'excel2suso servent, dans quelle interface et quelle
version. Envoyées par défaut, avec un avis au premier lancement et une case pour refuser.

Ce qui part : le nom de la fonction (dans la liste FONCTIONS ci-dessous, rien d'autre), l'interface (bureau, web,
ligne de commande), la version et la famille du système (Windows, macOS, Linux). Jamais le contenu, le titre ou
le nom d'un questionnaire, ni une adresse de serveur, un identifiant ou un mot de passe, ni un identifiant
d'utilisateur ou d'appareil. Chaque fonction est comptée au plus une fois par lancement.

Destination : un compteur GoatCounter (sans cookie, sans adresse IP conservée), indiqué dans
ressources/statistiques.json, ou dans le fichier désigné par la variable EXCEL2SUSO_STATISTIQUES_CONFIG (une
organisation peut ainsi utiliser son propre compteur). Sans compteur indiqué, rien n'est envoyé.

Refus : case « Statistiques anonymes d'utilisation » (bureau, application web), ou variable d'environnement
EXCEL2SUSO_STATISTIQUES=non (ligne de commande comme ailleurs), ou DO_NOT_TRACK=1. Rien n'est envoyé non plus
depuis une intégration continue (variable CI)."""
import json
import os
import platform
import threading
from pathlib import Path


FONCTIONS = {
    "demarrage": "Lancement",
    "nouveau": "Nouveau questionnaire",
    "ouvrir": "Ouverture d'un classeur",
    "exemple": "Questionnaire d'exemple",
    "modele": "Modèle Excel",
    "apercu": "Aperçu interactif",
    "envoi_designer": "Envoi au Designer",
    "mise_a_jour_designer": "Mise à jour d'un questionnaire du Designer",
    "compilation": "Compilation",
    "import_designer": "Import depuis le Designer",
    "import_headquarters": "Récupération depuis Headquarters",
    "import_pdf": "Import d'un PDF",
    "conversion_xlsform": "Conversion d'un formulaire ODK / KoboToolbox",
    "export_xlsform": "Export en XLSForm",
    "envoi_kobo": "Envoi vers KoboToolbox",
    "import_kobo": "Récupération depuis KoboToolbox",
    "traduction_auto": "Traduction automatique",
    "verification": "Vérification seule (ligne de commande)",
}
INTERFACES = ("bureau", "web", "cli")
FICHIER = Path(__file__).parent / "ressources" / "statistiques.json"
REFUS = ("non", "no", "0", "off", "false", "faux")
_deja = set()
_fils = []
_verrou = threading.Lock()


def configuration():
    """{"goatcounter": "https://CODE.goatcounter.com", "cle_api": "…", "tableau": "…"} ; vide si absent."""
    fichier = Path(os.environ.get("EXCEL2SUSO_STATISTIQUES_CONFIG") or FICHIER)
    try:
        c = json.loads(fichier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    adresse = (c.get("goatcounter") or "").strip().rstrip("/")
    if adresse and not adresse.startswith(("https://", "http://127.0.0.1:")):     # 127.0.0.1 : tests
        return {}
    return {"goatcounter": adresse, "cle_api": (c.get("cle_api") or "").strip(), "tableau": c.get("tableau") or ""}


def configuree():
    return bool(configuration().get("goatcounter"))


def refus_environnement():
    """Refus par l'environnement : EXCEL2SUSO_STATISTIQUES=non, DO_NOT_TRACK=1, intégration continue."""
    choix = os.environ.get("EXCEL2SUSO_STATISTIQUES", "").strip().lower()
    if choix in REFUS:
        return True
    if choix in ("oui", "yes", "1", "on", "true", "vrai"):
        return False
    return os.environ.get("DO_NOT_TRACK", "").strip() in ("1", "true") or bool(os.environ.get("CI"))


def actives(reglages=None):
    """Envoi autorisé : compteur indiqué, pas de refus (réglage ou environnement)."""
    if not configuree() or refus_environnement():
        return False
    return (reglages or {}).get("statistiques", True) is not False


def systeme():
    s = platform.system()
    return {"Windows": "Windows", "Darwin": "macOS"}.get(s, "Linux" if s == "Linux" else "Autre")


def version():
    try:
        from excel2suso import __version__
        return __version__
    except ImportError:
        return "?"


def evenement(fonction, interface):
    """Ce qui serait envoyé (vérifié : fonction et interface connues). Le lancement porte la version."""
    if fonction not in FONCTIONS or interface not in INTERFACES:
        raise ValueError(f"fonction ou interface inconnue : {fonction} / {interface}")
    chemin = f"/{interface}/{fonction}" + (f"/{version()}" if fonction == "demarrage" else "")
    return {"path": chemin, "title": FONCTIONS[fonction], "event": True,
            "user_agent": f"Mozilla/5.0 ({systeme()}) excel2suso/{version()} ({interface})"}


def _envoyer(hit, config):
    try:
        import requests
        entetes = {"Content-Type": "application/json"}
        if config.get("cle_api"):
            entetes["Authorization"] = f"Bearer {config['cle_api']}"
        requests.post(config["goatcounter"] + "/api/v0/count", data=json.dumps({"no_sessions": True, "hits": [hit]}),
                      headers=entetes, timeout=4)
    except Exception:  # noqa: BLE001 - jamais d'erreur visible pour des statistiques
        pass


def signaler(fonction, interface, reglages=None, attendre=False):
    """Compte une utilisation de la fonction (une fois par lancement), en arrière-plan. -> True si envoyé."""
    if not actives(reglages):
        return False
    with _verrou:
        if (fonction, interface) in _deja:
            return False
        _deja.add((fonction, interface))
    hit = evenement(fonction, interface)
    fil = threading.Thread(target=_envoyer, args=(hit, configuration()), daemon=True)
    fil.start()
    _fils.append(fil)
    if attendre:
        fil.join(5)
    return True


def terminer(delai=2.0):
    """Avant de quitter (ligne de commande) : laisse aux envois en cours au plus delai secondes."""
    import time
    fin = time.time() + delai
    for fil in list(_fils):
        fil.join(max(0.0, fin - time.time()))


def oublier_session():
    """Pour les tests : chaque fonction peut de nouveau être comptée."""
    with _verrou:
        _deja.clear()


AVIS = ("excel2suso envoie des statistiques anonymes d'utilisation : le nom des fonctions utilisées (envoi au "
        "Designer, import, export…), l'interface, la version et le système. Jamais le contenu ni le titre de vos "
        "questionnaires, ni vos adresses de serveur, identifiants ou mots de passe, ni aucun identifiant de "
        "personne ou d'appareil. Vous pouvez refuser maintenant ou à tout moment.")
