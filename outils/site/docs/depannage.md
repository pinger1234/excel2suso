---
titre: Dépannage
resume: Les messages les plus fréquents, leur cause et la conduite à tenir, ainsi que les limites connues.
---

## Messages fréquents

| Message | Cause probable | Que faire |
|---|---|---|
| `ligne N : …` ou `feuille X, ligne N : …` | Erreur dans le classeur | Corriger la ligne indiquée et relancer |
| `connexion refusée` | Identifiants incorrects, double authentification ou captcha | Vérifier les identifiants ; un compte à double authentification ne peut pas être utilisé |
| `… refusé (HTTP 406) : …` | Le Designer a rejeté une commande (variable réservée, texte trop long, combinaison non permise) | Corriger la ligne indiquée, puis relancer en mode Mettre à jour |
| `ce questionnaire n'a pas de page de couverture` | Ligne `couverture` sur un ancien questionnaire | Utiliser `portee` = `identification` dans une section ordinaire |
| `HTTP 403` / `vous n'avez pas accès` | Pas de droit d'écriture sur ce questionnaire | Vérifier qu'il vous appartient ou qu'il vous est partagé en écriture |
| `Designer injoignable` | Pas de connexion, ou adresse erronée | Vérifier l'adresse et la connexion |
| `bloqué par le pare-feu du serveur du Designer` | Le pare-feu placé devant le Designer a pris l'envoi d'un fichier pour une attaque ; la requête n'a pas atteint le Designer | Une image bloquée est sautée et le reste est envoyé. Ajoutez-la à la main dans le Designer (panneau Images) ; une image SVG, enregistrez-la en PNG. Si le Designer la refuse aussi, signalez-le au support de Survey Solutions avec la référence indiquée |
| `section temporaire … n'a pas pu être supprimée` | Le Designer refuse de supprimer la dernière section | Supprimer à la main la section « excel2suso (temporaire) » |
| Erreurs de compilation | Syntaxe d'une condition, validation, expression ou macro | Cliquer sur l'erreur, corriger, renvoyer en mode Mettre à jour |
| `Connexion interrompue … nouvelle tentative` | Coupure réseau passagère | Aucune action : la reprise est automatique ; après 4 échecs, relancer en mode Mettre à jour |
| `Modèle de traduction manquant` | Module de langue absent | Installer le module indiqué (gestionnaire de langues) |

## Bonnes pratiques

- Attendez la pastille **✓ Prêt à envoyer**, ou lancez `--dry-run`, avant chaque envoi.
- Testez un nouveau classeur sur un questionnaire de brouillon avant de mettre à jour un questionnaire en production.
- Conservez le classeur sous contrôle de version : il est la source du questionnaire.

## Limites connues

- **Scénarios de test** : ils s'enregistrent dans le Web Tester et ne peuvent pas être créés par excel2suso. Les scénarios existants ne sont jamais supprimés.
- **Traduction des catégories** : elle s'appuie sur le modèle de traduction du Designer, qui nomme lui-même les feuilles de catégories. Si ce nommage change, le journal d'envoi signale les textes non placés.
- **Images** : elles s'attachent aux textes statiques et aux catégories, comme dans le Designer. Pour illustrer une modalité, passez par une liste de la feuille `categories`.
- **Questions liées** : le Designer vérifie la cible à la compilation (type de question, niveau de roster).
- **Interface du Designer** : excel2suso utilise l'interface interne du Designer, qui peut évoluer.
