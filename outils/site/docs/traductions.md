---
titre: Traduire le questionnaire
resume: Les traductions se rangent dans une feuille dédiée, une colonne par langue. excel2suso la prépare, la vérifie et l'envoie dans le modèle de traduction du Designer.
---

## La feuille traductions

| variable | element | original | English | Español |
|---|---|---|---|---|
| | titre | | Household survey | Encuesta de hogares |
| sec_composition_du_menage | texte | Composition du ménage | Household composition | Composición del hogar |
| taille_menage | texte | Combien de personnes… | How many people… | ¿Cuántas personas…? |
| taille_menage | validation | Entre 1 et 30 personnes | Between 1 and 30 people | Entre 1 y 30 personas |
| sexe | modalite:1 | Masculin | Male | Masculino |
| professions | modalite:1 | Agriculteur | Farmer | Agricultor |
| chef_present | message | Le ménage doit… | The household must… | El hogar debe… |

- **Une colonne par langue.** Le nom de la colonne devient le nom de la traduction dans le Designer, tel que le verront les enquêteurs.
- **`variable`** : une variable du questionnaire, le nom d'une liste de catégories, le nom d'une règle critique, ou rien pour le titre.
- **`original`** est informatif ; une **cellule vide** affiche le texte d'origine.

### Valeurs de la colonne element

| element | Texte traduit |
|---|---|
| `texte` | Libellé de la question, titre du groupe ou texte statique |
| `instruction` | Instruction pour l'enquêteur |
| `validation`, `validation:2` | Message de la 1re, 2e… validation |
| `modalite:<valeur>` | Modalité, y compris issue d'une liste de catégories ou d'une cascade ; `modalite:11$1` si une même valeur existe sous deux parents |
| `liste_fixe:<valeur>` | Élément d'une liste fixe de roster |
| `valeur_speciale:<valeur>` | Valeur spéciale d'une question numérique |
| `message` | Message d'une règle critique |
| `titre` | Titre du questionnaire |

## Préremplir

Sur la page **Traductions**, **✨ Préremplir** ajoute une ligne pour chaque texte traduisible du questionnaire — questions, instructions, validations, modalités, catégories, listes fixes, valeurs spéciales, titres des groupes, textes statiques et messages des règles critiques — avec son texte original. Les lignes existantes sont conservées.

::capture traductions.png | La page Traductions : une ligne par texte, une colonne par langue.

### Titres des sections et sous-sections

Une traduction se rattache à la variable de l'élément. Les sections, sous-sections et textes statiques sans variable en reçoivent une au préremplissage, tirée de leur titre (`sec_composition_du_menage`, `ss_caracteristiques_du_logement`, `txt_…`). Leur titre apparaît ensuite dans la feuille comme celui des questions. Les imports depuis le Designer et Headquarters appliquent la même règle.

## Gérer les langues

Le **gestionnaire de langues** (**⚙ Langues…** sur la page Traductions, ou **⋯ → Gestionnaire de langues…**) réunit :

- la **langue d'origine** du questionnaire (paramètre `langue_par_defaut`) ;
- pour chaque langue, son code, le nombre de lignes traduites et l'état de la traduction automatique ;
- les actions **Ajouter**, **Renommer** (la colonne et ses traductions suivent), **Retirer** et **Traduire** ;
- les modules de traduction hors ligne installés (onglet *Modules*).

::capture langues_questionnaire.png | Le gestionnaire de langues : langues du questionnaire et avancement. | etroite

## Envoi des traductions

Les traductions sont envoyées en dernier, dans le modèle de traduction téléchargé auprès du Designer, ce qui couvre aussi les feuilles de catégories. Une traduction qui vise un élément inexistant est signalée avant l'envoi.
