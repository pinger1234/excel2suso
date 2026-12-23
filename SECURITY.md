# Sécurité d'excel2suso

## Versions suivies

Seule la **dernière version** publiée (application de bureau, paquet Python, application web, extension du navigateur) reçoit des correctifs de sécurité. Mettez à jour avant de signaler un problème.

## Signaler une vulnérabilité

**Ne publiez pas le détail d'une vulnérabilité dans une issue publique.**

Utilisez le signalement privé de GitHub : onglet **Security** du dépôt → **Report a vulnerability**. Indiquez :

- la version et le mode concernés (bureau, web, extension, ligne de commande, serveur `excel2suso-web`) ;
- les étapes pour reproduire, et ce qu'un attaquant peut obtenir ;
- si possible, un classeur ou une page de démonstration **sans données réelles**.

Vous recevez un accusé de réception sous 7 jours. Un correctif est publié dès que possible, et le signalement est rendu public une fois les utilisateurs protégés, avec votre accord pour vous citer.

## Ce qui est dans le périmètre

- Fuite d'identifiants (Designer, Headquarters, KoboToolbox) ou du contenu d'un questionnaire vers un tiers.
- Extension du navigateur : requête vers une adresse non autorisée, page non appairée qui la fait parler, cookies de session exposés.
- Serveur `excel2suso-web` : accès depuis une autre machine ou un autre site, lecture de fichiers hors de son dossier.
- Application web : exécution de code par un classeur, un PDF ou une page d'aperçu ; contournement de la politique de sécurité (CSP) ; fichier de Pyodide ou roue chargé sans vérification de son empreinte.
- Exécutable Windows ou paquet modifié (comparez avec les empreintes `SHA256SUMS-*.txt` jointes à chaque version).

Hors périmètre : les failles du Designer, de Headquarters ou de KoboToolbox eux-mêmes (signalez-les à leurs éditeurs), et les attaques qui supposent un ordinateur déjà compromis.

## Mesures en place

- Mot de passe jamais écrit en clair ; gardé chiffré 2 jours au plus après sa dernière utilisation si l'utilisateur le demande.
- Pyodide et les roues Python de l'application web servis depuis le site lui-même et vérifiés par leur empreinte SHA-256 (`excel2suso/web/static/integrite.json`).
- Politique de sécurité du contenu (CSP) sur l'application web et sur les pages d'aperçu.
- Extension : adresses autorisées une à une par l'utilisateur, applications locales appairées une à une, cookies `httpOnly` jamais rendus à la page.
- Dépendances surveillées par Dependabot et `pip-audit` (chaque semaine) ; tests d'intrusion de l'extension et du serveur à chaque envoi.
