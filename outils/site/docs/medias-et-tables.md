---
titre: Images et tables de correspondance
resume: Joindre des images, sons, vidéos ou PDF au questionnaire, et déclarer des tables de correspondance utilisables dans les expressions.
---

## Feuille images

| nom | fichier |
|---|---|
| logo | images/logo.png |
| toit_tole | images/toit_tole.jpg |

- **Formats acceptés** : jpg, png, gif, bmp, svg, mp3, wav, mp4 et pdf.
- Un chemin relatif part du dossier du classeur : conservez le dossier `images/` à côté du fichier Excel.
- Une image s'utilise dans la colonne `image` d'un **texte statique**, ou d'une **catégorie** (réponse illustrée).

Dans l'application, la page **Images** permet d'ajouter plusieurs fichiers à la fois, de changer un fichier et d'afficher un aperçu. Les chemins sont enregistrés relativement au classeur quand c'est possible.

## Tables de correspondance

Une table de correspondance associe à un code des valeurs numériques, consultables dans les expressions. Chaque table occupe une feuille nommée `table_<nom>` :

| rowcode | min | max |
|---|---|---|
| 1 | 150 | 400 |
| 2 | 200 | 550 |

- La première colonne s'appelle `rowcode` et contient des entiers uniques.
- Les autres colonnes sont numériques et portent des noms de variables valides.
- Utilisation dans une expression : `prix[region.Value].max`.

Dans l'application, la page **Tables** gère plusieurs tables (menu **Gérer ▾** : créer, renommer, supprimer, ajouter ou retirer une colonne). Un collage depuis Excel qui commence par la ligne d'en-têtes `rowcode…` remplace la table entière, après confirmation.
