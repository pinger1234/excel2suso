---
titre: Réponses et listes
resume: Questions à choix, listes de catégories réutilisables, listes déroulantes, cascades et questions liées.
---

## Modalités dans la ligne

Pour une liste courte, écrivez les modalités dans la colonne `modalites` : `1=Oui; 2=Non`. Les valeurs sont des entiers ; les libellés ne doivent pas être répétés dans une même liste. Pour un libellé qui contient un `;`, écrivez une modalité par ligne dans la cellule.

## Feuille categories

Une liste longue, ou utilisée par plusieurs questions, se déclare une fois dans la feuille `categories`, puis s'appelle par son nom dans la colonne `categories` de la question.

| categorie | valeur | libelle | parent | image |
|---|---|---|---|---|
| professions | 1 | Agriculteur | | |
| professions | 2 | Éleveur | | |
| communes | 11 | Commune A | 1 | |
| toits | 1 | Tôle | | toit_tole |

- La colonne `parent` est remplie pour toutes les lignes d'une liste en cascade, ou pour aucune.
- La colonne `image` (facultative) illustre la réponse avec une image de la feuille `images`.
- Dans l'application, coller deux colonnes « valeur, libellé » depuis Excel crée les lignes ; le nom de la liste est demandé.

## Listes déroulantes

`combobox` = `oui` affiche une liste déroulante avec recherche, adaptée aux longues listes. Pour un choix unique, `afficher_en_liste` = `oui` déploie toute la liste, et un seuil (par exemple `20`) ne la déploie que tant que le nombre de réponses possibles reste sous ce seuil.

## Cascades

Une cascade restreint les réponses d'une question selon la réponse d'une question parente (par exemple la commune selon la région) :

1. Indiquez la variable de la question parente dans `cascade_de`.
2. Donnez à chaque modalité sa valeur parente : `11=Commune A|1; 12=Commune B|1; 21=Commune C|2`, ou utilisez la colonne `parent` de la feuille `categories`.

Pour une cascade écrite dans `modalites`, excel2suso crée lui-même une liste de catégories nommée `cat_<variable>`.

## Questions liées

Une question liée propose comme réponses les lignes d'un roster : `liee_a` reçoit la variable du roster, ou celle d'une question placée dans le roster (ses réponses servent alors de libellés). Une question liée n'a pas de modalités. Le filtre `@current.age >= 15` restreint les lignes proposées.

## Filtres

La colonne `filtre` restreint les réponses affichées :

| Cas | Exemple |
|---|---|
| Question non liée, selon le code | `@optioncode < 10` |
| Question non liée, selon d'autres réponses | `@optioncode != 3 \|\| age >= 18` |
| Question liée, selon la ligne du roster | `@current.age >= 15` |
