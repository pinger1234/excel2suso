---
titre: Sécurité et confidentialité
resume: excel2suso s'exécute sur votre poste et ne communique qu'avec les serveurs Survey Solutions que vous indiquez. Cette page détaille les données traitées et les échanges réseau.
---

## Échanges réseau

| Destination | Quand | Contenu |
|---|---|---|
| Le Designer que vous indiquez | Connexion, envoi, compilation, import | Identifiants, contenu du questionnaire |
| Le serveur Headquarters que vous indiquez | Récupération d'un questionnaire | Identifiants, lecture du questionnaire |
| Aucune autre | — | — |

La traduction automatique s'exécute entièrement sur votre ordinateur. excel2suso n'envoie ni statistiques d'usage, ni rapport d'erreur, ni aucune donnée à son auteur ou à un tiers.

## Mots de passe

- Le mot de passe n'est **jamais** écrit dans un fichier d'excel2suso. S'il est gardé (case « Se souvenir du mot de passe »), c'est chiffré, par le trousseau du système ou par le navigateur, et il est **oublié après 2 jours sans utilisation**.
- Sur demande, il est confié au **trousseau sécurisé du système** : Gestionnaire d'identification Windows ou Trousseau macOS. Décocher la case l'en retire.
- En ligne de commande, il est demandé au clavier, ou lu dans la variable d'environnement `SUSO_PASSWORD`.

## Données conservées sur le poste

| Fichier | Contenu |
|---|---|
| `.excel2suso.json` (dossier personnel) | Adresse du Designer et de Headquarters, identifiant, fichiers récents, dernier questionnaire, thème ; jamais de mot de passe |
| `.excel2suso/langues/` (dossier personnel) | Modules de traduction installés |
| Vos classeurs et le dossier `images/` | Aux emplacements que vous choisissez |

## Données des enquêtes

excel2suso sert à concevoir des questionnaires. Il ne collecte ni ne traite les réponses des enquêtes, recueillies par Survey Solutions sur les tablettes des enquêteurs.

Voir aussi la [politique de confidentialité](../confidentialite.html).
