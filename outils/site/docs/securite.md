---
titre: Sécurité et confidentialité
resume: excel2suso s'exécute sur votre poste et ne communique qu'avec les serveurs Survey Solutions et KoboToolbox que vous indiquez. Cette page détaille les données traitées et les échanges réseau.
---

## Échanges réseau

| Destination | Quand | Contenu |
|---|---|---|
| Le Designer que vous indiquez | Connexion, envoi, compilation, import | Identifiants, contenu du questionnaire |
| Le serveur Headquarters que vous indiquez | Récupération d'un questionnaire | Identifiants, lecture du questionnaire |
| Le serveur KoboToolbox que vous indiquez | Envoi, déploiement ou récupération d'un formulaire | Clé d'API ou identifiants, formulaire XLSForm et ses fichiers joints |
| Le compteur de statistiques (GoatCounter), sauf refus | Première utilisation de chaque fonction, au plus une fois par lancement | Nom de la fonction, interface, version, système |
| Aucune autre | — | — |

La traduction automatique s'exécute entièrement sur votre ordinateur. excel2suso n'envoie ni rapport d'erreur, ni contenu de questionnaire, ni aucune donnée personnelle à son auteur ou à un tiers.

## Statistiques anonymes d'utilisation

Pour savoir quelles fonctions améliorer, excel2suso compte leur utilisation, sauf refus. Un avis s'affiche au premier lancement, et rien n'est envoyé avant.

- **Envoyé** : le nom de la fonction, pris dans une liste fixe (voir [Chiffres d'utilisation](../chiffres.html)), l'interface (bureau, web, ligne de commande), la version et la famille du système ou le type de navigateur.
- **Jamais envoyé** : contenu, titre ou nom d'un questionnaire, adresse de serveur, identifiant, mot de passe, clé d'API, nom de fichier, identifiant de personne ou d'appareil. Une fonction hors de la liste est refusée par le code avant tout envoi.
- **Fréquence** : chaque fonction au plus une fois par lancement.
- **Refuser** : bouton **Refuser** de l'avis, ou case **Statistiques anonymes d'utilisation** du menu **⋯**. En ligne de commande : `--sans-statistiques`, ou `EXCEL2SUSO_STATISTIQUES=non` pour toujours. `DO_NOT_TRACK=1`, « Do Not Track » du navigateur et la variable `CI` valent refus.
- **Compteur** : adresse indiquée dans `excel2suso/moteur/ressources/statistiques.json`. Une organisation peut utiliser son propre compteur avec la variable `EXCEL2SUSO_STATISTIQUES_CONFIG` (chemin d'un fichier de même forme). Sans compteur, rien n'est envoyé.

## Mots de passe

- Le mot de passe n'est **jamais** écrit dans un fichier d'excel2suso. S'il est gardé (case « Se souvenir du mot de passe »), c'est chiffré, par le trousseau du système ou par le navigateur, et il est **oublié après 2 jours sans utilisation**.
- Application de bureau : il est confié au **trousseau sécurisé du système** (Gestionnaire d'identification Windows, Trousseau macOS ou Secret Service). Application web : il est chiffré (AES-GCM) avec une clé que le navigateur crée et ne peut pas exporter. Décocher la case l'efface aussitôt.
- En ligne de commande, il est demandé au clavier, ou lu dans la variable d'environnement `SUSO_PASSWORD` (`KOBO_PASSWORD` pour KoboToolbox).
- La **clé d'API KoboToolbox** n'est jamais gardée : saisissez-la à chaque fois, ou donnez-la en ligne de commande dans `KOBO_TOKEN`. Le mot de passe KoboToolbox suit la même règle que celui du Designer (2 jours).
- Vers KoboToolbox, l'extension n'envoie **pas** les cookies du navigateur : une session KoboToolbox ouverte dans un autre onglet n'est pas utilisée, seule la clé d'API ou l'identifiant saisi vous identifie.

## Application web et extension

- **Python dans le navigateur vérifié** : Pyodide et les roues (openpyxl, pdfminer.six, pdfplumber) sont servis par le site de l'application lui-même, jamais par un CDN au moment de l'usage. Chaque fichier est comparé à son empreinte SHA-256 au déploiement, par le serveur `excel2suso-web` et par le navigateur (fichier `integrite.json`) ; un fichier altéré est refusé.
- **Politique de sécurité du contenu (CSP)** : l'application n'exécute que ses propres scripts, ne joint que sa propre adresse (et le compteur de statistiques, s'il est configuré), et n'autorise que le script de l'aperçu interactif, en français et en anglais, désigné par son empreinte.
- **Extension** : elle ne joint que les adresses que vous autorisez une à une. Une application locale (`excel2suso-web` sur `localhost`) doit être **appairée** une fois : la fenêtre « Appairer une application locale » indique son adresse et son port ; une autre page locale ne peut pas utiliser l'extension. Le bouton de l'extension liste les applications appairées et permet de les retirer.
- **Fichiers publiés** : chaque version est accompagnée de `SHA256SUMS-windows.txt`, `SHA256SUMS-python.txt` et `SHA256SUMS-extension.txt`. Vérifiez par exemple sous Windows : `Get-FileHash excel2suso-windows.zip` ; la valeur doit être celle du fichier d'empreintes.
- **Signaler une faille** : voir [SECURITY.md](https://github.com/pinger1234/excel2suso/blob/main/SECURITY.md) (signalement privé, sans détail dans une issue publique).

## Données conservées sur le poste

| Fichier | Contenu |
|---|---|
| `.excel2suso.json` (dossier personnel) | Adresse du Designer, de Headquarters et de KoboToolbox, identifiant, fichiers récents, dernier questionnaire, thème, choix pour les statistiques ; jamais de mot de passe |
| `.excel2suso/langues/` (dossier personnel) | Modules de traduction installés |
| Vos classeurs et le dossier `images/` | Aux emplacements que vous choisissez |

## Données des enquêtes

excel2suso sert à concevoir des questionnaires. Il ne collecte ni ne traite les réponses des enquêtes, recueillies par Survey Solutions sur les tablettes des enquêteurs.

Voir aussi la [politique de confidentialité](../confidentialite.html).
