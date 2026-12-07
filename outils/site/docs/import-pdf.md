---
titre: Import d'un PDF
resume: Pour un questionnaire auquel vous n'avez pas accès dans le Designer — reçu d'un partenaire, par exemple — excel2suso convertit son export PDF en classeur.
---

## Lancer l'import

Le Designer exporte un questionnaire en PDF (bouton **PDF** de la liste des questionnaires). excel2suso convertit cet export, en français ou en anglais :

- **Application de bureau et application web** : carte **Importer un PDF du Designer** de l'accueil, menu **⋯**, ou glisser le PDF sur la fenêtre. Dans l'application web, le PDF est lu par le navigateur lui-même, sans serveur ni extension. À la première utilisation, le navigateur télécharge les modules de lecture des PDF (environ 6 Mo, connexion nécessaire), puis il les garde pour les fois suivantes, même hors ligne ;
- **Ligne de commande** : `excel2suso nouveau_classeur.xlsx --depuis-pdf export.pdf`.

## Ce qui est repris

Sections, sous-sections, rosters (taille ou liste fixe), toutes les sortes de questions, variables calculées, textes statiques, titres, instructions, conditions, validations et messages (avec les avertissements), filtres, questions critiques, portée, listes de catégories complètes (annexe du PDF) et valeurs spéciales.

**Absents du PDF, donc non repris** : étiquettes de variables, masques de saisie, nombre de décimales, titre des lignes et affichage des rosters, mise en forme des textes statiques, images, traductions, règles critiques, tables de correspondance, et le contenu des macros.

## Le rapport

| Rubrique | Contenu |
|---|---|
| **Comptes** | Sections, sous-sections, rosters, questions et variables, comparés à la page de garde du PDF |
| **À compléter** | Le contenu des macros, que le PDF n'imprime pas ; la feuille `macros` est créée avec leurs noms |
| **Hypothèses** | Rattachement des cascades d'après les codes communs ; libellés en double numérotés ; questions photo « Signature… » en mode signature |
| **À revoir** | Les coupures de mots du PDF où excel2suso a hésité |

!!! tip "Préférer une source plus complète"
    Lorsque le questionnaire est accessible dans un Designer ou sur un serveur Headquarters, préférez ces imports : ils reprennent davantage d'éléments et ne font aucune hypothèse.
