---
titre: Feuille questions
resume: La feuille questions décrit la structure et le contenu du questionnaire, de haut en bas, une ligne par élément. Cette page est la référence complète des types de lignes et des colonnes.
---

## Types de lignes

### Structure

| Type | Effet |
|---|---|
| `couverture` | Les lignes suivantes vont dans la **page de couverture** (questions d'identification), jusqu'à la prochaine section |
| `section` | Nouvelle section ; ferme tous les groupes ouverts |
| `sous_section` | Sous-groupe dans le groupe courant ; se ferme par `fin` |
| `roster` | Roster dans le groupe courant ; se ferme par `fin` (voir [Rosters](rosters.html)) |
| `fin` | Ferme la dernière sous-section ou le dernier roster ouvert |
| `texte_statique` | Texte affiché sans réponse, avec image facultative |
| `variable` | Variable calculée, placée dans le groupe courant |

### Questions

| Type | Question créée |
|---|---|
| `texte` | Texte libre, avec masque de saisie facultatif |
| `entier`, `decimal` | Numérique |
| `choix_unique` | Choix unique (boutons, liste déroulante, cascade, liaison) |
| `choix_multiple` | Choix multiple |
| `oui_non` | Choix multiple présenté en Oui / Non pour chaque item |
| `liste` | Liste : l'enquêteur saisit plusieurs éléments |
| `date` | Date, ou horodatage avec `heure_actuelle` |
| `gps` | Coordonnées géographiques |
| `geographie` | Tracé sur une carte (polygone, ligne, point, multipoint) ; tablette uniquement, variable de 26 caractères au plus |
| `code_barres` | Lecture d'un code-barres ou d'un QR code |
| `photo` | Photo, ou signature avec `signature` = `oui` ; sans validation |
| `audio` | Enregistrement sonore ; sans validation |

## Colonnes communes

| Colonne | S'applique à | Rôle |
|---|---|---|
| `type` | toutes | Type de la ligne |
| `variable` | questions, rosters, variables (obligatoire) ; sections, sous-sections, textes statiques (facultatif) | Nom unique ; pour un groupe ou un texte statique, sert de clé aux traductions |
| `texte` | toutes sauf `fin`, `variable`, `couverture` | Libellé de la question, titre du groupe ou contenu du texte ; `%variable%` insère une réponse |
| `condition` | toutes | Condition d'activation, par exemple `age >= 15` |
| `validation`, `message_validation` | questions, textes statiques | Conditions de validation et messages, une par ligne ; préfixez un message par `avertissement:` pour un simple avertissement |
| `instruction` | questions | Instruction pour l'enquêteur |
| `portee` | questions | `enqueteur` (défaut), `superviseur`, `cachee` ou `identification` |
| `critique` | questions | `oui` : l'entretien ne peut pas être envoyé si la question est en erreur |
| `etiquette` | questions, variables | Étiquette de variable pour l'export |
| `masquer_si_desactive` | questions, groupes, rosters, textes statiques | `oui` : l'élément est caché, et non grisé, quand sa condition est fausse |
| `masquer_instructions` | questions | `oui` : l'instruction est repliée derrière un bouton |

## Colonnes par type

| Colonne | S'applique à | Rôle |
|---|---|---|
| `modalites` | choix | `1=Oui; 2=Non`, ou une modalité par ligne ; en cascade : `11=Commune A\|1` |
| `categories` | choix | Nom d'une liste de la feuille `categories`, à la place de `modalites` |
| `combobox` | choix unique ou multiple | `oui` : liste déroulante avec recherche |
| `afficher_en_liste` | choix unique avec `combobox` | `oui`, ou un seuil : liste affichée en entier tant qu'il y a moins de réponses que le seuil |
| `cascade_de` | choix unique | Variable de la question parente |
| `liee_a` | choix unique ou multiple | Roster ou question de roster dont les lignes servent de réponses |
| `filtre` | choix | Filtre des réponses : `@optioncode < 10`, ou `@current.age >= 15` pour une question liée |
| `ordonne` | choix multiple, oui/non | `oui` : enregistre l'ordre de sélection |
| `max_reponses` | choix multiple, oui/non, liste | Nombre maximum de réponses ou d'éléments |
| `valeurs_speciales` | entier, décimal | Codes particuliers : `-99=Ne sait pas; -98=Refus` |
| `decimales` | décimal | Chiffres après la virgule, de 1 à 15 |
| `separateur_milliers` | entier, décimal | `oui` : affiche le séparateur des milliers |
| `non_negatif` | entier, décimal | `oui` : refuse les valeurs négatives |
| `masque` | texte | Masque de saisie, par exemple `##-##-##` |
| `heure_actuelle` | date | `oui` : enregistre la date et l'heure de la tablette d'un appui |
| `date_defaut` | date | Date proposée par défaut, `AAAA-MM-JJ` |
| `signature` | photo | `oui` : recueille une signature |
| `geometrie` | géographie | `polygone` (défaut), `ligne`, `point` ou `multipoint` |
| `mode_saisie` | géographie | `manuel` (défaut), `automatique` ou `semi_automatique` |
| `chevauchement` | géographie | `oui` : signale les tracés qui se chevauchent entre lignes d'un roster |
| `image` | texte statique | Nom d'une image de la feuille `images` |
| `expression` | variable | Formule, par exemple `membres.Count(x => x.age >= 18)` |
| `type_variable` | variable | `entier`, `decimal`, `booleen` (défaut), `date` ou `texte` |
| `exporter` | variable | `non` : exclut la variable de l'export |
| `taille_roster`, `liste_fixe`, `affichage`, `titre_roster` | roster | Voir [Rosters](rosters.html) |

## Portée des questions

| `portee` | Effet |
|---|---|
| `enqueteur` | Posée par l'enquêteur (défaut) |
| `superviseur` | Remplie par le superviseur |
| `cachee` | Non affichée, remplie par préchargement |
| `identification` | Question d'identification, préchargée sur l'affectation ; possible pour texte, entier, décimal, choix unique, date et GPS |

!!! tip "Page de couverture"
    Les questions placées sous une ligne `couverture` deviennent automatiquement des questions d'identification. C'est la méthode recommandée avec les versions récentes du Designer.

## Exemple

| type | variable | texte | modalites | condition |
|---|---|---|---|---|
| couverture | | | | |
| texte | nom_village | Nom du village | | |
| section | s_menage | Composition du ménage | | |
| entier | taille_menage | Combien de personnes vivent dans ce ménage ? | | |
| roster | membres | Membres du ménage | | |
| texte | nom_membre | Nom du membre | | |
| choix_unique | sexe | Sexe de %nom_membre% | 1=Masculin; 2=Féminin | |
| entier | age | Âge de %nom_membre% | | |
| fin | | | | |
