---
titre: Formulaires ODK et KoboToolbox
resume: excel2suso convertit un formulaire XLSForm (ODK, KoboToolbox, SurveyCTO, Ona…) en questionnaire Survey Solutions, avec ses groupes, répétitions, listes, conditions, contrôles et langues.
---

## Lancer la conversion

Un formulaire ODK ou KoboToolbox est un classeur **XLSForm**, avec les feuilles `survey`, `choices` et `settings`. Dans KoboToolbox, téléchargez-le depuis la page du formulaire : **⋯ → Télécharger → XLS**.

- **Application de bureau et application web** : carte **Convertir un formulaire ODK / KoboToolbox** de l'accueil, ou menu **⋯**. Vous pouvez aussi ouvrir le formulaire (Ctrl+O) ou le glisser sur la fenêtre : excel2suso reconnaît un XLSForm et le convertit.
- **Directement depuis votre compte KoboToolbox** : carte **Récupérer depuis KoboToolbox** de l'accueil. Le formulaire est téléchargé avec ses fichiers joints ; voir [Vers KoboToolbox et ODK](kobotoolbox.html), qui décrit aussi l'export dans l'autre sens.
- **Ligne de commande** : `excel2suso questionnaire.xlsx --depuis-odk formulaire.xlsx`, ou `--depuis-kobo` pour un formulaire de votre compte.

La conversion se fait sur votre poste, et dans le navigateur pour l'application web : le formulaire n'est envoyé nulle part. Le résultat est un classeur excel2suso ordinaire, non encore enregistré. Il est vérifié aussitôt : enregistrez-le (Ctrl+S), corrigez les points signalés, puis envoyez-le au Designer. Le titre et la variable du questionnaire sont repris de la feuille `settings` (`form_title`, `form_id`).

!!! note "Format .xls"
    Un formulaire au format Excel 97 (`.xls`) doit d'abord être enregistré au format `.xlsx` depuis Excel.

## Correspondance des types

| XLSForm | Survey Solutions (excel2suso) |
|---|---|
| `begin_group` au premier niveau | Section |
| `begin_group` imbriqué | Sous-section |
| `begin_repeat` | Roster |
| `text` | Texte |
| `integer`, `decimal` | Nombre entier, nombre décimal |
| `range` | Nombre, avec une validation sur les bornes `start` et `end` |
| `select_one`, `select_multiple` | Choix unique, choix multiples |
| `select_one ${question}` | Question liée (aux lignes d'un roster ou aux éléments d'une liste) |
| `select_one_from_file liste.csv` | Choix unique, avec les codes et libellés du fichier CSV (colonnes `name` et `label`) |
| `rank` | Choix multiples ordonnés |
| `date`, `datetime` | Date |
| `time` | Texte au masque `##:##` |
| `geopoint` | GPS |
| `geotrace`, `geoshape` | Géographie (ligne, polygone) |
| `image` | Photo ; avec l'apparence `signature`, signature |
| `audio`, `barcode` | Audio, code-barres |
| `note` | Texte statique |
| `calculate` | Variable calculée, avec un type déduit de l'expression |
| `acknowledge` | Choix unique « OK / Pas encore » |
| `percentage` | Nombre entier, avec une validation entre 0 et 100 |
| `hidden` | Variable constante, égale à la valeur de la colonne `default` |

Les métadonnées (`start`, `end`, `today`, `deviceid`, `username`…) ne sont pas reprises : Survey Solutions enregistre de lui-même les dates, l'enquêteur et l'appareil. Les types sans équivalent dans Survey Solutions (`video`, `file`, `background-audio`, `xml-external`) sont signalés dans le rapport.

## Types propres à KoboToolbox

Le Formbuilder de KoboToolbox ajoute trois types qui n'existent pas dans l'XLSForm standard. On les retrouve dans le formulaire téléchargé depuis KoboToolbox (page **Formulaire**, menu ••• → **Télécharger XLS**). excel2suso les convertit ainsi :

| KoboToolbox | Colonnes | Survey Solutions (excel2suso) |
|---|---|---|
| Matrice de questions : `begin_kobomatrix` … `end_kobomatrix` | `kobo--matrix_list` (liste des lignes) | Roster fixe : une ligne par élément de la liste, les questions de la matrice dans le roster |
| Notation (Rating) : `begin_score`, `score__row`, `end_score` | `kobo--score-choices` (échelle) | Sous-section ; chaque ligne devient une question à choix unique sur l'échelle |
| Classement (Ranking) : `begin_rank`, `rank__level`, `end_rank` | `kobo--rank-items` (éléments à classer) | Une question à choix multiples ordonnés, limitée au nombre de rangs |

Les données exportées changent de forme :

- **Matrice** : KoboToolbox exporte une colonne par élément et par question (`M1_car/M1_car_Q1`…). Survey Solutions exporte un fichier pour le roster, avec une ligne par élément.
- **Classement** : KoboToolbox exporte une colonne par rang. Survey Solutions enregistre l'ordre dans lequel les éléments sont cochés : le premier coché est le 1er rang.

Une matrice construite dans le Formbuilder et téléchargée en XLSForm est déjà un ensemble de groupes : chaque groupe devient une sous-section. Le rapport de conversion signale chacune de ces transformations.

