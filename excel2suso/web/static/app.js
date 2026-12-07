/* excel2suso — application web. Édition, vérification et enregistrement fonctionnent hors ligne (moteur Python
   dans le navigateur) ; l'envoi au Designer et les imports passent par le serveur excel2suso-web. */
"use strict";
(function () {
  // ------------------------------------------------------------------ état
  var S = {
    schema: null, etat: null, images: {}, nom: "Nouveau questionnaire", modifie: false,
    page: "accueil", choix: { questions: 0 }, table: null, recherche: "",
    historique: [], futur: [], groupe: null, instant: 0,
    rapport: null, compilation: [], verification: 0,
    envoi: { mode: "nouveau", qid: "", titre: "", variable: "", journal: [], progres: 0, max: 0, encours: false, lien: "" },
    poignee: null
  };
  var PAGES = [
    ["accueil", "Accueil", "⌂"], ["-", "Rédaction"], ["questions", "Questions", "☰"], ["categories", "Catégories", "◉"],
    ["macros", "Macros", "$"], ["tables", "Tables", "▦"], ["images", "Images", "▣"], ["regles", "Règles critiques", "!"],
    ["traductions", "Traductions", "文"], ["parametres", "Paramètres", "⚙"], ["-", "Publication"], ["envoi", "Envoyer", "➤"]
  ];
  var LANGUES = ["English", "Español", "Português", "العربية", "Kiswahili", "Français", "Русский", "فارسی", "اردو", "हिन्दी",
                 "বাংলা", "Türkçe", "Українська", "Tiếng Việt", "中文", "Deutsch", "Italiano"];
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var page = $("#page");

  function h(balise, attrs) {
    var el = document.createElement(balise);
    for (var k in attrs || {}) {
      var v = attrs[k];
      if (v == null || v === false) continue;
      if (k === "class") el.className = v; else if (k === "texte") el.textContent = v; else if (k === "html") el.innerHTML = v;
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v); else if (v === true) el.setAttribute(k, ""); else el.setAttribute(k, v);
    }
    for (var i = 2; i < arguments.length; i++) {
      var e = arguments[i];
      if (e == null || e === false) continue;
      (Array.isArray(e) ? e : [e]).forEach(function (x) { if (x != null && x !== false) el.appendChild(typeof x === "string" ? document.createTextNode(x) : x); });
    }
    return el;
  }
  function toast(texte, erreur, duree) {
    var t = $("#toast"); t.textContent = texte; t.className = "toast" + (erreur ? " err" : ""); t.hidden = false;
    clearTimeout(toast.minuteur); toast.minuteur = setTimeout(function () { t.hidden = true; }, duree || 3500);
  }
  function b64(octets) { var s = ""; var u = new Uint8Array(octets); for (var i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); }
  function deB64(t) { var s = atob(t), u = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }
  function telecharger(nom, base64, type) {
    var url = URL.createObjectURL(new Blob([deB64(base64)], { type: type || "application/octet-stream" }));
    var a = h("a", { href: url, download: nom }); document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }
  function serveur() { return Moteur.etat.serveur; }

  // ------------------------------------------------------------------ brouillon (IndexedDB)
  var Brouillon = {
    ouvrir: function () {
      return new Promise(function (ok, ko) {
        var r = indexedDB.open("excel2suso", 1);
        r.onupgradeneeded = function () { r.result.createObjectStore("brouillons"); };
        r.onsuccess = function () { ok(r.result); }; r.onerror = function () { ko(r.error); };
      });
    },
    ecrire: function () {
      var donnees = { etat: S.etat, images: S.images, nom: S.nom, date: Date.now(), envoi: { mode: S.envoi.mode, qid: S.envoi.qid, titre: S.envoi.titre, variable: S.envoi.variable } };
      return this.ouvrir().then(function (db) { db.transaction("brouillons", "readwrite").objectStore("brouillons").put(donnees, "courant"); }).catch(function () {});
    },
    lire: function () {
      return this.ouvrir().then(function (db) {
        return new Promise(function (ok) { var r = db.transaction("brouillons").objectStore("brouillons").get("courant"); r.onsuccess = function () { ok(r.result); }; r.onerror = function () { ok(null); }; });
      }).catch(function () { return null; });
    }
  };
  var sauverPlusTard = (function () { var t; return function () { clearTimeout(t); t = setTimeout(function () { Brouillon.ecrire(); }, 700); }; })();

  // ------------------------------------------------------------------ modifications et historique
  function modifier(fonction, groupe) {
    var maintenant = Date.now();
    if (!(groupe && groupe === S.groupe && maintenant - S.instant < 1500)) {
      S.historique.push(JSON.stringify({ etat: S.etat, images: Object.keys(S.images) }));
      if (S.historique.length > 100) S.historique.shift();
    }
    S.futur = []; S.groupe = groupe; S.instant = maintenant;
    fonction();
    S.modifie = true; S.compilation = [];
    apresModification();
  }
  function apresModification() { majEntete(); planifierVerification(); sauverPlusTard(); }
  function annuler() {
    if (!S.historique.length) return;
    S.futur.push(JSON.stringify({ etat: S.etat })); S.etat = JSON.parse(S.historique.pop()).etat; S.groupe = null;
    S.modifie = true; afficher(); apresModification(); toast("Modification annulée.");
  }
  function retablir() {
    if (!S.futur.length) return;
    S.historique.push(JSON.stringify({ etat: S.etat })); S.etat = JSON.parse(S.futur.pop()).etat; S.groupe = null;
    S.modifie = true; afficher(); apresModification();
  }
  function charger(etat, images, nom, envoi) {
    S.etat = etat; S.images = images || {}; S.nom = nom || "Nouveau questionnaire"; S.modifie = false;
    S.historique = []; S.futur = []; S.choix = { questions: 0 }; S.compilation = []; S.poignee = null;
    S.table = Object.keys(etat.tables || {})[0] || null;
    S.envoi.mode = envoi && envoi.qid ? "mettre_a_jour" : "nouveau"; S.envoi.qid = (envoi && envoi.qid) || ""; S.envoi.titre = (envoi && envoi.titre) || ""; S.envoi.variable = (envoi && envoi.variable) || "";
    S.envoi.journal = []; S.envoi.lien = "";
    Brouillon.ecrire(); aller("questions"); verifier();
  }

  // ------------------------------------------------------------------ vérification
  var planifierVerification = (function () { var t; return function () { clearTimeout(t); t = setTimeout(verifier, 600); }; })();
  function verifier() {
    if (!S.etat) return;
    var n = ++S.verification;
    S.rapport = S.rapport || null; majPastille(true);
    Moteur.appeler("verifier", { etat: S.etat, images: S.images }).then(function (r) {
      if (n !== S.verification) return;
      S.rapport = r; majPastille(); majProblemes(); majNav();
      if (S.page === "questions") { dessinerListeQuestions(); majBandeau(); }
      else if (["categories", "macros", "images", "regles", "traductions", "tables"].indexOf(S.page) >= 0) marquerLignesGrille();
    }).catch(function (e) { if (n === S.verification) { S.rapport = null; majPastille(); toast("Vérification impossible : " + e.message, true, 6000); } });
  }
  function problemes() { return ((S.rapport && S.rapport.problemes) || []).concat(S.compilation); }
  function problemesPage(p, table) {
    var sortie = {};
    problemes().forEach(function (x) { if (x.page === p && x.index != null && (!table || !x.table || x.table === table)) (sortie[x.index] = sortie[x.index] || []).push(x); });
    return sortie;
  }
  function majPastille(enCours) {
    var p = $("#pastille");
    if (!S.etat) { p.hidden = true; return; }
    p.hidden = false;
    var n = problemes().length;
    if (enCours && !S.rapport) { p.className = "pastille attente"; p.textContent = "Vérification…"; return; }
    if (!S.rapport) { p.className = "pastille attente"; p.textContent = "Non vérifié"; return; }
    if (S.rapport.vide) { p.className = "pastille attente"; p.textContent = "Questionnaire vide"; return; }
    p.className = "pastille " + (n ? "err" : "ok"); p.textContent = n ? "⚠ " + n + " problème(s)" : "✓ Prêt à envoyer";
  }
  function majProblemes() {
    var liste = problemes(), ul = $("#liste-problemes");
    $("#titre-problemes").textContent = "Problèmes (" + liste.length + ")";
    ul.innerHTML = "";
    liste.forEach(function (p, i) {
      var nomPage = (PAGES.filter(function (x) { return x[0] === p.page; })[0] || [0, p.page || "Questionnaire"])[1];
      var ou = nomPage + (p.index != null ? " · ligne " + (p.index + 2) : "") + (p.table ? " · " + p.table : "");
      ul.appendChild(h("li", { class: p.compilation ? "compil" : "", onclick: function () { allerAuProbleme(i); } },
        h("span", { class: "ou", texte: (p.compilation ? "Compilation · " : "") + ou }), h("span", { texte: p.court || p.message })));
    });
    if (!liste.length) $("#problemes").hidden = true;
  }
  function allerAuProbleme(i) {
    var p = problemes()[i]; if (!p) return;
    S.dernierProbleme = i;
    if (p.page === "tables" && p.table) S.table = p.table;
    if (p.page) { if (p.page === "questions" && p.index != null) S.choix.questions = p.index; aller(p.page); }
    if (p.index != null && p.page !== "questions") setTimeout(function () { var tr = page.querySelector('tr[data-i="' + p.index + '"]'); if (tr) { tr.scrollIntoView({ block: "center" }); var inp = tr.querySelector("input"); if (inp) inp.focus(); } }, 50);
    Array.prototype.forEach.call($("#liste-problemes").children, function (li, k) { li.classList.toggle("choisi", k === i); });
  }

  // ------------------------------------------------------------------ navigation et en-tête
  function majNav() {
    var nav = $("#nav"); nav.innerHTML = "";
    var parPage = {};
    problemes().forEach(function (p) { if (p.page) parPage[p.page] = (parPage[p.page] || 0) + 1; });
    PAGES.forEach(function (p) {
      if (p[0] === "-") { nav.appendChild(h("div", { class: "titre-nav", texte: p[1] })); return; }
      nav.appendChild(h("button", { type: "button", class: S.page === p[0] ? "actif" : "", onclick: function () { aller(p[0]); } },
        h("span", { class: "ico", texte: p[2] }), p[1], parPage[p[0]] ? h("span", { class: "badge", texte: String(parPage[p[0]]) }) : null));
    });
  }
  function majEntete() {
    $("#nom-fichier").textContent = S.etat ? S.nom + (S.modifie ? " •" : "") : "excel2suso";
    $("#b-annuler").disabled = !S.historique.length; $("#b-retablir").disabled = !S.futur.length;
    ["#b-enregistrer", "#b-plus", "#b-envoyer"].forEach(function (s) { $(s).disabled = !S.etat; });
    document.title = (S.etat ? S.nom + (S.modifie ? " •" : "") + " — " : "") + "excel2suso";
  }
  function majEtatMoteur(e) {
    var d = $("#etat-moteur");
    var serv = e.serveur ? "Serveur excel2suso connecté" : "Sans serveur : envoi indisponible";
    if (e.local === "pret") d.innerHTML = "✓ Moteur hors ligne prêt<br><span style='opacity:.75'>" + serv + "</span>";
    else if (e.local === "echec") d.innerHTML = "⚠ Moteur hors ligne indisponible<br><span style='opacity:.75'>" + (e.serveur ? "Le serveur prend le relais" : e.localTexte) + "</span>";
    else d.innerHTML = (e.localTexte || "Préparation du moteur hors ligne…") + "<div class='jauge'><i style='width:" + (e.localPourcent || 5) + "%'></i></div>";
    if (S.page === "accueil" || S.page === "envoi") { if (!majEtatMoteur.dessine || majEtatMoteur.serveur !== !!e.serveur) { majEtatMoteur.serveur = !!e.serveur; majEtatMoteur.dessine = true; afficher(); } }
  }
  function aller(p) {
    if (!S.etat && p !== "accueil") p = "accueil";
    S.page = p; majNav(); afficher(); page.scrollTop = 0;
  }
  function afficher() {
    page.innerHTML = "";
    ({ accueil: pageAccueil, questions: pageQuestions, categories: pageGrille, macros: pageGrille, images: pageImages, regles: pageGrille,
       traductions: pageTraductions, tables: pageTables, parametres: pageParametres, envoi: pageEnvoi }[S.page] || pageAccueil)();
    majEntete(); majPastille();
  }

  // ------------------------------------------------------------------ accueil
  function pageAccueil() {
    var srv = serveur();
    page.appendChild(h("div", { class: "heros-accueil" }, h("img", { src: "icone-192.png", alt: "" }),
      h("div", {}, h("h1", { texte: "Bienvenue dans excel2suso" }),
        h("p", { class: "sous-titre", texte: "Concevez votre questionnaire Survey Solutions, vérifiez-le en direct et envoyez-le au Designer. L'édition et la vérification fonctionnent aussi sans connexion, une fois l'application chargée." }))));
    Brouillon.lire().then(function (b) {
      if (!b || !b.etat || S.etat) return;
      var date = new Date(b.date);
      page.insertBefore(h("div", { class: "carte", style: "margin-bottom:16px;display:flex;align-items:center;gap:14px" },
        h("div", { style: "flex:1" }, h("h3", { texte: "Reprendre « " + b.nom + " »" }),
          h("p", { class: "aide", texte: "Brouillon enregistré dans ce navigateur le " + date.toLocaleDateString("fr-FR") + " à " + date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) + "." })),
        h("button", { class: "btn primaire", type: "button", texte: "Reprendre", onclick: function () { charger(b.etat, b.images, b.nom, b.envoi); S.modifie = true; majEntete(); } })), page.children[1]);
    });
    var cartes = [
      ["＋", "Nouveau questionnaire", "Partir d'un questionnaire vierge.", function () { Moteur.appeler("vierge", {}).then(function (r) { charger(r.etat, {}, "Nouveau questionnaire.xlsx"); }).catch(erreur); }],
      ["📂", "Ouvrir un classeur", "Un fichier .xlsx, ou un projet .zip avec ses images.", ouvrir],
      ["★", "Partir de l'exemple", "Un questionnaire ménage complet, pour découvrir toutes les possibilités.", function () { Moteur.appeler("exemple", {}).then(function (r) { charger(r.etat, r.images, "Exemple.xlsx"); }).catch(erreur); }],
      ["⤓", "Télécharger le modèle Excel", "Avec l'exemple, ou vierge, pour travailler dans Excel.", function () { telechargerModele(true); }],
      ["⇩", "Importer depuis le Designer", srv ? "Un questionnaire de votre compte Designer." : "Nécessite le serveur excel2suso.", dialogueImportDesigner, true],
      ["⛁", "Récupérer depuis Headquarters", srv ? "Une version déployée sur votre serveur." : "Nécessite le serveur excel2suso.", dialogueImportHQ, true],
      ["▤", "Importer un PDF du Designer", srv && srv.pdf ? "Convertir l'export PDF d'un questionnaire." : "Nécessite le serveur excel2suso avec l'option PDF.", importPdf, true]
    ];
    page.appendChild(h("div", { class: "cartes" }, cartes.map(function (c) {
      var bloque = c[4] && !(srv && (c[3] !== importPdf || srv.pdf));
      return h("button", { type: "button", class: "carte carte-action" + (c[4] ? " serveur-requis" : ""), disabled: bloque, onclick: c[3] },
        h("div", { class: "ico", texte: c[0] }), h("h3", { texte: c[1] }), h("p", { texte: c[2] }));
    })));
    if (!srv) page.appendChild(h("div", { class: "info ambre", style: "margin-top:22px" },
      h("b", { texte: "Envoi et imports : serveur excel2suso. " }),
      "Le Designer et Headquarters n'acceptent pas les requêtes envoyées directement par un site web. L'envoi, la compilation et les imports passent donc par le serveur excel2suso : lancez ", h("code", { texte: "excel2suso-web" }),
      " sur votre poste, ou utilisez le serveur de votre organisation. ", h("a", { href: "https://pinger1234.github.io/excel2suso/docs/application-web.html", target: "_blank", rel: "noopener", texte: "En savoir plus" })));
  }
  function erreur(e) { toast(e.message || String(e), true, 7000); }
  function ouvrir() { $("#fichier").value = ""; $("#fichier").click(); }
  $("#fichier").addEventListener("change", function () {
    var f = this.files[0]; if (!f) return;
    lireFichier(f);
  });
  function lireFichier(f) {
    if (!/\.(xlsx|zip)$/i.test(f.name)) { if (/\.pdf$/i.test(f.name)) return importPdfFichier(f); return toast("Choisissez un fichier .xlsx ou .zip.", true); }
    toast("Ouverture de " + f.name + "…");
    f.arrayBuffer().then(function (buf) { return Moteur.appeler("ouvrir", { fichier: b64(buf), nom: f.name }); })
      .then(function (r) { charger(r.etat, r.images || {}, f.name.replace(/\.zip$/i, ".xlsx")); toast(f.name + " ouvert."); }).catch(erreur);
  }
  document.addEventListener("dragover", function (e) { e.preventDefault(); });
  document.addEventListener("drop", function (e) { e.preventDefault(); var f = e.dataTransfer.files[0]; if (f) lireFichier(f); });

  function telechargerModele(exemple) {
    Moteur.appeler("modele", { exemple: exemple }).then(function (r) { telecharger(exemple ? "modele_excel2suso_exemple.xlsx" : "modele_excel2suso.xlsx", r.fichier); }).catch(erreur);
  }
  function enregistrer(format) {
    if (!S.etat) return;
    var nom = /\.xlsx$/i.test(S.nom) ? S.nom : S.nom + ".xlsx";
    if (format === "archive") {
      return Moteur.appeler("archive", { etat: S.etat, images: S.images, nom: nom }).then(function (r) { telecharger(nom.replace(/\.xlsx$/i, ".zip"), r.fichier, "application/zip"); S.modifie = false; majEntete(); toast("Projet enregistré (classeur et images)."); }).catch(erreur);
    }
    return Moteur.appeler("enregistrer", { etat: S.etat, images: S.images }).then(function (r) {
      var type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
      if (window.showSaveFilePicker) {
        var choix = S.poignee ? Promise.resolve(S.poignee) : window.showSaveFilePicker({ suggestedName: nom, types: [{ description: "Classeur Excel", accept: { [type]: [".xlsx"] } }] });
        return choix.then(function (p) { S.poignee = p; S.nom = p.name; return p.createWritable(); })
          .then(function (w) { return w.write(new Blob([deB64(r.fichier)], { type: type })).then(function () { return w.close(); }); })
          .then(function () { S.modifie = false; majEntete(); toast("Enregistré : " + S.nom + (Object.keys(S.images).length ? " (les images se conservent avec « Projet complet .zip »)" : "")); })
          .catch(function (e) { if (e.name !== "AbortError") erreur(e); });
      }
      telecharger(nom, r.fichier, type); S.modifie = false; majEntete(); toast("Classeur téléchargé : " + nom);
    }).catch(erreur);
  }

  // ------------------------------------------------------------------ page Questions
  function types() { var t = {}; (S.schema.types || []).forEach(function (x) { t[x.cle] = x; }); return t; }
  function couleur(type) { var c = "#9ca3af"; S.schema.familles.forEach(function (f) { if (f.types.indexOf(type) >= 0) c = f.couleur; }); return c; }
  function profondeurs() {
    var d = 0, sortie = [];
    S.etat.questions.forEach(function (r) {
      var t = r.type;
      if (t === "section" || t === "couverture") { d = 0; sortie.push(0); d = 1; return; }
      if (t === "fin") { d = Math.max(1, d - 1); sortie.push(d); return; }
      sortie.push(d);
      if (t === "sous_section" || t === "roster") d++;
    });
    return sortie;
  }
  function pageQuestions() {
    var T = types();
    page.appendChild(h("div", { class: "barre-outils" },
      h("select", { class: "btn", id: "ajouter-type", "aria-label": "Ajouter une ligne", onchange: function () { if (this.value) ajouterLigne(this.value); this.value = ""; } },
        h("option", { value: "", texte: "＋ Ajouter…" }),
        S.schema.familles.map(function (f) { return h("optgroup", { label: f.nom }, f.types.map(function (t) { return h("option", { value: t, texte: T[t].symbole + "  " + T[t].libelle }); })); })),
      h("button", { class: "btn", type: "button", texte: "⧉ Dupliquer", onclick: dupliquer }),
      h("button", { class: "btn", type: "button", texte: "↑", title: "Monter (Alt+↑)", onclick: function () { deplacer(-1); } }),
      h("button", { class: "btn", type: "button", texte: "↓", title: "Descendre (Alt+↓)", onclick: function () { deplacer(1); } }),
      h("button", { class: "btn danger", type: "button", texte: "Supprimer", onclick: supprimerLigne }),
      h("span", { class: "espace" }),
      h("input", { type: "search", placeholder: "Rechercher (texte, variable, type…)", value: S.recherche, style: "padding:7px 10px;border:1px solid var(--line-2);border-radius:10px;min-width:260px;background:var(--surface)",
                   oninput: function () { S.recherche = this.value; dessinerListeQuestions(); } })));
    page.appendChild(h("div", { class: "editeur" }, h("div", { class: "arbre", id: "arbre" }), h("div", { class: "formulaire", id: "formulaire" })));
    if (!S.etat.questions.length) {
      $("#arbre").appendChild(h("div", { class: "vide" }, h("img", { src: "icone-192.png", alt: "" }), h("p", { texte: "Aucune ligne. Commencez par « ＋ Ajouter… » une section, puis des questions." })));
      return;
    }
    dessinerListeQuestions(); dessinerFormulaire();
  }
  function dessinerListeQuestions() {
    var arbre = $("#arbre"); if (!arbre) return;
    var T = types(), prof = profondeurs(), err = problemesPage("questions"), q = S.recherche.toLowerCase();
    arbre.innerHTML = "";
    S.etat.questions.forEach(function (r, i) {
      var texte = r.texte || r.expression || (T[r.type] ? T[r.type].libelle : r.type);
      if (q && [r.texte, r.variable, r.type, r.condition, r.expression, r.modalites].join(" ").toLowerCase().indexOf(q) < 0) return;
      arbre.appendChild(h("div", { class: "ligne-q" + (i === S.choix.questions ? " choisie" : "") + (err[i] ? " erreur" : "") + (/section|roster|couverture/.test(r.type) ? " groupe" : ""),
                                   style: "padding-left:" + (10 + prof[i] * 18) + "px", "data-i": i, onclick: function () { S.choix.questions = i; dessinerListeQuestions(); dessinerFormulaire(); } },
        h("span", { class: "sym", style: "background:" + couleur(r.type), texte: T[r.type] ? T[r.type].symbole : "?" }),
        h("span", { class: "txt", texte: texte }), r.variable ? h("span", { class: "var", texte: r.variable }) : null,
        err[i] ? h("span", { class: "marque-err", texte: "⚠", title: err[i].map(function (p) { return p.court; }).join("\n") }) : null));
    });
    var choisie = arbre.querySelector(".choisie"); if (choisie && !dessinerListeQuestions.sansDefilement) choisie.scrollIntoView({ block: "nearest" });
  }
  function valeursListe(genre) {
    var Q = S.etat.questions;
    var vars = function (f) { return Q.filter(f).map(function (r) { return r.variable; }).filter(Boolean); };
    if (genre === "liste_categories") return Array.from(new Set(S.etat.categories.map(function (r) { return r.categorie; }).filter(Boolean)));
    if (genre === "liste_cascade") return vars(function (r) { return r.type === "choix_unique"; });
    if (genre === "liste_liee") return vars(function (r) { return r.type !== "fin" && r.type !== "section" && r.type !== "couverture"; });
    if (genre === "liste_taille") return vars(function (r) { return ["entier", "choix_multiple", "oui_non", "liste"].indexOf(r.type) >= 0; });
    if (genre === "liste_titre") return vars(function (r) { return ["texte", "entier", "choix_unique"].indexOf(r.type) >= 0; });
    if (genre === "liste_image") return S.etat.images.map(function (r) { return r.nom; }).filter(Boolean);
    return null;
  }
  function dessinerFormulaire() {
    var f = $("#formulaire"); if (!f) return;
    f.innerHTML = "";
    var r = S.etat.questions[S.choix.questions]; if (!r) return;
    var T = types(), visibles = S.schema.visibles[r.type] || S.schema.colonnes, champs = {};
    S.schema.champs.forEach(function (c) { champs[c.cle] = c; });
    f.appendChild(h("div", { id: "bandeau" }));
    if (T[r.type]) f.appendChild(h("div", { class: "info", texte: T[r.type].aide }));
    S.schema.sections.forEach(function (sec) {
      var presents = sec.champs.filter(function (c) { return visibles.indexOf(c) >= 0 && champs[c]; });
      if (!presents.length) return;
      f.appendChild(h("div", { class: "carte" }, h("h3", { texte: sec.titre }), presents.map(function (c) { return champ(champs[c], r); })));
    });
    majBandeau();
  }
  function champ(c, r) {
    var id = "c-" + c.cle, valeur = r[c.cle] || "", el;
    var maj = function (v) { modifier(function () { r[c.cle] = v; }, c.cle + S.choix.questions); dessinerListeQuestions.sansDefilement = true; dessinerListeQuestions(); dessinerListeQuestions.sansDefilement = false; };
    if (c.cle === "type") {
      el = h("select", { id: id, onchange: function () { maj(this.value); dessinerFormulaire(); } }, S.schema.types.map(function (t) { return h("option", { value: t.cle, selected: t.cle === valeur, texte: t.libelle }); }));
    } else if (c.case) {
      var coche = c.cle === "exporter" ? valeur.toLowerCase() !== "non" : /^(oui|1|vrai|true|x)$/i.test(valeur);
      el = h("label", { class: "case" }, h("input", { type: "checkbox", id: id, checked: coche, onchange: function () { maj(c.cle === "exporter" ? (this.checked ? "" : "non") : (this.checked ? "oui" : "")); } }), c.case);
    } else if (/^texte\d/.test(c.genre)) {
      el = h("textarea", { id: id, rows: c.genre.slice(5) || 3, oninput: function () { maj(this.value); } }); el.value = valeur;
    } else if (S.schema.valeurs_fixes[c.genre] && c.cle !== "type") {
      el = h("select", { id: id, onchange: function () { maj(this.value); } }, h("option", { value: "", texte: "—" }),
        S.schema.valeurs_fixes[c.genre].map(function (v) { return h("option", { value: v, selected: v === valeur, texte: v }); }));
    } else {
      var liste = valeursListe(c.genre), dl = null;
      if (liste) { dl = h("datalist", { id: id + "-l" }, liste.map(function (v) { return h("option", { value: v }); })); }
      el = h("input", { type: "text", id: id, list: liste ? id + "-l" : null, spellcheck: c.cle === "texte" || c.cle === "instruction" ? "true" : "false", oninput: function () { maj(this.value); } });
      el.value = valeur;
      if (dl) el = h("div", {}, el, dl);
    }
    return h("div", { class: "champ" }, h("label", { for: id, texte: c.libelle }), el);
  }
  function majBandeau() {
    var b = $("#bandeau"); if (!b) return;
    var err = problemesPage("questions")[S.choix.questions];
    b.innerHTML = ""; if (err) b.appendChild(h("div", { class: "bandeau-erreur" }, err.map(function (p) { return h("div", { texte: "⚠ " + p.court }); })));
  }
  function ajouterLigne(type) {
    var Q = S.etat.questions, i = Math.min(Q.length, S.choix.questions + 1);
    var vide = {}; S.schema.colonnes.forEach(function (c) { vide[c] = ""; }); vide.type = type;
    if (["section", "sous_section", "texte_statique", "fin", "couverture"].indexOf(type) < 0) vide.variable = nouvelleVariable(type === "variable" ? "var" : type === "roster" ? "roster" : "q");
    modifier(function () {
      Q.splice(i, 0, vide);
      if (type === "roster" || type === "sous_section") { var fin = {}; S.schema.colonnes.forEach(function (c) { fin[c] = ""; }); fin.type = "fin"; Q.splice(i + 1, 0, fin); }
    });
    S.choix.questions = i; afficher(); var t = $("#c-texte") || $("#c-variable"); if (t) t.focus();
  }
  function nouvelleVariable(base) {
    var prises = {}; S.etat.questions.forEach(function (r) { prises[(r.variable || "").toLowerCase()] = 1; });
    for (var k = 1; ; k++) { var v = base + "_" + k; if (!prises[v]) return v; }
  }
  function dupliquer() {
    var Q = S.etat.questions, r = Q[S.choix.questions]; if (!r) return;
    var copie = JSON.parse(JSON.stringify(r));
    if (copie.variable) { var b = copie.variable.replace(/_\d+$/, ""), prises = {}; Q.forEach(function (x) { prises[(x.variable || "").toLowerCase()] = 1; }); for (var k = 2; prises[(b + "_" + k).toLowerCase()]; k++); copie.variable = b + "_" + k; }
    modifier(function () { Q.splice(S.choix.questions + 1, 0, copie); }); S.choix.questions++; afficher();
  }
  function supprimerLigne() {
    var Q = S.etat.questions; if (!Q[S.choix.questions]) return;
    modifier(function () { Q.splice(S.choix.questions, 1); }); S.choix.questions = Math.max(0, Math.min(S.choix.questions, Q.length - 1)); afficher();
  }
  function deplacer(sens) {
    var Q = S.etat.questions, i = S.choix.questions, j = i + sens; if (j < 0 || j >= Q.length) return;
    modifier(function () { var x = Q[i]; Q[i] = Q[j]; Q[j] = x; }); S.choix.questions = j; dessinerListeQuestions();
  }

  // ------------------------------------------------------------------ grilles (catégories, macros, règles, images, traductions, tables)
  var TITRES = {
    categories: ["Catégories", "Listes de réponses réutilisables. Colonne parent : cascades ; colonne image : réponse illustrée. Collez directement depuis Excel (Ctrl+V)."],
    macros: ["Macros", "Fragments d'expression réutilisables, appelés par $nom dans les conditions, validations et variables."],
    regles: ["Règles critiques", "Vérifiées sur tout l'entretien : si l'expression est fausse, le message s'affiche et l'entretien ne peut pas être envoyé."]
  };
  function pageGrille() {
    var p = S.page, colonnes = S.schema.feuilles[p];
    page.appendChild(h("h1", { texte: TITRES[p][0] })); page.appendChild(h("p", { class: "sous-titre", texte: TITRES[p][1] }));
    page.appendChild(grille(S.etat[p], colonnes, p));
  }
  function grille(lignes, colonnes, nomPage, options) {
    options = options || {};
    var estTableau = options.tableau, cadre = h("div", {});
    var barre = h("div", { class: "barre-outils" },
      h("button", { class: "btn", type: "button", texte: "＋ Ligne", onclick: function () { modifier(function () { lignes.push(estTableau ? colonnes.map(function () { return ""; }) : vide()); }); afficher(); setTimeout(function () { var ins = page.querySelectorAll("tbody tr:last-child input"); if (ins[0]) ins[0].focus(); }, 30); } }),
      h("button", { class: "btn danger", type: "button", texte: "Supprimer la ligne", onclick: function () { var i = cadre.ligneChoisie; if (i == null || !lignes[i]) return toast("Sélectionnez une ligne (clic sur son numéro)."); modifier(function () { lignes.splice(i, 1); }); afficher(); } }),
      options.outils || null, h("span", { class: "espace" }), h("span", { class: "aide", texte: lignes.length + " ligne(s) · Ctrl+V colle des cellules copiées dans Excel" }));
    function vide() { var r = {}; colonnes.forEach(function (c) { r[c] = ""; }); return r; }
    var table = h("table", { class: "grille" },
      h("thead", {}, h("tr", {}, h("th", { texte: "#" }), colonnes.map(function (c) { return h("th", { texte: c }); }), options.apercu ? h("th", { texte: "Aperçu" }) : null)));
    var corps = h("tbody", {});
    lignes.forEach(function (r, i) {
      corps.appendChild(h("tr", { "data-i": i },
        h("td", { class: "num", texte: String(i + 2), onclick: function () { cadre.ligneChoisie = i; Array.prototype.forEach.call(corps.children, function (tr, k) { tr.classList.toggle("choisie", k === i); }); } }),
        colonnes.map(function (c, j) {
          var v = estTableau ? r[j] : r[c];
          var inp = h("input", { type: "text", "data-c": j, oninput: function () { var val = this.value; modifier(function () { if (estTableau) r[j] = val; else r[c] = val; }, nomPage + i + "-" + j); },
                                 onfocus: function () { cadre.ligneChoisie = i; cadre.colonne = j; } });
          inp.value = v == null ? "" : v;
          return h("td", {}, inp);
        }), options.apercu ? h("td", {}, options.apercu(r)) : null));
    });
    table.appendChild(corps);
    cadre.appendChild(barre);
    cadre.appendChild(h("div", { class: "grille-cadre" }, table));
    cadre.addEventListener("paste", function (e) {
      var texte = (e.clipboardData || window.clipboardData).getData("text");
      if (!texte || (texte.indexOf("\t") < 0 && texte.indexOf("\n") < 0)) return;
      e.preventDefault();
      var lignesColle = texte.replace(/\r/g, "").replace(/\n$/, "").split("\n").map(function (l) { return l.split("\t"); });
      var i0 = cadre.ligneChoisie || 0, j0 = cadre.colonne || 0;
      modifier(function () {
        lignesColle.forEach(function (cells, k) {
          while (lignes.length <= i0 + k) lignes.push(estTableau ? colonnes.map(function () { return ""; }) : vide());
          cells.forEach(function (v, m) { var j = j0 + m; if (j >= colonnes.length) return; if (estTableau) lignes[i0 + k][j] = v; else lignes[i0 + k][colonnes[j]] = v; });
        });
      });
      afficher(); toast(lignesColle.length + " ligne(s) collée(s).");
    });
    cadre.dataset.page = nomPage; cadre.className = "grille-page";
    setTimeout(marquerLignesGrille, 0);
    return cadre;
  }
  function marquerLignesGrille() {
    var err = problemesPage(S.page, S.page === "tables" ? S.table : null);
    page.querySelectorAll(".grille tbody tr").forEach(function (tr) {
      var e = err[+tr.getAttribute("data-i")];
      tr.classList.toggle("erreur", !!e); tr.title = e ? e.map(function (p) { return p.court; }).join("\n") : "";
    });
  }
  function pageImages() {
    page.appendChild(h("h1", { texte: "Images" }));
    page.appendChild(h("p", { class: "sous-titre", texte: "Images, sons, vidéos et PDF joints au questionnaire : formats jpg, png, gif, bmp, svg, mp3, wav, mp4, pdf. Ils sont gardés dans ce navigateur et joints au « Projet complet (.zip) »." }));
    var entree = h("input", { type: "file", multiple: true, hidden: true, accept: ".jpg,.jpeg,.png,.gif,.bmp,.svg,.mp3,.wav,.mp4,.pdf", onchange: function () {
      var fichiers = Array.prototype.slice.call(this.files);
      Promise.all(fichiers.map(function (f) { return f.arrayBuffer().then(function (b) { return [f.name, b64(b)]; }); })).then(function (lus) {
        modifier(function () {
          lus.forEach(function (x) {
            var rel = "images/" + x[0], nom = x[0].replace(/\.[^.]+$/, "").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^A-Za-z0-9_]/g, "_").replace(/^([^A-Za-z])/, "i_$1").slice(0, 32);
            S.images[rel] = x[1];
            var existant = S.etat.images.filter(function (r) { return r.fichier === rel; })[0];
            if (!existant) S.etat.images.push({ nom: nom, fichier: rel });
          });
        });
        afficher(); toast(lus.length + " fichier(s) ajouté(s).");
      });
    } });
    page.appendChild(entree);
    page.appendChild(grille(S.etat.images, S.schema.feuilles.images, "images", {
      outils: h("button", { class: "btn primaire", type: "button", texte: "Ajouter des fichiers…", onclick: function () { entree.click(); } }),
      apercu: function (r) {
        var d = S.images[(r.fichier || "").replace(/\\/g, "/")];
        if (!d) return h("span", { class: "aide", texte: "fichier absent" });
        return /\.(png|jpe?g|gif|bmp|svg)$/i.test(r.fichier) ? h("img", { class: "apercu", alt: "", src: "data:image/" + (/svg$/i.test(r.fichier) ? "svg+xml" : r.fichier.split(".").pop().replace("jpg", "jpeg")) + ";base64," + d }) : h("span", { class: "aide", texte: "✓ présent" });
      }
    }));
  }
  function pageTables() {
    var T = S.etat.tables, noms = Object.keys(T);
    if (!S.table || !T[S.table]) S.table = noms[0] || null;
    page.appendChild(h("h1", { texte: "Tables de correspondance" }));
    page.appendChild(h("p", { class: "sous-titre", texte: "Une table associe à un code (rowcode) des valeurs numériques, utilisables dans les expressions : prix[region.Value].max." }));
    page.appendChild(h("div", { class: "barre-outils" },
      noms.length ? h("select", { class: "btn", onchange: function () { S.table = this.value; afficher(); } }, noms.map(function (n) { return h("option", { value: n, selected: n === S.table, texte: n }); })) : null,
      h("button", { class: "btn", type: "button", texte: "＋ Nouvelle table", onclick: function () {
        dialogue("Nouvelle table", [["nom", "Nom de la table", ""], ["colonnes", "Colonnes (séparées par des virgules)", "min, max"]], function (v) {
          var nom = v.nom.trim(); if (!/^[A-Za-z][A-Za-z0-9_]*$/.test(nom)) return "Nom invalide (lettres, chiffres, _).";
          if (T[nom]) return "Cette table existe déjà.";
          var cols = ["rowcode"].concat(v.colonnes.split(",").map(function (c) { return c.trim(); }).filter(Boolean));
          modifier(function () { T[nom] = { colonnes: cols, lignes: [] }; }); S.table = nom; afficher();
        });
      } }),
      S.table ? h("button", { class: "btn", type: "button", texte: "＋ Colonne", onclick: function () {
        dialogue("Ajouter une colonne", [["nom", "Nom de la colonne", ""]], function (v) {
          var c = v.nom.trim(); if (!/^[A-Za-z][A-Za-z0-9_]*$/.test(c)) return "Nom invalide.";
          modifier(function () { T[S.table].colonnes.push(c); T[S.table].lignes.forEach(function (l) { l.push(""); }); }); afficher();
        });
      } }) : null,
      S.table ? h("button", { class: "btn danger", type: "button", texte: "Supprimer la table", onclick: function () { if (confirm("Supprimer la table « " + S.table + " » ?")) { modifier(function () { delete T[S.table]; }); S.table = null; afficher(); } } }) : null));
    if (!S.table) { page.appendChild(h("div", { class: "vide" }, h("img", { src: "icone-192.png", alt: "" }), h("p", { texte: "Aucune table. Créez-en une avec « ＋ Nouvelle table »." }))); return; }
    page.appendChild(grille(T[S.table].lignes, T[S.table].colonnes, "tables", { tableau: true }));
  }
  function pageTraductions() {
    var tr = S.etat.traductions, srv = serveur();
    page.appendChild(h("h1", { texte: "Traductions" }));
    page.appendChild(h("p", { class: "sous-titre", texte: "Une colonne par langue. « Préremplir » ajoute chaque texte traduisible du questionnaire ; une cellule vide affiche le texte d'origine." }));
    var outils = [
      h("button", { class: "btn", type: "button", texte: "🌐 Ajouter une langue…", onclick: function () {
        dialogue("Ajouter une langue", [["nom", "Nom de la langue (vu par les enquêteurs)", "", LANGUES]], function (v) {
          var n = v.nom.trim(); if (!n) return "Indiquez un nom."; if (tr.langues.indexOf(n) >= 0) return "Cette langue existe déjà.";
          modifier(function () { tr.langues.push(n); }); afficher();
        });
      } }),
      tr.langues.length ? h("button", { class: "btn", type: "button", texte: "Retirer une langue…", onclick: function () {
        dialogue("Retirer une langue", [["nom", "Langue", tr.langues[0], tr.langues, true]], function (v) {
          modifier(function () { tr.langues = tr.langues.filter(function (l) { return l !== v.nom; }); tr.lignes.forEach(function (r) { delete r[v.nom]; }); }); afficher();
        });
      } }) : null,
      h("button", { class: "btn", type: "button", texte: "✨ Préremplir", onclick: function () {
        Moteur.appeler("preremplir", { etat: S.etat, images: S.images }).then(function (r) {
          modifier(function () { S.etat = r.etat; }); afficher();
          toast(r.ajoutees + " texte(s) ajouté(s)." + (r.cles ? " " + r.cles + " section(s) ont reçu une variable pour être traduites." : ""), false, 5000);
        }).catch(function (e) { erreur(new Error("Corrigez d'abord les erreurs du questionnaire : " + e.message)); });
      } }),
      h("button", { class: "btn primaire", type: "button", texte: "🌍 Traduire", disabled: !(srv && srv.traduction && srv.traduction.moteur), title: srv ? "" : "La traduction automatique passe par le serveur excel2suso et ses modules de langue", onclick: dialogueTraduire })
    ];
    page.appendChild(h("div", { class: "barre-outils" }, outils));
    if (!(srv && srv.traduction && srv.traduction.moteur)) page.appendChild(h("div", { class: "info ambre", texte: "Traduction automatique : disponible avec le serveur excel2suso et ses modules de langue (installés une fois, utilisés sans connexion par le serveur)." }));
    page.appendChild(grille(tr.lignes, ["variable", "element", "original"].concat(tr.langues), "traductions"));
  }
  function pageParametres() {
    var P = S.etat.parametres;
    page.appendChild(h("h1", { texte: "Paramètres et métadonnées" }));
    page.appendChild(h("p", { class: "sous-titre", texte: "Réglages généraux du questionnaire et métadonnées du Designer. Les champs vides ne modifient rien dans le Designer." }));
    var carte = h("div", { class: "carte" });
    S.schema.parametres.forEach(function (p) {
      var id = "p-" + p.cle, inp = h("input", { type: "text", id: id, oninput: function () { var v = this.value; modifier(function () { if (v) P[p.cle] = v; else delete P[p.cle]; }, id); } });
      inp.value = P[p.cle] || "";
      carte.appendChild(h("div", { class: "champ" }, h("label", { for: id, texte: p.cle }), h("div", {}, inp, h("div", { class: "aide", texte: p.aide }))));
    });
    page.appendChild(carte);
  }

  // ------------------------------------------------------------------ envoi (serveur)
  function pageEnvoi() {
    var srv = serveur(), E = S.envoi;
    page.appendChild(h("h1", { texte: "Envoyer vers le Designer" }));
    page.appendChild(h("p", { class: "sous-titre", texte: "Crée ou met à jour le questionnaire dans votre compte Designer, puis lance la compilation. Les erreurs sont rattachées aux lignes." }));
    if (!srv) {
      page.appendChild(h("div", { class: "carte" }, h("h3", { texte: "Serveur excel2suso nécessaire" }),
        h("p", { texte: "Le Designer de Survey Solutions n'accepte pas les requêtes envoyées directement par une page web (sécurité du navigateur). L'envoi passe donc par le serveur excel2suso, qui s'exécute sur votre poste ou dans votre organisation et ne transmet vos données qu'au Designer." }),
        h("pre", { class: "journal", texte: "pip install \"excel2suso[tout] @ git+https://github.com/pinger1234/excel2suso\"\nexcel2suso-web" }),
        h("p", { class: "aide", texte: "L'application s'ouvre alors à l'adresse http://localhost:8765, avec l'envoi, la compilation, les imports et la traduction automatique. Votre travail actuel reste disponible : enregistrez-le (.xlsx) et rouvrez-le là-bas." })));
      return;
    }
    var memo = JSON.parse(localStorage.getItem("excel2suso-connexion") || "{}");
    var f = h("div", { class: "formulaire-envoi" });
    var url = h("input", { type: "url", value: memo.url || "https://designer.mysurvey.solutions" });
    var login = h("input", { type: "text", value: memo.login || "", autocomplete: "username" });
    var mdp = h("input", { type: "password", autocomplete: "current-password", placeholder: "Jamais enregistré" });
    f.appendChild(h("div", { class: "carte" }, h("h3", { texte: "1. Connexion" }),
      h("div", { class: "rangee" }, h("label", {}, "Adresse du Designer", url), h("label", {}, "Identifiant", login)),
      h("label", {}, "Mot de passe", mdp),
      h("div", { class: "barre-outils", style: "margin:12px 0 0" }, h("button", { class: "btn", type: "button", texte: "Tester la connexion", onclick: function () {
        connexion().then(function (c) { return Moteur.api("connexion", c); }).then(function (r) { toast(r.message, !r.ok); }).catch(erreur);
      } }))));
    var modes = [["nouveau", "Nouveau questionnaire"], ["mettre_a_jour", "Mettre à jour"], ["ajouter", "Ajouter à la fin"]];
    var titre = h("input", { type: "text", value: E.titre, oninput: function () { E.titre = this.value; if (!E.varTouchee) { E.variable = varDepuisTitre(this.value); variable.value = E.variable; } } });
    var variable = h("input", { type: "text", value: E.variable, oninput: function () { E.variable = this.value; E.varTouchee = true; } });
    var qid = h("input", { type: "text", value: E.qid, placeholder: "Lien du questionnaire (…/q/details/…) ou identifiant", oninput: function () { E.qid = this.value; } });
    var zoneCible = h("div", {});
    function dessinerCible() {
      zoneCible.innerHTML = "";
      if (E.mode === "nouveau") zoneCible.appendChild(h("div", { class: "rangee" }, h("label", {}, "Titre", titre), h("label", {}, "Variable", variable)));
      else zoneCible.appendChild(h("label", {}, "Questionnaire", qid));
      if (E.mode === "mettre_a_jour") zoneCible.appendChild(h("p", { class: "aide", texte: "Le contenu du questionnaire est recréé à l'identique du classeur, sans doublon ; les identifiants des questions restent les mêmes." }));
    }
    dessinerCible();
    var compiler = h("input", { type: "checkbox", checked: true });
    f.appendChild(h("div", { class: "carte" }, h("h3", { texte: "2. Destination" }),
      h("div", { class: "modes" }, modes.map(function (m) { return h("label", {}, h("input", { type: "radio", name: "mode", value: m[0], checked: E.mode === m[0], onchange: function () { E.mode = this.value; dessinerCible(); } }), m[1]); })),
      h("div", { style: "margin-top:12px" }, zoneCible),
      h("label", { class: "case", style: "display:flex;gap:8px;align-items:center;margin-top:10px" }, compiler, "Compiler après l'envoi")));
    var jauge = h("div", { class: "jauge-envoi" }, h("i", { style: "width:" + (E.max ? Math.round(100 * E.progres / E.max) : 0) + "%" }));
    var journal = h("div", { class: "journal", "aria-live": "polite" });
    E.journal.forEach(function (m) { journal.appendChild(h("div", { class: m.style || "", texte: m.texte })); });
    var bEnvoyer = h("button", { class: "btn primaire", type: "button", texte: E.encours ? "Envoi en cours…" : "🚀 Envoyer vers le Designer", disabled: E.encours, onclick: function () {
      if (problemes().length && !S.compilation.length) return toast("Corrigez d'abord les problèmes du questionnaire (pastille rouge).", true, 5000);
      connexion().then(function (c) {
        var d = Object.assign({ etat: S.etat, images: S.images, mode: E.mode, titre: E.titre, variable: E.variable, qid: idDepuisLien(E.qid), compiler: compiler.checked }, c);
        if (E.mode === "nouveau" && !(E.titre && E.variable)) throw new Error("Indiquez le titre et la variable du nouveau questionnaire.");
        if (E.mode !== "nouveau" && !d.qid) throw new Error("Indiquez le questionnaire à mettre à jour (lien ou identifiant).");
        E.encours = true; E.journal = []; E.progres = 0; E.max = 0; afficher();
        return Moteur.tache("envoi", d, suiviEnvoi);
      }).then(function (t) {
        E.encours = false;
        var r = t.resultat || {};
        if (r.qid) { E.qid = r.qid; E.mode = "mettre_a_jour"; }
        if (r.link) E.lien = r.link;
        if (r.compilation) { S.compilation = r.compilation.problemes.map(function (p) { p.compilation = true; return p; }); majProblemes(); majNav(); majPastille(); if (S.compilation.length) $("#problemes").hidden = false; }
        Brouillon.ecrire(); afficher();
        toast(t.ok ? (r.compilation ? r.compilation.resume : "Envoi terminé.") : "L'envoi a échoué : voir le journal.", !t.ok || (r.compilation && !r.compilation.ok), 7000);
        notifierFin(t.ok ? "Questionnaire envoyé" : "Envoi échoué", r.compilation ? r.compilation.resume : "");
      }).catch(function (e) { E.encours = false; afficher(); erreur(e); });
    } });
    var bCompiler = h("button", { class: "btn", type: "button", texte: "⚙ Compiler", disabled: E.encours, onclick: function () {
      connexion().then(function (c) {
        var q = idDepuisLien(E.qid); if (!q) throw new Error("Indiquez le questionnaire (lien ou identifiant).");
        return Moteur.tache("compiler", Object.assign({ etat: S.etat, images: S.images, qid: q }, c), suiviEnvoi);
      }).then(function (t) {
        var r = t.resultat || {};
        if (r.compilation) { S.compilation = r.compilation.problemes.map(function (p) { p.compilation = true; return p; }); majProblemes(); majNav(); majPastille(); toast(r.compilation.resume, !r.compilation.ok, 6000); if (S.compilation.length) $("#problemes").hidden = false; }
      }).catch(erreur);
    } });
    f.appendChild(h("div", { class: "carte" }, h("h3", { texte: "3. Envoi" }),
      h("div", { class: "barre-outils" }, bEnvoyer, bCompiler, E.lien ? h("a", { class: "btn", href: E.lien, target: "_blank", rel: "noopener", texte: "↗ Ouvrir dans le Designer" }) : null),
      jauge, h("div", { style: "height:10px" }), journal));
    page.appendChild(f);
    function connexion() {
      if (!login.value || !mdp.value) return Promise.reject(new Error("Indiquez votre identifiant et votre mot de passe du Designer."));
      localStorage.setItem("excel2suso-connexion", JSON.stringify({ url: url.value, login: login.value }));
      return Promise.resolve({ url: url.value, login: login.value, mdp: mdp.value });
    }
    function suiviEnvoi(t) {
      if (t.debut) return;
      (t.messages || []).forEach(function (m) { E.journal.push(m); journal.appendChild(h("div", { class: m.style || "", texte: m.texte })); });
      journal.scrollTop = journal.scrollHeight;
      E.max = t.max; E.progres = t.progres;
      jauge.firstChild.style.width = (t.max ? Math.round(100 * t.progres / t.max) : (t.fini ? 100 : 5)) + "%";
    }
  }
  function varDepuisTitre(t) { var v = t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 32); return /^[a-z]/.test(v) ? v : (v ? "q_" + v : ""); }
  function idDepuisLien(t) { var m = /([0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12})/.exec(t || ""); return m ? m[1].replace(/-/g, "") : ""; }
  function notifierFin(titre, texte) {
    if (document.visibilityState === "visible" || !("Notification" in window)) return;
    if (Notification.permission === "granted") new Notification(titre, { body: texte, icon: "icone-192.png" });
  }

  // ------------------------------------------------------------------ imports et traduction (serveur)
  function dialogue(titre, champs, valider, texteOk) {
    var d = h("dialog", {}), f = h("form", { method: "dialog" });
    var entrees = {};
    f.appendChild(h("h2", { texte: titre }));
    champs.forEach(function (c) {
      var el;
      if (c[4]) el = h("select", {}, c[3].map(function (v) { return h("option", { value: v, texte: v }); }));
      else { el = h("input", { type: c[0] === "mdp" ? "password" : "text", value: c[2] || "", list: c[3] ? "dl-" + c[0] : null }); }
      entrees[c[0]] = el;
      f.appendChild(h("label", {}, c[1], el, c[3] && !c[4] ? h("datalist", { id: "dl-" + c[0] }, c[3].map(function (v) { return h("option", { value: v }); })) : null));
    });
    var msg = h("div", { class: "aide" });
    f.appendChild(msg);
    f.appendChild(h("div", { class: "actions" }, h("button", { class: "btn", value: "annuler", formnovalidate: true, texte: "Annuler" }), h("button", { class: "btn primaire", value: "ok", texte: texteOk || "Valider" })));
    f.addEventListener("submit", function (e) {
      if (e.submitter && e.submitter.value === "annuler") return;
      e.preventDefault();
      var v = {}; for (var k in entrees) v[k] = entrees[k].value;
      var r = valider(v, msg);
      if (r && r.then) { r.then(function (x) { if (typeof x === "string") msg.textContent = x; else d.close(); }); return; }
      if (typeof r === "string") msg.textContent = r; else d.close();
    });
    d.appendChild(f); document.body.appendChild(d); d.addEventListener("close", function () { d.remove(); }); d.showModal();
    var premier = f.querySelector("input,select"); if (premier) premier.focus();
    return d;
  }
  function suiviSimple(t) { if (t.messages && t.messages.length) toast(t.messages[t.messages.length - 1].texte, false, 6000); }
  function finImport(t, nom) {
    var r = t.resultat; if (!r) return;
    charger(r.etat, r.images, nom, r.qid ? { qid: r.qid } : null);
    if (r.rapport) { var p = (r.rapport.a_completer || []).concat(r.rapport.hypotheses || []).concat(r.rapport.a_revoir || []); toast("Import terminé." + (p.length ? " " + p.length + " point(s) à vérifier : " + p[0] : ""), false, 9000); }
  }
  function dialogueImportDesigner() {
    var memo = JSON.parse(localStorage.getItem("excel2suso-connexion") || "{}");
    dialogue("Importer depuis le Designer", [["url", "Adresse du Designer", memo.url || "https://designer.mysurvey.solutions"], ["login", "Identifiant", memo.login || ""], ["mdp", "Mot de passe", ""], ["lien", "Lien du questionnaire (…/q/details/…)", ""]], function (v, msg) {
      if (!v.login || !v.mdp || !v.lien) return "Tous les champs sont nécessaires.";
      msg.textContent = "Lecture du questionnaire…";
      return Moteur.tache("import/designer", v, function (t) { if (t.max) msg.textContent = "Lecture : " + t.progres + " / " + t.max; })
        .then(function (t) { finImport(t, "Import Designer.xlsx"); return true; }).catch(function (e) { return e.message; });
    }, "Importer");
  }
  function dialogueImportHQ() {
    var d = dialogue("Récupérer depuis Headquarters", [["url", "Adresse du serveur Headquarters", ""], ["espace", "Espace de travail", "primary"], ["login", "Compte (administrateur ou utilisateur API)", ""], ["mdp", "Mot de passe", ""], ["qid", "Questionnaire (identifiant$version) — laissez vide pour lister", ""]], function (v, msg) {
      if (!v.url || !v.login || !v.mdp) return "Adresse, compte et mot de passe sont nécessaires.";
      if (!v.qid) {
        msg.textContent = "Recherche des questionnaires…";
        return Moteur.api("hq/lister", v).then(function (r) {
          var liste = r.questionnaires || [];
          var champ = d.querySelector("input:last-of-type");
          var dl = h("datalist", { id: "dl-hq" }, liste.map(function (q) { return h("option", { value: q.id + "$" + q.version, texte: q.titre + " — version " + q.version }); }));
          d.querySelector("form").appendChild(dl); d.querySelectorAll("input")[4].setAttribute("list", "dl-hq");
          return liste.length + " questionnaire(s) trouvés : choisissez-en un dans le dernier champ.";
        }).catch(function (e) { return e.message; });
      }
      var p = v.qid.split("$"); v.qid = p[0]; v.version = p[1] ? +p[1] : null;
      msg.textContent = "Récupération…";
      return Moteur.tache("import/hq", v, function (t) { if (t.max) msg.textContent = "Lecture : " + t.progres + " / " + t.max; })
        .then(function (t) { finImport(t, "Import Headquarters.xlsx"); return true; }).catch(function (e) { return e.message; });
    }, "Continuer");
  }
  function importPdf() { var i = h("input", { type: "file", accept: ".pdf" }); i.onchange = function () { if (i.files[0]) importPdfFichier(i.files[0]); }; i.click(); }
  function importPdfFichier(f) {
    if (!(serveur() && serveur().pdf)) return toast("L'import PDF nécessite le serveur excel2suso avec l'option PDF.", true);
    toast("Conversion du PDF…", false, 20000);
    f.arrayBuffer().then(function (b) { return Moteur.tache("import/pdf", { fichier: b64(b) }, suiviSimple); })
      .then(function (t) { finImport(t, f.name.replace(/\.pdf$/i, ".xlsx")); }).catch(erreur);
  }
  function dialogueTraduire() {
    var tr = S.etat.traductions, srv = serveur();
    if (!tr.langues.length) return toast("Ajoutez d'abord une langue.", true);
    var codes = { english: "en", "español": "es", "português": "pt", "العربية": "ar", kiswahili: "sw", "français": "fr", "русский": "ru", "فارسی": "fa", "اردو": "ur", "हिन्दी": "hi", "বাংলা": "bn", "türkçe": "tr", "українська": "uk", "tiếng việt": "vi", "中文": "zh", deutsch: "de", italiano: "it" };
    var source = ((S.etat.parametres.langue_par_defaut || "Français").toLowerCase());
    dialogue("Traduire automatiquement", [["source", "Langue du questionnaire (code : fr, en…)", codes[source] || "fr"], ["cibles", "Colonnes à remplir (séparées par des virgules)", tr.langues.join(", ")], ["ecraser", "Remplacer les traductions déjà saisies ? (oui / non)", "non"]], function (v, msg) {
      var cibles = v.cibles.split(",").map(function (c) { return c.trim(); }).filter(function (c) { return tr.langues.indexOf(c) >= 0; }).map(function (c) { return [c, codes[c.toLowerCase()] || c.slice(0, 2).toLowerCase()]; });
      if (!cibles.length) return "Aucune colonne reconnue.";
      var prep = tr.lignes.length > 1 ? Promise.resolve() : Moteur.appeler("preremplir", { etat: S.etat, images: S.images }).then(function (r) { S.etat = r.etat; });
      msg.textContent = "Traduction en cours, sur le serveur, sans service en ligne…";
      return prep.then(function () { return Moteur.tache("traduire", { etat: S.etat, source: v.source, cibles: cibles, ecraser: /^o/i.test(v.ecraser) }, function (t) { if (t.max) msg.textContent = "Traduction : " + t.progres + " / " + t.max; }); })
        .then(function (t) { modifier(function () { S.etat.traductions.lignes = t.resultat.lignes; }); afficher(); toast("Traduction terminée : relisez les lignes avant l'envoi.", false, 6000); return true; })
        .catch(function (e) { return e.message; });
    }, "Traduire");
  }

  // ------------------------------------------------------------------ démarrage
  $("#b-annuler").onclick = annuler; $("#b-retablir").onclick = retablir; $("#b-ouvrir").onclick = ouvrir;
  $("#b-enregistrer").onclick = function () { enregistrer("xlsx"); };
  $("#b-envoyer").onclick = function () { aller("envoi"); };
  $("#b-plus").onclick = function (e) { e.stopPropagation(); $("#menu-enregistrer").hidden = !$("#menu-enregistrer").hidden; };
  document.addEventListener("click", function () { $("#menu-enregistrer").hidden = true; });
  $("#menu-enregistrer").addEventListener("click", function (e) {
    var a = e.target.getAttribute("data-action"); if (!a) return;
    if (a === "enregistrer") enregistrer("xlsx"); else if (a === "archive") enregistrer("archive");
    else if (a === "modele-exemple") telechargerModele(true); else if (a === "modele-vierge") telechargerModele(false);
  });
  $("#pastille").onclick = function () { if (problemes().length) $("#problemes").hidden = !$("#problemes").hidden; };
  $("#fermer-problemes").onclick = function () { $("#problemes").hidden = true; };
  document.addEventListener("keydown", function (e) {
    var ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
    if (ctrl && k === "s") { e.preventDefault(); enregistrer("xlsx"); }
    else if (ctrl && k === "o") { e.preventDefault(); ouvrir(); }
    else if (ctrl && k === "z" && !e.shiftKey && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); annuler(); }
    else if (ctrl && (k === "y" || (k === "z" && e.shiftKey)) && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); retablir(); }
    else if (ctrl && k === "z" && e.altKey) { e.preventDefault(); annuler(); }
    else if (e.key === "F8") { e.preventDefault(); var n = problemes().length; if (n) { $("#problemes").hidden = false; allerAuProbleme(((S.dernierProbleme == null ? -1 : S.dernierProbleme) + 1) % n); } }
    else if (e.altKey && S.page === "questions" && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); deplacer(e.key === "ArrowUp" ? -1 : 1); }
  });
  window.addEventListener("beforeunload", function () { Brouillon.ecrire(); });
  function majReseau() { $("#reseau").hidden = navigator.onLine !== false; }
  window.addEventListener("online", function () { majReseau(); Moteur.sonderServeur(); }); window.addEventListener("offline", majReseau); majReseau();

  var installation = null;
  window.addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); installation = e; $("#installer").hidden = false; });
  $("#installer").onclick = function () { if (installation) { installation.prompt(); installation = null; $("#installer").hidden = true; } };
  if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register("sw.js").catch(function () {});
  if ("Notification" in window && Notification.permission === "default") document.addEventListener("click", function demander() { Notification.requestPermission(); document.removeEventListener("click", demander); }, { once: true });

  Moteur.ecouter(majEtatMoteur);
  Moteur.demarrerLocal();
  majNav(); majEntete();
  page.appendChild(h("div", { class: "vide" }, h("img", { src: "icone-192.png", alt: "" }), h("p", { texte: "Préparation d'excel2suso…" })));
  Moteur.sonderServeur().then(function () { return Moteur.appeler("schema", {}); }).then(function (schema) {
    S.schema = schema;
    var params = new URLSearchParams(location.search);
    return Brouillon.lire().then(function (b) {
      if (b && b.etat && params.get("brouillon") !== "non") { S.etat = b.etat; S.images = b.images || {}; S.nom = b.nom; S.modifie = true; S.envoi.mode = b.envoi && b.envoi.qid ? "mettre_a_jour" : "nouveau"; Object.assign(S.envoi, b.envoi || {}); S.table = Object.keys(S.etat.tables || {})[0] || null; aller("questions"); verifier(); }
      else aller("accueil");
    });
  }).catch(function (e) { page.innerHTML = ""; page.appendChild(h("div", { class: "info rouge", texte: "Démarrage impossible : " + e.message })); });
  window.excel2suso = { S: S, verifier: verifier, aller: aller };
})();
