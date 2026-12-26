---
titre: Notes de version
resume: Les évolutions d'excel2suso, version par version.
---

## 2.2.0

- **Survey Solutions ⇄ KoboToolbox**, dans les deux sens, depuis l'application de bureau, l'application web et la ligne de commande. **Exporter en XLSForm** écrit le formulaire avec ses tables et images. **Envoyer vers KoboToolbox** crée ou remplace le formulaire de votre compte, fichiers joints compris, puis le déploie. **Récupérer depuis KoboToolbox** convertit un formulaire de votre compte en questionnaire, avec ses fichiers. Les expressions C# font l'aller et retour sans perte (colonne `excel2suso_csharp`). Ce qui n'a pas d'équivalent est listé à la fin. Voir [Vers KoboToolbox et ODK](kobotoolbox.html).
- **Import ODK / XLSForm enrichi** : questions liées (`select_one ${question}`), `count-selected`, `indexed-repeat`, `pulldata()` avec ses tables, `select_one_from_file`, images des notes, dates par défaut.
- **Mise à jour sans doublon ni reste.** Il n'est plus nécessaire de supprimer l'ancienne version avant d'envoyer la mise à jour. Chaque classeur retient son questionnaire. Un balayage final retire tout reste d'une version précédente (sections, couverture, annexes). En **Nouveau questionnaire**, un titre déjà présent dans votre compte propose la mise à jour au lieu de créer une copie. Les listes de catégories et les traductions déjà présentes sont mises à jour sur place, comme le fait l'éditeur du Designer : plus aucune ligne en double dans les listes, et une liste déjà doublée par une version précédente est réparée à la prochaine mise à jour.
- **Images et pare-feu du Designer** : les images sont envoyées sous la forme qu'utilise l'éditeur du Designer, avec un nom de fichier sans accent ni apostrophe et sans leurs métadonnées textuelles (XMP, commentaires ; pixels inchangés). Si le pare-feu du serveur bloque une image, elle est sautée et le reste du questionnaire est envoyé ; le message nomme l'image et la référence du blocage, au lieu de la page HTML du pare-feu.
- **Correction** : l'import depuis le Designer, ainsi que l'envoi et la récupération KoboToolbox, ne s'arrêtent plus sur l'erreur « Internal C++ object already deleted » quand la fenêtre de connexion est fermée avant la fin. « Tester la connexion » demande l'identifiant et le mot de passe avant de joindre le Designer.
- **Recherche de questionnaires** dans les listes du Designer et de Headquarters (titre, variable, version, identifiant ; accents et casse ignorés).
- **Mot de passe gardé 2 jours** pour le Designer, Headquarters et KoboToolbox : chiffré (trousseau du système, ou AES-GCM dans le navigateur), oublié après 2 jours sans utilisation, case décochable. La clé d'API KoboToolbox n'est jamais gardée.
- **Interface en anglais** : application de bureau, application web, extension et aperçu interactif suivent la langue du système ou du navigateur ; menu **⋯ → Langue de l'interface / Interface language**. Le contenu des questionnaires n'est jamais traduit. **Documentation en anglais** sur le site.
- **Accessibilité** : noms lus par les lecteurs d'écran pour chaque champ et bouton, navigation au clavier, contrastes conformes WCAG 2.1 AA, en thème clair et sombre. L'application web et le site sont vérifiés à chaque changement (axe-core).
- **Sécurité de l'application web** : Pyodide et ses modules servis par le site et vérifiés par empreinte SHA-256, politique de sécurité du contenu stricte, appairage de l'extension avec une application locale, fichiers d'empreintes `SHA256SUMS` pour chaque téléchargement.
- **Extension** prête pour le Chrome Web Store et addons.mozilla.org (Firefox) : textes en français et en anglais, serveurs autorisés retirables, paquets par navigateur.
- **Chiffres d'utilisation** : nombre de téléchargements et fonctions les plus utilisées, sur la page [Chiffres d'utilisation](../chiffres.html). Les statistiques anonymes d'utilisation peuvent être refusées à tout moment ; voir [Sécurité et confidentialité](securite.html#statistiques-anonymes-d-utilisation).

## 2.1.1

