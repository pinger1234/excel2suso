---
titre: Vers KoboToolbox et ODK
resume: Exporter un questionnaire en XLSForm, l'envoyer et le déployer sur KoboToolbox, ou récupérer un formulaire de votre compte KoboToolbox, depuis l'application de bureau, l'application web ou la ligne de commande.
---

excel2suso passe d'un sens à l'autre entre Survey Solutions et KoboToolbox (ou ODK, SurveyCTO, Ona) :

| Action | Où | Résultat |
|---|---|---|
| **Exporter en XLSForm** | Menu **⋯**, ou page **Envoyer** → *Aussi :* | Un formulaire XLSForm (`.xlsx`), avec ses tables et images à côté. Dans l'application web, un `.zip` s'il y a des fichiers à joindre |
| **Envoyer vers KoboToolbox** | Menu **⋯**, ou page **Envoyer** → *Aussi :* | Le formulaire créé (ou remplacé) dans votre compte, fichiers joints compris, puis déployé |
| **Récupérer depuis KoboToolbox** | Accueil, ou menu **⋯** | Un formulaire de votre compte converti en questionnaire Survey Solutions |

Le questionnaire de départ peut être un classeur excel2suso, ou un questionnaire repris du Designer, de Headquarters ou d'un PDF : importez-le d'abord, puis exportez-le.

## Se connecter à KoboToolbox

| Champ | Valeur |
|---|---|
| **Serveur** | `https://kf.kobotoolbox.org` (serveur global), `https://eu.kobotoolbox.org` (serveur européen), ou l'adresse du serveur de votre organisation |
| **Clé d'API** | Dans KoboToolbox : icône du profil → **Paramètres du compte → Sécurité → Clé d'API → Afficher**. C'est la méthode conseillée |
| **ou identifiant et mot de passe** | Ceux de votre compte KoboToolbox : excel2suso demande alors la clé d'API au serveur. Avec la double authentification (2FA), utilisez la clé d'API |

Cliquez sur **Afficher mes formulaires** : la liste se filtre au fur et à mesure de la frappe (titre, identifiant, date ; accents et majuscules ignorés).

Le mot de passe est traité comme celui du Designer : si la case **Se souvenir du mot de passe** est cochée, il est gardé chiffré sur cet appareil, et oublié après 2 jours sans utilisation. La clé d'API n'est jamais gardée.

!!! note "Application web"
    Les requêtes vers KoboToolbox passent par l'extension excel2suso, comme pour le Designer. À la première connexion, l'extension vous demande d'autoriser l'adresse du serveur. Elle n'envoie pas vos cookies KoboToolbox : seule la clé d'API (ou l'identifiant) que vous saisissez sert à vous identifier.

## Envoyer et déployer

1. Vérifiez le questionnaire : l'envoi part d'un questionnaire sans erreur.
2. **Envoyer vers KoboToolbox…**, connectez-vous, puis choisissez :
   - **Nouveau formulaire**, avec son titre ;
   - ou **Remplacer le formulaire choisi** dans la liste : son contenu est remplacé, ses données collectées restent attachées au formulaire.
3. Laissez **Déployer le formulaire** coché pour qu'il soit prêt pour la collecte. Un formulaire déjà déployé est redéployé dans sa nouvelle version.

Si votre compte a déjà un formulaire de même titre, excel2suso propose de le **remplacer** plutôt que d'en créer un second.

Les tables de correspondance sont envoyées en fichiers CSV et les images en fichiers joints (médias du formulaire). Un fichier de même nom déjà joint est remplacé, pas doublé.

À la fin, la liste des remarques indique ce qui n'a pas d'équivalent exact (voir plus bas), et le bouton **Ouvrir dans KoboToolbox** mène à la page du formulaire.

## Correspondances

| Survey Solutions (excel2suso) | XLSForm |
|---|---|
| Section, sous-section | `begin_group` |
| Roster | `begin_repeat`, avec `repeat_count` : la question de taille, le nombre de choix cochés (`count-selected`), ou le nombre de titres fixes |
| Question « liste » | Répétition d'une question texte |
| Texte (masque) | `text` (contrainte `regex` équivalente au masque) |
| Entier, décimal | `integer`, `decimal` |
| Choix unique, choix multiples | `select_one`, `select_multiple` ; combobox → `autocomplete` |
| Oui / non | `select_multiple` des « oui » |
| Question liée | `select_one ${question}` |
| Date (horodatage) | `date` (`datetime`) |
| GPS, géographie | `geopoint`, `geoshape` / `geotrace` |
| Code-barres, photo (signature), audio | `barcode`, `image` (`signature`), `audio` |
| Texte statique (image) | `note` (`image`) |
| Variable calculée | `calculate` |
| Condition, validation et message | `relevant`, `constraint`, `constraint_message` |
| Question critique, instruction | `required`, `hint` |
| Cascade, filtre de choix | `choice_filter` |
| Traductions | `label::Langue (code)`, `hint::…`, `constraint_message::…` |

Les expressions C# sont traduites en XPath : `==`, `&&`, `||`, `!`, `? :`, `IsAnswered`, `Contains`, `Length`, `InRange`, `InList`, `ContainsAny` / `ContainsAll`, `Count`, `Sum`, `Any`, `All`, `Max`, `Min` sur un roster, `@rowcode`, `@optioncode`, `DateTime.Now`, `Math.*`, `Year` / `Month` / `Day`, `AddDays`… Les macros sont développées. Les substitutions `%x%` deviennent `${x}`.

## Ce qui change

ODK et KoboToolbox n'ont pas tout ce qu'a Survey Solutions. Chaque cas est signalé dans les remarques, la ligne du classeur en tête :

- **Avertissements** : ODK n'a que des contraintes bloquantes, l'avertissement n'est pas repris.
- **Valeurs spéciales** (−99 = Ne sait pas…) : ajoutez une question ou une liste.
- **Oui / non** : la réponse « non » explicite n'existe pas, seuls les « oui » sont cochés.
- **Questions du superviseur, cachées** : exportées comme des questions ordinaires.
- **Règles critiques** : à reprendre à la main.
- **Tables de correspondance** : écrites en CSV, lues dans ODK avec `pulldata('table', colonne, 'rowcode', code)`.
- **Titres fixes d'un roster** : la répétition a le même nombre de lignes, sans leurs titres.
- **Expressions sans équivalent XPath** : signalées, et gardées en C# dans la colonne `excel2suso_csharp`.

## Aller et retour sans perte

La colonne `excel2suso_csharp` du XLSForm garde l'expression C# d'origine de chaque condition, validation ou calcul, avec l'empreinte de sa traduction XPath. Quand ce formulaire revient dans excel2suso (conversion d'un XLSForm, ou récupération depuis KoboToolbox) :

