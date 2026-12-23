---
titre: Rosters
resume: A roster repeats a group of questions for each member, plot, visit or any other item of a list.
---

## Open and close a roster

A roster opens with a `roster` row and closes with a `fin` row. Every row between the two is repeated. Rosters can be nested: each `fin` closes the last open group.

## Roster size

| Source | Column | Rows created |
|---|---|---|
| `entier` question placed above | `taille_roster` | As many as the value entered |
| `choix_multiple` or `oui_non` question | `taille_roster` | One per ticked answer |
| `liste` question | `taille_roster` | One per item entered |
| Fixed list | `liste_fixe` | One per item: `1=Breakfast; 2=Lunch; 3=Dinner` |

## Display

| `affichage` | Presentation |
|---|---|
| `sous_section` | Each row is a subgroup (default) |
| `plat` | The questions of every row are shown one after another |
| `tableau` | One table row per item |
| `matrice` | Matrix of choice questions |

## Row titles

For a roster sized by an integer, `titre_roster` names a question of the roster whose answer is the title of each row — for example `nom_membre`. The following questions can then use it as a substitution: `Age of %nom_membre%`.

## Example

| type | variable | texte | taille_roster | titre_roster |
|---|---|---|---|---|
| entier | taille_menage | How many people live in this household? | | |
| roster | membres | Household members | taille_menage | nom_membre |
| texte | nom_membre | Member's first name | | |
| entier | age | Age of %nom_membre% | | |
| fin | | | | |
