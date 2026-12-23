"""Mot de passe du Designer et de Headquarters gardé dans le trousseau du système (Gestionnaire d'identification
Windows, Trousseau macOS, Secret Service sous Linux), si le module « keyring » est installé.

Il est oublié après DUREE sans utilisation (2 jours) : chaque connexion réussie repousse l'échéance ; passé ce délai,
l'application le redemande. Il n'est jamais écrit dans les réglages ni dans un fichier d'excel2suso, et l'utilisateur
peut refuser qu'il soit gardé (case décochée)."""
import json
import time

SERVICE = "excel2suso"
DUREE = 2 * 24 * 3600          # secondes sans utilisation avant oubli
HORLOGE = time.time            # remplaçable dans les tests


def _module():
    try:
        import keyring
        from keyring.backends.fail import Keyring as Echec
    except Exception:  # noqa: BLE001 - module absent ou cassé : fonction indisponible
        return None
    try:
        return None if isinstance(keyring.get_keyring(), Echec) else keyring
    except Exception:  # noqa: BLE001
        return None


def disponible():
    return _module() is not None


def _cle(url, login, service="designer"):
    prefixe = "" if service == "designer" else service + "|"     # clé du Designer inchangée depuis la version 2.0
    return f"{prefixe}{(url or '').rstrip('/')}|{login}"


def _ecrire(k, cle, mot_de_passe):
    k.set_password(SERVICE, cle, json.dumps({"mdp": mot_de_passe, "dernier": int(HORLOGE())}))


def lire(url, login, service="designer"):
    """Mot de passe gardé, ou "" s'il n'y en a pas ou s'il n'a pas servi depuis DUREE (il est alors effacé)."""
    k = _module()
    if not (k and url and login):
        return ""
    cle = _cle(url, login, service)
    try:
        brut = k.get_password(SERVICE, cle) or ""
    except Exception:  # noqa: BLE001
        return ""
    if not brut:
        return ""
    try:
        d = json.loads(brut)
        mdp, dernier = d["mdp"], float(d["dernier"])
    except (ValueError, KeyError, TypeError):      # ancien format (mot de passe seul) : délai compté d'aujourd'hui
        try:
            _ecrire(k, cle, brut)
        except Exception:  # noqa: BLE001
            pass
        return brut
    if HORLOGE() - dernier > DUREE:
        oublier(url, login, service)
        return ""
    return mdp


def memoriser(url, login, mot_de_passe, service="designer"):
    """Garde le mot de passe (et repousse l'échéance de DUREE)."""
    k = _module()
    if not (k and url and login and mot_de_passe):
        return False
    try:
        _ecrire(k, _cle(url, login, service), mot_de_passe)
        return True
    except Exception:  # noqa: BLE001
        return False


def oublier(url, login, service="designer"):
    k = _module()
    if not (k and url and login):
        return
    try:
        k.delete_password(SERVICE, _cle(url, login, service))
    except Exception:  # noqa: BLE001 - rien à oublier
        pass


def apres_connexion(url, login, mot_de_passe, garder, service="designer"):
    """Après une connexion réussie : garde le mot de passe 2 jours de plus si demandé, sinon l'oublie."""
    if garder:
        memoriser(url, login, mot_de_passe, service)
    else:
        oublier(url, login, service)


LIBELLE = "Se souvenir du mot de passe sur cet ordinateur (oublié après 2 jours sans utilisation)"
AIDE = ("Gardé chiffré par le système (Gestionnaire d'identification Windows, Trousseau macOS ou Secret Service), "
        "jamais dans un fichier d'excel2suso. Chaque connexion repousse l'échéance ; après 2 jours sans "
        "utilisation, il est effacé et redemandé.")