- **Aperçu interactif**, comme le Testeur web du Designer, sans rien envoyer : bouton **▶ Aperçu** (ou **F5**) dans l'application de bureau, bouton **▶ Aperçu** dans l'application web, option `--apercu` en ligne de commande. Le questionnaire s'ouvre dans le navigateur, sur le modèle du Testeur du Designer (sections à gauche, une page par sous-section et par ligne de roster, boutons de groupe avec leur état, page Terminer avec ses compteurs), et se remplit comme sur la tablette : conditions, validations, substitutions, rosters (quatre affichages, imbriqués), variables calculées, cascades, filtres, questions liées, tables de correspondance, traductions et règles critiques. La page **Terminer** fait le bilan de l'entretien. Les points GPS se prennent sur la position de l'appareil, comme sur la tablette, sans saisie à la main. La page est autonome : elle se partage en un seul fichier. Voir [Aperçu interactif](apercu.html).
- **Aperçu vérifié fonction par fonction** contre le code source de Survey Solutions, avec un questionnaire d'essai qui utilise toutes les fonctions (195 vérifications de la logique, 85 dans le navigateur). Corrections :
  - fonctions ajoutées : `DaysBetweenDates`, `DaysInMonth`, `CenturyMonthCode`, `YearOfCmc`, `MonthOfCmc`, `IsDate(année, mois, jour)`, `IsMilitaryTime`, `BracketIndexLeft`/`Right`, `Bmi`, `SelectKish1949`, `SelectKishIlo`, `IsNoneOf`, `ContainsAnyOtherThan`, `CountValues`, `Left`, `Right`, `IsLike`, `ConsistsOf`, `IsSectionAnswered`, `EnabledQuestionsCount` ;
  - résultats alignés sur la tablette : `GpsDistance` (rayon terrestre de Survey Solutions), `FullYearsBetween` (−9999 et −9998), `ContainsAny`/`All`/`Only` sur un ensemble vide, `IsAnswered` d'un texte blanc ou d'un point GPS à zéro ;
  - questions liées à une liste : leurs options s'affichent ; les lignes d'un roster sans titre ne sont plus proposées ;
  - substitutions écrites comme sur la tablette (dates `AAAA-MM-JJ`, nombres sans séparateur, valeurs spéciales, `oui|non`, `[...]`) ; lignes d'un roster numérique sans question titre numérotées 1, 2, 3 ;
  - une erreur d'exécution fait échouer la validation ou la règle critique et retire l'option filtrée, comme sur la tablette ;
  - lignes d'une liste lues par `.Value` et `.Text`, indexeur `[code]` et `.All` des questions oui/non, durée d'un enregistrement audio ;
  - masque de saisie : `~` accepte les lettres accentuées ; entier limité à ±2 147 483 647 ;
  - compteurs et page Terminer limités aux questions de l'enquêteur ; filtre d'une liste déroulante vidé après le choix ; en-tête d'un roster en tableau sans le titre de la première ligne.

## 2.1.0

- **Autocomplétion des noms existants**, dans l'application de bureau et l'application web. Dans une condition, une validation, une expression ou un filtre, excel2suso propose dès la première lettre les questions, rosters, variables calculées et tables du questionnaire, et les macros après `$`. Dans un texte, une instruction ou un message, il propose les substitutions après `%` et les referme. La liste montre le type et le texte de chaque question ; ↑ ↓ pour choisir, Entrée ou Tab pour insérer, Échap pour fermer, Ctrl+Espace pour l'ouvrir à tout endroit. Elle fonctionne aussi dans les pages Macros et Règles critiques.
- **Import depuis le Designer rétabli.** Le Designer donne désormais une liste d'éléments, vide, à chaque question, texte statique et variable ; excel2suso les prenait pour des groupes et l'import s'arrêtait sur « introuvable : api/questionnaire/EditGroup/… ». Le genre de chaque élément est maintenant lu dans son type.
- **Variables calculées importées en entier depuis le Designer.** Le Designer donne désormais le nom, l'expression, le type et le libellé d'une variable calculée directement, et non plus dans un bloc `variableData` : l'import les laissait vides. Ils sont de nouveau repris.

## 2.0.1

- **Sécurité de l'extension et du serveur web.** L'extension ne pré-autorise plus aucun serveur : chaque adresse, Designer compris, doit être approuvée une première fois dans une fenêtre qui en affiche l'adresse, ce qui empêche une autre page du navigateur de joindre le Designer ou Headquarters à votre insu. Les cookies de session (`httpOnly`) ne sont plus exposés au JavaScript de la page. Des tests d'intrusion automatiques (extension et serveur) accompagnent ces protections.
- Après mise à jour, rechargez l'extension : la première connexion au Designer demandera une autorisation, une seule fois.

## 2.0.0

