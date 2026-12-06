"""Mot de passe du Designer dans le trousseau du système (Gestionnaire d'identification Windows, Trousseau macOS,
Secret Service sous Linux), uniquement si l'utilisateur le demande et si le module « keyring » est installé.
Le mot de passe n'est jamais écrit dans les réglages ni dans un fichier d'excel2suso."""

SERVICE = "excel2suso"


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


def _cle(url, login):
    return f"{url.rstrip('/')}|{login}"


def lire(url, login):
    k = _module()
    if not (k and url and login):
        return ""
    try:
        return k.get_password(SERVICE, _cle(url, login)) or ""
    except Exception:  # noqa: BLE001
        return ""


def memoriser(url, login, mot_de_passe):
    k = _module()
    if not k:
        return False
    try:
        k.set_password(SERVICE, _cle(url, login), mot_de_passe)
        return True
    except Exception:  # noqa: BLE001
        return False


def oublier(url, login):
    k = _module()
    if not k:
        return
    try:
        k.delete_password(SERVICE, _cle(url, login))
    except Exception:  # noqa: BLE001 - rien à oublier
        pass
