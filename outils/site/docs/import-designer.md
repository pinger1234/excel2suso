---
titre: Import depuis le Designer
resume: La méthode de référence pour reprendre un questionnaire de votre compte Designer, ou partagé avec vous. Rien n'est deviné : tout est lu directement dans le Designer.
---

## Lancer l'import

- **Application** : carte **Importer depuis le Designer…** de l'accueil, ou menu **⋯**. Indiquez vos identifiants et le lien du questionnaire, puis l'emplacement du classeur.
- **Ligne de commande** :

```bash
excel2suso nouveau_classeur.xlsx --login MON_LOGIN \
    --depuis-designer https://designer.mysurvey.solutions/q/details/0f1e2d3c4b5a69788796a5b4c3d2e1f0
```

::capture import_designer.png | La fenêtre d'import depuis le Designer. | etroite

## Ce qui est repris

| Élément | Repris |
|---|---|
| Sections, sous-sections, page de couverture | Oui, avec conditions et masquage |
| Rosters | Oui : taille, affichage, titre des lignes |
| Questions de tous types | Oui, avec leurs options (masques, décimales, valeurs spéciales, portée…) |
| Listes de réponses | Oui, **complètes**, au-delà de ce que l'éditeur du Designer affiche |
| Cascades et liaisons | Oui, avec la question parente |
| Variables calculées | Oui, avec expression, type et étiquette |
| Textes statiques | Oui, avec leurs images |
| Listes de catégories | Oui, réponses illustrées comprises |
| Macros | Oui, **avec leur contenu** |
| Tables de correspondance | Oui |
| Images | Oui, enregistrées dans `images/` à côté du classeur |
| Traductions | Oui, y compris les titres des groupes |
| Règles critiques | Oui, nommées `regle_1`, `regle_2`… |
| Réglages et métadonnées | Oui, dans la feuille `parametres` |

Le classeur obtenu se renvoie tel quel en mode **Mettre à jour** : excel2suso se positionne de lui-même sur ce questionnaire. Seuls les scénarios de test du Web Tester, qui ne font pas partie du questionnaire, ne sont pas repris.

## Le rapport d'import

À la fin, un rapport indique ce qui a été lu et les rares points à vérifier.

::capture rapport.png | Le rapport d'import : comptes, points à compléter, hypothèses et points à revoir. | etroite
