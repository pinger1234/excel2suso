# excel2suso — Créer un questionnaire Survey Solutions depuis Excel

excel2suso crée et met à jour un questionnaire dans le **Designer de Survey Solutions** à partir d'un fichier Excel. Vous décrivez le questionnaire dans un tableur ou dans l'éditeur d'excel2suso, puis excel2suso le crée sur votre compte Designer, sans saisie manuelle. Le fichier couvre les sections, les rosters, les questions, les catégories, les macros, les tables de correspondance, les images, les règles critiques et les traductions.

| Fichier ou dossier | Rôle |
|---|---|
| `excel2suso/moteur/` | Le cœur d'excel2suso, sans interface : lecture du classeur, vérification, construction des commandes, dialogue avec le Designer |
| `excel2suso/interface/` | Application de bureau d'excel2suso (PySide6 / Qt) |
| `excel2suso/web/` | Application web (hors ligne via Pyodide) et serveur `excel2suso-web` |
| `extension/` | Extension du navigateur : transmet les requêtes de l'application web au Designer, à Headquarters et à KoboToolbox |
| `pyproject.toml` | Description du paquet Python, pour l'installer avec pip |
| `excel2suso.py`, `excel2suso_gui.py` | Lanceurs pour utiliser excel2suso sans l'installer, depuis ce dossier |
| `modele_questionnaire.xlsx` + dossier `images/` | Le modèle avec un exemple complet, une feuille d'aide et les images de l'exemple |
| `modele_questionnaire_vierge.xlsx` | Le même modèle, vide |

La section 8 décrit l'organisation du code.

> ⚠️ **Outil non officiel.** Le Designer n'offre pas d'import de questionnaire pour les utilisateurs ordinaires. excel2suso passe donc par l'API interne que l'interface web du Designer utilise. Cette API n'est pas documentée et peut changer après une mise à jour du Designer. Si excel2suso cesse de fonctionner du jour au lendemain, c'est la cause la plus probable.

---

## 1. Comment ça marche

Quand vous travaillez dans le Designer, votre navigateur envoie des « commandes » au serveur. Par exemple, `AddDefaultTypeQuestion` puis `UpdateSingleOptionQuestion` créent une question, et un envoi de fichier ajoute une liste de catégories ou une traduction. excel2suso envoie exactement les mêmes commandes à partir du fichier Excel.

```
Fichier Excel ──► lecture et vérification ──► liste de commandes ──► Designer
 (questions,       (types, variables,          (catégories, macros,     (votre compte,
  catégories,       modalités, rosters,          tables, sections,        comme si vous
  macros, tables,   cascades, traductions…)      questions, traductions)  cliquiez)
  traductions)
```

Étapes :

1. **Lecture et vérification du classeur.** Tout est vérifié avant le moindre envoi : types inconnus, variables invalides ou en double, modalités mal écrites, rosters sans taille, cascades incohérentes, catégories incomplètes, tables non numériques, traductions qui visent un élément inexistant… Chaque erreur indique la feuille et la ligne.
   Les **expressions** (conditions, validations, variables calculées, filtres, macros, règles critiques) sont aussi relues : guillemets et parenthèses équilibrés, noms de questions ou de variables inconnus (avec une suggestion : « vouliez-vous dire `age_chef` ? »), erreur de majuscules, macro `$nom` inexistante, question d'un roster utilisée hors de ce roster. Ce n'est pas un compilateur C# : la compilation du Designer (étape 5) reste la vérification complète.
