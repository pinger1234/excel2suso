---
titre: Prise en main
resume: Ce parcours mène d'un classeur vierge à un questionnaire compilé dans le Designer. Comptez une dizaine de minutes.
---

## 1. Ouvrir l'exemple

Lancez excel2suso. Au premier démarrage, une visite guidée en trois écrans présente la démarche ; terminez-la par **Partir de l'exemple**. Vous pouvez aussi cliquer sur la carte **Partir de l'exemple** de l'accueil.

L'exemple est un questionnaire ménage complet : page de couverture, sections, roster des membres, questions de tous types, cascade région → commune, liste de catégories illustrée, macro, table de correspondance, règle critique et traduction anglaise. Il sert de référence pour chaque fonctionnalité.

::capture accueil.png | L'accueil : reprise des derniers classeurs et points de départ.

## 2. Parcourir et modifier

La page **Questions** présente l'arbre du questionnaire à gauche et le formulaire de la ligne sélectionnée à droite.

- Sélectionnez une ligne pour afficher ses propriétés. Seuls les champs utiles au type de la ligne apparaissent.
- **＋ Ajouter** (Ctrl+N) insère une ligne sous la sélection ; un roster ou une sous-section arrive avec sa ligne de fermeture.
- Glissez une ligne pour la déplacer, ou utilisez Alt+↑ / Alt+↓.

Chaque modification est vérifiée immédiatement. Une erreur s'affiche en rouge dans l'arbre, dans un bandeau en haut du formulaire et dans le panneau des problèmes en bas de la fenêtre.

## 3. Vérifier

La pastille en haut de la fenêtre résume l'état du classeur : **✓ Prêt à envoyer** ou **⚠ N problème(s)**. Un clic sur un problème ouvre la bonne page à la bonne ligne ; **F8** passe au suivant.

!!! tip "Bon réflexe"
    Attendez la pastille **✓ Prêt à envoyer** avant chaque envoi. En ligne de commande, l'option `--dry-run` fait la même vérification sans rien envoyer.

## 4. Envoyer au Designer

1. Ouvrez la page **Envoyer** (Ctrl+E).
2. Saisissez l'adresse du Designer (par défaut `https://designer.mysurvey.solutions`), votre identifiant et votre mot de passe, puis **Tester la connexion**.
3. Choisissez **Nouveau questionnaire** et indiquez un titre ; la variable est proposée automatiquement.
4. Cliquez sur **🚀 Envoyer vers le Designer**.

L'envoi prend de quelques secondes à quelques minutes. À la fin, excel2suso lance la compilation : une pastille **✓ Compilation réussie** confirme que le questionnaire est prêt à être testé dans le Web Tester.

::capture envoi.png | La page Envoyer : connexion, destination, contenu et envoi.

## 5. Faire évoluer le questionnaire

Modifiez le classeur, puis renvoyez-le. Après une création, la page Envoyer passe d'elle-même en mode **Mettre à jour** sur ce questionnaire : le contenu est recréé à l'identique du fichier, sans doublon, et les identifiants des questions restent les mêmes.

## Et ensuite

<div class="cartes-doc">
<a href="questions.html"><b>Référence des types et colonnes</b><span>Tout ce que peut contenir la feuille questions.</span></a>
<a href="expressions.html"><b>Conditions et validations</b><span>Écrire des expressions fiables.</span></a>
<a href="traductions.html"><b>Traduire le questionnaire</b><span>Préremplir, traduire hors ligne, relire.</span></a>
<a href="envoi.html"><b>Modes d'envoi</b><span>Nouveau, mettre à jour, ajouter.</span></a>
</div>
