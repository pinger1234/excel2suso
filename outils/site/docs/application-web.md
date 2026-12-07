---
titre: L'application web
resume: excel2suso s'utilise aussi dans le navigateur. L'application se charge une fois, puis l'édition, la vérification et l'enregistrement fonctionnent sans connexion.
---

## En bref

L'application web reprend l'éditeur d'excel2suso dans un navigateur récent (Chrome, Edge, Firefox ou Safari). Rien à installer pour rédiger : ouvrez [l'application](../app/), attendez que l'indicateur en bas de la barre latérale affiche **Moteur hors ligne prêt**, et vous pouvez couper la connexion.

| Fonction | Hors ligne, dans le navigateur | Avec le serveur excel2suso |
|---|---|---|
| Créer, ouvrir et modifier un classeur `.xlsx` ou un projet `.zip` | ✓ | ✓ |
| Vérification continue, problèmes rattachés aux lignes, **F8** | ✓ | ✓ |
| Enregistrer le classeur, le projet complet (classeur et images), les modèles | ✓ | ✓ |
| Préremplir la feuille des traductions | ✓ | ✓ |
| Envoyer au Designer et compiler | — | ✓ |
| Importer depuis le Designer, Headquarters ou un PDF | — | ✓ |
| Traduction automatique | — | ✓ (avec les modules de langue) |

## Comment fonctionne le mode hors ligne

À la première visite, le navigateur télécharge l'application, l'environnement Python **Pyodide** (environ 15 Mo) et le moteur d'excel2suso, puis les garde en mémoire grâce à un *service worker*. Aux visites suivantes, tout est lu depuis cette mémoire : l'application s'ouvre et vérifie le questionnaire même en avion ou sur le terrain.

Le moteur exécuté dans le navigateur est exactement celui de l'application de bureau : les mêmes règles de vérification, les mêmes messages, le même classeur en sortie.

Votre travail est sauvegardé en continu dans le navigateur (brouillon). Il est proposé à la réouverture, mais il ne remplace pas un enregistrement : utilisez **Enregistrer** (Ctrl+S) pour obtenir le fichier `.xlsx`, ou **⋯ → Projet complet (.zip)** pour garder aussi les images.

!!! note "Installer l'application"
    Dans Chrome ou Edge, le bouton **Installer** de la barre latérale ajoute excel2suso à vos applications, avec sa propre fenêtre et son icône. Elle reste utilisable hors ligne.

## Pourquoi l'envoi demande un serveur

Le Designer et Headquarters n'autorisent pas un site web tiers à les appeler depuis le navigateur : ils ne renvoient pas l'autorisation d'origine croisée (CORS) et le jeton anti-falsification du Designer est limité au site du Designer lui-même. Aucune page web, quelle qu'elle soit, ne peut donc envoyer un questionnaire directement.

Le **serveur excel2suso** lève cette limite. C'est un petit programme qui sert l'application et transmet les demandes au Designer. Il tourne sur votre poste, ou sur un serveur de votre organisation.

```bash
pip install "excel2suso[tout] @ git+https://github.com/pinger1234/excel2suso"
excel2suso-web
```

L'application s'ouvre à l'adresse `http://localhost:8765`, avec toutes les fonctions. Options :

| Option | Rôle |
|---|---|
| `--port 8765` | Port d'écoute |
| `--hote 127.0.0.1` | Adresse d'écoute ; par défaut, le serveur n'est accessible que depuis le poste |
| `--nom serveur.exemple.org` | Nom d'hôte supplémentaire accepté, pour un déploiement dans l'organisation |
| `--sans-navigateur` | Ne pas ouvrir le navigateur au démarrage |

## Sécurité

- Le mot de passe du Designer est transmis avec chaque demande et n'est **jamais enregistré**, ni par le navigateur ni par le serveur. Seuls l'adresse du Designer et l'identifiant sont mémorisés dans le navigateur.
- Le serveur n'écrit aucun journal des requêtes, refuse les noms d'hôte inconnus et n'accepte que des requêtes JSON, ce qui bloque les appels venus d'autres sites.
- Hors ligne, vos classeurs ne quittent pas le navigateur.

Pour un déploiement partagé, placez le serveur derrière un proxy HTTPS : le mot de passe ne doit jamais circuler en clair.
