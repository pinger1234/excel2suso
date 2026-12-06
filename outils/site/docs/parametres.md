---
titre: Réglages et métadonnées
resume: La feuille parametres, facultative, porte les réglages généraux du questionnaire et les métadonnées affichées dans le Designer.
---

## Format

Deux colonnes, `parametre` et `valeur`, une ligne par paramètre. Les paramètres absents ne sont pas modifiés dans le Designer. Les imports depuis le Designer et Headquarters remplissent cette feuille.

## Réglages

| parametre | valeur | Effet |
|---|---|---|
| `masquer_si_desactive` | `oui` | Tout élément désactivé est caché, et non grisé, dans l'ensemble du questionnaire |
| `langue_par_defaut` | ex. `Français` | Nom de la langue d'origine, affiché à côté des traductions |

## Métadonnées

Elles correspondent à la fenêtre **Paramètres → Métadonnées** du Designer.

| parametre | Contenu |
|---|---|
| `sous_titre` | Sous-titre du questionnaire |
| `type_etude` | Type d'étude, par exemple `HouseholdSurvey`, `LaborForceSurvey`, `AgriculturalSurvey`, `PopulationAndHousingCensus` |
| `version`, `notes_version` | Version et notes de version |
| `nature_donnees` | Nature des données |
| `pays`, `annee`, `langue` | Pays, année (4 chiffres), langue de l'enquête |
| `couverture`, `univers`, `unite_analyse` | Couverture géographique, univers, unité d'analyse |
| `investigateur_principal`, `financement`, `consultant` | Responsables de l'enquête |
| `mode_collecte` | `Capi`, `Cati`, `FaceToFace`, `Mail`, `FocusGroup`, `Internet` ou `Other` |
| `notes`, `mots_cles` | Notes libres et mots-clés |

Une clé inconnue, un type d'étude, un mode de collecte ou une année invalides sont signalés avant l'envoi.
