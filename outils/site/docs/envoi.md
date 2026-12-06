---
titre: Envoyer au Designer
resume: L'envoi crée ou met à jour le questionnaire dans votre compte Designer, puis lance sa compilation. Les erreurs reviennent rattachées aux lignes du classeur.
---

## Connexion

Indiquez l'adresse du Designer (`https://designer.mysurvey.solutions`, ou celle d'un Designer installé par votre organisation), votre identifiant et votre mot de passe. **Tester la connexion** vérifie les identifiants sans rien envoyer.

- L'adresse et l'identifiant sont mémorisés.
- Le mot de passe n'est **jamais** écrit dans un fichier. La case **Mémoriser le mot de passe dans le trousseau sécurisé du système** le confie au Gestionnaire d'identification Windows ou au Trousseau macOS ; décocher la case l'en retire.

!!! warning "Double authentification"
    Un compte Designer protégé par une double authentification ou un captcha ne peut pas être utilisé par excel2suso.

## Les trois modes

| Mode | Effet | Renvoyer le même fichier |
|---|---|---|
| **Nouveau questionnaire** | Crée un questionnaire et le remplit | — |
| **Mettre à jour** | Supprime le contenu du questionnaire puis le recrée à partir du fichier : sections, couverture, catégories, macros, tables, traductions | Donne exactement le même questionnaire, **sans doublon** |
| **Ajouter à la fin** | Ajoute le contenu du fichier ; met à jour les catégories, macros, tables, images et traductions de même nom | Crée des doublons de questions |

Le mode **Mettre à jour** recrée tout à chaque envoi. C'est la seule façon de garantir que le questionnaire correspond exactement au fichier, y compris après des modifications faites à la main dans le Designer. Les identifiants des questions restent stables d'un envoi à l'autre : un questionnaire déjà déployé sur Headquarters reconnaît les mêmes questions dans la nouvelle version.

!!! warning "Modifications manuelles"
    Le mode Mettre à jour efface ce qui a été modifié à la main dans le Designer. L'historique du Designer permet de revenir à une version précédente. Les scénarios de test ne sont jamais supprimés.

## Déroulement de l'envoi

1. **Vérification** du classeur ; l'envoi est impossible tant qu'il reste une erreur.
2. **Envoi des commandes**, dans cet ordre : images, listes de catégories, macros, tables, règles critiques, page de couverture, sections et questions, titres des lignes de rosters, traductions.
3. **Reprise automatique** : une commande interrompue par une coupure réseau est retentée jusqu'à quatre fois (après 2, 5 puis 15 secondes).
4. **Compilation** par le Designer, comme avec le bouton COMPILE.

Une barre de progression et un journal suivent chaque étape. **Arrêter** interrompt l'envoi entre deux commandes ; relancez ensuite en mode Mettre à jour.

## Compilation et erreurs

La pastille finale indique **✓ Compilation réussie** ou **✗ N erreur(s)**. Chaque erreur est placée dans le panneau des problèmes, rattachée à la ligne du classeur : un clic y mène. Corrigez, renvoyez en mode Mettre à jour, et la compilation est relancée.

::capture compilation.png | Une erreur de compilation WB0017 rattachée à la question concernée.

**⚙ Compiler** relance la compilation seule, sans rien envoyer — utile après une modification faite dans le Designer. **↗ Ouvrir dans le Designer** ouvre le questionnaire dans le navigateur.
