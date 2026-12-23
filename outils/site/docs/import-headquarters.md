---
titre: Récupération depuis Headquarters
resume: Récupérez un questionnaire déployé sur votre serveur Headquarters, même s'il n'est pas, ou plus, dans votre compte Designer. Headquarters conserve le questionnaire complet de chaque version importée.
---

## Lancer la récupération

**Application** : carte **Récupérer depuis Headquarters…** de l'accueil, ou menu **⋯**.

1. Indiquez l'adresse du serveur, l'espace de travail (`primary` par défaut) et un compte.
2. Cliquez sur **Afficher les questionnaires**.
3. Choisissez le questionnaire et sa version, puis **Récupérer**.

::capture import_headquarters.png | La récupération depuis Headquarters. | etroite

**Ligne de commande** :

```bash
# lister les questionnaires et leurs versions
excel2suso x.xlsx --depuis-headquarters https://monserveur.mysurvey.solutions --login MON_COMPTE_API

# récupérer une version (sans $version : la plus récente)
excel2suso enquete.xlsx --depuis-headquarters https://monserveur.mysurvey.solutions \
    --login MON_COMPTE_API --questionnaire 1f2e3d4c5b6a79881726354a5b6c7d8e$3
```

`--espace NOM` choisit un autre espace de travail.

## Compte à utiliser

De préférence un compte **administrateur** du serveur ; à défaut, un compte **utilisateur API** de l'espace de travail (Headquarters → Équipes et rôles → Utilisateurs API). Les comptes superviseur, enquêteur et observateur n'ont pas accès aux interfaces nécessaires. Le mot de passe est gardé chiffré 2 jours au plus après sa dernière utilisation si la case **Se souvenir du mot de passe** est cochée, jamais sinon. Le champ **Rechercher** filtre la liste des questionnaires (titre, variable, version, identifiant ; accents et majuscules ignorés).

!!! note "Aucune connexion de tablette"
    excel2suso utilise uniquement les interfaces publiques et le site de Headquarters. Il ne se fait jamais passer pour une tablette d'enquêteur ou de superviseur.

## Ce qui est repris

**Dans tous les cas** : sections, rosters, questions de tous types et leurs options, conditions, validations avec leur gravité, instructions, étiquettes, masques, cascades, liaisons, listes de réponses complètes, listes de catégories, variables calculées avec leur expression, textes statiques, macros avec leur contenu, règles critiques, réglages, métadonnées, et la traduction des questions et des réponses.

**Compléments automatiques** :

| Élément | Avec un compte administrateur | Si le questionnaire est aussi dans votre Designer |
|---|---|---|
| Traductions complètes (sections, instructions, messages, textes statiques) | Oui, lues dans les PDF traduits conservés par Headquarters | Oui |
| Images des textes statiques | Oui, en qualité réduite | Oui, en pleine qualité |
| Images des réponses | Non | Oui |
| Tables de correspondance | Non | Oui |

Le questionnaire porte le même identifiant sur Headquarters et dans le Designer. Si vos identifiants du Designer sont connus d'excel2suso (trousseau, ou saisis sur la page Envoyer pendant la session) et que le questionnaire vous est accessible, les tables, images et traductions y sont prises. En ligne de commande, fournissez-les par les variables `SUSO_DESIGNER_LOGIN` et `SUSO_DESIGNER_PASSWORD` (et `SUSO_DESIGNER_URL` pour un autre Designer).

Le classeur récupéré se renvoie dans le Designer en mode **Nouveau questionnaire**, avec le titre et la variable préremplis.
