---
titre: Présentation
resume: excel2suso transforme un classeur Excel en questionnaire Survey Solutions. Cette documentation couvre l'installation, la conception du classeur, l'application de bureau, l'envoi au Designer, la reprise de questionnaires existants et la traduction.
---

## Qu'est-ce qu'excel2suso ?

excel2suso est un outil de conception de questionnaires pour **Survey Solutions**, la plateforme de collecte assistée par ordinateur de la Banque mondiale. Vous décrivez le questionnaire dans un classeur — une ligne par question, une colonne par propriété — ou directement dans l'éditeur d'excel2suso. excel2suso vérifie le contenu, crée le questionnaire dans votre compte **Designer**, lance la compilation et rattache chaque erreur éventuelle à la ligne du classeur qui l'a produite.

Le classeur couvre l'ensemble d'un questionnaire : page de couverture, sections, sous-sections, rosters, toutes les sortes de questions, variables calculées, textes statiques, listes de catégories, macros, tables de correspondance, images, règles critiques, réglages, métadonnées et traductions.

::capture verification.png | La fenêtre principale d'excel2suso : arbre du questionnaire, formulaire de la ligne et panneau des problèmes.

## À qui s'adresse-t-il ?

- **Concepteurs de questionnaires** qui préfèrent rédiger et relire dans un tableur, travailler à plusieurs sur un fichier, ou comparer deux versions ligne à ligne.
- **Instituts statistiques et équipes de projet** qui réutilisent des modules d'une enquête à l'autre et veulent un questionnaire reproductible à partir d'un fichier source.
- **Équipes multilingues** qui doivent produire et tenir à jour plusieurs traductions.
- **Équipes techniques** qui automatisent la production ou le contrôle de questionnaires, grâce à la ligne de commande et au module Python.

## Les principes

**Le classeur fait foi.** Le fichier Excel est la source unique du questionnaire. En mode *Mettre à jour*, le contenu du Designer est entièrement recréé à partir du fichier : ce que vous voyez dans le classeur est exactement ce qui se trouve dans le Designer.

**Vérifier avant d'envoyer.** Le classeur est contrôlé avant toute connexion : types, noms de variables, modalités, rosters, cascades, catégories, tables, traductions, et syntaxe des expressions. Chaque problème indique la feuille et la ligne.

**Rien ne transite par un tiers.** excel2suso s'exécute sur votre ordinateur et communique directement avec le Designer ou le serveur Headquarters que vous indiquez. La traduction automatique fonctionne entièrement hors ligne.

**Des identifiants stables.** Les identifiants internes des questions dérivent du questionnaire et du nom de variable. Une nouvelle version envoyée depuis le même classeur conserve les mêmes identifiants, ce qui préserve la continuité des données et des scénarios de test.

## Par où commencer

<div class="cartes-doc">
<a href="installation.html"><b>Installer excel2suso</b><span>Exécutable Windows, paquet pip ou dossier source.</span></a>
<a href="prise-en-main.html"><b>Prise en main</b><span>Un premier questionnaire envoyé au Designer en quelques minutes.</span></a>
<a href="classeur.html"><b>Le classeur</b><span>Les feuilles, les colonnes et leurs règles.</span></a>
<a href="import-designer.html"><b>Partir d'un questionnaire existant</b><span>Import depuis le Designer, Headquarters, un PDF ou un formulaire ODK / KoboToolbox.</span></a>
</div>

!!! warning "Outil non officiel"
    Le Designer n'offre pas d'import de questionnaire aux utilisateurs. excel2suso utilise donc l'interface de programmation interne qu'emploie l'application web du Designer. Cette interface n'est pas documentée publiquement et peut évoluer lors d'une mise à jour du Designer. excel2suso n'est pas affilié à la Banque mondiale.
