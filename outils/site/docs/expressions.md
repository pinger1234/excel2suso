---
titre: Expressions et logique
resume: Conditions d'activation, validations, variables calculées, filtres, macros et règles critiques s'écrivent dans la syntaxe C# du Designer. excel2suso les relit avant l'envoi et rattache les erreurs de compilation à leur ligne.
---

## Où s'écrivent les expressions

| Colonne ou feuille | Rôle | Exemple |
|---|---|---|
| `condition` | Active l'élément quand l'expression est vraie | `age >= 15` |
| `validation` | Signale une erreur quand l'expression est fausse | `self >= 0 && self <= 120` |
| `expression` (type `variable`) | Calcule une valeur | `membres.Count(x => x.age >= 18)` |
| `filtre` | Restreint les réponses proposées | `@optioncode < 10` |
| feuille `macros` | Fragment réutilisable | `age >= 18` |
| feuille `regles_critiques` | Bloque l'envoi de l'entretien | `nb_adultes >= 1` |

## Autocomplétion des noms

Pendant la saisie, excel2suso propose les noms qui existent déjà dans le questionnaire, dans l'application de bureau comme dans l'application web :

| Où | Ce qui est proposé | Déclencheur |
|---|---|---|
| Condition, validation, expression d'une variable calculée, filtre ; contenu d'une macro ; expression d'une règle critique | Questions, rosters, variables calculées et tables de correspondance | Dès la première lettre d'un nom |
| Les mêmes champs | Macros | Après `$` |
| Texte, instruction et message de validation d'une question ; message d'une règle critique | Questions et variables calculées, et `rostertitle` | Après `%` : la substitution est refermée d'office (`%nom_membre%`) |

Chaque nom est suivi de son type et du texte de sa question, ou du contenu de la macro. Les noms qui commencent par ce que vous avez tapé viennent en premier, puis ceux qui le contiennent (`mois` propose `age_mois`).

| Touche | Effet |
|---|---|
| ↑ / ↓ | Choisir un nom |
| Entrée ou Tab | Insérer le nom choisi (un clic l'insère aussi) |
| Échap | Fermer la liste |
| Ctrl+Espace | Ouvrir la liste à tout endroit ; dans un texte, insère la substitution complète `%nom%` |

La liste ne s'ouvre pas dans une chaîne `"…"`, après un point (`membres.Count`), après `@` (`@optioncode`) ni après un pourcentage (`50 %`). Sections, sous-sections et textes statiques ne sont pas proposés : une expression ne peut pas les citer.

::capture completion.png | La condition d'activation propose les noms qui commencent par « ag », avec leur type et le texte de la question.

## Validations et messages

Une question peut porter plusieurs validations : écrivez **une condition par ligne** dans la cellule `validation`, et le message correspondant à la même position dans `message_validation`. Un message préfixé par `avertissement:` produit un avertissement, que l'enquêteur peut ignorer, au lieu d'une erreur.

| validation | message_validation |
|---|---|
| `self >= 1`<br>`self <= 30` | Au moins une personne<br>avertissement: Plus de 30 personnes, à confirmer |

## Substitutions

Dans un texte, `%variable%` insère la réponse à une question ou la valeur d'une variable calculée : `Quel âge a %nom_membre% ?`. Les substitutions sont conservées telles quelles par la traduction automatique.

## Macros

| nom | contenu | description |
|---|---|---|
| adulte_age | age >= 18 | Membre de 18 ans ou plus |

Une macro s'utilise dans n'importe quelle expression sous la forme `$adulte_age`. Elle est remplacée par son contenu lors de la compilation.

## Règles critiques

| nom | message | expression |
|---|---|---|
| chef_present | Le ménage doit compter au moins un adulte | nb_adultes >= 1 |

Si l'expression est fausse, le message s'affiche et l'entretien ne peut pas être envoyé. Le nom est facultatif ; il sert de clé dans la feuille des traductions.

## Contrôles effectués par excel2suso

Avant l'envoi, chaque expression est relue :

- guillemets et parenthèses équilibrés ;
- noms de questions et de variables inconnus, avec suggestion du nom le plus proche (« vouliez-vous dire `age_chef` ? ») ;
- erreurs de majuscules dans un nom ;
- macro `$nom` inexistante ;
- question d'un roster utilisée en dehors de ce roster.

!!! note "Vérification complète"
    excel2suso n'est pas un compilateur C#. La compilation du Designer, lancée automatiquement après chaque envoi, reste la vérification de référence ; ses erreurs sont rattachées aux lignes du classeur.
