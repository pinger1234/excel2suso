---
titre: The desktop app
resume: The desktop app brings questionnaire editing, continuous checking, sending to the Designer and translation together in one window.
---

## The window

::capture verification.png | The Questions page, with a reported problem and its suggested fix.

| Area | Content |
|---|---|
| **Sidebar** | Home, writing pages (Questions, Categories, Macros, Tables, Images, Critical rules, Translations) and Send; a ⚠ badge shows the number of problems on a page |
| **Header** | File name (• if not saved), status badge, undo ↶ / redo ↷, ▶ Preview, Save, ⋯ menu and Send → |
| **Problem panel** | Every error of the workbook and of the last compilation; a click goes to the row, **F8** goes to the next one |

The light or dark theme is chosen at the bottom of the sidebar. The interface language is chosen in **⋯ → Langue de l'interface / Interface language** (applied at the next launch).

## Startup and home page

At launch, a startup screen shows the current step, then excel2suso reopens the last workbook used. On the very first launch, a three-screen guided tour presents the approach; it can be replayed with **⋯ → Guided tour**.

The home page offers to **resume** the last five workbooks and nine starting points: new questionnaire, open a workbook, start from the example, download the Excel template, import from the Designer, retrieve from Headquarters, import a PDF, convert an ODK / KoboToolbox form and retrieve from KoboToolbox. An `.xlsx` workbook, an XLSForm form or a Designer PDF can also be dropped anywhere on the window: an ODK / KoboToolbox form is recognised and converted.

## The Questions page

On the left, the questionnaire tree shows how groups nest; each type has its badge. On the right, the form is organised in cards — *Essentials*, *Answers*, *Roster*, *Logic*, *Presentation and export* — and only shows the fields useful for the row's type. Lists offer the possible values: questions that can size a roster, cascade parents, link targets, category lists, images.

::capture choix.png | A single-choice question as a drop-down list, shown as a list up to 20 answers.

| Action | Command |
|---|---|
| Add a row | **＋ Add** or Ctrl+N |
| Duplicate | **⧉ Duplicate** or Ctrl+D (new variable: `age_2`…) |
| Delete | **🗑** or Del |
| Move | Drag and drop, or Alt+↑ / Alt+↓ |
| Search | Ctrl+F: text, variable, type, expression or option |
| Insert an existing name | Type the start of the name, `$` (macro) or `%` (substitution), or Ctrl+Space; see [Expressions](expressions.html#autocompletion-of-names) |

## Table pages

Categories, Macros, Tables, Images, Critical rules and Translations work like a spreadsheet: type directly or double-click to edit, **Ctrl+V** to paste cells copied in Excel (missing rows are added), **Ctrl+C**, **Del**, **Ctrl+Enter** for a new row. Rows in error are marked ⚠ with a message on hover.

An empty page shows a short explanation and the first action to take.

## Undo, save

- **Ctrl+Z / Ctrl+Y** undo and redo every change, on every page: typing, adding, pasting, prefilling, machine translation.
- **Ctrl+S** saves, **Ctrl+Shift+S** saves as. A file open in Excel is reported.
- When quitting or changing file, excel2suso offers to save.

## Activity and notifications

During a sending, a compilation or a translation, the header logo is animated; a click brings you back to the page concerned. At the end, a ✓ or ✗ badge shows for a few seconds. If the window is in the background, a system notification gives the result and the icon flashes in the taskbar.

## Accessibility

Every field and button has a name read by screen readers (the label of its field, or the tooltip of an icon button), the keyboard reaches every control, and the colours meet the WCAG AA contrast ratio in both themes.

## Windows integration

**⋯ → “Open with excel2suso” on Excel files** adds this command to the right-click menu of `.xlsx` files, for your account only. Excel stays the default program; the same entry removes the command.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+O / Ctrl+S / Ctrl+Shift+S | Open / save / save as |
| Ctrl+Shift+N | New questionnaire |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Ctrl+1 … Ctrl+9 | Go to a page |
| Ctrl+E | Send page |
| F5 | [Interactive preview](apercu.html) |
| F8 | Next problem |
| F1 | Help and shortcuts |
| Ctrl+N, Ctrl+D, Del, Alt+↑/↓, Ctrl+F | Questions: add, duplicate, delete, move, search |
| Ctrl+V, Ctrl+C, Del, Ctrl+Enter | Tables: paste, copy, clear, new row |
| Ctrl+Space, ↑/↓, Enter or Tab, Esc | Typing: existing names, choose, insert, close |

The settings (Designer address, username, recent files, theme, interface language) are saved in `.excel2suso.json`, in your home folder.