2. **Connexion au Designer** avec votre login et votre mot de passe.
3. **Choix de la destination** : nouveau questionnaire, mise à jour d'un questionnaire existant, ou ajout à la fin d'un questionnaire existant (voir plus bas).
4. **Envoi** (une coupure réseau ou un Designer momentanément indisponible ne l'arrête pas : chaque commande est retentée jusqu'à 4 fois, après 2, 5 puis 15 secondes, et le journal l'indique), dans cet ordre : images, listes de catégories, macros, tables de correspondance, règles critiques, page de couverture, sections et questions, titres des lignes de rosters, puis traductions. Les traductions sont écrites dans le modèle de traduction téléchargé auprès du Designer, ce qui couvre aussi les feuilles de catégories.
5. **Compilation par le Designer, lancée par excel2suso.** Après l'envoi, excel2suso demande au Designer de compiler le questionnaire (comme le bouton **COMPILE**). Chaque erreur s'affiche dans le panneau des problèmes, **rattachée à la ligne du classeur** concernée : un clic y mène. On peut aussi relancer la compilation seule (bouton **⚙ Compiler**, ou `--compiler`).

### Créer, mettre à jour ou ajouter

| Mode | Ce qui se passe | Relancer le même fichier |
|---|---|---|
| **Nouveau** | Un questionnaire est créé et rempli. | — |
| **Mettre à jour (remplacer)** | Tout le contenu du questionnaire est supprimé puis recréé à partir du fichier : sections, page de couverture, catégories, macros, tables et traductions. | Donne exactement le même questionnaire, **sans doublons**. |
| **Ajouter** | Le contenu du fichier est ajouté à la fin. Les catégories, macros, tables, images et traductions qui existent déjà sous le même nom sont **mises à jour**. Une traduction existante est complétée : ses textes sont conservés, ceux du fichier sont ajoutés ou remplacés. Une règle critique au même message est mise à jour. | Crée des doublons de questions (normal : c'est un ajout). |

Le mode **Mettre à jour** recrée tout à chaque envoi : il n'envoie pas seulement ce qui a changé. C'est voulu : c'est la seule façon de garantir que le questionnaire correspond exactement au fichier, même après des modifications à la main dans le Designer. Comptez de une à quelques minutes pour un gros questionnaire.

Pour faire évoluer un questionnaire, modifiez le fichier et envoyez-le en mode **Mettre à jour**. Les identifiants internes des questions sont **stables** d'un envoi à l'autre, car ils dérivent du questionnaire et du nom de variable. Un questionnaire déjà importé sur un serveur reconnaît donc les mêmes questions dans la nouvelle version.

> Le mode **Mettre à jour** efface aussi ce qui a été modifié à la main dans le Designer. L'historique du Designer permet de revenir à une version précédente. Les **scénarios de test** ne sont jamais supprimés. Comme les identifiants restent les mêmes, ceux enregistrés dans le Web Tester devraient continuer à fonctionner après une mise à jour.

---

## 2. Installation

### Avec pip (recommandé)

Il faut Python 3.10 ou plus récent. excel2suso s'installe comme un paquet Python, directement depuis GitHub :

```bash
pip install "excel2suso[tout] @ git+https://github.com/pinger1234/excel2suso"
```

Ou, sans Git, depuis le fichier `.whl` joint à chaque version (page **Releases** du dépôt) :

```bash
pip install "excel2suso-1.0.0-py3-none-any.whl[tout]"
```

`[tout]` installe aussi les modules facultatifs. Pour n'installer que le nécessaire, choisissez les options utiles :

| Installation | Ce qu'elle ajoute |
|---|---|
| `excel2suso` | La ligne de commande et le module Python (openpyxl, requests) |
| `excel2suso[gui]` | Application de bureau d'excel2suso (PySide6) |
| `excel2suso[pdf]` | L'import d'un export PDF du Designer (pdfplumber) |
| `excel2suso[trousseau]` | La mémorisation du mot de passe dans le trousseau Windows ou macOS (keyring) |
| `excel2suso[tout]` | Les trois |

Après l'installation, deux commandes sont disponibles partout :

```bash
excel2suso --help        # la ligne de commande (aussi : python -m excel2suso)
excel2suso-gui           # application de bureau d'excel2suso
```

Sous Windows, si la commande est introuvable, utilisez `python -m excel2suso`, ou ajoutez au PATH le dossier `Scripts` de Python que pip indique à l'installation.

Mise à jour : la même commande avec `--upgrade`. Désinstallation : `pip uninstall excel2suso`.

Pour l'utiliser dans un programme Python :

```python
from excel2suso import Classeur, Validateur

projet = Validateur(Classeur.lire("questionnaire.xlsx")).valider()
```

### Sans installation, depuis le dossier d'excel2suso

```bash
pip install -r requirements.txt
python excel2suso.py --help       # la ligne de commande
python excel2suso_gui.py          # application de bureau
```

`requirements.txt` installe toutes les options (application de bureau, import PDF, trousseau, traduction hors ligne). Il est **généré depuis `pyproject.toml`**, la seule liste à modifier : après un changement de dépendance, lancez `python tests/verifier_dependances.py --ecrire`. GitHub vérifie à chaque envoi qu'il est à jour et que chaque module importé par le code est déclaré.

Les lanceurs `excel2suso.py` et `excel2suso_gui.py` doivent rester à côté du dossier `excel2suso/`. Dans le reste de ce guide, `python excel2suso.py` peut toujours être remplacé par la commande `excel2suso`.

### Version Windows sans Python (exécutable)

Sur un PC Windows avec Python, depuis le dossier d'excel2suso, lancez `windows\construire.bat`. Le script installe ce qu'il faut dans un environnement à part et construit `dist\excel2suso\` avec `excel2suso.exe` (excel2suso) et `excel2suso_cli.exe` (la ligne de commande). Zippez **tout le dossier** `dist\excel2suso` pour le diffuser : les utilisateurs n'ont alors besoin ni de Python ni d'aucune installation. Windows SmartScreen peut avertir au premier lancement d'un exécutable non signé (« Informations complémentaires » → « Exécuter quand même »).

---

## 3. Le classeur Excel

| Feuille | Contenu |
|---|---|
| `questions` | La structure et les questions (obligatoire) |
| `categories` | Listes de catégories réutilisables |
| `macros` | Macros utilisables dans les expressions |
| `regles_critiques` | Règles vérifiées sur tout l'entretien |
| `images` | Images, sons, vidéos ou PDF à joindre au questionnaire |
| `table_<nom>` | Une feuille par table de correspondance |
| `traductions` | Les traductions, une colonne par langue |
| `aide` | Rappel des colonnes (ignorée à la lecture) |

Dans chaque feuille, la première ligne contient les en-têtes. Leur ordre n'a pas d'importance, et la casse et les accents sont ignorés. Les lignes vides sont ignorées.

### Feuille `questions` : types de lignes

| Type | Ce qui est créé |
|---|---|
| `couverture` | Les lignes suivantes vont dans la **page de couverture** (questions d'identification), jusqu'à la prochaine section. |
| `section` | Une nouvelle section (chapitre). Ferme tous les groupes ouverts. |
| `sous_section` | Un sous-groupe dans le groupe courant |
| `roster` | Un roster dans le groupe courant (voir « Rosters ») |
| `fin` | Ferme la dernière sous-section ou le dernier roster ouvert |
| `texte` | Question texte |
| `entier` / `decimal` | Question numérique |
| `choix_unique` | Question à choix unique |
| `choix_multiple` | Question à choix multiple |
| `oui_non` | Choix multiple affiché en Oui/Non pour chaque item |
| `liste` | Question liste : l'enquêteur saisit plusieurs éléments |
| `date` | Question date (ou « heure actuelle » avec la colonne `heure_actuelle`) |
| `gps` | Coordonnées GPS |
| `geographie` | Tracé sur une carte : polygone, ligne, point ou multipoint. Tablette uniquement ; variable de 26 caractères au plus. |
| `code_barres` | Lecture d'un code-barres ou d'un QR code |
| `photo` | Photo, ou signature avec `signature` = `oui`. Pas de validation possible. |
| `audio` | Enregistrement sonore. Pas de validation possible. |
| `texte_statique` | Texte affiché, sans réponse |
| `variable` | Variable calculée, placée dans le groupe courant |

### Feuille `questions` : colonnes

| Colonne | Pour | Rôle |
|---|---|---|
| `type` | toutes | Type de la ligne |
| `variable` | questions, rosters, variables (obligatoire) ; sections et textes statiques (facultatif) | Lettre puis lettres/chiffres/`_`, 32 caractères max, unique. Pour une section ou un texte statique, elle sert de clé pour les traductions. |
| `texte` | toutes sauf `fin`, `roster`, `variable`, `couverture` | Libellé de la question, titre du groupe, contenu du texte statique. `%variable%` insère une réponse. |
| `modalites` | choix | `1=Oui; 2=Non` (séparées par `;`), ou une par ligne dans la cellule : un libellé peut alors contenir un `;`. En cascade : `11=Paris\|1`. |
| `condition` | toutes | Condition d'activation, ex. `age >= 15` |
| `validation` / `message_validation` | questions, textes statiques | Conditions de validation et messages, **une par ligne** dans la cellule. Préfixez un message par `avertissement:` pour un simple avertissement au lieu d'une erreur. |
| `instruction` | questions | Instruction pour l'enquêteur |
| `portee` | questions | `enqueteur` (défaut), `superviseur`, `cachee` ou `identification` |
| `critique` | questions | `oui` : question critique (l'entretien ne peut pas être envoyé si elle est en erreur) |
| `taille_roster` | roster | Question qui donne le nombre de lignes |
| `liste_fixe` | roster | Liste fixe : `1=Lundi; 2=Mardi` |
| `affichage` | roster | `sous_section` (défaut), `plat`, `tableau` ou `matrice` |
| `titre_roster` | roster dimensionné par un entier | Question du roster dont la réponse sert de titre aux lignes (ex. `nom_membre`) |
| `categories` | choix | Nom d'une liste de la feuille `categories` (à la place de `modalites`) |
| `combobox` | choix unique ou multiple | `oui` : liste déroulante avec recherche, pour les longues listes |
| `cascade_de` | choix unique | Variable de la question parente |
| `liee_a` | choix unique ou multiple | Question liée : variable d'un roster ou d'une question placée dans un roster. Les réponses proposées sont les lignes du roster (pas de modalités). |
| `filtre` | choix | Filtre des réponses proposées. Question liée : `@current.age >= 15`. Question non liée : `@optioncode < 10`, ou une condition sur d'autres réponses. (L'ancien nom `filtre_liaison` est toujours accepté.) |
| `ordonne` | choix multiple, oui/non | `oui` : enregistre l'ordre dans lequel les réponses sont cochées |
| `valeurs_speciales` | entier, décimal | Codes particuliers : `-99=Ne sait pas; -98=Refus` |
| `decimales` | décimal | Nombre maximum de chiffres après la virgule (1 à 15) |
| `separateur_milliers` | entier, décimal | `oui` : affiche le séparateur des milliers |
| `non_negatif` | entier, décimal | `oui` : refuse les valeurs négatives |
| `heure_actuelle` | date | `oui` : enregistre la date et l'heure de la tablette d'un appui |
| `date_defaut` | date | Date proposée par défaut, `AAAA-MM-JJ` |
| `signature` | photo | `oui` : recueille une signature au lieu d'une photo |
| `geometrie` | géographie | `polygone` (défaut), `ligne`, `point` ou `multipoint` |
| `mode_saisie` | géographie | `manuel` (défaut : tracé à l'écran), `automatique` (points GPS à intervalle régulier) ou `semi_automatique` (un point GPS à chaque appui) |
| `chevauchement` | géographie | `oui` : signale les tracés qui se chevauchent entre lignes d'un roster |
| `image` | texte statique | Nom d'une image de la feuille `images` |
| `etiquette` | questions, variables | Étiquette de variable |
| `max_reponses` | choix multiple, oui/non, liste | Nombre maximum de réponses ou d'éléments |
| `masque` | texte | Masque de saisie, ex. `##-##-##` |
| `expression` | variable | Formule, ex. `membres.Count(x => x.age >= 18)` |
| `type_variable` | variable | `entier`, `decimal`, `booleen` (défaut), `date` ou `texte` |
| `exporter` | variable | `non` pour l'exclure de l'export |
| `masquer_si_desactive` | questions, sections, rosters, textes statiques | `oui` : l'élément est caché (et non grisé) quand sa condition est fausse |
| `masquer_instructions` | questions | `oui` : l'instruction est repliée derrière un bouton |
| `afficher_en_liste` | choix unique avec `combobox=oui` | `oui`, ou un seuil (ex. `20`) : liste affichée en entier tant qu'il y a moins de réponses que le seuil |

### Rosters

Un roster s'ouvre par une ligne `roster` et se ferme par une ligne `fin`. Sa taille vient :

- **d'une question** placée plus haut, indiquée dans `taille_roster` : `entier` (nombre de lignes), `choix_multiple` ou `oui_non` (une ligne par réponse cochée), ou `liste` (une ligne par élément saisi) ;
- **ou d'une liste fixe**, dans `liste_fixe` : `1=Petit déjeuner; 2=Déjeuner; 3=Dîner`.

### Portée des questions

| `portee` | Effet |
|---|---|
| `enqueteur` | Question posée par l'enquêteur (défaut) |
| `superviseur` | Remplie par le superviseur |
| `cachee` | Non affichée, remplie par préchargement |
| `identification` | Question d'identification (préchargée sur l'affectation). Possible pour texte, entier, décimal, choix unique, date et GPS. |

Les questions placées sous une ligne `couverture` sont automatiquement des questions d'identification. C'est la façon recommandée dans les versions récentes du Designer.

### Choix : modalités, catégories, combobox et cascades

- **Liste courte** : écrivez les modalités dans `modalites`.
- **Liste longue ou réutilisée** : créez-la dans la feuille `categories` et indiquez son nom dans `categories`. Ajoutez `combobox` = `oui` pour une liste déroulante avec recherche.
- **Cascade** (ex. commune selon la région) : `cascade_de` = variable de la question parente. Chaque modalité indique sa valeur parente : `11=Commune A|1; 12=Commune B|1; 21=Commune C|2`, ou une colonne `parent` dans la feuille `categories`. Pour une cascade écrite dans `modalites`, excel2suso crée lui-même une liste de catégories nommée `cat_<variable>`.

### Feuille `categories`

| categorie | valeur | libelle | parent | image |
|---|---|---|---|---|
| professions | 1 | Agriculteur | | |
| professions | 2 | Éleveur | | |
| communes | 11 | Commune A | 1 | |
| toits | 1 | Tôle | | toit_tole |

Une ligne par catégorie. La colonne `parent` est remplie pour toutes les lignes d'une liste en cascade, ou pour aucune. La colonne `image` (facultative) affiche une image de la feuille `images` avec la catégorie.

### Feuille `macros`

| nom | contenu | description |
|---|---|---|
| adulte_age | age >= 18 | Membre de 18 ans ou plus |

Utilisation dans une expression : `$adulte_age`.

### Feuille `regles_critiques`

| nom | message | expression | description |
|---|---|---|---|
| chef_present | Le ménage doit compter au moins un adulte | nb_adultes >= 1 | |

Si l'expression est fausse, le message s'affiche et l'entretien ne peut pas être envoyé. Le nom est facultatif : il sert de clé dans la feuille des traductions.

### Feuille `images`

| nom | fichier |
|---|---|
| logo | images/logo.png |

- Formats : jpg, png, gif, bmp, svg, mp3, wav, mp4 et pdf.
- Un chemin relatif part du dossier du classeur. Gardez donc le dossier `images/` à côté du fichier Excel.
- Utilisation : colonne `image` d'un texte statique, ou d'une catégorie.

### Traduction automatique, hors ligne

Page **Traductions** : **🌐 Ajouter une langue…** propose les langues courantes des enquêtes (English, Español, Português, العربية, Kiswahili, Русский, فارسی, اردو, हिन्दी, Türkçe, 中文…), avec l'état de leur modèle ; **🌍 Traduire** préremplit la feuille au besoin puis remplit **chaque ligne** par traduction automatique, sans connexion. Les `%variables%`, balises, `$macros` et `@optioncode` sont conservés ; les cellules déjà remplies sont gardées (sauf option). Une seule étape d'annulation (Ctrl+Z).

Le moteur utilise les modèles libres d'Argos Translate (CTranslate2 + SentencePiece, inclus dans la version Windows ; sinon `pip install "excel2suso[traduction]"`). Les packs de langues se téléchargent **une fois** (page des versions GitHub : `excel2suso-langues-essentielles.zip` = français ↔ anglais + espagnol, portugais, arabe, swahili ; autres langues en `.argosmodel`), puis s'installent sans connexion : **Installer des packs de langues…** ou `excel2suso --installer-langues FICHIER`. Le français et les autres langues passent par l'anglais. Ligne de commande : `excel2suso enquete.xlsx --traduire English,Español`.

**Titres des sections et sous-sections** : une traduction se rattache à la variable de l'élément. Au préremplissage (et aux imports Designer / Headquarters), les sections, sous-sections et textes statiques sans variable en reçoivent une, tirée du titre (`sec_composition_du_menage`, `ss_…`, `txt_…`), pour que leur titre se traduise comme les questions.

**Gestionnaire de langues** (page Traductions → **⚙ Langues…**, ou **⋯ → Gestionnaire de langues…**) : langues du questionnaire (langue d'origine, code, lignes traduites, état de la traduction automatique ; ajouter, renommer, retirer, traduire) et modules de traduction hors ligne (version, taille, origine ; installer, supprimer, ouvrir le dossier, copier les liens des modules manquants).

### Feuille `parametres` (facultative)

Deux colonnes, `parametre` et `valeur`. Réglages du questionnaire : `masquer_si_desactive` (`oui` : tout élément désactivé est caché), `langue_par_defaut` (nom de la langue d'origine, ex. `Français`). Métadonnées (Designer : Paramètres → Métadonnées) : `sous_titre`, `type_etude` (ex. `HouseholdSurvey`), `version`, `notes_version`, `nature_donnees`, `pays`, `annee`, `langue`, `couverture`, `univers`, `unite_analyse`, `investigateur_principal`, `financement`, `consultant`, `mode_collecte` (ex. `Capi`), `notes`, `mots_cles`. Les métadonnées non renseignées gardent leur valeur dans le Designer. Les imports (Designer, Headquarters) remplissent cette feuille.

### Feuilles `table_<nom>`

Une feuille par table de correspondance. La première colonne s'appelle `rowcode` et contient des entiers uniques. Les autres colonnes sont numériques et portent des noms de variables. Exemple : la feuille `table_prix`, avec les colonnes `rowcode`, `min` et `max`, s'utilise ainsi : `prix[region.Value].max`.

### Feuille `traductions`

| variable | element | original | English | Wolof |
|---|---|---|---|---|
| | titre | | Household survey | |
| taille_menage | texte | Combien de personnes… | How many people… | |
| taille_menage | validation | Entre 1 et 30 personnes | Between 1 and 30 people | |
| sexe | modalite:1 | Masculin | Male | Góor |
| commune | modalite:11 | Commune A | Municipality A | |
| professions | modalite:1 | Agriculteur | Farmer | |
| taille_menage | valeur_speciale:-99 | Ne sait pas | Don't know | |
| r_repas | liste_fixe:1 | Petit déjeuner | Breakfast | |
| chef_present | message | Le ménage doit… | The household must… | |

- **Une colonne par langue.** Le nom de la colonne devient le nom de la traduction dans le Designer.
- **`variable`** : une variable du questionnaire, le nom d'une liste de catégories, le nom d'une règle critique, ou rien pour le titre du questionnaire.
- **`element`** :
  - `texte`, `instruction` ;
  - `validation` (ou `validation:2` pour la 2e condition) ;
  - `modalite:<valeur>` : aussi pour les modalités qui viennent d'une liste de catégories ou d'une cascade. Si une même valeur existe sous deux parents, écrivez `modalite:11$1` ;
  - `liste_fixe:<valeur>`, `valeur_speciale:<valeur>` ;
  - `message` pour une règle critique, `titre` pour le titre du questionnaire.
- **`original`** est seulement informatif. L'éditeur le remplit avec **Préremplir**.
- **Cellule vide** : le texte d'origine s'affiche.

### Obtenir le modèle

- Dans excel2suso : carte **Télécharger le modèle Excel** de l'accueil (ou menu **⋯**), en version vierge ou avec l'exemple.
- En ligne de commande : `python excel2suso.py mon_fichier.xlsx --modele`, avec `--vierge` pour un modèle vide. Le modèle avec l'exemple crée aussi, à côté du classeur, le dossier `images/` utilisé par l'exemple.

### Partir d'un questionnaire existant : import depuis le Designer

C'est la méthode à privilégier pour un questionnaire de votre compte (ou partagé avec vous) : excel2suso le lit directement dans le Designer, sans rien deviner.

- dans excel2suso : carte **Importer depuis le Designer…** de l'accueil ou menu **⋯** ; indiquez vos identifiants et le lien du questionnaire, puis l'emplacement du classeur ;
- en ligne de commande : `python excel2suso.py nouveau_classeur.xlsx --login MON_LOGIN --depuis-designer LIEN_OU_ID`.

Tout est repris : sections, rosters (taille, affichage, titre des lignes), toutes les sortes de questions et leurs options, variables calculées, textes statiques, étiquettes de variables, masques, décimales, cascades avec leur question parente, **listes complètes** (même au-delà de ce que l'éditeur affiche), listes de catégories, **macros avec leur contenu**, tables de correspondance, **images** (enregistrées dans `images/` à côté du classeur), **traductions** et règles critiques.

Le classeur obtenu se renvoie tel quel en mode **Mettre à jour** : excel2suso se place de lui-même sur ce questionnaire. Le rapport d'import signale les rares points à vérifier : les règles critiques n'ont pas de nom dans le Designer (elles sont nommées `regle_1`, `regle_2`…), et ce qu'excel2suso ne gère pas (« masquer si désactivé », qualité des photos, scénarios de test…).

### Partir d'un questionnaire existant : récupération depuis Headquarters

Pour un questionnaire **importé sur votre serveur Headquarters**, même s'il n'est pas (ou plus) dans votre compte Designer : Headquarters garde le questionnaire complet de chaque version importée.

- dans excel2suso : carte **Récupérer depuis Headquarters…** de l'accueil ou menu **⋯**. Indiquez l'adresse du serveur, l'espace de travail (`primary` par défaut) et un compte, cliquez sur **Afficher les questionnaires**, choisissez le questionnaire et sa version, puis **Récupérer** ;
- en ligne de commande :

  ```bash
  # liste des questionnaires et versions du serveur
  excel2suso x.xlsx --depuis-headquarters https://monserveur.mysurvey.solutions --login MON_COMPTE_API
  # récupération d'une version (sans $version : la plus récente)
  excel2suso enquete.xlsx --depuis-headquarters https://monserveur.mysurvey.solutions --login MON_COMPTE_API \
      --questionnaire 1f2e3d4c5b6a79881726354a5b6c7d8e$3
  ```

  `--espace NOM` choisit un autre espace de travail.

**Compte à utiliser** : de préférence un compte **administrateur** du serveur ; à défaut un compte **utilisateur API** de l'espace de travail (Headquarters → Équipes et rôles → Utilisateurs API). Les comptes superviseur, enquêteur ou observateur n'ont pas accès à ces API. Le mot de passe est gardé chiffré 2 jours au plus après sa dernière utilisation si la case **Se souvenir du mot de passe** est cochée. Le champ **Rechercher** filtre la liste des questionnaires.

**Ce qui est repris dans tous les cas** : sections, rosters, toutes les sortes de questions et leurs options, conditions, validations (avec leur gravité), instructions, étiquettes, masques, cascades, liaisons, listes de réponses complètes, listes de catégories réutilisables, variables calculées, textes statiques, macros avec leur contenu, règles critiques, et la traduction des textes des questions et des réponses.

**Ce qui est complété automatiquement**, sans réglage :

| Élément | Avec un compte administrateur | Si le questionnaire est aussi dans votre Designer |
|---|---|---|
| Traductions complètes (sections, instructions, messages, textes statiques) | Oui, lues dans les PDF traduits que Headquarters conserve | Oui |
| Images des textes statiques | Oui, en vignettes (qualité réduite) | Oui, en pleine qualité |
| Images des réponses | Non | Oui |
| Tables de correspondance | Non | Oui |

Le questionnaire garde le même identifiant sur Headquarters et dans le Designer : si les identifiants du Designer sont connus d'excel2suso (mot de passe mémorisé dans le trousseau, ou saisi sur la page Envoyer pendant la session) et que le questionnaire vous appartient ou vous est partagé, excel2suso y prend les tables, images et traductions. En ligne de commande, fournissez-les par les variables d'environnement `SUSO_DESIGNER_LOGIN` et `SUSO_DESIGNER_PASSWORD` (et `SUSO_DESIGNER_URL` pour un autre Designer). Si la version du Designer a changé depuis le déploiement, le rapport le signale.

Seules les **tables de correspondance** restent impossibles à récupérer depuis Headquarters seul : recréez alors les feuilles `table_<nom>` (à partir des fichiers d'origine) avant d'envoyer. Le rapport d'import dit précisément ce qui a été complété, d'où, et ce qui reste à faire. Dans les traductions lues dans les PDF, les titres de sections sont en majuscules (comme dans le PDF) : à relire.

Le classeur récupéré se renvoie dans le Designer en mode **Nouveau questionnaire** : excel2suso préremplit le titre et la variable.

### Partir d'un questionnaire existant : import d'un PDF

Pour un questionnaire auquel vous n'avez **pas accès** dans le Designer (reçu d'un partenaire, par exemple).

Le Designer sait exporter un questionnaire en PDF (bouton **PDF** de la liste des questionnaires, ou menu du questionnaire). excel2suso convertit cet export, en français ou en anglais, en classeur au format du modèle :

- dans excel2suso : carte **Importer un PDF du Designer** de l'accueil, menu **⋯**, ou glisser le PDF sur la fenêtre ;
- en ligne de commande : `python excel2suso.py nouveau_classeur.xlsx --depuis-pdf export.pdf`.

Sont repris : sections, sous-sections, rosters (taille ou liste fixe), toutes les sortes de questions, variables calculées, textes statiques, titres, instructions, conditions, validations et messages (avec les avertissements), filtres, questions critiques, portée, listes de catégories complètes (annexe du PDF) et valeurs spéciales.

À la fin, un **rapport** indique :

- **les comptes**, comparés à ceux de la page de garde du PDF (sections, sous-sections, rosters, questions, variables) ;
- **ce qu'il faut compléter** : le contenu des **macros**, que le PDF n'imprime pas (la feuille `macros` est créée avec leurs noms) ;
- **les hypothèses à vérifier** :
  - **Cascades.** Le PDF dit qu'une question est en cascade, mais pas de quelle question elle dépend. Si sa liste a exactement les mêmes codes qu'une question à choix unique placée plus haut, excel2suso la rattache à cette question, chaque élément ayant pour parent l'élément de même code. Sinon, la question devient une simple liste déroulante.
  - **Libellés en double.** Dans une liste sans parent, ils sont numérotés, car le Designer les refuserait.
  - **Signatures.** Les questions photo dont le titre commence par « Signature » sont mises en mode signature.
- **les points à relire** : le PDF coupe les lignes au milieu des mots ; excel2suso remet les espaces d'après le vocabulaire du document, et compte les coupures où il a hésité.

Ne sont pas dans le PDF, donc pas repris : étiquettes de variables, masques de saisie, nombre de décimales, titre des lignes et affichage des rosters, mise en forme des textes statiques, images, traductions, règles critiques et tables de correspondance.

### Partir d'un formulaire ODK ou KoboToolbox

excel2suso convertit un formulaire **XLSForm** (ODK, KoboToolbox, SurveyCTO, Ona…) en classeur : carte **Convertir un formulaire ODK / KoboToolbox** de l'accueil (bureau et web), menu **⋯**, ouverture ou glisser-déposer du formulaire, ou `excel2suso questionnaire.xlsx --depuis-odk formulaire.xlsx`.

La conversion reprend :
- les groupes (sections, sous-sections) et les répétitions (rosters, avec `repeat_count`) ;
- tous les types de questions ayant un équivalent ;
- les types propres à KoboToolbox : matrice (`begin_kobomatrix`) → roster fixe, notation (`begin_score`) → choix uniques, classement (`begin_rank`) → choix multiple ordonné, `percentage`, `hidden` ;
- les listes de choix (codes texte numérotés 1, 2, 3…) et les cascades (`choice_filter`) ;
- `relevant`, `constraint` et `calculation`, traduits de XPath en C# (`${x} = 'oui'` → `x == 1`, `selected()` → `.Contains()`, `count-selected()` → `.Length`…) ;
- les questions obligatoires (devenues critiques), les substitutions `${x}` → `%x%` et les langues (feuille `traductions`).

Un rapport liste ce qui reste à compléter ou à vérifier. Détails : https://pinger1234.github.io/excel2suso/docs/odk-kobotoolbox.html

### Vers KoboToolbox et ODK

Dans l'autre sens, un questionnaire excel2suso (ou repris du Designer, de Headquarters ou d'un PDF) s'exporte en **XLSForm** (`--xlsform formulaire.xlsx`, ou menu **⋯ → Exporter en XLSForm**), s'envoie et se déploie sur **KoboToolbox** (`--vers-kobo`, ou **Envoyer vers KoboToolbox…**), et un formulaire de votre compte KoboToolbox se récupère avec ses fichiers joints (`--depuis-kobo UID`, `--depuis-kobo liste`, ou carte **Récupérer depuis KoboToolbox**). La clé d'API se donne dans `KOBO_TOKEN` en ligne de commande. La colonne `excel2suso_csharp` du XLSForm garde les expressions C# d'origine pour un aller-retour exact. Détails : https://pinger1234.github.io/excel2suso/docs/kobotoolbox.html

Le modèle se remplit dans Excel, LibreOffice ou Google Sheets (en le téléchargeant ensuite en `.xlsx`), ou directement dans l'éditeur d'excel2suso. Il contient des listes déroulantes pour `type`, `portee`, `affichage`, `combobox`, `type_variable` et `exporter`.

---

## Application web

L'application web s'ouvre sur https://pinger1234.github.io/excel2suso/app/. Elle a la même interface que l'application de bureau et utilise le même modèle de document. Après un premier chargement, l'édition, la vérification et l'enregistrement fonctionnent sans connexion : le moteur Python d'excel2suso s'exécute dans le navigateur (Pyodide).

Le Designer et Headquarters refusent les appels venus d'un autre site (CORS). Avec l'extension `extension/` (Chrome, Edge 137+, voir https://pinger1234.github.io/excel2suso/extension.html), le navigateur envoie, compile et importe lui-même, sans serveur. L'import d'un PDF et la conversion ODK / KoboToolbox se font aussi dans le navigateur. Le serveur `excel2suso-web`, facultatif, ajoute la traduction automatique :

```bash
pip install "excel2suso[tout] @ git+https://github.com/pinger1234/excel2suso"
excel2suso-web                 # ouvre http://localhost:8765 ; --port, --hote, --nom, --sans-navigateur
```

Le mot de passe est transmis à chaque demande et jamais enregistré ; le serveur écoute sur 127.0.0.1 par défaut et ne journalise pas les requêtes.

### Statistiques anonymes d'utilisation

Sauf refus, excel2suso compte quelles fonctions servent (nom de la fonction dans une liste fixe, interface, version, système), au plus une fois par lancement : jamais le contenu d'un questionnaire, une adresse de serveur ou un identifiant. Un avis s'affiche au premier lancement ; on refuse avec son bouton **Refuser**, la case du menu **⋯**, `--sans-statistiques` ou `EXCEL2SUSO_STATISTIQUES=non`. Le compteur (GoatCounter) se règle dans `excel2suso/moteur/ressources/statistiques.json` ; vide, rien n'est envoyé. Détails : https://pinger1234.github.io/excel2suso/docs/securite.html et https://pinger1234.github.io/excel2suso/chiffres.html

---

## 4. Utiliser l'application de bureau d'excel2suso

```bash
python excel2suso_gui.py                 # ou : python excel2suso_gui.py mon_questionnaire.xlsx
```

La fenêtre se compose de trois zones :

- **à gauche**, la barre de navigation : Accueil, les pages de rédaction et Envoyer. Un badge ⚠ indique le nombre de problèmes d'une page ;
- **en haut**, le nom du fichier (avec • s'il n'est pas enregistré), une pastille d'état (**✓ Prêt à envoyer** ou **⚠ N problème(s)**, cliquable), les boutons annuler ↶ / rétablir ↷, **▶ Aperçu**, **Enregistrer**, le menu **⋯** et **Envoyer →** ;
- **en bas**, le panneau des problèmes. Un clic sur un problème ouvre la bonne page à la bonne ligne ; **F8** passe au suivant.

Le thème clair ou sombre se choisit en bas de la barre de navigation. Ce choix est mémorisé.

**▶ Aperçu** (ou **F5**) ouvre le questionnaire dans le navigateur, sur le modèle du Testeur web du Designer (sections à gauche, une page par sous-section et par ligne de roster, boutons de groupe avec leur état), et le fait fonctionner comme sur la tablette : conditions, validations, substitutions, rosters, variables calculées, cascades, filtres, questions liées, tables, traductions et règles critiques, puis un bilan **Terminer**. Rien n'est envoyé ; la page est autonome et se partage en un seul fichier. Les expressions que l'aperçu ne sait pas évaluer sont signalées : la compilation du Designer reste la référence.

### Démarrage

Au lancement, un écran de démarrage montre le logo, la version et l'étape en cours (chargement de l'interface, ouverture du dernier classeur), puis s'efface quand la fenêtre est prête. Pour s'en passer (scripts, postes lents), définissez la variable d'environnement `EXCEL2SUSO_SANS_DEMARRAGE=1`. Menu **⋯ → À propos d'excel2suso** : version, liens vers le site, le code source et le guide.

Au tout premier lancement, une **visite guidée** en trois écrans (rédiger, vérifier, envoyer) se termine sur « Partir de l'exemple » ou « Questionnaire vierge » ; **⋯ → Visite guidée** la relance. L'accueil propose de **reprendre** les cinq derniers classeurs, avec leur date de modification.

Pendant un envoi ou une compilation, le **logo de l'en-tête s'anime** (arc ambre) ; à la fin, une pastille ✓ ou ✗ s'y affiche quelques secondes. Si la fenêtre est en arrière-plan, une **notification du système** donne le résultat et l'icône clignote dans la barre des tâches. Les pages encore vides affichent le logo grisé et la première action à faire.

Sous Windows, **⋯ → « Ouvrir avec excel2suso » sur les fichiers Excel** ajoute cette commande au clic droit des fichiers `.xlsx` (compte de l'utilisateur seulement, Excel reste le programme par défaut) ; la même entrée la retire. Le modèle Excel porte le logo et sa version en tête de la feuille `aide`.

### Accueil

Sept cartes : **Nouveau questionnaire**, **Ouvrir un classeur…**, **Partir de l'exemple**, **Télécharger le modèle Excel**, **Importer depuis le Designer…**, **Récupérer depuis Headquarters…** et **Importer un PDF du Designer…**. En dessous apparaissent les fichiers récents. Vous pouvez aussi **glisser un fichier .xlsx ou un PDF du Designer** sur la fenêtre. Au lancement, excel2suso rouvre le dernier fichier utilisé.

### Page « Questions »

À gauche se trouve la liste des lignes. L'imbrication y est visible, et chaque type a sa pastille de couleur : ◆ couverture, § section, ▸ sous-section, ↻ roster, T texte, # entier, ◉ choix unique, ⬠ géographie, ▥ code-barres, ◫ photo, ♪ audio, ƒ variable calculée… Une ligne en erreur s'affiche en rouge, avec un point rouge.

- **＋ Ajouter** (Ctrl+N) ouvre un menu classé par familles (structure, questions, autres). La ligne est insérée sous la sélection, et un roster ou une sous-section arrive avec sa ligne de fin.
- **Glisser-déposer** une ligne pour la déplacer, ou utiliser Alt+↑ / Alt+↓.
- **⧉ Dupliquer** (Ctrl+D) donne un nouveau nom de variable (`age_2`…). **🗑 Supprimer** correspond à la touche Suppr. Un clic droit ouvre les mêmes actions.
- **Rechercher** (Ctrl+F) filtre la liste par texte, variable, type, expression ou modalité.

À droite, le formulaire est rangé en cartes : *Essentiel*, *Réponses*, *Roster*, *Logique*, *Présentation et export*. Seuls les champs utiles au type choisi s'affichent. Les listes proposent les valeurs possibles :

- les questions qui peuvent dimensionner un roster ;
- le titre des lignes ;
- les parents de cascade ;
- les cibles de liaison ;
- les listes de catégories et les images.

Pendant la saisie d'une condition, d'une validation, d'une expression ou d'un filtre, une liste propose les **noms existants** dès la première lettre : questions, rosters, variables calculées, tables, et les macros après `$`. Dans un texte, une instruction ou un message, `%` propose les substitutions et les referme. ↑ ↓ pour choisir, Entrée ou Tab pour insérer, Échap pour fermer, Ctrl+Espace pour ouvrir la liste à tout endroit. Les pages Macros et Règles critiques en profitent aussi.

Les problèmes de la ligne s'affichent en haut du formulaire, dans un bandeau rouge. La vérification se relance d'elle-même pendant la saisie.

### Pages en tableau : Catégories, Macros, Tables, Images, Règles critiques, Traductions

Ces pages fonctionnent comme un tableur :

- **double-clic** ou frappe directe pour modifier une cellule ;
- **Ctrl+V** colle des cellules copiées dans Excel à partir de la cellule sélectionnée, en ajoutant les lignes manquantes ;
- **Ctrl+C** copie la sélection ;
- **Suppr** efface les cellules sélectionnées ;
- **Ctrl+Entrée** ajoute une ligne.

Les lignes en erreur sont surlignées : leur numéro porte ⚠, et le message s'affiche au survol et dans le bandeau.

- **Catégories** : si vous collez seulement « valeur, libellé », excel2suso demande le nom de la liste.
- **Tables** : choisissez la table dans la liste. Le menu **Gérer ▾** permet de créer, renommer ou supprimer une table, et d'ajouter ou supprimer une colonne. Un collage qui commence par la ligne d'en-têtes `rowcode…` remplace toute la table, après confirmation.
- **Images** : **Ajouter des images…** (plusieurs à la fois) ou **Changer le fichier…**. Un aperçu s'affiche à droite. Les chemins sont enregistrés relativement au classeur quand c'est possible.
- **Traductions** : **Ajouter une langue…**, puis **✨ Préremplir**, qui ajoute chaque texte traduisible avec son original. La colonne « Texte original » est en lecture seule.

### Annuler, enregistrer, Excel

- **Ctrl+Z / Ctrl+Y** annulent et rétablissent toute modification, sur toutes les pages : saisie, ajout, déplacement, collage, préremplissage… Les frappes successives dans un même champ comptent comme une seule étape.
- **Ctrl+S** enregistre ; **Ctrl+Shift+S** enregistre sous. Si le fichier est ouvert dans Excel, un message l'indique.
- **⋯ → Ouvrir dans Excel** : modifiez le classeur dans Excel et enregistrez-le. Quand vous revenez dans excel2suso, le fichier est **rechargé automatiquement**. Si vous aviez aussi des modifications non enregistrées, excel2suso vous demande laquelle des deux versions garder.
- En quittant ou en changeant de fichier, excel2suso propose d'enregistrer.

### Page « Envoyer »

La page se remplit en quatre étapes numérotées.

1. **Connexion** : adresse du Designer, identifiant et mot de passe. **Tester la connexion** vérifie les identifiants sans rien envoyer. L'adresse et l'identifiant sont mémorisés. Le mot de passe n'est **jamais** écrit dans un fichier d'excel2suso ; si le module `keyring` est installé, la case **Se souvenir du mot de passe sur cet ordinateur** (cochée par défaut) le confie au Gestionnaire d'identification Windows, au Trousseau macOS ou au Secret Service. Il est **oublié après 2 jours sans utilisation** (chaque connexion réussie repousse l'échéance) ; décocher la case l'efface aussitôt.
2. **Destination** : trois cartes à choisir.
   - **Nouveau questionnaire** : titre et variable. La variable est proposée à partir du titre.
   - **Mettre à jour** : remplace le contenu ; une confirmation est demandée.
   - **Ajouter à la fin.**

   Pour un questionnaire existant, collez son lien ou son identifiant : une pastille indique s'il est reconnu.
3. **Contenu envoyé** : résumé et arbre de la structure. Si le questionnaire a des problèmes, **Voir les problèmes** ouvre le panneau.
4. **🚀 Envoyer vers le Designer.**
   - Le bouton reste grisé tant qu'il manque quelque chose, et la raison s'affiche dessous.
   - Pendant l'envoi, une barre de progression et un journal en couleur suivent chaque étape. **Arrêter** interrompt l'envoi entre deux commandes.
   - À la fin, excel2suso lance la **compilation** par le Designer. Une pastille donne le résultat (**✓ Compilation réussie** ou **✗ N erreur(s)**) ; les erreurs vont dans le panneau des problèmes, rattachées aux lignes du classeur. Corrigez, renvoyez : la compilation est relancée.
   - **⚙ Compiler** relance la compilation seule, sans rien envoyer (par exemple après une modification faite dans le Designer).
   - **↗ Ouvrir dans le Designer** ouvre le questionnaire dans le navigateur.
   - Après une création, la page passe d'elle-même en **Mettre à jour** sur ce questionnaire.

### Raccourcis clavier (F1 dans excel2suso)

| Raccourci | Action |
|---|---|
| Ctrl+O / Ctrl+S / Ctrl+Shift+S | Ouvrir / enregistrer / enregistrer sous |
| Ctrl+Shift+N | Nouveau questionnaire |
| Ctrl+Z / Ctrl+Y | Annuler / rétablir |
| Ctrl+1 … Ctrl+9 | Aller à une page |
| Ctrl+E | Page Envoyer |
| F8 | Problème suivant |
| Ctrl+N, Ctrl+D, Suppr, Alt+↑/↓, Ctrl+F | Questions : ajouter, dupliquer, supprimer, déplacer, rechercher |
| Ctrl+V, Ctrl+C, Suppr, Ctrl+Entrée | Tableaux : coller, copier, effacer, nouvelle ligne |

Les réglages sont enregistrés dans `~/.excel2suso.json` : adresse, identifiant, fichiers récents, dernier questionnaire et thème.

---

## 5. Utiliser la ligne de commande

```bash
# Générer un modèle (avec l'exemple, ou vierge)
python excel2suso.py mon_questionnaire.xlsx --modele
python excel2suso.py mon_questionnaire.xlsx --modele --vierge

# Convertir l'export PDF d'un questionnaire du Designer en classeur (puis compléter les macros)
python excel2suso.py mon_questionnaire.xlsx --depuis-pdf export_du_designer.pdf

# Vérifier le fichier sans rien envoyer (écrit les commandes dans commandes.json)
python excel2suso.py mon_questionnaire.xlsx --dry-run

# Créer un nouveau questionnaire
python excel2suso.py mon_questionnaire.xlsx --login MON_LOGIN \
    --titre "Enquête ménages 2027" --variable enquete_menages_2027

# Mettre à jour un questionnaire existant (sans doublons)
python excel2suso.py mon_questionnaire.xlsx --login MON_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --remplacer

# Ajouter le contenu à la fin d'un questionnaire existant
python excel2suso.py mon_questionnaire.xlsx --login MON_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --ajouter

# Compiler un questionnaire déjà envoyé (erreurs rattachées aux lignes du fichier)
python excel2suso.py mon_questionnaire.xlsx --login MON_LOGIN \
    --questionnaire-id 0f1e2d3c4b5a69788796a5b4c3d2e1f0 --compiler

# Importer un questionnaire du Designer dans un nouveau classeur
python excel2suso.py nouveau_classeur.xlsx --login MON_LOGIN \
    --depuis-designer https://designer.mysurvey.solutions/q/details/0f1e2d3c4b5a69788796a5b4c3d2e1f0
```

Après un envoi, la compilation est lancée automatiquement ; le code de sortie vaut **0** si elle réussit et **2** s'il y a des erreurs (utile dans un script).

| Option | Rôle |
|---|---|
| `--designer URL` | Adresse du Designer (pour un Designer auto-hébergé) |
| `--login` | Login ou e-mail du compte Designer |
| `--titre`, `--variable` | Titre et variable du nouveau questionnaire |
| `--public` | Rendre le nouveau questionnaire public |
| `--questionnaire-id` | Travailler sur un questionnaire existant ; il faut alors `--remplacer` ou `--ajouter` |
| `--remplacer` | Supprimer tout le contenu puis le recréer à partir du fichier |
| `--ajouter` | Ajouter le contenu à la fin |
| `--dry-run` | Vérifier sans envoyer |
| `--apercu [FICHIER.html]` | Vérifier, puis écrire l'aperçu interactif (page HTML autonome, comme le Testeur du Designer) |
| `--modele` | Écrire le modèle Excel dans le fichier indiqué et quitter |
| `--vierge` | Avec `--modele` : modèle sans l'exemple |
| `--compiler` | Avec `--questionnaire-id` seul : compiler dans le Designer, sans rien envoyer |
| `--sans-compilation` | Ne pas compiler après l'envoi |
| `--depuis-designer LIEN` | Lire un questionnaire du Designer et l'écrire dans le fichier indiqué |
| `--depuis-headquarters URL` | Récupérer un questionnaire depuis Headquarters ; sans `--questionnaire`, liste les questionnaires du serveur |
| `--questionnaire ID[$VERSION]` | Avec `--depuis-headquarters` : questionnaire et version (défaut : la plus récente) |
| `--espace NOM` | Avec `--depuis-headquarters` : espace de travail (défaut : `primary`) |
| `--depuis-pdf PDF` | Convertir l'export PDF d'un questionnaire en classeur |

Le mot de passe est demandé au clavier. Pour un usage automatisé, il peut être lu dans la variable d'environnement `SUSO_PASSWORD`.

---

## 6. En cas de problème

| Message | Cause probable | Que faire |
|---|---|---|
| `ligne N : …` ou `feuille X, ligne N : …` | Erreur dans le classeur | Corriger la ligne indiquée et relancer |
| `connexion refusée` | Mauvais login/mot de passe, double authentification ou captcha | Vérifier les identifiants ; avec la double authentification, excel2suso ne peut pas se connecter |
| `Arrêt (ligne Excel N) : … refusé (HTTP 406) : …` | Le Designer a rejeté une commande (variable réservée, texte trop long, combinaison non permise…). Son message est affiché. | Corriger la ligne N, puis relancer en mode **Mettre à jour** : le questionnaire incomplet est remplacé proprement. |
| `ce questionnaire n'a pas de page de couverture` | Ligne `couverture` sur un questionnaire ancien | Utiliser `portee` = `identification` dans une section ordinaire |
| `HTTP 403` / `vous n'avez pas accès` | Pas le droit de modifier ce questionnaire | Vérifier qu'il vous appartient ou qu'il est partagé avec vous en écriture |
| `Designer injoignable` | Pas de connexion, mauvaise adresse | Vérifier l'adresse et la connexion Internet |
| `section temporaire … n'a pas pu être supprimée` | Le Designer refuse de supprimer la dernière section | Supprimer à la main la section « excel2suso (temporaire) » |
| Erreurs de compilation (panneau des problèmes) | Syntaxe d'une condition, validation, expression ou macro | Cliquer sur l'erreur pour aller à la ligne, corriger, renvoyer en mode **Mettre à jour** |
| `Connexion interrompue … nouvelle tentative` | Coupure réseau passagère | Rien : excel2suso reprend seul. Après 4 échecs, l'envoi s'arrête ; relancez en mode **Mettre à jour** |

**Bon réflexe :** attendez la pastille **✓ Prêt à envoyer** (ou lancez `--dry-run`) avant un envoi, et testez un nouveau fichier sur un questionnaire de brouillon.

---

## 7. Limites actuelles

- **Scénarios de test.** Le Designer ne permet pas d'en créer par son API : un scénario s'enregistre dans le Web Tester. excel2suso ne supprime jamais les scénarios existants, y compris en mode **Mettre à jour**. Comme les identifiants restent stables, ceux-ci devraient continuer à fonctionner.
- **Traduction des catégories.** Elle s'appuie sur le modèle de traduction du Designer, qui nomme lui-même les feuilles de catégories. Si le Designer change ce nommage, le journal d'envoi signale les textes de catégories qui n'ont pas été placés.
- **Images.** Elles ne s'attachent qu'aux textes statiques et aux catégories, comme dans le Designer. Pour une modalité écrite directement dans `modalites`, passez par une liste de la feuille `categories`.
- **Questions liées.** Le Designer vérifie lui-même la cible à la compilation (type de question, niveau de roster).

---

## Site et documentation en ligne

Le site (`site/`, publié sur GitHub Pages) est **généré** par `python outils/site/generer.py` (module `markdown`) à partir de :

- `outils/site/docs/*.md` : la documentation, une page par fichier (barre latérale, sommaire, recherche et pages précédente/suivante sont produits automatiquement) ;
- `outils/site/pages/*.html` : accueil, confidentialité, assistance ;
- `outils/site/assets/` : feuille de style et script ;
- `docs/captures/*.png` : captures réelles de l'application, refaites par GitHub.

GitHub régénère et publie le site à chaque modification de ces sources. Ne modifiez pas `site/` à la main.

## 8. Tests

- **Tests automatiques** (sans réseau) : ils simulent le Designer et l'interface ; ils ne sont pas fournis dans le paquet.
- **Test d'intégration avec un vrai Designer** (`tests/integration_designer.py`), à lancer à la main avec un **compte de test** avant de diffuser une nouvelle version ou après une mise à jour du Designer :

  ```bat
  set SUSO_TEST_URL=https://designer.mysurvey.solutions
  set SUSO_TEST_LOGIN=mon_compte_de_test
  set SUSO_PASSWORD=...
  python tests\integration_designer.py
  ```

  Il crée un questionnaire « excel2suso – test d'intégration … », y envoie l'exemple complet (tous les types), le compile, le met à jour, provoque une erreur pour vérifier qu'elle est rattachée à la bonne ligne, puis l'importe et le renvoie. Code de sortie 0 si tout passe. Le questionnaire reste dans le compte pour inspection.

---

## 9. Organisation du code

Le code est un paquet Python, `excel2suso`, réparti en deux sous-paquets. **`excel2suso/moteur/`** fait tout le travail et ne dépend d'aucune interface : la ligne de commande et l'application de bureau d'excel2suso l'utilisent de la même façon. **`excel2suso/interface/`** ne contient que l'application de bureau d'excel2suso.

### Le parcours d'un envoi

```
Classeur.lire(chemin)                  → Projet          contenu brut des feuilles
Validateur(projet).valider()           → ProjetValide    ou ErreursValidation (une erreur par ligne)
ConstructeurCommandes(projet_valide…)  → [Etape]         commandes du Designer, dans l'ordre
Envoi(client, projet_valide, qid, mode).executer()       envoi via ClientDesigner
```

En Python, depuis le dossier d'excel2suso :

```python
from excel2suso import Classeur, Validateur, ClientDesigner, Envoi

projet = Validateur(Classeur.lire("mon_questionnaire.xlsx")).valider()
client = ClientDesigner("https://designer.mysurvey.solutions", "login", "mot de passe")
qid = client.creer_questionnaire("Enquête ménages", "enquete_menages")
Envoi(client, projet, qid, "nouveau").executer()
```

### `excel2suso/moteur/` — le cœur

| Fichier | Contenu |
|---|---|
| `constantes.py` | Vocabulaire du classeur : types de lignes, colonnes, valeurs admises, modes d'envoi |
| `outils.py` | Petites fonctions de conversion (normalisation, lecture des modalités `1=Oui; 2=Non`…) |
| `projet.py` | **`Projet`** (contenu brut d'un classeur) et **`ProjetValide`** (contenu vérifié, avec ses comptes) |
| `exemple.py` | Le questionnaire d'exemple et ses images |
| `classeur.py` | **`Classeur`** : lecture d'un .xlsx en `Projet`, écriture d'un `Projet` (via **`EcritureClasseur`**) et du modèle |
| `validation.py` | **`Validateur`** : une méthode par feuille (`valider_categories`, `valider_questions`…) ; **`ErreursValidation`** |
| `choix.py` | **`Modalites`** : où sont stockées les modalités d'une question (sur la question ou dans une liste de catégories) |
| `traductions.py` | **`Traductions`** : ce qui est traduisible et vérification de la feuille ; **`RemplissageTraduction`** : remplissage du fichier de traduction du Designer |
| `commandes.py` | **`ConstructeurCommandes`** (annexes puis structure), **`StructureQuestionnaire`** (sections, rosters, textes, variables), **`CommandesQuestion`** (une question), **`Charges`** (formats JSON), **`Etape`**, **`Identifiants`** (stables ou aléatoires) |
| `designer.py` | **`ClientDesigner`** : connexion, création d'un questionnaire, envoi des commandes et des fichiers (avec nouvelles tentatives), lectures (structure, détails, listes complètes, tables, images, compilation) |
| `compilation.py` | **`compiler()`** : compilation par le Designer ; **`Localisateur`** retrouve la ligne du classeur de chaque élément (identifiants stables recalculés, ou nom de variable) |
| `designer_import.py` | **`ImportDesigner`** : lecture complète d'un questionnaire du Designer en `Projet` |
| `headquarters.py` | **`ClientHeadquarters`** (API REST et GraphQL de Headquarters) et **`ImportHeadquarters`** : récupération d'un questionnaire importé sur Headquarters |
| `expressions.py` | **`VerificateurExpressions`** : relecture des expressions C# (équilibre, noms connus, macros, portée des rosters) |
| `apercu.py` | **`Apercu`** : modèle JSON du questionnaire validé, assemblé avec `ressources/apercu.js` (interpréteur des expressions C#, logique de l'entretien, interface) et `ressources/apercu.css` en une page HTML autonome |
| `envoi.py` | **`Envoi`** : un envoi complet selon le mode (nettoyage en mode « remplacer », mise à jour des annexes en mode « ajouter ») |
| `cli.py` | **`LigneDeCommande`** : les options de `excel2suso.py` |
| `pdf/` | Import d'un export PDF du Designer : **`LecturePdf`** (mots, polices, positions, blocs entre les traits), **`Recolleur`** (espaces aux coupures de ligne), **`AnalyseurBlocs`** (en-têtes, questions, textes statiques, variables), `lire_annexes` (catégories et expressions longues), **`ImportPdf`** (imbrication, cascades, catégories, macros) et **`RapportImport`** ; `libelles.py` contient les libellés imprimés par le Designer en français et en anglais |

### `excel2suso/interface/` — l'application de bureau d'excel2suso

L'interface d'excel2suso est coupée en deux. **`interface/modeles/`** contient toute la logique de l'éditeur, sans aucune dépendance graphique : on peut la tester sans écran. **`interface/vues/`** ne fait que l'affichage, avec PySide6.

```
interface/
├── __init__.py          main() : vérifie PySide6, crée la QApplication et la fenêtre
├── modeles/             logique, sans Qt
│   ├── document.py      Document : toutes les feuilles, le fichier, annuler/rétablir (appliquer, annuler, retablir)
│   ├── questions.py     ModeleQuestions : lignes, imbrication, ajout, glisser-déposer, recherche, propositions
│   ├── tableaux.py      TableauEditable et ses modèles : catégories, macros, images, règles, tables, traductions
│   ├── verification.py  Rapport et Probleme : chaque erreur rattachée à sa page et à sa ligne
│   ├── envoi.py         ProcessusEnvoi : connexion, création, envoi ; messages vers l'interface
│   ├── reglages.py      Reglages : ~/.excel2suso.json, fichiers récents
│   ├── trousseau.py     mot de passe dans le trousseau du système (facultatif, module keyring)
│   ├── champs.py        types, champs du formulaire, sections, familles, couleurs ; ConversionLigne
│   └── outils.py        lien → identifiant, collage depuis Excel, ouverture d'un fichier
└── vues/                affichage PySide6
    ├── fenetre.py       FenetrePrincipale : navigation, en-tête, panneau des problèmes, fichiers, raccourcis
    ├── page_accueil.py  PageAccueil
    ├── page_questions.py PageQuestions : ListeQuestions + DelegueQuestion (dessin des lignes), FormulaireLigne
    ├── page_tableau.py  PageTableau (ModeleQtTableau) et ses pages : PageCategories, PageTables, PageImages…
    ├── page_envoi.py    PageEnvoi : étapes, FilEnvoi (QThread), journal
    ├── import_pdf.py    FilImport (QThread), progression, DialogueRapportImport, DialogueImportDesigner
    ├── composants.py    Carte, Puce, Toast (notifications), dialogues
    └── theme.py         palettes claire et sombre, feuille de style Qt
```

Toute modification du document passe par `Document.appliquer(fonction)`. Cette méthode mémorise l'état précédent, ce qui rend chaque action annulable. Après une modification, la page émet le signal `modifie`. La fenêtre relance alors la vérification après une courte pause et distribue le `Rapport` aux pages : chacune a une méthode `marquer_erreurs(rapport)` et une méthode `aller_a(index)`. L'envoi tourne dans un `QThread`. `ProcessusEnvoi` y envoie ses messages (`log`, `progress`, `link`, `done`…), qui arrivent dans la fenêtre par un signal Qt.

### Ajouter une colonne à la feuille « questions »

1. `moteur/constantes.py` : ajoutez-la à `COLONNES` (et à `LISTES_DEROULANTES` si elle a des valeurs fixes).
2. `moteur/validation.py` : vérifiez-la dans `Validateur._ligne`.
3. `moteur/commandes.py` : utilisez-la dans `Charges`, `CommandesQuestion` ou `StructureQuestionnaire`.
4. `moteur/classeur.py` : décrivez-la dans `AIDE`.
5. `interface/modeles/champs.py` : ajoutez-la à `CHAMPS`, aux types concernés dans `CHAMPS_VISIBLES` et à une carte de `SECTIONS_FORMULAIRE`. Pour une colonne propre à certains types, ajoutez aussi une entrée dans `Validateur.OPTIONS_PAR_TYPE`. Le formulaire s'en déduit tout seul.
