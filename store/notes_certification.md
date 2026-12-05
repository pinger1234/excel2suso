# Notes pour la certification

À coller dans Partner Center → la soumission → **Options de soumission** → **Notes pour la certification**.
Les testeurs de Microsoft lisent l'anglais : le texte est donné en anglais, avec sa traduction pour vous.

---

## Texte à coller (anglais)

excel2suso is a desktop tool (Python / Qt, packaged with PyInstaller) for designers of Survey Solutions
questionnaires (Survey Solutions is the World Bank's survey software). The user interface is in French.

How to test without any account:
1. Start the app and click "Partir de l'exemple" (Start from the example) on the home page. A complete sample
   questionnaire opens.
2. Browse the pages on the left (Questions, Catégories, Macros, Tables, Images, Règles critiques, Traductions) and
   edit any row; changes are checked as you type. The top bar shows "Prêt à envoyer" (ready to send).
3. Click "Enregistrer" (Save) to write the Excel workbook to disk.
4. Command line: open a terminal and run "excel2suso test.xlsx --modele" then "excel2suso test.xlsx --dry-run".

Sending to the Survey Solutions Designer (page "Envoyer") requires a free account on
https://designer.mysurvey.solutions, which testers can create in a minute if they wish. No account is needed for
any other feature.

runFullTrust: the app is a classic Win32 desktop application. It reads and writes Excel workbooks and attachments in
folders chosen by the user, and opens HTTPS connections only to the Survey Solutions Designer address entered by the
user. It collects no telemetry. Privacy policy: https://pinger1234.github.io/excel2suso/confidentialite.html

## Traduction (pour vous)

excel2suso est un outil de bureau (Python / Qt, empaqueté avec PyInstaller) pour les concepteurs de questionnaires
Survey Solutions (logiciel d'enquête de la Banque mondiale). L'interface est en français.

Pour tester sans compte : 1. lancer l'application et cliquer sur « Partir de l'exemple » ; 2. parcourir les pages et
modifier une ligne, vérifiée pendant la saisie, la barre du haut indique « Prêt à envoyer » ; 3. « Enregistrer » ;
4. en ligne de commande : « excel2suso test.xlsx --modele » puis « excel2suso test.xlsx --dry-run ».

L'envoi au Designer demande un compte gratuit sur designer.mysurvey.solutions ; rien d'autre n'en demande.

runFullTrust : application de bureau Win32 classique, qui lit et écrit les classeurs dans les dossiers choisis par
l'utilisateur et ne se connecte qu'au Designer indiqué par l'utilisateur. Aucune télémétrie.