- si l'expression XPath n'a pas été modifiée dans KoboToolbox, le C# d'origine est repris à l'identique ;
- si elle a été modifiée, c'est la nouvelle expression XPath qui est traduite.

KoboToolbox et ODK ignorent cette colonne.

## Récupérer depuis KoboToolbox

1. **Récupérer depuis KoboToolbox…** (accueil ou menu **⋯**), connectez-vous, puis **Afficher mes formulaires**.
2. Choisissez le formulaire, puis **Récupérer**.
3. Dans l'application de bureau, choisissez le dossier : le formulaire XLSForm, ses fichiers joints et le classeur converti y sont enregistrés. Dans l'application web, le questionnaire s'ouvre comme brouillon, ses images comprises.

La conversion est celle de [Formulaires ODK et KoboToolbox](odk-kobotoolbox.html), fichiers joints compris : tables lues par `pulldata()`, listes de `select_one_from_file` et images des notes. Le rapport d'import liste ce qui reste à compléter.

## Ligne de commande

| Option | Effet |
|---|---|
| `--xlsform FORMULAIRE.xlsx` | Vérifie le classeur puis l'exporte en XLSForm, tables et images à côté |
| `--vers-kobo` | Vérifie le classeur, l'envoie à KoboToolbox et le déploie (titre : `--titre`, sinon le nom du classeur) |
| `--kobo-formulaire UID` | Avec `--vers-kobo` : formulaire à remplacer |
| `--sans-deploiement` | Avec `--vers-kobo` : ne pas déployer |
| `--depuis-kobo UID` | Récupère le formulaire (identifiant ou lien) dans le classeur indiqué ; `--depuis-kobo liste` affiche vos formulaires |
| `--kobo URL` | Serveur (défaut : `https://kf.kobotoolbox.org`) |

La clé d'API se donne dans la variable d'environnement `KOBO_TOKEN`. Sans elle, utilisez `--login` : le mot de passe est lu dans `KOBO_PASSWORD`, sinon demandé.

```
set KOBO_TOKEN=votre_cle_d_api
excel2suso enquete.xlsx --vers-kobo --kobo https://eu.kobotoolbox.org --titre "Enquête ménages 2027"
excel2suso repris.xlsx --depuis-kobo liste
excel2suso repris.xlsx --depuis-kobo aBcDeFgHiJkLmNoPqRsTuV
```

Si votre compte a déjà un formulaire de même titre, `--vers-kobo` s'arrête et indique la commande pour le remplacer avec `--kobo-formulaire`.
