# Publication sur le Microsoft Store

Tout ce qu'il faut pour publier excel2suso sur le Microsoft Store. Le paquet MSIX est construit automatiquement par
GitHub ; le Store le signe lui-même, sans certificat à acheter.

## Contenu de ce dossier

| Fichier | Sert à |
|---|---|
| `fiche_store_fr.md` | Textes de la fiche du Store en français : description, fonctionnalités, mots-clés, légendes des captures |
| `fiche_store_en.md` | Les mêmes textes en anglais (facultatif) |
| `notes_certification.md` | Texte à donner aux testeurs de Microsoft |
| `classification_age.md` | Réponses au questionnaire de classification par âge |
| `captures/` | Captures d'écran réelles de l'application, 1920 × 1080 (mises à jour par GitHub à chaque modification de l'interface) |

Pages web publiées avec la page de téléchargement (GitHub Pages) et demandées par le Store :

* politique de confidentialité : https://pinger1234.github.io/excel2suso/confidentialite.html
* assistance : https://pinger1234.github.io/excel2suso/assistance.html

## Étapes

1. **Compte développeur** (gratuit pour un particulier) : https://storedeveloper.microsoft.com → « Get started for
   free » → « Individual developer ». Vérification d'identité par pièce d'identité et selfie.
2. **Réserver le nom** : Partner Center → Applications et jeux → Nouveau produit → « Application MSIX ou PWA » →
   nom « excel2suso ».
3. **Identité du paquet** : Partner Center → Gestion du produit → Identité du produit. Recopier dans GitHub
   (Settings → Secrets and variables → Actions → onglet **Variables**) :
   * `MSIX_IDENTITY_NAME` = Package/Identity/Name
   * `MSIX_PUBLISHER` = Package/Identity/Publisher (commence par `CN=`)
   * `MSIX_PUBLISHER_NAME` = Package/Properties/PublisherDisplayName
4. **Construire le paquet** : publier une version (Releases → Draft a new release → étiquette `v1.0` → Publish).
   Le fichier `excel2suso-store.msix` est joint à la version.
5. **Soumission** dans Partner Center :
   * Tarification et disponibilité : gratuit, tous les marchés (ou seulement ceux voulus) ;
   * Propriétés : catégorie **Productivité** ; lien de la politique de confidentialité ci-dessus ;
   * Classifications par âge : voir `classification_age.md` ;
   * Packages : déposer `excel2suso-store.msix` ;
   * Fiches du Store : copier `fiche_store_fr.md`, déposer les images de `captures/` et le logo
     `windows/msix/Assets/StoreListing300.png` ;
   * Options de soumission → Notes pour la certification : copier `notes_certification.md`.
6. **Soumettre**. La certification prend de quelques heures à quelques jours. En cas de refus, Partner Center donne
   un rapport : il suffit souvent de corriger la fiche et de resoumettre.

## Nouvelle version

Changer le numéro dans `pyproject.toml` **et** `excel2suso/__init__.py` (ex. 1.1.0), publier la release `v1.1`,
puis dans Partner Center : « Mettre à jour » la soumission et déposer le nouveau `excel2suso-store.msix`.
Le Store distribue la mise à jour aux utilisateurs automatiquement.

## Essayer le paquet avant le Store

Dans les « Artifacts » de la construction Windows (onglet Actions), `excel2suso-msix` contient
`excel2suso-test.msix` et `excel2suso-test.cer`. Sur un PC Windows, en administrateur : double-cliquer sur le
`.cer` → Installer le certificat → Ordinateur local → magasin « Personnes autorisées » ; puis double-cliquer sur le
`.msix` → Installer.
