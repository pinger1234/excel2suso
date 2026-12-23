---
titre: L'application web
resume: excel2suso s'utilise aussi dans le navigateur, avec la même interface que l'application de bureau. Une fois chargée, l'application édite et vérifie sans connexion ; avec l'extension excel2suso, elle envoie elle-même au Designer.
---

## En bref

L'application web est l'application de bureau dans le navigateur : mêmes pages (Accueil, Questions, Catégories, Macros, Tables, Images, Règles critiques, Traductions, Envoyer), mêmes boutons, mêmes raccourcis, même panneau des problèmes. Elle exécute le même moteur et le même modèle de document. Ouvrez [l'application](../app/) : l'écran de démarrage prépare le moteur, puis la connexion peut être coupée.

| Fonction | Navigateur seul | Avec l'extension excel2suso | Avec le serveur `excel2suso-web` |
|---|---|---|---|
| Créer, ouvrir, modifier, annuler/rétablir, glisser-déposer | ✓ hors ligne | ✓ | ✓ |
| Vérification continue, problèmes rattachés aux lignes, **F8** | ✓ hors ligne | ✓ | ✓ |
| [Aperçu interactif](apercu.html) (nouvel onglet) | ✓ hors ligne | ✓ | ✓ |
| Autocomplétion des noms existants (variables, `$macros`, `%substitutions%`) | ✓ hors ligne | ✓ | ✓ |
| Enregistrer le classeur, le projet complet (classeur et images), les modèles | ✓ hors ligne | ✓ | ✓ |
| Préremplir les traductions, gestionnaire de langues | ✓ hors ligne | ✓ | ✓ |
| Convertir un formulaire ODK / KoboToolbox, exporter en XLSForm | ✓ hors ligne | ✓ | ✓ |
| Importer un PDF du Designer | ✓ (connexion à la première utilisation) | ✓ | ✓ |
| Envoyer au Designer, compiler, tester la connexion | — | ✓ | ✓ |
| Importer depuis le Designer, récupérer depuis Headquarters | — | ✓ | ✓ |
| Envoyer vers KoboToolbox, récupérer depuis KoboToolbox | — | ✓ | ✓ |
| Traduction automatique | — | — | ✓ |

Les derniers questionnaires sont gardés dans le navigateur : ils apparaissent dans **Reprendre** sur l'accueil et dans **⋯ → Fichiers récents**. Le dernier est rouvert au démarrage, comme dans l'application de bureau.

L'interface suit la langue du navigateur (français, sinon anglais) ; **⋯ → Langue de l'interface / Interface language** la change.

## Comment fonctionne le mode hors ligne

À la première visite, le navigateur télécharge l'application, l'environnement Python **Pyodide** (environ 15 Mo) et le moteur d'excel2suso, puis les garde en mémoire grâce à un *service worker*. Aux visites suivantes, tout est lu depuis cette mémoire : l'application s'ouvre et vérifie le questionnaire même en avion ou sur le terrain.

Le moteur exécuté dans le navigateur est exactement celui de l'application de bureau : les mêmes règles de vérification, les mêmes messages, le même classeur en sortie.

Votre travail est sauvegardé en continu dans le navigateur (brouillon). Il est proposé à la réouverture, mais il ne remplace pas un enregistrement : utilisez **Enregistrer** (Ctrl+S) pour obtenir le fichier `.xlsx`, ou **⋯ → Projet complet (.zip)** pour garder aussi les images.

!!! note "Installer l'application"
    Dans Chrome ou Edge, le bouton **Installer** de la barre latérale ajoute excel2suso à vos applications, avec sa propre fenêtre et son icône. Elle reste utilisable hors ligne.

## Envoyer depuis le navigateur : l'extension excel2suso

Le Designer et Headquarters n'autorisent pas un site web tiers à les appeler : ils ne renvoient pas l'autorisation d'origine croisée (CORS), et le jeton anti-falsification du Designer est réservé à son propre site. Une page web seule ne peut donc pas envoyer un questionnaire.

L'[extension excel2suso](../extension.html) lève cette limite. Une fois installée dans Chrome ou Edge, l'application envoie, compile, teste la connexion et importe depuis le Designer et Headquarters, sans application de bureau ni serveur. Le moteur Python du navigateur fait tout le travail ; l'extension transmet ses requêtes aux seules adresses que vous avez autorisées. La première connexion à un serveur Headquarters ou à un Designer privé ouvre une fenêtre d'autorisation. L'envoi direct demande Chrome ou Edge version 137 ou plus.

## Le serveur excel2suso-web (facultatif)

Le serveur `excel2suso-web` est un petit programme qui sert l'application et transmet lui-même les demandes au Designer. Il ajoute la traduction automatique avec les modules de langue. Il tourne sur votre poste, ou sur un serveur de votre organisation.

```bash
pip install "excel2suso[tout] @ https://pinger1234.github.io/excel2suso/telechargements/excel2suso-{{version}}-py3-none-any.whl"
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

- Le mot de passe du Designer et de Headquarters est transmis avec chaque demande ; ni l'extension ni le serveur ne l'enregistrent. Si la case **Se souvenir du mot de passe sur cet appareil** est cochée (par défaut), le navigateur le garde **chiffré** (AES-GCM, clé non exportable créée par le navigateur) et l'**oublie après 2 jours sans utilisation** ; chaque connexion réussie repousse l'échéance. Décocher la case l'efface aussitôt.
- L'extension n'accepte que les demandes des pages de l'application excel2suso, et ne joint que les adresses autorisées.
- Le serveur n'écrit aucun journal des requêtes, refuse les noms d'hôte inconnus et n'accepte que des requêtes JSON, ce qui bloque les appels venus d'autres sites.
- Hors ligne, vos classeurs ne quittent pas le navigateur.

Pour un déploiement partagé, placez le serveur derrière un proxy HTTPS : le mot de passe ne doit jamais circuler en clair.
