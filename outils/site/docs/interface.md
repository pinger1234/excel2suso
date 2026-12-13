---
titre: L'application de bureau
resume: L'application de bureau réunit l'édition du questionnaire, la vérification continue, l'envoi au Designer et la traduction dans une seule fenêtre.
---

## La fenêtre

::capture verification.png | La page Questions, avec un problème signalé et sa suggestion de correction.

| Zone | Contenu |
|---|---|
| **Barre latérale** | Accueil, pages de rédaction (Questions, Catégories, Macros, Tables, Images, Règles critiques, Traductions) et Envoyer ; un badge ⚠ indique le nombre de problèmes d'une page |
| **En-tête** | Nom du fichier (• s'il n'est pas enregistré), pastille d'état, annuler ↶ / rétablir ↷, ▶ Aperçu, Enregistrer, menu ⋯ et Envoyer → |
| **Panneau des problèmes** | Toutes les erreurs du classeur et de la dernière compilation ; un clic mène à la ligne, **F8** passe au suivant |

Le thème clair ou sombre se choisit en bas de la barre latérale.

## Démarrage et accueil

Au lancement, un écran de démarrage indique l'étape en cours, puis excel2suso rouvre le dernier classeur utilisé. Au tout premier lancement, une visite guidée en trois écrans présente la démarche ; elle se relance par **⋯ → Visite guidée**.

L'accueil propose de **reprendre** les cinq derniers classeurs et huit points de départ : nouveau questionnaire, ouvrir un classeur, partir de l'exemple, télécharger le modèle Excel, importer depuis le Designer, récupérer depuis Headquarters, importer un PDF et convertir un formulaire ODK / KoboToolbox. Un classeur `.xlsx`, un formulaire XLSForm ou un PDF du Designer peut aussi être déposé n'importe où sur la fenêtre : un formulaire ODK / KoboToolbox est reconnu et converti.

## La page Questions

À gauche, l'arbre du questionnaire montre l'imbrication des groupes ; chaque type a sa pastille. À droite, le formulaire est organisé en cartes — *Essentiel*, *Réponses*, *Roster*, *Logique*, *Présentation et export* — et n'affiche que les champs utiles au type de la ligne. Les listes proposent les valeurs possibles : questions pouvant dimensionner un roster, parents de cascade, cibles de liaison, listes de catégories, images.

::capture choix.png | Une question à choix unique en liste déroulante, affichée en liste jusqu'à 20 réponses.

| Action | Commande |
|---|---|
| Ajouter une ligne | **＋ Ajouter** ou Ctrl+N |
| Dupliquer | **⧉ Dupliquer** ou Ctrl+D (nouvelle variable : `age_2`…) |
| Supprimer | **🗑** ou Suppr |
| Déplacer | Glisser-déposer, ou Alt+↑ / Alt+↓ |
| Rechercher | Ctrl+F : texte, variable, type, expression ou modalité |
| Insérer un nom existant | Tapez le début du nom, `$` (macro) ou `%` (substitution), ou Ctrl+Espace ; voir [Expressions](expressions.html#autocompletion-des-noms) |

## Les pages en tableau

Catégories, Macros, Tables, Images, Règles critiques et Traductions se manipulent comme un tableur : frappe directe ou double-clic pour modifier, **Ctrl+V** pour coller des cellules copiées dans Excel (les lignes manquantes sont ajoutées), **Ctrl+C**, **Suppr**, **Ctrl+Entrée** pour une nouvelle ligne. Les lignes en erreur sont signalées par ⚠ et un message au survol.

Une page encore vide affiche une courte explication et la première action à réaliser.

## Annuler, enregistrer

- **Ctrl+Z / Ctrl+Y** annulent et rétablissent toute modification, sur toutes les pages : saisie, ajout, collage, préremplissage, traduction automatique.
- **Ctrl+S** enregistre, **Ctrl+Shift+S** enregistre sous. Un fichier ouvert dans Excel est signalé.
- En quittant ou en changeant de fichier, excel2suso propose d'enregistrer.

## Activité et notifications

Pendant un envoi, une compilation ou une traduction, le logo de l'en-tête s'anime ; un clic ramène à la page concernée. À la fin, une pastille ✓ ou ✗ s'affiche quelques secondes. Si la fenêtre est en arrière-plan, une notification du système donne le résultat et l'icône clignote dans la barre des tâches.

## Intégration à Windows

**⋯ → « Ouvrir avec excel2suso » sur les fichiers Excel** ajoute cette commande au clic droit des fichiers `.xlsx`, pour votre compte uniquement. Excel reste le programme par défaut ; la même entrée retire la commande.

## Raccourcis clavier

| Raccourci | Action |
|---|---|
| Ctrl+O / Ctrl+S / Ctrl+Shift+S | Ouvrir / enregistrer / enregistrer sous |
| Ctrl+Shift+N | Nouveau questionnaire |
| Ctrl+Z / Ctrl+Y | Annuler / rétablir |
| Ctrl+1 … Ctrl+9 | Aller à une page |
| Ctrl+E | Page Envoyer |
| F5 | [Aperçu interactif](apercu.html) |
| F8 | Problème suivant |
| F1 | Aide et raccourcis |
| Ctrl+N, Ctrl+D, Suppr, Alt+↑/↓, Ctrl+F | Questions : ajouter, dupliquer, supprimer, déplacer, rechercher |
| Ctrl+V, Ctrl+C, Suppr, Ctrl+Entrée | Tableaux : coller, copier, effacer, nouvelle ligne |
| Ctrl+Espace, ↑/↓, Entrée ou Tab, Échap | Saisie : noms existants, choisir, insérer, fermer |

Les réglages (adresse du Designer, identifiant, fichiers récents, thème) sont enregistrés dans `.excel2suso.json`, dans votre dossier personnel.
