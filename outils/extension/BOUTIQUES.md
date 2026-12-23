# Publier l'extension dans les boutiques

Ce dossier contient tout ce qu'il faut pour publier l'extension excel2suso dans le **Chrome Web Store** (Chrome et Edge) et sur **addons.mozilla.org** (Firefox). La création des comptes et la soumission restent à faire par le propriétaire du projet.

| Fichier | Rôle |
|---|---|
| `empaqueter.py` | Construit `excel2suso-extension-chrome-<version>.zip` et `excel2suso-extension-firefox-<version>.zip`, avec un manifeste propre à chaque navigateur |
| `captures.py` | Prend les captures 1280×800 (français, anglais) et la vignette 440×280 |
| `captures/` | Les images à déposer dans les fiches |
| Ce document | Textes des fiches (français, anglais), justification des permissions, déclarations de confidentialité, notes pour les examinateurs |

Le workflow **Extension** (`.github/workflows/extension.yml`) construit les deux paquets, passe `web-ext lint` sur celui de Firefox et essaie celui de Chrome dans Chromium. Les paquets sont téléchargeables dans l'onglet *Actions*, et joints à chaque version publiée.

## Étapes

### Chrome Web Store (Chrome, Edge par le même paquet)

1. Créez un compte développeur : https://chrome.google.com/webstore/devconsole (frais d'inscription unique).
2. **Nouvel élément** → déposez `excel2suso-extension-chrome-<version>.zip`.
3. Onglet **Fiche du Store** : textes ci-dessous (français par défaut, ajoutez l'anglais), catégorie, icône (`extension/icone-128.png`), captures `captures/fr-*.png` et `captures/en-*.png`, petite vignette `captures/vignette-440x280.png`.
4. Onglet **Pratiques de confidentialité** : objectif unique, justification de chaque permission et données utilisées, ci-dessous.
5. Onglet **Distribution** : public, tous les pays.
6. **Envoyer pour examen.** L'examen peut prendre plusieurs jours, plus long pour une demande d'accès large (`https://*/*` facultatif).

Edge : l'extension Chrome s'installe telle quelle depuis le Chrome Web Store. Une fiche sur Microsoft Edge Add-ons (https://partner.microsoft.com/dashboard/microsoftedge) est possible avec le même zip et les mêmes textes.

### addons.mozilla.org (Firefox 153 ou plus récent)

1. Créez un compte : https://addons.mozilla.org/developers/.
2. **Soumettre un nouveau module** → *Sur ce site* → déposez `excel2suso-extension-firefox-<version>.zip`.
3. Question sur le code source : le paquet n'est ni minifié ni généré, aucun code source séparé n'est nécessaire.
4. Fiche : textes ci-dessous, catégorie, captures, adresses de support et de confidentialité.
5. Notes pour les examinateurs : ci-dessous.

### Après publication

- Remplacez le lien de téléchargement manuel de `site/extension.html` par les liens des fiches (le fichier source est `outils/site/pages/extension.html`).
- Les boutiques affichent le nombre d'utilisateurs ; la page **Chiffres d'utilisation** du site compte, elle, les téléchargements des fichiers publiés.

## Textes des fiches

### Nom

- fr : `excel2suso — Survey Solutions et KoboToolbox`
- en : `excel2suso — Survey Solutions and KoboToolbox`

### Résumé (132 caractères au plus)

- fr : Relie l'application web excel2suso au Designer, à Headquarters et à KoboToolbox : envoi, lecture et publication de questionnaires.
- en : Connects the excel2suso web app to Survey Solutions Designer, Headquarters and KoboToolbox to send, read and publish questionnaires.

### Description (français)

```
excel2suso est une application web gratuite qui transforme un classeur Excel en questionnaire Survey Solutions, et inversement.

Cette extension lui permet de joindre vos serveurs directement depuis le navigateur :
• envoyer un questionnaire au Designer de Survey Solutions, le mettre à jour sans doublon, le compiler ;
• importer un questionnaire du Designer, ou le récupérer depuis votre serveur Headquarters ;
• publier un formulaire sur KoboToolbox (XLSForm), le déployer, ou en récupérer un.

Pourquoi une extension ? Le Designer, Headquarters et KoboToolbox refusent les requêtes venues d'un autre site (CORS). L'extension transmet celles de l'application excel2suso, et seulement celles-là.

Sécurité et confidentialité :
• aucun serveur n'est autorisé d'office : chaque adresse vous est soumise une première fois, et se retire en un clic depuis le bouton de l'extension ;
• seules les pages de l'application excel2suso peuvent utiliser l'extension ; une application locale (excel2suso-web) doit être appairée une fois ;
• l'extension n'enregistre ni identifiant, ni mot de passe, ni questionnaire ; elle n'envoie rien à son auteur ;
• vers KoboToolbox, elle n'envoie pas les cookies du navigateur : seule la clé d'API ou l'identifiant que vous saisissez vous identifie ;
• code public, vérifié par des tests d'intrusion automatiques.

Outil indépendant, non affilié à la Banque mondiale ni à KoboToolbox. Survey Solutions est un produit de la Banque mondiale.

Application : https://pinger1234.github.io/excel2suso/app/
Documentation : https://pinger1234.github.io/excel2suso/docs/
```

### Description (anglais)

```
excel2suso is a free web app that turns an Excel workbook into a Survey Solutions questionnaire, and back.

This extension lets it reach your servers directly from the browser:
• send a questionnaire to Survey Solutions Designer, update it without duplicates, compile it;
• import a questionnaire from Designer, or retrieve it from your Headquarters server;
• publish a form to KoboToolbox (XLSForm), deploy it, or retrieve one.

Why an extension? Designer, Headquarters and KoboToolbox refuse requests coming from another site (CORS). The extension relays the excel2suso app's requests, and only those.

Security and privacy:
• no server is allowed by default: each address is shown to you once for approval, and can be removed in one click from the extension button;
• only the excel2suso app pages can use the extension; a local app (excel2suso-web) must be paired once;
• the extension stores no username, password or questionnaire, and sends nothing to its author;
• towards KoboToolbox it does not send browser cookies: only the API key or username you enter identifies you;
• public code, checked by automatic intrusion tests.

Independent tool, not affiliated with the World Bank or KoboToolbox. Survey Solutions is a World Bank product.

App: https://pinger1234.github.io/excel2suso/app/
Documentation: https://pinger1234.github.io/excel2suso/docs/
```

### Catégorie

- Chrome Web Store : *Productivité* → *Outils*.
- addons.mozilla.org : *Autres*.

### Adresses

| Champ | Adresse |
|---|---|
| Site | https://pinger1234.github.io/excel2suso/extension.html |
| Assistance | https://pinger1234.github.io/excel2suso/assistance.html |
| Confidentialité | https://pinger1234.github.io/excel2suso/confidentialite.html |

## Confidentialité et permissions (Chrome : onglet « Pratiques de confidentialité »)

### Objectif unique

- fr : Permettre à l'application web excel2suso d'envoyer et de lire des questionnaires sur les serveurs Survey Solutions (Designer, Headquarters) et KoboToolbox que l'utilisateur autorise, ces serveurs refusant les requêtes d'un autre site (CORS).
- en : Let the excel2suso web app send and read questionnaires on the Survey Solutions (Designer, Headquarters) and KoboToolbox servers the user allows, since these servers refuse cross-site requests (CORS).

### Justification des permissions

| Permission | Justification (fr) | Justification (en) |
|---|---|---|
| `storage` | Garder la liste des applications locales (excel2suso-web) que l'utilisateur a appairées, avec leur jeton. Rien d'autre n'est stocké. | Keep the list of local apps (excel2suso-web) the user has paired, with their token. Nothing else is stored. |
| `cookies` | Lire, pour les seuls serveurs autorisés, le jeton anti-falsification du Designer (cookie lisible par un script) et le rendre à l'application. Les cookies de session (`httpOnly`) ne sont jamais transmis à la page. | Read, for allowed servers only, the Designer's anti-forgery token (a script-readable cookie) and return it to the app. Session cookies (`httpOnly`) are never passed to the page. |
| `webRequest` | Observer la destination des redirections des requêtes de l'extension elle-même (connexion au Designer). Aucune requête de navigation n'est lue ni modifiée. | Observe where the extension's own requests are redirected (Designer sign-in). No browsing request is read or changed. |
| Hôtes `http://localhost/*`, `http://127.0.0.1/*` | Joindre le serveur excel2suso-web que l'utilisateur lance sur son poste, une fois appairé. | Reach the excel2suso-web server the user runs on their computer, once paired. |
| Hôtes facultatifs `https://*/*` | L'adresse du Designer, de Headquarters ou de KoboToolbox est propre à chaque organisation : chaque serveur n'est demandé qu'au moment de s'y connecter, dans une fenêtre qui affiche son adresse, et peut être retiré à tout moment. | Designer, Headquarters and KoboToolbox addresses differ for each organisation: each server is requested only when connecting to it, in a window showing its address, and can be removed at any time. |
| Script de contenu sur `pinger1234.github.io/excel2suso/*` et `localhost` | Relayer les messages entre la page de l'application excel2suso et l'arrière-plan de l'extension, pour cette page seulement. | Relay messages between the excel2suso app page and the extension background, for that page only. |

### Code distant

Non : tout le code exécuté est dans le paquet.

### Données utilisées

| Type (Chrome) | Utilisé | Pourquoi |
|---|---|---|
| Informations d'authentification | Oui | L'identifiant, le mot de passe ou la clé d'API que l'utilisateur saisit dans l'application sont transmis au serveur qu'il a choisi, le temps de la requête. Jamais stockés. |
| Contenu de site Web | Oui | Le contenu des questionnaires que l'utilisateur envoie ou lit, transmis entre l'application et son serveur. Jamais stocké. |
| Autres types (identité, santé, finances, communications, localisation, historique, activité) | Non | — |

Attestations : les données ne sont ni vendues, ni utilisées ou transférées à d'autres fins que l'objectif unique, ni utilisées pour évaluer une solvabilité.

### Firefox : `data_collection_permissions`

Le manifeste Firefox déclare `"required": ["authenticationInfo"]` : les identifiants saisis dans l'application sont transmis au serveur choisi par l'utilisateur, qui est la raison d'être de l'extension. Aucune autre donnée n'est transmise.

## Notes pour les examinateurs

```
How to test (no account needed for the first two steps):
1. Install the extension, then open https://pinger1234.github.io/excel2suso/app/ in the same browser.
   Go to the "Envoyer" page: a green banner shows "Extension excel2suso <version>".
2. Click the extension button: the popup lists allowed servers (none at first) and paired local apps.
3. With a free Survey Solutions Designer account (https://designer.mysurvey.solutions):
   on the "Envoyer" page, enter https://designer.mysurvey.solutions, your login and password,
   click "Tester la connexion". The extension opens a window asking to allow that address; accept it.
   The app then connects through the extension. "Envoyer vers le Designer" creates a questionnaire
   from the built-in example (home page → "Partir de l'exemple").
4. The popup now lists designer.mysurvey.solutions with a "Remove" button.

The code is not minified or generated; there is no build step. Data handling: credentials typed in the
app are relayed to the server the user chose and never stored; the extension contacts no other server
and sends nothing to the developer.
```
