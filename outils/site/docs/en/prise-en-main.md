---
titre: Getting started
resume: This walkthrough goes from a blank workbook to a questionnaire compiled in the Designer. Allow about ten minutes.
---

## 1. Open the example

Start excel2suso. On first launch, a three-screen guided tour presents the approach; finish it with **Start from the example**. You can also click the **Start from the example** card on the home page.

The example is a complete household questionnaire: cover page, sections, a roster of members, questions of every type, a region → commune cascade, an illustrated category list, a macro, a lookup table, a critical rule and an English translation. It is the reference for every feature.

::capture accueil.png | The home page: recent workbooks and starting points.

## 2. Browse and edit

The **Questions** page shows the questionnaire tree on the left and the form of the selected row on the right.

- Select a row to show its properties. Only the fields useful for the row's type appear.
- **＋ Add** (Ctrl+N) inserts a row below the selection; a roster or subsection comes with its closing row.
- Drag a row to move it, or use Alt+↑ / Alt+↓.

Every change is checked immediately. An error shows in red in the tree, in a banner at the top of the form and in the problem panel at the bottom of the window.

## 3. Check

The badge at the top of the window sums up the workbook's state: **✓ Ready to send** or **⚠ N problem(s)**. Clicking a problem opens the right page at the right row; **F8** goes to the next one.

!!! tip "Good habit"
    Wait for the **✓ Ready to send** badge before each sending. On the command line, the `--dry-run` option runs the same check without sending anything.

## 4. Send to the Designer

1. Open the **Send** page (Ctrl+E).
2. Enter the Designer address (by default `https://designer.mysurvey.solutions`), your username and your password, then **Test the connection**.
3. Choose **New questionnaire** and enter a title; the variable is suggested automatically.
4. Click **🚀 Send to the Designer**.

Sending takes from a few seconds to a few minutes. At the end, excel2suso runs the compilation: a **✓ Compilation succeeded** badge confirms that the questionnaire is ready to be tested in the Web Tester.

::capture envoi.png | The Send page: connection, destination, content and sending.

## 5. Evolve the questionnaire

Edit the workbook, then send it again. After a creation, the Send page switches by itself to **Update** mode on that questionnaire: the content is recreated exactly as in the file, without duplicates, and the question identifiers stay the same.

## Next steps

<div class="cartes-doc">
<a href="questions.html"><b>Types and columns reference</b><span>Everything the questions sheet can contain.</span></a>
<a href="expressions.html"><b>Conditions and validations</b><span>Writing reliable expressions.</span></a>
<a href="traductions.html"><b>Translating the questionnaire</b><span>Prefill, translate offline, review.</span></a>
<a href="envoi.html"><b>Sending modes</b><span>New, update, add.</span></a>
</div>
