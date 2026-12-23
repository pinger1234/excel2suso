---
titre: Envoyer au Designer
resume: L'envoi crée ou met à jour le questionnaire dans votre compte Designer, puis lance sa compilation. Les erreurs reviennent rattachées aux lignes du classeur.
---

## Connexion

Indiquez l'adresse du Designer (`https://designer.mysurvey.solutions`, ou celle d'un Designer installé par votre organisation), votre identifiant et votre mot de passe. **Tester la connexion** vérifie les identifiants sans rien envoyer.

- L'adresse et l'identifiant sont mémorisés.
- Le mot de passe n'est **jamais** écrit dans un fichier d'excel2suso. La case **Se souvenir du mot de passe sur cet ordinateur** (cochée par défaut) le confie au Gestionnaire d'identification Windows, au Trousseau macOS ou au Secret Service ; il est **oublié après 2 jours sans utilisation** et redemandé ensuite. Chaque connexion réussie repousse l'échéance ; décocher la case l'efface aussitôt. Même règle pour Headquarters, dans l'application de bureau comme dans l'application web.

!!! warning "Double authentification"
    Un compte Designer protégé par une double authentification ou un captcha ne peut pas être utilisé par excel2suso.

## Les trois modes

| Mode | Effet | Renvoyer le même fichier |
|---|---|---|
| **Nouveau questionnaire** | Crée un questionnaire et le remplit | — |
| **Mettre à jour** | Supprime le contenu du questionnaire puis le recrée à partir du fichier : sections, couverture, catégories, macros, tables, traductions | Donne exactement le même questionnaire, **sans doublon** |
| **Ajouter à la fin** | Ajoute le contenu du fichier ; met à jour les catégories, macros, tables, images et traductions de même nom | Crée des doublons de questions |

Inutile de supprimer l'ancienne version avant d'envoyer la nouvelle :

- **Chaque classeur retient son questionnaire.** Après le premier envoi, le classeur est lié au questionnaire créé : en le rouvrant, la page Envoyer passe d'elle-même en **Mettre à jour** sur ce questionnaire. Un autre classeur ne reprend jamais ce lien par erreur.
- **Choisir…** ouvre la liste de vos questionnaires du Designer (les vôtres et ceux partagés avec vous), avec une **recherche** par titre ; plus besoin de copier le lien.
- **Pas de copie par erreur.** En mode **Nouveau questionnaire**, si votre compte a déjà un questionnaire du même titre, excel2suso propose de le **mettre à jour** plutôt que d'en créer un second.
- **Aucun reste.** Après une mise à jour, excel2suso relit le questionnaire et supprime tout ce qui ne vient pas de cet envoi (section, élément de la couverture, catégories, macro, table, traduction, image ou règle d'une version précédente) ; le journal indique ce qui a été retiré.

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