Les exports de **données** de KoboToolbox (XLS, CSV, GeoJSON, SPSS Labels, KML, pièces jointes ZIP) contiennent les réponses collectées, pas le formulaire. excel2suso convertit le formulaire lui-même. Ces exports ne s'ouvrent donc pas dans excel2suso.

## Colonnes reprises

| XLSForm | excel2suso |
|---|---|
| `name` | `variable`, adaptée aux règles de Survey Solutions (lettres, chiffres et `_`, 32 caractères au plus) |
| `label` | `texte` ; les références `${question}` deviennent des substitutions `%question%` |
| `hint` | `instruction` |
| `relevant` | `condition` |
| `constraint`, `constraint_message` | `validation`, `message_validation` |
| `required` | `critique` : la question doit être répondue pour terminer l'entretien |
| `calculation` | `expression` |
| `choice_filter` de la forme `colonne = ${question}` | Cascade (`cascade_de`) |
| `repeat_count` | `taille_roster` (question, ou `count-selected(${q})` : une ligne par choix coché), ou liste fixe pour un nombre constant |
| `media::image`, `image` d'une note | Image du texte statique, si le fichier est à côté du formulaire |
| `default` d'une date | `date_defaut` (date proposée dans le calendrier) |
| `appearance` `minimal`, `autocomplete`, `search` | `combobox` |
| `label::Langue`, `hint::Langue`… | Feuille `traductions`, une colonne par langue |

**Listes de choix.** Survey Solutions code les réponses par des nombres. Les listes aux codes numériques gardent leurs codes. Les codes texte d'ODK (`yes`, `no`…) deviennent 1, 2, 3… dans l'ordre de la liste, et les expressions sont converties en conséquence : `${eau} = 'yes'` devient `eau == 1`. Une liste utilisée par plusieurs questions, ou très longue, va dans la feuille `categories`.

**Répétitions sans nombre fixe.** Une répétition sans `repeat_count` reçoit une question « liste » placée juste avant : l'enquêteur y énumère les éléments, qui forment les lignes du roster. Une répétition qui ne contient qu'une question texte devient directement une question « liste ».

**Fichiers joints.** Placez les fichiers du formulaire (médias) à côté du XLSForm, ou dans un dossier `media` : les CSV lus par `pulldata()` deviennent des tables de correspondance (première colonne numérique), ceux de `select_one_from_file` des listes de choix, et les images des notes des images du questionnaire. La récupération depuis KoboToolbox télécharge ces fichiers d'elle-même.

**Formulaires exportés par excel2suso.** La colonne `excel2suso_csharp` garde les expressions C# d'origine : tant que l'expression XPath n'a pas été modifiée, le C# est repris à l'identique (voir [aller et retour sans perte](kobotoolbox.html#aller-et-retour-sans-perte)).

**Langues.** La langue par défaut (`default_language` de `settings`, sinon les colonnes sans langue, sinon la première) donne les textes du questionnaire. Les autres langues remplissent la feuille `traductions`.

## Expressions

Les expressions XPath d'ODK sont traduites en C#, le langage des expressions de Survey Solutions :

| ODK (XPath) | Survey Solutions (C#) |
|---|---|
| `${age} >= 15 and ${sexe} = 'f'` | `age >= 15 && sexe == 2` |
| `selected(${biens}, 'tv')` | `biens.Contains(2)` |
| `count-selected(${biens})` | `biens.Length` |
| `not(...)`, `or` | `!(...)`, `\|\|` |
| `${nom} != ''` | `IsAnswered(nom)` |
| `.` (la question elle-même) | `self` |
| `string-length(.)` | `(self ?? "").Length` |
| `if(c, a, b)` | `(c ? a : b)` |
| `div`, `mod` | `/`, `%` |
| `today()`, `now()` | `DateTime.Today`, `DateTime.Now` |
| `sum(${x})` sur une répétition | `roster.Sum(x => x.x ?? 0)` |
| `selected-at(${q}, position(..) - 1)`, dans une répétition d'un choix multiple | `@rowcode` (code de l'option de la ligne) |
| `indexed-repeat(${q}, ${repet}, n)` | `repet.Skip((int)(n) - 1).FirstOrDefault()?.q` |
| `pulldata('table', 'colonne', 'cle', ${code})` | `(table.ContainsKey((long)(code)) ? table[(long)(code)].colonne : null)`, avec la table de correspondance |
| `concat()`, `coalesce()`, `round()`, `regex()`… | Équivalents C# |

Une expression sans équivalent automatique (par exemple `jr:choice-name()`) est convertie au plus près. Elle est alors signalée dans le rapport, avec l'original et le résultat. La vérification d'excel2suso, puis la compilation du Designer, confirment ensuite que chaque expression est valide.

## Le rapport

| Rubrique | Contenu |
|---|---|
| **À compléter** | Ce que la conversion n'a pas pu écrire : expression illisible, répétition au nombre calculé, choix lus dans un fichier externe |
| **Hypothèses** | Codes texte remplacés par des numéros, questions obligatoires devenues critiques, noms adaptés, langue d'origine, métadonnées non reprises |
| **À revoir** | Expressions converties au plus près, filtres de choix à réécrire, types sans équivalent |

## Non repris

Les valeurs par défaut autres que celles des dates et des questions `hidden`, les images des questions (autres que les notes), les fichiers vidéo et audio joints, et les apparences de mise en page (`field-list`, `likert`…) n'ont pas d'équivalent direct et ne sont pas repris : le rapport les signale.
