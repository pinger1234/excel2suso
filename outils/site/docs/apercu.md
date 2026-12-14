---
titre: Aperçu interactif
resume: Testez le questionnaire comme sur la tablette, sans l'envoyer au Designer : conditions, validations, substitutions, rosters et variables réagissent à chaque réponse.
---

L'aperçu joue le rôle du Testeur web du Designer, mais directement depuis le classeur. Il s'ouvre dans le navigateur, sans connexion et sans compte : rien n'est envoyé.

## Ouvrir l'aperçu

| Où | Comment |
| --- | --- |
| Application de bureau | Bouton **▶ Aperçu** de l'en-tête, ou **F5** |
| Application web | Bouton **▶ Aperçu** de l'en-tête : l'aperçu s'ouvre dans un nouvel onglet |
| Ligne de commande | `excel2suso questionnaire.xlsx --apercu` écrit `questionnaire_apercu.html` à côté du classeur |

L'aperçu part d'un questionnaire valide : s'il reste des problèmes, la pastille d'état les montre d'abord. Après une modification du classeur, ouvrez de nouveau l'aperçu.

La page produite est **autonome** : un seul fichier HTML, avec les images du questionnaire. Vous pouvez l'envoyer à un collègue ou à l'équipe de terrain pour une relecture : il suffit de l'ouvrir dans un navigateur.

## Ce que fait l'aperçu

- **Navigation du Testeur** : les sections sont à gauche, avec une pastille d'état (verte terminée, bleue commencée, rouge avec erreurs, vide non commencée). Comme dans le Testeur du Designer, chaque sous-section et chaque ligne de roster s'ouvre sur sa propre page, depuis un **bouton de groupe** qui affiche son état. Le fil d'Ariane, **↑ Retour** et **Ligne suivante** permettent de circuler, et la barre de gauche déplie le chemin en cours. Une section désactivée est grisée, ou masquée si elle est « masquée si désactivée ».
- **Tous les types de questions** : texte (avec masque), nombres (décimales, séparateur des milliers, valeurs spéciales), choix unique et multiple (ordre de sélection, maximum, liste déroulante avec recherche), oui/non, liste, date et horodatage, GPS, géographie, code-barres, photo, signature et audio.
- **Points GPS pris sur l'appareil**, comme sur la tablette : pas de saisie à la main. **Enregistrer la position de l'appareil** demande la position au navigateur, qui demande votre autorisation la première fois. La latitude, la longitude, la précision, l'altitude et l'heure sont enregistrées, et **Voir sur la carte** ouvre le point dans OpenStreetMap. Si l'accès est refusé ou la position indisponible, un message indique comment autoriser la localisation.
- **Conditions et validations**, avec les messages d'erreur et d'avertissement de la tablette. Les macros `$nom` sont remplacées par leur contenu.
- **Substitutions** `%variable%` et `%rostertitle%` dans les textes, instructions et messages, écrites comme sur la tablette : dates `AAAA-MM-JJ`, nombres sans séparateur, valeur spéciale par son libellé, `oui|non` pour une question oui/non, `True`/`False` pour une variable booléenne, `[...]` quand la valeur manque.
- **Fonctions de Survey Solutions**, avec les mêmes résultats que sur la tablette, cas limites compris : `IsAnswered`, `InRange`, `InList`, `IsNoneOf`, `ContainsAny`, `ContainsAll`, `ContainsOnly`, `ContainsAnyOtherThan`, `CountValue`, `CountValues`, `FullYearsBetween` et `FullYearsSince` (−9999 si une date manque, −9998 si elles sont inversées), `DaysBetweenDates`, `DaysInMonth`, `CenturyMonthCode`, `YearOfCmc`, `MonthOfCmc`, `IsDate`, `IsMilitaryTime`, `BracketIndexLeft`, `BracketIndexRight`, `Bmi`, `SelectKish1949`, `SelectKishIlo`, `GpsDistance`, `InRectangle`, `IsValidEmail`, `IsNumber`, `IsAlphaLatin`, `ConsistsOf`, `IsLike`, `Left`, `Right`, `IsSectionAnswered`, `EnabledQuestionsCount`, ainsi que `.Yes`, `.No`, `.Missing` et `[code]` d'une question oui/non et `.Value`, `.Text` d'une liste.
- **Erreurs d'exécution traitées comme sur la tablette** (par exemple `.Value` sur une question sans réponse) : la condition devient fausse, la validation échoue, l'option filtrée disparaît et la variable reste vide.
- **Rosters** : par nombre, choix multiple, oui/non, liste ou liste fixe, imbriqués ou non, avec leurs quatre affichages (sous-section, plat, tableau, matrice).
- **Variables calculées**, recalculées à chaque réponse. Le menu **Affichage** les montre dans le questionnaire.
- **Cascades, filtres** (`@optioncode`), **questions liées** à un roster, à une question d'un roster ou à une liste (`@current`), et **tables de correspondance**.
- **Réponses devenues impossibles retirées**, comme sur la tablette : une commune qui ne correspond plus à la région, les lignes d'un roster dont la taille diminue, un choix exclu par un filtre.
- **Traductions** : la liste des langues, en haut à droite, passe le questionnaire dans une autre langue.
- **Terminer** : compteurs (questions répondues, sans réponse, erreurs, points bloquants), puis la liste des questions critiques sans réponse, des règles critiques non respectées, des erreurs, des avertissements et des questions sans réponse. Un clic mène à la question. Une note pour le superviseur et le bouton **Terminer l'entretien** complètent la page, qui refuse la fin s'il reste un point bloquant.
- **Mise en forme HTML** des textes, réduite aux balises que conserve le Designer (`<b>`, `<i>`, `<u>`, `<font color>`, `<big>`, `<small>`, `<br>`…).

Les questions du superviseur et les questions cachées n'apparaissent pas, comme pour l'enquêteur ; le menu **Affichage** permet de les montrer. Les réponses et la page ouverte restent dans le navigateur d'une ouverture à l'autre ; **Recommencer** efface les réponses.

## Limites

L'aperçu évalue lui-même les expressions C#, sans le compilateur du Designer. Il couvre les fonctions courantes de Survey Solutions et de C#. Une expression qu'il ne sait pas lire est signalée par **⚠ Aperçu** sous l'élément, et la liste complète figure dans **Terminer**.

- Ce n'est pas une compilation : un questionnaire peut s'afficher correctement dans l'aperçu et être refusé par le Designer. Envoyez-le en brouillon et compilez-le avant le terrain.
- Sur un ordinateur sans GPS, la position vient du réseau (Wi-Fi) : elle n'est précise qu'à quelques dizaines de mètres, et les contrôles de précision ou de distance peuvent afficher des avertissements.
- La géographie se saisit en mesures (surface, longueur, nombre de points), sans carte.
- La photo, la signature et l'audio sont simulés : rien n'est enregistré ailleurs que dans le navigateur.
- Les questions en lecture seule et le préchargement ne sont pas reproduits : toutes les questions se remplissent à la main.