- **Formulaires ODK et KoboToolbox** : conversion d'un formulaire XLSForm (ODK, KoboToolbox, SurveyCTO, Ona…) en questionnaire Survey Solutions, dans l'application de bureau, l'application web et la ligne de commande (`--depuis-odk`). La conversion reprend les groupes, répétitions, listes de choix et cascades, ainsi que les conditions, contrôles et calculs, traduits de XPath en C#. Elle reprend aussi les questions obligatoires et les langues. Un rapport détaille ce qui reste à vérifier. Un formulaire ouvert ou glissé sur la fenêtre est reconnu automatiquement.
- **Types propres à KoboToolbox** : la matrice de questions (`begin_kobomatrix`) devient un roster fixe, la notation (`begin_score`) une série de choix uniques, le classement (`begin_rank`) un choix multiple ordonné. `percentage` et `hidden` sont aussi convertis.
- **Import d'un PDF dans l'application web**, sans serveur : le navigateur lit lui-même le PDF.
- **Icônes identiques** dans l'application de bureau et l'application web, sur tous les systèmes : polices de symboles embarquées.
- **Application web sur téléphone et tablette** : menu en tiroir, page Questions en deux temps, formulaires sur une colonne.

## 1.9.0

- **Envoi depuis le navigateur** : avec la nouvelle extension excel2suso (Chrome, Edge), l'application web envoie, compile, teste la connexion, importe depuis le Designer et récupère depuis Headquarters, sans application de bureau ni serveur.
- **Interface identique à l'application de bureau** : mêmes pages, boutons, menus, dialogues et raccourcis. Le document web est le même modèle que celui de l'application de bureau, avec la même imbrication, les mêmes listes proposées, le même collage depuis Excel et le même annuler/rétablir.
- Écran de démarrage, fichiers récents gardés dans le navigateur, visite guidée, thème sombre, gestionnaire de langues.
- Correction : le mode « Mettre à jour » de l'application web 1.8.0 envoyait un mode inconnu du moteur.

## 1.8.0

- **Application web** : l'éditeur d'excel2suso dans le navigateur, installable. Après un premier chargement, l'édition, la vérification continue et l'enregistrement fonctionnent sans connexion : le moteur Python s'exécute dans le navigateur (Pyodide).
- **Serveur `excel2suso-web`** : sert l'application et assure l'envoi au Designer, la compilation, les imports (Designer, Headquarters, PDF) et la traduction automatique. Le mot de passe n'est jamais enregistré.
- Brouillon sauvegardé en continu dans le navigateur, projet complet `.zip` (classeur et images).

## 1.7.0

- **Titres des sections et sous-sections traduisibles** : les groupes et textes statiques sans variable reçoivent une clé tirée de leur titre au préremplissage et lors des imports.
- **Gestionnaire de langues** : langues du questionnaire (langue d'origine, avancement, ajouter, renommer, retirer, traduire) et modules de traduction hors ligne (installer, supprimer, liens des modules manquants).

## 1.6.0

- **Traduction automatique hors ligne** de chaque ligne de la feuille des traductions, avec protection des substitutions, balises, macros et codes.
- Langues proposées avec leur nom natif et l'état de leur module ; installation des modules sans connexion.
- Ligne de commande : `--traduire`, `--installer-langues`, `--langues`.
- `requirements.txt` généré depuis `pyproject.toml` et vérifié automatiquement.

## 1.5.0

- Accueil « Reprendre » avec les derniers classeurs, visite guidée au premier lancement.
- Logo animé pendant les opérations longues, notification du système en fin d'envoi.
- Pages vides explicatives ; commande « Ouvrir avec excel2suso » sous Windows ; logo dans le modèle Excel.

## 1.4.0

- Écran de démarrage, nouvelle identité visuelle, fenêtre « À propos ».

## 1.3.0

- Colonnes `masquer_si_desactive`, `masquer_instructions` et `afficher_en_liste`.
- Feuille `parametres` : réglages et métadonnées du questionnaire.
- Réponses illustrées dans les listes de catégories.

## 1.2.0 et 1.2.1

- Récupération depuis Headquarters : compléments automatiques (images, traductions et tables depuis le Designer ou les PDF conservés par Headquarters).
- Correction : textes statiques et variables calculées désormais toujours repris.

## 1.1.0

- Récupération d'un questionnaire depuis un serveur Headquarters.

## 1.0.0

- Première version : classeur complet, application de bureau, envoi et compilation, imports depuis le Designer et depuis un PDF, ligne de commande, exécutable Windows et paquet pip.
