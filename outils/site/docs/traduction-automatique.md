---
titre: Traduction automatique hors ligne
resume: excel2suso traduit chaque ligne de la feuille des traductions sur votre ordinateur, sans connexion et sans service en ligne, à partir de modèles libres installés une fois pour toutes.
---

## Principe

La traduction automatique utilise les modèles libres du projet Argos Translate, exécutés localement par CTranslate2 et SentencePiece. Aucun texte ne quitte l'ordinateur. Chaque module traduit d'une langue vers une autre ; le français et les autres langues passent par l'anglais (français → anglais → espagnol, par exemple).

## Traduire

1. Sur la page **Traductions**, ajoutez les langues voulues (**🌐 Ajouter une langue…**).
2. Cliquez sur **🌍 Traduire**. Si la feuille est vide, elle est d'abord préremplie.
3. Vérifiez la langue du questionnaire et cochez les colonnes à remplir. Chaque langue indique « prête, hors ligne » ou le module qui manque.
4. Lancez la traduction. Elle s'exécute en arrière-plan ; **Arrêter** l'interrompt après le lot en cours.

::capture traduire.png | Choix des langues : l'espagnol est traduit en passant par l'anglais. | etroite

Les cellules déjà remplies sont conservées, sauf si vous cochez **Remplacer aussi les traductions déjà saisies**. L'ensemble de la traduction forme une seule étape d'annulation (Ctrl+Z).

::capture traductions_auto.png | Traductions anglaise et espagnole remplies automatiquement, hors ligne.

### Ce qui est préservé

| Élément | Exemple |
|---|---|
| Substitutions | `%nom_membre%` |
| Balises de mise en forme | `<b>Important :</b>` |
| Macros | `$adulte` |
| Codes de réponse | `@optioncode` |
| Lignes et phrases | Les retours à la ligne et la découpe en phrases sont respectés |

Si un élément protégé n'a pas pu être placé automatiquement, la ligne est traduite morceau par morceau et signalée « à vérifier » ; la sélection se place sur la première de ces lignes à la fin de la traduction.

!!! warning "Relecture indispensable"
    Une traduction automatique est un premier jet. Faites relire chaque langue par un locuteur, en particulier les termes techniques, les noms de lieux et les libellés courts, avant tout déploiement.

## Langues proposées

| Langue | Nom affiché | Module à partir de l'anglais |
|---|---|---|
| Anglais | English | `fr_en` (depuis le français) |
| Espagnol | Español | `en_es` |
| Portugais | Português | `en_pt` (Brésil : `en_pb`) |
| Arabe | العربية | `en_ar` |
| Swahili | Kiswahili | `en_sw` |
| Russe | Русский | `en_ru` |
| Persan | فارسی | `en_fa` |
| Ourdou | اردو | `en_ur` |
| Hindi | हिन्दी | `en_hi` |
| Bengali | বাংলা | `en_bn` |
| Turc | Türkçe | `en_tr` |
| Ukrainien | Українська | `en_uk` |
| Vietnamien | Tiếng Việt | `en_vi` |
| Chinois | 中文 | `en_zh` |
| Allemand, Italien, Néerlandais | Deutsch, Italiano, Nederlands | `en_de`, `en_it`, `en_nl` |
| Thaï, Japonais, Coréen | ไทย, 日本語, 한국어 | `en_th`, `en_ja`, `en_ko` |

Une langue absente de cette liste (langue nationale ou locale, par exemple) s'ajoute en tapant son nom ; elle se traduit alors à la main.

## Installer les modules de langue

Les modules se téléchargent **une seule fois**, depuis n'importe quel ordinateur connecté, puis s'installent sans connexion (une clé USB suffit).

| Paquet | Contenu | Taille |
|---|---|---|
| `excel2suso-langues-essentielles.zip` | Français ↔ anglais, puis espagnol, portugais, arabe et swahili | ≈ 450 Mo |
| `excel2suso-langues-toutes` | Les 22 modules | ≈ 2,1 Go |
| `translate-xx_yy-*.argosmodel` | Un module isolé | 65 à 200 Mo |

Pour un questionnaire en français, le module **français → anglais** est toujours nécessaire, plus un module **anglais → langue** par langue voulue.

**Installation**, au choix :

- **Gestionnaire de langues → Modules → Installer des modules…**, puis sélection des fichiers `.argosmodel` ou du zip ;
- **Version Windows** : copier les fichiers dans un dossier `langues` placé à côté de `excel2suso.exe` (disponibles pour tous les comptes de l'ordinateur) ;
- **Ligne de commande** : `excel2suso --installer-langues DOSSIER_OU_FICHIERS`.

::capture langues_modules.png | Les modules installés, leur version, leur taille et leur origine. | etroite

Le bouton **Copier les liens manquants** copie l'adresse de téléchargement des modules qui manquent pour les langues du questionnaire.

## En ligne de commande

```bash
excel2suso --installer-langues excel2suso-langues-essentielles.zip
excel2suso --langues                                  # modules installés
excel2suso enquete.xlsx --traduire English,Español     # préremplit, traduit, enregistre
excel2suso enquete.xlsx --traduire English --ecraser-traductions --langue-source fr
```

Les modules installés depuis excel2suso sont rangés dans `.excel2suso/langues`, dans votre dossier personnel ; la variable d'environnement `EXCEL2SUSO_LANGUES` permet d'en choisir un autre.
