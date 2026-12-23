/* excel2suso — autocomplétion des noms existants pendant la saisie.
   Même logique que excel2suso/interface/modeles/completion.py (application de bureau) ; tests/completion_cas.json
   vérifie que les deux donnent les mêmes résultats.
   - dans une expression C# : variables, rosters, tables de correspondance dès la première lettre ; $macros ;
   - dans un texte : substitution %variable% après « % », refermée d'office ;
   - Ctrl+Espace ouvre la liste à tout endroit. ↑ ↓ pour choisir, Entrée ou Tab pour insérer, Échap pour fermer. */
"use strict";
var Completion = (function () {
  var TYPES_REFERENCABLES = ["texte", "entier", "decimal", "choix_unique", "choix_multiple", "oui_non", "liste", "date",
                             "gps", "geographie", "code_barres", "photo", "audio", "roster", "variable"];
  var CHAMPS = { condition: "expression", validation: "expression", expression: "expression", filtre: "expression",
                 texte: "texte", instruction: "texte", message_validation: "texte" };
  var COLONNES = { macros: { contenu: "expression" }, regles: { expression: "expression", message: "texte" } };
  var LIMITE = 50, LONGUEUR_DETAIL = 70;
  // toujours admise dans un texte (voir moteur/validation.py : _substitutions)
  var ROSTERTITLE = { nom: "rostertitle", genre: "variable", type: "", detail: "Titre de la ligne du roster" };
  var IDENTIFIANT = /[A-Za-z0-9_]/, FIN_IDENTIFIANT = /[A-Za-z_][A-Za-z0-9_]*$/, SUITE_IDENTIFIANT = /^[A-Za-z0-9_]*/;
  var MACRO = /\$([A-Za-z0-9_]*)$/, SUBSTITUTION = /%([A-Za-z_][A-Za-z0-9_]*)?$/;
  var ESPACES = " \t  ", INTERDITS_AVANT_NOM = ".@$%";

  function espacesUniques(t) { return String(t || "").split(/\s+/).filter(Boolean).join(" "); }
  function court(t) {
    t = espacesUniques(t);
    return t.length <= LONGUEUR_DETAIL ? t : t.slice(0, LONGUEUR_DETAIL - 1).replace(/\s+$/, "") + "…";
  }
  function commencePar(texte, motif, position) { return texte.slice(position, position + motif.length) === motif; }

  /* Noms proposables, dans l'ordre du questionnaire, sans doublon.
     questions : [{type, variable, texte}] ; macros : [{nom, contenu}] ; tables : [noms] ; libelles : {type: libellé}. */
  function elements(questions, macros, tables, libelles) {
    libelles = libelles || {};
    var vus = {}, sortie = [];
    function ajouter(nom, genre, type, detail) {
      nom = String(nom || "").trim();
      if (!nom || vus[genre + " " + nom]) return;
      vus[genre + " " + nom] = true;
      sortie.push({ nom: nom, genre: genre, type: type, detail: court(detail) });
    }
    (questions || []).forEach(function (q) {
      var t = q.type || "";
      if (TYPES_REFERENCABLES.indexOf(t) < 0) return;
      var texte = espacesUniques(q.texte);
      ajouter(q.variable, "variable", t, (libelles[t] || t) + (texte && texte !== "(sans texte)" ? " · " + texte : ""));
    });
    (macros || []).forEach(function (m) { ajouter(m.nom, "macro", "", m.contenu || ""); });
    (tables || []).forEach(function (nom) { ajouter(nom, "table", "", "Table de correspondance"); });
    return sortie;
  }

  function dansUneChaine(ligne) {
    var guillemets = 0;
    for (var i = 0; i < ligne.length; i++) {
      if (ligne[i] === "\\") { i++; continue; }
      if (ligne[i] === '"') guillemets++;
    }
    return guillemets % 2 === 1;
  }

  /* Nom en cours de saisie juste avant le curseur : {debut, fin, prefixe, genre, avant, apres} ou null. */
  function contexte(texte, curseur, mode, force) {
    texte = String(texte || "");
    curseur = Math.max(0, Math.min(curseur | 0, texte.length));
    var avantCurseur = texte.slice(0, curseur);
    var ligne = avantCurseur.slice(avantCurseur.lastIndexOf("\n") + 1);
    var suite = SUITE_IDENTIFIANT.exec(texte.slice(curseur))[0].length;
    function resultat(prefixe, genre, avant, apres) {
      return { debut: curseur - prefixe.length, fin: curseur + (prefixe ? suite : 0), prefixe: prefixe, genre: genre,
               avant: avant || "", apres: apres || "" };
    }
    var m;
    if (mode === "expression") {
      if (dansUneChaine(ligne)) return null;
      m = MACRO.exec(ligne);
      if (m) return resultat(m[1], "macro");
      m = FIN_IDENTIFIANT.exec(ligne);
      if (m) {
        var k = m.index;
        if (k > 0 && (INTERDITS_AVANT_NOM.indexOf(ligne[k - 1]) >= 0 || IDENTIFIANT.test(ligne[k - 1]))) return null;
        return resultat(m[0], "variable");
      }
      if (force && !(ligne && (INTERDITS_AVANT_NOM.indexOf(ligne[ligne.length - 1]) >= 0 || IDENTIFIANT.test(ligne[ligne.length - 1]))))
        return resultat("", "variable");
      return null;
    }
    if (mode === "texte") {
      m = SUBSTITUTION.exec(ligne);
      if (m) {
        var p = m.index, precedent = p > 0 ? ligne[p - 1] : "", j = p - 1;
        while (j >= 0 && ESPACES.indexOf(ligne[j]) >= 0) j--;
        var pourcentage = j >= 0 && "0123456789".indexOf(ligne[j]) >= 0;
        if (!precedent || (precedent !== "%" && !IDENTIFIANT.test(precedent) && !pourcentage))
          return resultat(m[1] || "", "substitution", "", "%");
      }
      if (force) return resultat("", "substitution", "%", "%");
    }
    return null;
  }

  function candidats(elts, genre, prefixe, limite) {
    var p = prefixe.toLowerCase(), rangs = [[], [], []];
    elts = elts || [];
    if (genre === "substitution" && !elts.some(function (e) { return e.nom === ROSTERTITLE.nom; })) elts = elts.concat([ROSTERTITLE]);
    elts.forEach(function (e) {
      var garde = genre === "variable" ? (e.genre === "variable" || e.genre === "table")
                : genre === "substitution" ? (e.genre === "variable" && e.type !== "roster") : e.genre === genre;
      if (!garde) return;
      var nom = e.nom, bas = nom.toLowerCase();
      if (nom.indexOf(prefixe) === 0) rangs[0].push(e);
      else if (bas.indexOf(p) === 0) rangs[1].push(e);
      else if (p && bas.indexOf(p) >= 0) rangs[2].push(e);
    });
    return rangs[0].concat(rangs[1], rangs[2]).slice(0, limite || LIMITE);
  }

  function propositions(texte, curseur, mode, elts, force) {
    var ctx = contexte(texte, curseur, mode, force);
    if (!ctx) return null;
    var liste = candidats(elts, ctx.genre, ctx.prefixe);
    if (!liste.length || (!force && liste.length === 1 && liste[0].nom === ctx.prefixe)) return null;
    ctx.liste = liste;
    return ctx;
  }

  function completer(texte, ctx, nom) {
    var dejaFerme = ctx.apres && commencePar(texte, ctx.apres, ctx.fin);
    var remplacement = ctx.avant + nom + (ctx.apres && !dejaFerme ? ctx.apres : "");
    return { debut: ctx.debut, fin: ctx.fin, remplacement: remplacement,
             texte: texte.slice(0, ctx.debut) + remplacement + texte.slice(ctx.fin),
             curseur: ctx.debut + remplacement.length + (dejaFerme ? ctx.apres.length : 0) };
  }

  /* ------------------------------------------------------------- liste flottante (une pour toute la page) */
  var liste = null, actif = null, suivi = null, cadre = null;
  function listeDom() {
    if (liste) return liste;
    liste = document.createElement("div");
    liste.className = "completion"; liste.id = "completion-liste"; liste.hidden = true;
    liste.setAttribute("role", "listbox"); liste.setAttribute("aria-label", "Noms existants");
    liste.addEventListener("mousedown", function (e) { e.preventDefault(); });      // le champ garde le clavier
    document.body.appendChild(liste);
    return liste;
  }
  var PROPRIETES = ["direction", "boxSizing", "width", "height", "overflowX", "overflowY", "borderTopWidth",
    "borderRightWidth", "borderBottomWidth", "borderLeftWidth", "borderStyle", "paddingTop", "paddingRight",
    "paddingBottom", "paddingLeft", "fontStyle", "fontVariant", "fontWeight", "fontStretch", "fontSize", "lineHeight",
    "fontFamily", "textAlign", "textTransform", "textIndent", "letterSpacing", "wordSpacing", "tabSize"];
  /* Position du curseur à l'écran : copie invisible du champ, mesurée jusqu'au curseur. */
  function positionCurseur(champ) {
    var style = getComputedStyle(champ), saisie = champ.nodeName === "INPUT", b = champ.getBoundingClientRect();
    var miroir = document.createElement("div"), s = miroir.style;
    PROPRIETES.forEach(function (p) { s[p] = style[p]; });
    s.position = "absolute"; s.visibility = "hidden"; s.top = "0"; s.left = "-9999px"; s.overflow = "hidden";
    s.whiteSpace = saisie ? "pre" : "pre-wrap"; if (!saisie) s.wordWrap = "break-word";
    miroir.textContent = champ.value.slice(0, champ.selectionStart);
    var marque = document.createElement("span");
    marque.textContent = champ.value.slice(champ.selectionStart) || ".";
    miroir.appendChild(marque);
    document.body.appendChild(miroir);
    var gauche = marque.offsetLeft, haut = marque.offsetTop;
    document.body.removeChild(miroir);
    var hauteur = parseFloat(style.lineHeight); if (isNaN(hauteur)) hauteur = parseFloat(style.fontSize) * 1.3;
    var x = b.left + gauche - champ.scrollLeft;
    if (saisie) return { x: x, haut: b.top, bas: b.bottom };
    var y = b.top + haut - champ.scrollTop;
    return { x: x, haut: y, bas: y + hauteur };
  }
  function placer() {
    var c = positionCurseur(actif.champ), l = liste;
    l.style.left = "0px"; l.style.top = "0px";
    var largeur = l.offsetWidth, hauteur = l.offsetHeight;
    var bas = window.visualViewport ? window.visualViewport.height : innerHeight;
    var x = Math.max(4, Math.min(c.x - 8, innerWidth - largeur - 4)), y = c.bas + 2;
    if (y + hauteur > bas - 4 && c.haut - hauteur - 2 > 4) y = c.haut - hauteur - 2;     // au-dessus, faute de place
    l.style.left = x + "px"; l.style.top = y + "px";
    cadre = actif.champ.getBoundingClientRect();
  }
  /* La liste suit son champ : si la page se décale (bandeau d'erreur, défilement), elle est replacée,
     et fermée si le champ disparaît ou sort de l'écran. */
  function replacer() { if (actif) placer(); }
  function suivre() {
    suivi = null;
    if (!actif) return;
    var c = actif.champ, r = c.getBoundingClientRect();
    if (!document.body.contains(c) || !r.width || r.bottom < 0 || r.top > innerHeight) return fermer();
    if (!cadre || r.top !== cadre.top || r.left !== cadre.left) placer();
    suivi = requestAnimationFrame(suivre);
  }
  function fermer() {
    if (!actif) return;
    liste.hidden = true; liste.innerHTML = "";
    actif.champ.removeAttribute("aria-activedescendant"); actif.champ.setAttribute("aria-expanded", "false");
    actif.ctx = null; actif = null; cadre = null;
    if (suivi) { cancelAnimationFrame(suivi); suivi = null; }
    window.removeEventListener("resize", replacer);
  }
  function surligner(etat) {
    Array.prototype.forEach.call(liste.children, function (o, k) { o.setAttribute("aria-selected", k === etat.index ? "true" : "false"); });
    var o = liste.children[etat.index];
    if (o) { etat.champ.setAttribute("aria-activedescendant", o.id); if (o.scrollIntoView) o.scrollIntoView({ block: "nearest" }); }
  }
  function afficher(etat) {
    var l = listeDom();
    if (actif && actif !== etat) fermer();
    actif = etat;
    l.innerHTML = "";
    etat.ctx.liste.forEach(function (e, k) {
      var o = document.createElement("div");
      o.className = "choix"; o.id = "completion-" + k; o.setAttribute("role", "option");
      var nom = document.createElement("span"); nom.className = "nom"; nom.textContent = e.nom; o.appendChild(nom);
      if (e.detail) { var d = document.createElement("span"); d.className = "detail"; d.textContent = e.detail; o.appendChild(d); }
      o.title = e.nom + (e.detail ? " — " + e.detail : "");
      o.addEventListener("click", function () { choisir(etat, k); });
      l.appendChild(o);
    });
    l.hidden = false;
    etat.champ.setAttribute("aria-controls", "completion-liste"); etat.champ.setAttribute("aria-expanded", "true");
    surligner(etat);
    placer();
    if (!suivi) suivi = requestAnimationFrame(suivre);
    window.addEventListener("resize", replacer);
  }
  function maj(etat, force) {
    var c = etat.champ;
    if (!document.body.contains(c) || c.selectionStart !== c.selectionEnd) { if (actif === etat) fermer(); return; }
    var p = propositions(c.value, c.selectionStart, etat.mode, etat.fournisseur ? etat.fournisseur() : [], !!force);
    if (!p) { if (actif === etat) fermer(); return; }
    etat.ctx = p; etat.index = 0;
    afficher(etat);
  }
  function choisir(etat, k) {
    var e = etat.ctx && etat.ctx.liste[k];
    if (!e) return fermer();
    var c = etat.champ, r = completer(c.value, etat.ctx, e.nom);
    fermer();
    etat.insertion = true;
    try {
      c.focus();
      c.setRangeText(r.remplacement, r.debut, r.fin, "end");
      c.setSelectionRange(r.curseur, r.curseur);
      c.dispatchEvent(new Event("input", { bubbles: true }));      // comme une saisie : le document est mis à jour
    } finally { etat.insertion = false; }
  }
  function deplacer(etat, pas) {
    var n = etat.ctx.liste.length;
    etat.index = pas === 1 || pas === -1 ? (etat.index + pas + n) % n : Math.max(0, Math.min(n - 1, etat.index + pas));
    surligner(etat);
  }

  /* Branche l'autocomplétion sur un champ (input ou textarea). À appeler avant les autres écouteurs « keydown »
     du champ : quand la liste est ouverte, ↑ ↓ Entrée Tab Échap lui reviennent. fournisseur() rend les éléments. */
  function attacher(champ, mode, fournisseur) {
    var etat = { champ: champ, mode: mode, fournisseur: fournisseur, ctx: null, index: 0, insertion: false };
    champ.setAttribute("role", "combobox");            // aria-expanded n'est permis que sur un combobox
    champ.setAttribute("aria-autocomplete", "list");
    champ.setAttribute("aria-expanded", "false");
    champ.addEventListener("keydown", function (e) {
      if (e.isComposing || e.keyCode === 229) return;
      if (e.ctrlKey && !e.altKey && (e.key === " " || e.code === "Space")) {
        e.preventDefault(); e.stopImmediatePropagation(); maj(etat, true); return;
      }
      if (actif !== etat) return;
      var cle = e.key, consomme = true;
      if (cle === "ArrowDown") deplacer(etat, 1);
      else if (cle === "ArrowUp") deplacer(etat, -1);
      else if (cle === "PageDown") deplacer(etat, 7);
      else if (cle === "PageUp") deplacer(etat, -7);
      else if (cle === "Enter" || (cle === "Tab" && !e.shiftKey)) choisir(etat, etat.index);
      else if (cle === "Escape") fermer();
      else { consomme = false; if (cle === "Tab") fermer(); }
      if (consomme) { e.preventDefault(); e.stopImmediatePropagation(); }
    });
    champ.addEventListener("input", function (e) {
      if (etat.insertion || e.isComposing) return;
      var t = e.inputType || "";
      if (!t || /^(insertText|insertCompositionText|insertReplacementText|deleteContent|deleteWord)/.test(t)) maj(etat);
      else if (actif === etat) maj(etat);
    });
    champ.addEventListener("compositionend", function () { maj(etat); });
    champ.addEventListener("keyup", function (e) {
      if (actif === etat && /^(ArrowLeft|ArrowRight|Home|End)$/.test(e.key)) maj(etat);
    });
    champ.addEventListener("mousedown", function () { if (actif === etat) fermer(); });
    champ.addEventListener("blur", function () {
      setTimeout(function () { if (actif === etat && document.activeElement !== champ) fermer(); }, 150);
    });
    return etat;
  }

  return { TYPES_REFERENCABLES: TYPES_REFERENCABLES, CHAMPS: CHAMPS, COLONNES: COLONNES, elements: elements,
           contexte: contexte, candidats: candidats, propositions: propositions, completer: completer,
           attacher: attacher, fermer: fermer };
})();
if (typeof module !== "undefined" && module.exports) module.exports = Completion;   // tests (Node)
