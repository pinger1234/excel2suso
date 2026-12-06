---
titre: Rosters
resume: Un roster répète un groupe de questions pour chaque membre, parcelle, visite ou tout autre élément d'une liste.
---

## Ouvrir et fermer un roster

Un roster s'ouvre par une ligne `roster` et se ferme par une ligne `fin`. Toutes les lignes situées entre les deux sont répétées. Les rosters peuvent être imbriqués : chaque `fin` ferme le dernier groupe ouvert.

## Taille du roster

| Source | Colonne | Lignes créées |
|---|---|---|
| Question `entier` placée plus haut | `taille_roster` | Autant que la valeur saisie |
| Question `choix_multiple` ou `oui_non` | `taille_roster` | Une par réponse cochée |
| Question `liste` | `taille_roster` | Une par élément saisi |
| Liste fixe | `liste_fixe` | Une par élément : `1=Petit déjeuner; 2=Déjeuner; 3=Dîner` |

## Affichage

| `affichage` | Présentation |
|---|---|
| `sous_section` | Chaque ligne est un sous-groupe (défaut) |
| `plat` | Les questions de toutes les lignes s'affichent à la suite |
| `tableau` | Une ligne de tableau par élément |
| `matrice` | Matrice de questions à choix |

## Titre des lignes

Pour un roster dimensionné par un entier, `titre_roster` désigne une question du roster dont la réponse sert de titre à chaque ligne — par exemple `nom_membre`. Les questions suivantes peuvent alors l'utiliser comme substitution : `Âge de %nom_membre%`.

## Exemple

| type | variable | texte | taille_roster | titre_roster |
|---|---|---|---|---|
| entier | taille_menage | Combien de personnes vivent dans ce ménage ? | | |
| roster | membres | Membres du ménage | taille_menage | nom_membre |
| texte | nom_membre | Prénom du membre | | |
| entier | age | Âge de %nom_membre% | | |
| fin | | | | |
