---
titre: Structure du classeur
resume: Un questionnaire excel2suso est un classeur .xlsx de quelques feuilles. Seule la feuille questions est obligatoire ; les autres s'ajoutent selon les besoins.
---

## Les feuilles

| Feuille | Contenu | Obligatoire |
|---|---|---|
| `questions` | Structure et questions, une ligne par élément | Oui |
| `categories` | Listes de réponses réutilisables, avec parent et image facultatifs | Non |
| `macros` | Fragments d'expression réutilisables (`$nom`) | Non |
| `regles_critiques` | Règles vérifiées sur l'ensemble de l'entretien | Non |
| `images` | Images, sons, vidéos et PDF joints au questionnaire | Non |
| `table_<nom>` | Une feuille par table de correspondance | Non |
| `traductions` | Textes traduits, une colonne par langue | Non |
| `parametres` | Réglages et métadonnées du questionnaire | Non |
| `aide` | Rappel des colonnes, logo et version du modèle ; ignorée à la lecture | Non |

## Règles générales

- La **première ligne** de chaque feuille contient les en-têtes. Leur ordre n'a pas d'importance ; la casse et les accents sont ignorés.
- Les **lignes vides** sont ignorées.
- Les **listes** (modalités, valeurs spéciales, validations) s'écrivent séparées par `;`, ou une par ligne dans la cellule — ce qui autorise un `;` dans un libellé.
- Les **noms de variables** commencent par une lettre, ne contiennent que des lettres, chiffres et `_`, font au plus 32 caractères et sont uniques dans le questionnaire.

## Obtenir le modèle

| Depuis | Comment |
|---|---|
| L'application | Carte **Télécharger le modèle Excel** de l'accueil, ou menu **⋯** ; avec l'exemple ou vierge |
| La ligne de commande | `excel2suso mon_fichier.xlsx --modele` (ajoutez `--vierge` pour un modèle vide) |

Le modèle avec l'exemple crée aussi, à côté du classeur, le dossier `images/` utilisé par l'exemple. Il contient des listes déroulantes pour les colonnes à valeurs fixes (`type`, `portee`, `affichage`, `combobox`, `type_variable`, `exporter`, cases oui/non).

## Éditer le classeur

Trois façons de travailler, librement combinables :

- **Dans l'éditeur d'excel2suso**, qui affiche les seuls champs utiles et vérifie en continu.
- **Dans Excel, LibreOffice ou Google Sheets** (en téléchargeant ensuite le fichier au format `.xlsx`).
- **Les deux à la fois** : menu **⋯ → Ouvrir dans Excel**. Quand vous revenez dans excel2suso, le fichier est rechargé automatiquement ; en cas de modifications des deux côtés, excel2suso vous demande quelle version garder.

## Pages de référence

<div class="cartes-doc">
<a href="questions.html"><b>Feuille questions</b><span>Types de lignes et colonnes.</span></a>
<a href="choix-et-listes.html"><b>Réponses et listes</b><span>Modalités, catégories, cascades, liaisons.</span></a>
<a href="rosters.html"><b>Rosters</b><span>Taille, affichage, titre des lignes.</span></a>
<a href="expressions.html"><b>Expressions</b><span>Conditions, validations, macros, règles critiques.</span></a>
<a href="medias-et-tables.html"><b>Images et tables</b><span>Fichiers joints et tables de correspondance.</span></a>
<a href="parametres.html"><b>Réglages et métadonnées</b><span>Feuille parametres.</span></a>
</div>
