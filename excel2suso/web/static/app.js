/* excel2suso — application web. Reprise fidèle de l'application de bureau (excel2suso/interface/vues) :
   mêmes pages, mêmes boutons, mêmes textes, mêmes raccourcis. Le document est le Document de l'application de
   bureau, exécuté par le moteur Python du navigateur (session.py) : même comportement, hors ligne. */
"use strict";
(function () {
  // =================================================================== état
  var NAVIGATION = [
    ["accueil", "⌂", "Accueil"], [null, null, "RÉDACTION"], ["questions", "☰", "Questions"],
    ["categories", "≡", "Catégories"], ["macros", "$", "Macros"], ["tables", "⊞", "Tables"], ["images", "🖼\ufe0e", "Images"],
    ["regles", "⛔\ufe0e", "Règles critiques"], ["traductions", "🌐\ufe0e", "Traductions"], [null, null, "PUBLICATION"],
    ["envoi", "🚀\ufe0e", "Envoyer"]
  ];
  var TITRES = {}; NAVIGATION.forEach(function (n) { if (n[0]) TITRES[n[0]] = n[2]; }); TITRES.envoi = "Envoyer vers le Designer";
  var PAGES_DOCUMENT = ["questions", "categories", "macros", "tables", "images", "regles", "traductions"];
  var DESIGNER_URL = "https://designer.mysurvey.solutions";

  var S = {
    schema: null, vue: null, rapport: null, compilation: [], page: "accueil", session: null, docId: null,
    pages: {}, poignee: null
  };
  var R = (function () {          // réglages (comme Reglages de l'application de bureau)
    var cle = "excel2suso-reglages", d = {};
    try { d = JSON.parse(localStorage.getItem(cle) || "{}"); } catch (e) { d = {}; }
    return { get: function (k, v) { return d[k] != null ? d[k] : v; },
             set: function (k, v) { d[k] = v; try { localStorage.setItem(cle, JSON.stringify(d)); } catch (e) {} } };
  })();
  try { S.session = sessionStorage.getItem("excel2suso-session"); } catch (e) {}
  if (!S.session) { S.session = Math.random().toString(36).slice(2); try { sessionStorage.setItem("excel2suso-session", S.session); } catch (e) {} }

  var $ = function (s, r) { return (r || document).querySelector(s); };

  /* Langue de l'interface (comme interface/i18n.py) : les textes sont écrits en français ; en anglais, ils sont
     remplacés à l'affichage d'après le catalogue en.json (textes exacts et motifs à parties variables {}).
     Ce qui est saisi par l'utilisateur est marqué translate="no" et n'est pas touché. */
  var Langue = (function () {
    var code = R.get("langue_interface", null) || (/^fr/i.test(navigator.language || "fr") ? "fr" : "en");
    if (["fr", "en"].indexOf(code) < 0) code = "fr";
    var exact = {}, motifs = [], cache = {}, pret = null;
    function echapper(t) { return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
    function remplir(modele, valeurs) {
      var m = modele.split("{}"); if (m.length - 1 !== valeurs.length) return null;
      var r = m[0]; for (var i = 0; i < valeurs.length; i++) r += valeurs[i] + m[i + 1]; return r;
    }
    function traduire(t, p) {
      p = p || 0;
      if (Object.prototype.hasOwnProperty.call(exact, t)) return exact[t];
      var coeur = t.trim();
      if (coeur !== t && Object.prototype.hasOwnProperty.call(exact, coeur)) return t.replace(coeur, exact[coeur]);
      for (var i = 0; i < motifs.length; i++) {
        var mo = motifs[i];
        if (mo.indice && t.indexOf(mo.indice) < 0) continue;
        var m = mo.rx.exec(t);
        if (m) {
          var v = m.slice(1).map(function (g) { return p < 3 ? traduire(g, p + 1) : g; });
          var r = remplir(mo.en, v); if (r !== null) return r;
        }
      }
      var s;
      if (p < 3 && (s = /^([^\p{L}\p{N}\s]{1,3}\s+|\S{1,2}\s{2,})(\p{L}[\s\S]*)$/u.exec(t))) { var suite = traduire(s[2], p + 1); if (suite !== s[2]) return s[1] + suite; }
      if (p < 3 && (s = /^(\p{L}[\s\S]*?)(\s+[^\p{L}\p{N}\s()]{1,3})$/u.exec(t))) { var deb = traduire(s[1], p + 1); if (deb !== s[1]) return deb + s[2]; }
      if (p && t.indexOf(", ") >= 0) { var parts = t.split(", "), tp = parts.map(function (x) { return traduire(x, p + 1); }); if (tp.join("\u0001") !== parts.join("\u0001")) return tp.join(", "); }
      if (p < 3 && t.length > 2 && t === t.toUpperCase() && t !== t.toLowerCase()) {
        var f = t.charAt(0) + t.slice(1).toLowerCase(), tf = traduire(f, p + 1); if (tf !== f) return tf.toUpperCase();
      }
      if (p < 2 && t.indexOf("\n") >= 0) { var l = t.split("\n"), tl = l.map(function (x) { return x.trim() ? traduire(x, p + 1) : x; }); if (tl.join("\n") !== t) return tl.join("\n"); }
      return t;
    }
    function T(t) {
      if (code === "fr" || typeof t !== "string" || !t.trim()) return t;
      if (Object.prototype.hasOwnProperty.call(cache, t)) return cache[t];
      var r = cache[t] = traduire(t);
      if (r === t && window.excel2susoManquants && /[a-zà-ÿ]{3}/i.test(t)) window.excel2susoManquants.add(t);   // tests
      return r;
    }
    var ATTRIBUTS = ["title", "placeholder", "aria-label"];
    function protege(n) { var e = n.nodeType === 1 ? n : n.parentElement; return !e || !!e.closest("[translate=no],script,style,textarea"); }
    function texte(n) { if (!protege(n)) { var v = T(n.nodeValue); if (v !== n.nodeValue) n.nodeValue = v; } }
    function attributs(e) {
      if (e.closest && e.closest("[translate=no]")) return;
      ATTRIBUTS.forEach(function (a) { var v = e.getAttribute && e.getAttribute(a); if (v) { var t = T(v); if (t !== v) e.setAttribute(a, t); } });
      if (e.tagName === "INPUT" && (e.type === "button" || e.type === "submit") && e.value) e.value = T(e.value);
    }
    function parcourir(racine) {
      if (racine.nodeType === 3) return texte(racine);
      if (racine.nodeType !== 1 || protege(racine)) return;
      attributs(racine);
      var w = document.createTreeWalker(racine, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
      for (var n = w.nextNode(); n; n = w.nextNode()) { if (n.nodeType === 3) texte(n); else attributs(n); }
    }
    function charger() {
      if (code === "fr") return Promise.resolve();
      return fetch("en.json", { cache: "no-cache" }).then(function (r) { return r.json(); }).then(function (c) {
        exact = c.exact || {};
        motifs = (c.motifs || []).map(function (m) {
          var morceaux = m[0].split("{}");
          return { longueur: m[0].length - 2 * (morceaux.length - 1), indice: morceaux.reduce(function (a, b) { return b.length > a.length ? b : a; }, ""),
                   rx: new RegExp("^" + morceaux.map(echapper).join("([\\s\\S]+?)") + "$"), en: m[1] };
        }).sort(function (a, b) { return b.longueur - a.longueur; });
        document.documentElement.lang = "en";
        parcourir(document.documentElement);
        new MutationObserver(function (ms) {
          ms.forEach(function (m) {
            if (m.type === "characterData") texte(m.target);
            else if (m.type === "attributes") attributs(m.target);
            else m.addedNodes.forEach(parcourir);
          });
        }).observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRIBUTS });
      }).catch(function () { code = "fr"; });
    }
    pret = charger();
    return { code: function () { return code; }, T: T, pret: function () { return pret; },
             changer: function (c) { R.set("langue_interface", c); location.reload(); } };
  })();
  var T = Langue.T;

  /* Accessibilité : dans les formulaires « étiquette, champ », chaque champ reçoit le nom de son étiquette. */
  function lierEtiquettes(racine) {
    (racine.querySelectorAll ? racine.querySelectorAll(".formulaire-2col > label") : []).forEach(function (l) {
      var c = l.nextElementSibling;
      if (c && /^(INPUT|SELECT|TEXTAREA)$/.test(c.tagName) && !c.getAttribute("aria-label") && !l.htmlFor) {
        if (!c.id) c.id = "champ-" + Math.random().toString(36).slice(2, 9);
        l.htmlFor = c.id;
      }
    });
  }
  new MutationObserver(function (ms) {
    ms.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1) lierEtiquettes(n.parentNode || n); }); });
  }).observe(document.documentElement, { childList: true, subtree: true });

  /* Statistiques anonymes d'utilisation (comme moteur/statistiques.py) : nom de la fonction, interface « web » et
     version, une fois par session ; le navigateur ajoute son type et son système. Jamais le contenu d'un
     questionnaire, une adresse de serveur ou un identifiant. Rien avant l'avis, rien après un refus. */
  var Stats = (function () {
    var meta = document.querySelector('meta[name="excel2suso-statistiques"]');
    var adresse = meta && /^(https:\/\/|http:\/\/127\.0\.0\.1:)[^\s'"]+$/.test(meta.content) ? meta.content.replace(/\/$/, "") : "";   // 127.0.0.1 : tests
    var deja = {};
    var TITRES = { demarrage: "Lancement", nouveau: "Nouveau questionnaire", ouvrir: "Ouverture d'un classeur", exemple: "Questionnaire d'exemple",
      modele: "Modèle Excel", apercu: "Aperçu interactif", envoi_designer: "Envoi au Designer", mise_a_jour_designer: "Mise à jour d'un questionnaire du Designer",
      compilation: "Compilation", import_designer: "Import depuis le Designer", import_headquarters: "Récupération depuis Headquarters",
      import_pdf: "Import d'un PDF", conversion_xlsform: "Conversion d'un formulaire ODK / KoboToolbox", export_xlsform: "Export en XLSForm",
      envoi_kobo: "Envoi vers KoboToolbox", import_kobo: "Récupération depuis KoboToolbox", traduction_auto: "Traduction automatique" };
    var AVIS = "excel2suso envoie des statistiques anonymes d'utilisation : le nom des fonctions utilisées (envoi au Designer, import, export…), l'interface, la version et le type de navigateur. Jamais le contenu ni le titre de vos questionnaires, ni vos adresses de serveur, identifiants ou mots de passe, ni aucun identifiant de personne ou d'appareil.";
    function configure() { return !!adresse && navigator.doNotTrack !== "1"; }
    function choix() { return R.get("statistiques", null); }        // null : avis pas encore montré
    function url(fonction, version) {
      var chemin = "/web/" + fonction + (fonction === "demarrage" && version ? "/" + version : "");
      return adresse + "/count?p=" + encodeURIComponent(chemin) + "&t=" + encodeURIComponent(TITRES[fonction]) + "&e=true&rnd=" + Math.random().toString(36).slice(2);
    }
    function signaler(fonction) {
      if (!configure() || choix() !== true || deja[fonction] || !TITRES[fonction]) return false;
      deja[fonction] = true;
      try { fetch(url(fonction, S.schema && S.schema.version), { mode: "no-cors", credentials: "omit", referrerPolicy: "no-referrer", keepalive: true, cache: "no-store" }).catch(function () {}); } catch (e) { /* rien */ }
      return true;
    }
    function definir(actif) { R.set("statistiques", !!actif); if (actif) signaler("demarrage"); }
    /* Avis au premier lancement : bandeau discret, sans blocage ; ignoré, il vaut accord (statistiques par défaut). */
    function avis() {
      if (!configure()) return;
      if (choix() !== null) { signaler("demarrage"); return; }
      if (document.querySelector("dialog[open]")) { setTimeout(avis, 1500); return; }     // après la visite guidée
      var bandeau = h("div", { class: "bandeau-statistiques", role: "region", "aria-label": "Statistiques anonymes d'utilisation" },
        h("div", {}, h("b", { texte: "Aidez à améliorer excel2suso. " }), AVIS + " Vous pouvez refuser maintenant ou à tout moment (menu ⋯)."),
        h("div", { class: "ligne-boutons" },
          bouton("Refuser", { rappel: function () { definir(false); bandeau.remove(); notifier("Aucune statistique ne sera envoyée."); } }),
          bouton("D'accord", { principal: true, rappel: function () { bandeau.remove(); signaler("demarrage"); } })));
      document.body.appendChild(bandeau);
      R.set("statistiques", true);                        // sans réponse : accord ; le lancement attend 30 s
      setTimeout(function () { if (choix() === true) signaler("demarrage"); }, 30000);
    }
    return { signaler: signaler, avis: avis, definir: definir, configure: configure, choix: choix, url: url, AVIS: AVIS };
  })();

  // =================================================================== éléments (composants.py)
  function h(balise, attrs) {
    var el = document.createElement(balise);
    for (var k in attrs || {}) {
      var v = attrs[k];
      if (v == null || v === false) continue;
      if (k === "class") el.className = v; else if (k === "texte") el.textContent = v; else if (k === "html") el.innerHTML = v;
      else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
      else if (k.slice(0, 2) === "on") el.addEventListener(k.slice(2), v); else if (v === true) el.setAttribute(k, ""); else el.setAttribute(k, v);
    }
    for (var i = 2; i < arguments.length; i++) ajouter(el, arguments[i]);
    return el;
  }
  function ajouter(el, e) {
    if (e == null || e === false) return;
    if (Array.isArray(e)) { e.forEach(function (x) { ajouter(el, x); }); return; }
    el.appendChild(typeof e === "string" ? document.createTextNode(e) : e);
  }
  function bouton(texte, opts) {
    opts = opts || {};
    return h("button", { type: "button", class: "btn" + (opts.principal ? " principal" : "") + (opts.nom ? " " + opts.nom : ""),
                         title: opts.info, onclick: opts.rappel, disabled: opts.desactive }, texte);
  }
  function boutonPlat(texte, info, rappel) { return h("button", { type: "button", class: "plat", title: info, onclick: rappel }, texte); }
  function etiquette(texte, classe) { return h("div", { class: classe || "" }, texte); }
  function carte(titre, aide) {
    var c = h("div", { class: "carte" });
    if (titre) c.appendChild(etiquette(titre, "titre-carte"));
    if (aide) c.appendChild(etiquette(aide, "aide"));
    return c;
  }
  function carteCliquable(symbole, titre, description, classe, rappel) {
    var c = h("button", { type: "button", class: (classe || "carte carte-survol") + " carte-cliquable", onclick: rappel },
      h("span", { class: "ico", texte: symbole }),
      h("span", { class: "textes" }, h("span", { class: "titre-carte", texte: titre }), h("span", { class: "aide description", texte: description })));
    return c;
  }
  function etatVide(symbole, titre, texte, boutonTexte, rappel) {
    return h("div", { class: "etat-vide" }, h("img", { src: "icone-192.png", alt: "" }),
      etiquette(symbole + "   " + titre, "titre-carte"), etiquette(texte, "aide"),
      boutonTexte ? bouton(boutonTexte, { principal: true, rappel: rappel }) : null);
  }
  function puce(el, texte, etat) { el.textContent = texte; el.className = "puce " + ({ ok: "ok", err: "err" }[etat] || "neutre"); el.hidden = false; }

  var notifier = (function () {
    var t;
    return function (texte, erreur, duree) {
      var el = $("#toast");
      el.textContent = texte; el.className = "toast" + (erreur ? " err" : ""); el.hidden = false;
      clearTimeout(t);
      t = setTimeout(function () { el.classList.add("sortie"); t = setTimeout(function () { el.hidden = true; }, 400); }, duree || 3200);
    };
  })();

  // --- menus (QMenu)
  var menuOuvert = null;
  function fermerMenu() { if (menuOuvert) { menuOuvert.remove(); menuOuvert = null; } }
  function ouvrirMenu(elements, x, y, ancre) {
    fermerMenu();
    var m = construireMenu(elements);
    document.body.appendChild(m);
    var r = ancre ? ancre.getBoundingClientRect() : null;
    var gx = r ? r.right - m.offsetWidth : x, gy = r ? r.bottom + 4 : y;
    m.style.left = Math.max(6, Math.min(gx, innerWidth - m.offsetWidth - 6)) + "px";
    m.style.top = Math.max(6, Math.min(gy, innerHeight - m.offsetHeight - 6)) + "px";
    menuOuvert = m;
    var premier = m.querySelector("button:not(:disabled)"); if (premier) premier.focus();
    return m;
  }
  function construireMenu(elements) {
    var m = h("div", { class: "menu", role: "menu" });
    elements.forEach(function (e) {
      if (!e) return;
      if (e === "-") { m.appendChild(h("hr")); return; }
      if (e.section) { m.appendChild(h("div", { class: "menu-section", texte: e.section })); return; }
      var b = h("button", { type: "button", role: "menuitem", title: e.info, disabled: e.desactive },
        h("span", { texte: e.texte }), e.raccourci ? h("span", { class: "raccourci", texte: e.raccourci }) : (e.sous ? h("span", { class: "raccourci", texte: "›" }) : null));
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (e.sous) { var r = b.getBoundingClientRect(); var sm = construireMenu(e.sous); sm.style.left = (r.right + 2) + "px"; sm.style.top = r.top + "px"; document.body.appendChild(sm); var ancien = menuOuvert; menuOuvert = sm; sm._parent = ancien; return; }
        var parent = menuOuvert && menuOuvert._parent; if (parent) parent.remove();
        fermerMenu(); e.action && e.action();
      });
      m.appendChild(b);
    });
    m.addEventListener("keydown", function (ev) {
      var bs = Array.prototype.slice.call(m.querySelectorAll("button:not(:disabled)")), i = bs.indexOf(document.activeElement);
      if (ev.key === "ArrowDown") { ev.preventDefault(); (bs[i + 1] || bs[0]).focus(); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); (bs[i - 1] || bs[bs.length - 1]).focus(); }
      else if (ev.key === "Escape") { ev.preventDefault(); fermerMenu(); }
    });
    return m;
  }
  document.addEventListener("mousedown", function (e) {
    if (menuOuvert && !e.target.closest(".menu")) { var p = menuOuvert._parent; if (p) p.remove(); fermerMenu(); }
  });

  // --- boîtes de dialogue (QDialog / QMessageBox)
  function dialogue(titreFenetre, construire, largeur) {
    return new Promise(function (resoudre) {
      var d = h("dialog", { "aria-label": titreFenetre, style: { width: (largeur || 520) + "px" } });
      var corps = h("div", { class: "corps-dialogue" });
      d.appendChild(corps);
      var fini = false;
      var api = { fermer: function (valeur) { if (fini) return; fini = true; d.close(); d.remove(); resoudre(valeur); }, dialogue: d };
      construire(corps, api);
      d.addEventListener("cancel", function (e) { e.preventDefault(); if (!d._bloque) api.fermer(null); });
      document.body.appendChild(d);
      d.showModal();
      var f = corps.querySelector("input:not([type=checkbox]),select,textarea,.btn.principal"); if (f) f.focus();
    });
  }
  function boutonsBas(gauche, droite) {
    return h("div", { class: "boutons" }, gauche || null, h("span", { class: "espace" }), droite);
  }
  function demanderTexte(titre, question, valeur) {
    return dialogue(titre, function (c, api) {
      var entree = h("input", { type: "text", value: valeur || "" });
      c.appendChild(etiquette(question, "")); c.appendChild(entree);
      var ok = function () { api.fermer(entree.value.trim() || null); };
      entree.addEventListener("keydown", function (e) { if (e.key === "Enter") ok(); });
      c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }), bouton("OK", { principal: true, rappel: ok })]));
      setTimeout(function () { entree.select(); }, 0);
    }, 420);
  }
  /* Mot de passe du Designer et de Headquarters gardé sur cet appareil, oublié après 2 jours sans utilisation :
     chiffré (AES-GCM) avec une clé que le navigateur crée et range dans IndexedDB sans pouvoir l'exporter.
     Chaque connexion réussie repousse l'échéance ; l'utilisateur peut décocher la case pour ne rien garder. */
  var Secrets = (function () {
    var DUREE = 2 * 24 * 3600 * 1000, BASE = "excel2suso-secrets";
    var dispo = !!(window.indexedDB && window.crypto && crypto.subtle && window.isSecureContext);
    function ouvrir() {
      return new Promise(function (ok, ko) {
        var r = indexedDB.open(BASE, 1);
        r.onupgradeneeded = function () { r.result.createObjectStore("cles"); r.result.createObjectStore("mdp"); };
        r.onsuccess = function () { ok(r.result); }; r.onerror = function () { ko(r.error); };
      });
    }
    function op(magasin, mode, f) {
      return ouvrir().then(function (db) {
        return new Promise(function (ok, ko) {
          var tx = db.transaction(magasin, mode), req = f(tx.objectStore(magasin));
          tx.oncomplete = function () { db.close(); ok(req && req.result); };
          tx.onerror = function () { db.close(); ko(tx.error); };
        });
      });
    }
    function cle() {
      return op("cles", "readonly", function (st) { return st.get("aes"); }).then(function (k) {
        if (k) return k;
        return crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]).then(function (k2) {
          return op("cles", "readwrite", function (st) { st.put(k2, "aes"); }).then(function () { return k2; });
        });
      });
    }
    function id(service, url, login) { return service + "|" + String(url || "").replace(/\/+$/, "") + "|" + login; }
    function oublier(service, url, login) { return dispo ? op("mdp", "readwrite", function (st) { st.delete(id(service, url, login)); }).catch(function () {}) : Promise.resolve(); }
    function garder(service, url, login, mdp) {
      if (!dispo || !url || !login || !mdp) return Promise.resolve(false);
      var iv = crypto.getRandomValues(new Uint8Array(12));
      return cle().then(function (c) { return crypto.subtle.encrypt({ name: "AES-GCM", iv: iv }, c, new TextEncoder().encode(mdp)); })
        .then(function (data) { return op("mdp", "readwrite", function (st) { st.put({ iv: iv, data: data, dernier: Date.now() }, id(service, url, login)); }); })
        .then(function () { return true; }, function () { return false; });
    }
    function lire(service, url, login) {
      if (!dispo || !url || !login) return Promise.resolve("");
      var k = id(service, url, login);
      return op("mdp", "readonly", function (st) { return st.get(k); }).then(function (e) {
        if (!e) return "";
        if (Date.now() - e.dernier > DUREE) return oublier(service, url, login).then(function () { return ""; });
        return cle().then(function (c) { return crypto.subtle.decrypt({ name: "AES-GCM", iv: e.iv }, c, e.data); })
          .then(function (b) { return new TextDecoder().decode(b); });
      }).catch(function () { return ""; });
    }
    function purger() {      // au démarrage : efface tout mot de passe arrivé à échéance
      if (!dispo) return Promise.resolve();
      return ouvrir().then(function (db) {
        var tx = db.transaction("mdp", "readwrite"), cur = tx.objectStore("mdp").openCursor();
        cur.onsuccess = function () { var c = cur.result; if (!c) return; if (Date.now() - c.value.dernier > DUREE) c.delete(); c.continue(); };
        tx.oncomplete = function () { db.close(); };
      }).catch(function () {});
    }
    return { disponible: dispo, lire: lire, garder: garder, oublier: oublier, purger: purger, DUREE: DUREE };
  })();
  Secrets.purger();
  /* Case « Se souvenir du mot de passe » liée aux champs adresse, identifiant et mot de passe d'un formulaire. */
  function caseMemoire(service, url, login, mdp) {
    var c = h("input", { type: "checkbox" });
    c.checked = Secrets.disponible && R.get("garder_mdp", true) !== false;
    var el = h("label", { class: "case", hidden: !Secrets.disponible, title: "Gardé chiffré dans ce navigateur, jamais envoyé ailleurs. Chaque connexion repousse l'échéance ; après 2 jours sans utilisation, il est effacé et redemandé." },
      c, "Se souvenir du mot de passe sur cet appareil (oublié après 2 jours sans utilisation)");
    mdp.placeholder = Secrets.disponible ? "Gardé 2 jours au plus si la case est cochée" : "Jamais enregistré";
    function remplir() { if (!mdp.value) Secrets.lire(service, url.value.trim(), login.value.trim()).then(function (m) { if (m && !mdp.value) { mdp.value = m; mdp.dispatchEvent(new Event("input")); } }); }
    url.addEventListener("change", remplir); login.addEventListener("change", remplir); remplir();
    c.addEventListener("change", function () { R.set("garder_mdp", c.checked); if (!c.checked) Secrets.oublier(service, url.value.trim(), login.value.trim()); });
    return { el: el, case: c, apresConnexion: function () {
      var u = url.value.trim(), l = login.value.trim();
      return c.checked ? Secrets.garder(service, u, l, mdp.value) : Secrets.oublier(service, u, l);
    } };
  }

  /* Liste avec recherche (questionnaires du Designer ou de Headquarters) : chaque mot tapé doit figurer,
     accents et casse ignorés. onActive(élément) : double-clic ou Entrée. */
  function sansAccents(t) { return String(t || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function listeRecherche(invite, onActive, nom) {
    nom = nom || "questionnaire";
    var elements = [], libelle = null, courant = -1, visibles = [];
    var champ = h("input", { type: "search", placeholder: invite || "Rechercher un questionnaire (titre, variable, identifiant…)", "aria-label": "Rechercher dans la liste" });
    var liste = h("ul", { class: "liste-recherche-items", translate: "no", role: "listbox", tabindex: "0", "aria-label": nom.charAt(0).toUpperCase() + nom.slice(1) + "s" });
    var compteur = etiquette("", "aide");
    function dessiner() {
      var mots = sansAccents(champ.value).split(/\s+/).filter(Boolean);
      liste.innerHTML = ""; visibles = [];
      elements.forEach(function (e, k) {
        var cle = sansAccents([e.titre, e.variable, e.id, e.date, e.version, e.proprietaire].join(" "));
        if (!mots.every(function (m) { return cle.indexOf(m) >= 0; })) return;
        visibles.push(k);
        var l = libelle(e);
        var li = h("li", { role: "option", "aria-selected": k === courant ? "true" : "false", class: k === courant ? "choisi" : "",
          onclick: function () { courant = k; dessiner(); }, ondblclick: function () { courant = k; if (onActive) onActive(e); } },
          h("b", { texte: l[0] }), h("span", { class: "aide", texte: l[1] || "" }));
        liste.appendChild(li);
      });
      if (visibles.length && visibles.indexOf(courant) < 0) { courant = visibles[0]; var p = liste.firstChild; p.classList.add("choisi"); p.setAttribute("aria-selected", "true"); }
      if (!visibles.length) courant = -1;
      compteur.textContent = !elements.length ? "" : mots.length ? visibles.length + " " + nom + "(s) sur " + elements.length : elements.length + " " + nom + "(s)";
    }
    function deplacer(d) { var i = visibles.indexOf(courant); if (!visibles.length) return; courant = visibles[Math.max(0, Math.min(visibles.length - 1, i + d))]; dessiner(); var c = liste.querySelector(".choisi"); if (c) c.scrollIntoView({ block: "nearest" }); }
    function touche(ev) {
      if (ev.key === "ArrowDown") { ev.preventDefault(); deplacer(1); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); deplacer(-1); }
      else if (ev.key === "Enter" && courant >= 0 && onActive) { ev.preventDefault(); onActive(elements[courant]); }
    }
    champ.addEventListener("input", dessiner); champ.addEventListener("keydown", touche); liste.addEventListener("keydown", touche);
    return {
      el: h("div", { class: "liste-recherche" }, champ, liste, compteur), champ: champ,
      remplir: function (items, fonctionLibelle) { elements = items || []; libelle = fonctionLibelle; courant = elements.length ? 0 : -1; dessiner(); },
      selection: function () { return courant >= 0 ? elements[courant] : null; }
    };
  }
  function libelleDesigner(q) { return [q.titre, "modifié le " + (q.date || "?") + (q.proprietaire ? " · " + q.proprietaire : "")]; }
  function libelleHq(q) { return [q.titre + " — version " + q.version, q.variable + " · " + q.date]; }
  /* Mes questionnaires du Designer -> questionnaire choisi (ou null). */
  function choisirDansDesigner(connexion) {
    if (!(connexion.url && connexion.login && connexion.mdp)) { notifier("Renseignez l'adresse, l'identifiant et le mot de passe pour afficher vos questionnaires.", true); return Promise.resolve(null); }
    var prog = dialogueProgression("liste de vos questionnaires", "Connexion au Designer…");
    return Moteur.reseau("designer/lister", connexion).then(function (r) {
      prog.fermer();
      var items = r.questionnaires || [];
      if (!items.length) { notifier("Aucun questionnaire dans ce compte Designer."); return null; }
      return dialogue("Mes questionnaires du Designer", function (c, api) {
        var lr = listeRecherche(null, function (q) { api.fermer(q); });
        c.appendChild(h("div", { class: "titre-carte", texte: "Mes questionnaires du Designer" }));
        c.appendChild(etiquette("Les vôtres et ceux partagés avec vous, les plus récents d'abord.", "aide"));
        c.appendChild(lr.el); lr.remplir(items, libelleDesigner);
        c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }),
          bouton("Choisir", { principal: true, rappel: function () { api.fermer(lr.selection()); } })]));
        setTimeout(function () { lr.champ.focus(); }, 0);
      }, 640);
    }, function (e) { prog.fermer(); notifier(e.message, true, 6000); return null; });
  }
  function confirmer(titre, question, oui, danger) {
    return dialogue(titre, function (c, api) {
      c.appendChild(h("div", { class: "titre-carte", texte: (danger ? "⚠  " : "") + titre }));
      c.appendChild(h("div", { style: { whiteSpace: "pre-wrap" }, texte: question }));
      c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(false); } }),
        bouton(oui || "Continuer", { principal: true, rappel: function () { api.fermer(true); } })]));
    }, 460);
  }
  function erreur(titre, texte) {
    return dialogue(titre, function (c, api) {
      c.appendChild(h("div", { class: "titre-carte", style: { color: "var(--err)" }, texte: "✕  " + titre }));
      c.appendChild(h("div", { style: { whiteSpace: "pre-wrap" }, texte: texte }));
      c.appendChild(boutonsBas(null, bouton("OK", { principal: true, rappel: function () { api.fermer(); } })));
    }, 460);
  }
  function demanderEnregistrement(nom) {
    return dialogue("Modifications non enregistrées", function (c, api) {
      c.appendChild(h("div", { class: "titre-carte", texte: "Enregistrer les modifications de « " + nom + " » ?" }));
      c.appendChild(etiquette("Sinon, elles seront perdues.", "aide"));
      c.appendChild(boutonsBas(null, [bouton("Ne pas enregistrer", { rappel: function () { api.fermer("abandonner"); } }),
        bouton("Annuler", { rappel: function () { api.fermer(null); } }),
        bouton("Enregistrer", { principal: true, rappel: function () { api.fermer("enregistrer"); } })]));
    }, 460);
  }

  // =================================================================== fichiers
  function b64(octets) { var s = "", u = new Uint8Array(octets); for (var i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); }
  function deB64(t) { var s = atob(t), u = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }
  var XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
  function telecharger(nom, base64, type) {
    var url = URL.createObjectURL(new Blob([deB64(base64)], { type: type || "application/octet-stream" }));
    var a = h("a", { href: url, download: nom }); document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }
  function choisirFichiers(accept, plusieurs) {
    return new Promise(function (resoudre) {
      var i = h("input", { type: "file", accept: accept, multiple: plusieurs, hidden: true });
      i.addEventListener("change", function () { resoudre(Array.prototype.slice.call(i.files)); i.remove(); });
      document.body.appendChild(i); i.click();
    });
  }

  // --- brouillons et fichiers récents (IndexedDB) : le navigateur garde les derniers questionnaires
  var Recents = {
    db: function () {
      return new Promise(function (ok, ko) {
        var r = indexedDB.open("excel2suso", 2);
        r.onupgradeneeded = function () { var db = r.result; if (!db.objectStoreNames.contains("recents")) db.createObjectStore("recents", { keyPath: "id" }); };
        r.onsuccess = function () { ok(r.result); }; r.onerror = function () { ko(r.error); };
      });
    },
    ecrire: function (donnees) {
      return this.db().then(function (db) {
        return new Promise(function (ok) { var t = db.transaction("recents", "readwrite"); t.objectStore("recents").put(donnees); t.oncomplete = ok; t.onerror = ok; });
      }).then(function () { return Recents.elaguer(); }).catch(function () {});
    },
    liste: function () {
      return this.db().then(function (db) {
        return new Promise(function (ok) { var r = db.transaction("recents").objectStore("recents").getAll(); r.onsuccess = function () { ok((r.result || []).sort(function (a, b) { return b.date - a.date; })); }; r.onerror = function () { ok([]); }; });
      }).catch(function () { return []; });
    },
    lire: function (id) {
      return this.db().then(function (db) {
        return new Promise(function (ok) { var r = db.transaction("recents").objectStore("recents").get(id); r.onsuccess = function () { ok(r.result); }; r.onerror = function () { ok(null); }; });
      }).catch(function () { return null; });
    },
    elaguer: function () {
      return this.liste().then(function (l) {
        if (l.length <= 8) return;
        return Recents.db().then(function (db) { var s = db.transaction("recents", "readwrite").objectStore("recents"); l.slice(8).forEach(function (x) { s.delete(x.id); }); });
      });
    }
  };
  var sauverBrouillon = (function () {
    var t;
    return function (immediat) {
      clearTimeout(t);
      var faire = function () {
        if (!S.docId) return;
        var id = S.docId;
        Doc.instantane().then(function (i) {
          if (!i || id !== S.docId) return;
          if (!i.modifie && !i.enregistre && i.nom === "Nouveau questionnaire") return;   // page blanche intacte
          Recents.ecrire({ id: id, nom: i.nom, date: Date.now(), etat: i.etat, images: i.images, enregistre: i.enregistre,
                           modifie: i.modifie, qid: R.get("last_questionnaire", "") });
          R.set("dernier", id);
        });
      };
      if (immediat) faire(); else t = setTimeout(faire, 1200);
    };
  })();
  function dateRelative(t) {
    var d = new Date(t), m = new Date(), hh = d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    var jours = Math.round((new Date(m.toDateString()) - new Date(d.toDateString())) / 864e5);
    if (jours === 0) return "modifié aujourd'hui à " + hh;
    if (jours === 1) return "modifié hier à " + hh;
    return "modifié le " + d.toLocaleDateString("fr-FR");
  }

  // =================================================================== document (session Python)
  var Doc = {
    op: function (op, args) {
      var d = Object.assign({ session: S.session, op: op }, args || {});
      return Moteur.appeler("session", d).then(function (r) {
        if (r.erreur_saisie) { notifier(r.erreur_saisie, true); return Promise.reject(Object.assign(new Error(r.erreur_saisie), { saisie: true })); }
        if (r.vue) appliquerVue(r.vue);
        return r.resultat !== undefined ? r.resultat : r;
      });
    },
    /* modification : historique, vérification, brouillon (comme document.appliquer + signal modifie) */
    modifier: function (op, args) {
      return Doc.op(op, args).then(function (r) { documentModifie(); return r; });
    },
    instantane: function () { return Moteur.appeler("session", { session: S.session, op: "instantane" }).catch(function () { return null; }); }
  };
  function appliquerVue(v) {
    if (!S.vue) S.vue = { tableaux: {} };
    S.vue.entete = v.entete;
    if (v.questions) S.vue.questions = v.questions;
    if (v.parametres) S.vue.parametres = v.parametres;
    for (var p in v.tableaux || {}) S.vue.tableaux[p] = v.tableaux[p];
    majTitre();
  }
  var minuterieVerif = null;
  function documentModifie() {
    majTitre();
    clearTimeout(minuterieVerif); minuterieVerif = setTimeout(verifier, 350);
    sauverBrouillon();
  }
  function apresChargement(page, message) {
    S.compilation = []; S.pages = {};
    S.poignee = null;
    Object.keys(selections).forEach(function (k) { delete selections[k]; });
    verifier();
    afficher(page || "questions");
    if (message) notifier(message);
    sauverBrouillon(true);
  }

  // =================================================================== fenêtre principale
  function construireNavigation() {
    var nav = $("#navigation"); nav.innerHTML = "";
    var nombres = (S.rapport && S.rapport.par_page) || {};
    NAVIGATION.forEach(function (n) {
      if (!n[0]) { nav.appendChild(h("div", { class: "titre-nav", texte: n[2] })); return; }
      var compte = PAGES_DOCUMENT.indexOf(n[0]) >= 0 ? (nombres[n[0]] || 0) : 0;
      nav.appendChild(h("button", { type: "button", class: S.page === n[0] ? "actif" : "", title: n[2], onclick: function () { afficher(n[0]); } },
        h("span", { class: "sym", texte: n[1] }), h("span", { class: "lib", texte: "  " + n[2] + (compte ? "   ⚠ " + compte : "") })));
    });
  }
  function majTitre() {
    var e = S.vue && S.vue.entete; if (!e) return;
    var marque = e.modifie ? " •" : "";
    $("#nom-fichier").textContent = e.nom + marque + (e.enregistre ? "" : "   (non enregistré)");
    document.title = e.nom + marque + " — excel2suso";
    $("#b-annuler").disabled = !e.peut_annuler; $("#b-retablir").disabled = !e.peut_retablir;
  }
  function fermerNav() { document.body.classList.remove("nav-ouverte"); $("#b-menu-nav").setAttribute("aria-expanded", "false"); }
  function mobile() { return matchMedia("(max-width: 760px)").matches; }
  function afficher(cle) {
    Completion.fermer();
    fermerNav();
    S.page = cle;
    $("#titre-page").textContent = TITRES[cle] || "";
    $("#b-envoyer").hidden = cle === "envoi";
    construireNavigation();
    var pile = $("#pile"); pile.innerHTML = "";
    var page = h("div", { class: "page" }); pile.appendChild(page);
    ({ accueil: pageAccueil, questions: pageQuestions, envoi: pageEnvoi }[cle] || pageTableau)(page, cle);
    marquerErreurs();
  }
  /* aperçu interactif : page autonome produite par le moteur, ouverte dans un nouvel onglet. L'onglet est
     ouvert tout de suite (dans le clic), sinon le navigateur le bloquerait. */
  function apercu() {
    var onglet = window.open("", "_blank");
    if (onglet) { try { onglet.document.title = "Aperçu…"; onglet.document.body.textContent = "Préparation de l'aperçu…"; } catch (e) { /* onglet d'une autre origine */ } }
    return Doc.op("apercu", { langue: Langue.code() }).then(function (r) {
      if (!r.html) {
        if (onglet) onglet.close();
        notifier(r.erreur || "Aperçu impossible.", true, 6000);
        if (r.problemes) montrerProblemes();
        return;
      }
      var url = URL.createObjectURL(new Blob([r.html], { type: "text/html" }));
      Stats.signaler("apercu");
      if (onglet) onglet.location.href = url;
      else { var a = document.createElement("a"); a.href = url; a.target = "_blank"; a.rel = "noopener"; document.body.appendChild(a); a.click(); a.remove(); }
      setTimeout(function () { URL.revokeObjectURL(url); }, 120000);
    }).catch(function (e) {
      if (onglet) onglet.close();
      if (!e.saisie) notifier("Aperçu impossible : " + e.message, true, 6000);
    });
  }
  function montrerProblemes() {
    if (S.rapport && (S.rapport.problemes.length || S.compilation.length)) {
      $("#problemes").hidden = false;
      if (panneau.courant < 0) panneau.suivant();
    } else if (S.rapport && S.rapport.ok) notifier("Aucun problème : le questionnaire est prêt à être envoyé.");
  }
  function allerAuProbleme(p) {
    if (!p || !p.page) return;
    var aller = function () { afficher(p.page); var f = S.pages[p.page]; if (f && f.allerA) f.allerA(p.index); };
    if (p.page === "tables" && p.table && S.vue.tableaux.tables.courante !== p.table) Doc.op("table_choisir", { nom: p.table }).then(aller);
    else aller();
  }

  // --- panneau des problèmes
  var panneau = {
    courant: -1, liste: [],
    remplir: function () {
      var r = S.rapport, comp = S.compilation, probs = ((r && r.problemes) || []).concat(comp);
      this.liste = probs; this.courant = -1;
      $("#titre-problemes").textContent = "Problèmes (" + probs.length + ")" + (comp.length ? " — dont " + comp.length + " de la compilation du Designer" : "");
      var ul = $("#liste-problemes"); ul.innerHTML = "";
      probs.forEach(function (p, i) {
        ul.appendChild(h("li", { onclick: function () { panneau.choisir(i); } }, (TITRES[p.page] || "Général") + "  ·  " + p.message));
      });
      if (!probs.length) $("#problemes").hidden = true;
    },
    choisir: function (i) {
      this.courant = i;
      Array.prototype.forEach.call($("#liste-problemes").children, function (li, k) { li.classList.toggle("choisi", k === i); if (k === i) li.scrollIntoView({ block: "nearest" }); });
      allerAuProbleme(this.liste[i]);
    },
    suivant: function () {
      var n = this.liste.length; if (!n) return;
      $("#problemes").hidden = false;
      this.choisir((this.courant + 1) % n);
    }
  };

  // --- vérification (350 ms après chaque modification, comme l'application de bureau)
  function verifier() {
    return Doc.op("verifier").then(function (r) {
      S.rapport = r;
      var p = $("#puce");
      if (r.vide) puce(p, "Vide", "neutre");
      else if (r.ok) puce(p, "✓ Prêt à envoyer", "ok");
      else puce(p, "⚠ " + r.problemes.length + " problème(s)", "err");
      p.title = r.resume;
      panneau.remplir();
      construireNavigation();
      marquerErreurs();
      if (S.page === "envoi" && S.pages.envoi) S.pages.envoi.actualiser();
    }).catch(function (e) { if (!e.saisie) notifier("Vérification impossible : " + e.message, true, 6000); });
  }
  function problemesDe(page, table) {
    var sortie = {};
    ((S.rapport && S.rapport.problemes) || []).concat(S.compilation).forEach(function (p) {
      if (p.page === page && p.index != null && (!table || !p.table || p.table === table)) (sortie[p.index] = sortie[p.index] || []).push(p);
    });
    return sortie;
  }
  function marquerErreurs() { var f = S.pages[S.page]; if (f && f.marquer) f.marquer(); }

  // =================================================================== fichiers (fenetre.py)
  function peutAbandonner() {
    var e = S.vue && S.vue.entete;
    if (!e || !e.modifie) return Promise.resolve(true);
    return demanderEnregistrement(e.nom).then(function (c) {
      if (c === "enregistrer") return enregistrer();
      return c === "abandonner";
    });
  }
  function nouveauDoc() { S.docId = "d" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function nouveau() {
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      Doc.op("nouveau").then(function () { nouveauDoc(); Stats.signaler("nouveau"); apresChargement("questions", "Nouveau questionnaire : ajoutez des questions avec « ＋ Ajouter »."); });
    });
  }
  function exemple() {
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      Doc.op("exemple").then(function () { nouveauDoc(); Stats.signaler("exemple"); apresChargement("questions", "Exemple chargé : parcourez les lignes pour voir chaque possibilité."); });
    });
  }
  function ouvrir(fichier) {
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      (fichier ? Promise.resolve([fichier]) : choisirFichiers(".xlsx,.zip", false)).then(function (fs) {
        var f = fs[0]; if (!f) return;
        f.arrayBuffer().then(function (b) { return Doc.op("ouvrir", { fichier: b64(b), nom: f.name }); })
          .then(function (r) {
            nouveauDoc();
            if (r && r.converti) return apresConversion(r);
            Stats.signaler("ouvrir");
            apresChargement("questions", "« " + f.name + " » ouvert.");
          })
          .catch(function (e) { if (!e.saisie) erreur("Ouverture impossible", "Impossible de lire ce fichier :\n" + e.message); });
      });
    });
  }
  /* Formulaire ODK / KoboToolbox (XLSForm) converti par le moteur : comme l'application de bureau. */
  function convertirOdk(fichier) {
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      (fichier ? Promise.resolve([fichier]) : choisirFichiers(".xlsx,.xls", false)).then(function (fs) {
        var f = fs[0]; if (!f) return;
        if (/\.xls$/i.test(f.name)) return erreur("Conversion impossible", "Ce formulaire est au format Excel 97 (.xls) : ouvrez-le dans Excel et enregistrez-le au format .xlsx, puis recommencez.");
        f.arrayBuffer().then(function (b) { return Doc.op("convertir_xlsform", { fichier: b64(b), nom: f.name }); })
          .then(function (r) { nouveauDoc(); apresConversion(r); })
          .catch(function (e) { if (!e.saisie) erreur("Conversion impossible", "Impossible de lire ce formulaire :\n" + e.message); });
      });
    });
  }
  function apresConversion(r) {
    var rap = r.rapport || {};
    Stats.signaler("conversion_xlsform");
    ENVOI.mode = "nouveau"; ENVOI.titre = rap.titre_questionnaire || ""; ENVOI.variable = rap.variable_questionnaire || ""; ENVOI.variableAuto = !ENVOI.variable;
    apresChargement("questions", "Formulaire ODK / KoboToolbox converti : enregistrez le classeur (Ctrl+S), puis vérifiez les points signalés.");
    return dialogueRapport(rap);
  }
  function reprendre(id) {
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      Recents.lire(id).then(function (b) {
        if (!b) return notifier("Ce questionnaire n'est plus dans le navigateur.", true);
        Doc.op("charger", { etat: b.etat, images: b.images, nom: b.nom, enregistre: b.enregistre, modifie: b.modifie }).then(function () {
          S.docId = b.id; if (b.qid) R.set("last_questionnaire", b.qid);
          apresChargement("questions", "« " + b.nom + " » ouvert.");
        });
      });
    });
  }
  function enregistrer() {
    if (!S.vue.entete.enregistre) return enregistrerSous();
    return ecrire(S.vue.entete.nom, S.poignee);
  }
  function enregistrerSous() {
    var propose = S.vue.entete.nom.replace(/\.xlsx$/i, "") + ".xlsx";
    if (propose === "Nouveau questionnaire.xlsx") propose = "questionnaire.xlsx";
    if (window.showSaveFilePicker) {
      return window.showSaveFilePicker({ suggestedName: propose, types: [{ description: "Classeurs Excel", accept: { [XLSX]: [".xlsx"] } }] })
        .then(function (p) { return ecrire(p.name, p); }, function () { return false; });
    }
    return demanderTexte("Enregistrer le classeur", "Nom du fichier :", propose).then(function (nom) {
      if (!nom) return false;
      if (!/\.xlsx$/i.test(nom)) nom += ".xlsx";
      return ecrire(nom, null);
    });
  }
  function ecrire(nom, poignee) {
    return Doc.op("enregistrer", { nom: nom }).then(function (r) {
      var fin = function () {
        S.poignee = poignee; majTitre(); sauverBrouillon(true);
        notifier("Enregistré dans « " + r.nom + " »." + (S.vue.tableaux.images.lignes.length ? "  Les images se gardent avec « Enregistrer le projet complet (.zip) »." : ""), false, 2600);
        return true;
      };
      if (poignee) return poignee.createWritable().then(function (w) { return w.write(new Blob([deB64(r.fichier)], { type: XLSX })).then(function () { return w.close(); }); }).then(fin);
      telecharger(r.nom, r.fichier, XLSX); return fin();
    }).catch(function (e) { if (!e.saisie && e.name !== "AbortError") erreur("Enregistrement impossible", e.message); return false; });
  }
  function enregistrerProjet() {
    return Doc.op("archive", {}).then(function (r) { telecharger(r.nom, r.fichier, "application/zip"); majTitre(); sauverBrouillon(true); notifier("Projet enregistré : « " + r.nom + " » (classeur et images)."); })
      .catch(function (e) { if (!e.saisie) erreur("Enregistrement impossible", e.message); });
  }
  function telechargerModele() {
    dialogue("Modèle Excel", function (c, api) {
      c.appendChild(etiquette("Quel modèle voulez-vous ?", "titre-carte"));
      c.appendChild(etiquette("Le modèle contient toutes les feuilles, les listes déroulantes et une notice.", "aide"));
      c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }), bouton("Vierge", { rappel: function () { api.fermer("vierge"); } }),
        bouton("Avec un exemple rempli", { principal: true, rappel: function () { api.fermer("exemple"); } })]));
    }, 480).then(function (choix) {
      if (!choix) return;
      Moteur.appeler("session", { session: S.session, op: "modele", exemple: choix === "exemple" }).then(function (r) {
        var nom = choix === "exemple" ? "modele_questionnaire_exemple.xlsx" : "modele_questionnaire.xlsx";
        telecharger(nom, r.fichier, XLSX); Stats.signaler("modele");
        notifier("Le modèle « " + nom + " » a été téléchargé : remplissez-le dans Excel, puis ouvrez-le ici.", false, 5000);
      }).catch(function (e) { erreur("Modèle", e.message); });
    });
  }

  // =================================================================== page Accueil (page_accueil.py)
  function pageAccueil(page) {
    var col = h("div", { class: "accueil" });
    page.appendChild(col);
    var salut = etiquette("Bienvenue dans excel2suso", "grand-titre");
    col.appendChild(h("div", { class: "tete" }, h("img", { src: "icone-192.png", alt: "" }),
      h("div", { style: { display: "flex", flexDirection: "column", gap: "4px" } }, salut,
        etiquette("Rédigez votre questionnaire ici ou dans Excel, vérifiez-le en direct, puis envoyez-le au Designer de Survey Solutions en un clic.", "sous-titre"))));
    var recents = carte("Reprendre"); recents.hidden = true; col.appendChild(recents);
    Recents.liste().then(function (l) {
      if (!l.length) return;
      recents.hidden = false;
      var heure = new Date().getHours();
      salut.textContent = (heure >= 5 && heure < 18 ? "Bonjour" : "Bonsoir") + " — on reprend ?";
      l.slice(0, 5).forEach(function (b) {
        recents.appendChild(h("button", { type: "button", class: "recent", translate: "no", title: b.nom, onclick: function () { reprendre(b.id); } },
          "📄\ufe0e   " + b.nom + "      " + dateRelative(b.date) + "   ·   " + (b.enregistre ? "enregistré" : "brouillon") + " dans ce navigateur"));
      });
    });
    var cartes = [
      ["✚", "Nouveau questionnaire", "Une page blanche avec une première section.", nouveau],
      ["📂\ufe0e", "Ouvrir un classeur…", "Un fichier .xlsx rempli à partir du modèle (Ctrl+O).", function () { ouvrir(); }],
      ["✨\ufe0e", "Partir de l'exemple", "Un questionnaire complet qui montre toutes les possibilités.", exemple],
      ["⬇", "Télécharger le modèle Excel", "Pour remplir le questionnaire dans Excel, puis l'ouvrir ici.", telechargerModele],
      ["⇅", "Importer depuis le Designer…", "Lit tout un questionnaire existant de votre compte et le convertit en classeur, sans rien deviner.", importerDesigner],
      ["⇩", "Récupérer depuis Headquarters…", "Un questionnaire importé sur votre serveur Headquarters, même absent de votre compte Designer.", importerHeadquarters],
      ["⇪", "Importer un PDF du Designer…", "Pour un questionnaire auquel vous n'avez pas accès : conversion de son export PDF.", function () { importerPdf(); }],
      ["⇄", "Convertir un formulaire ODK / KoboToolbox…", "Un formulaire XLSForm (ODK, KoboToolbox, SurveyCTO…) converti en questionnaire Survey Solutions.", function () { convertirOdk(); }],
      ["⇆", "Récupérer depuis KoboToolbox…", "Un formulaire de votre compte KoboToolbox, avec ses fichiers joints, converti en questionnaire Survey Solutions.", function () { importerKobo(); }]
    ];
    var grille = h("div", { class: "grille" });
    cartes.forEach(function (c, k) {
      var el = carteCliquable(c[0], c[1], c[2], "carte carte-survol", c[3]);
      if (k === cartes.length - 1 && cartes.length % 2) el.classList.add("large");
      grille.appendChild(el);
    });
    col.appendChild(grille);
    var astuces = carte("Astuces");
    ["Glissez un classeur .xlsx, un formulaire ODK / KoboToolbox ou l'export PDF d'un questionnaire sur la fenêtre pour l'ouvrir.",
     "Ctrl+Z / Ctrl+Y : annuler et rétablir, sur toutes les pages.",
     "Dans la liste des questions : glissez-déposez pour réordonner, Ctrl+F pour chercher.",
     "Dans les tableaux : copiez des cellules dans Excel puis Ctrl+V.",
     "Les problèmes s'affichent en bas de la fenêtre : cliquez dessus pour aller à la ligne.",
     "Une fois l'application chargée, l'édition et la vérification fonctionnent sans connexion."].forEach(function (t) { astuces.appendChild(etiquette("•  " + t, "aide")); });
    col.appendChild(astuces);
  }

  // =================================================================== page Questions (page_questions.py)
  var selections = {};
  function couleurType(t) { var c = "#9ca3af"; S.schema.familles.forEach(function (f) { if (f.types.indexOf(t) >= 0) c = f.couleur; }); return c; }
  function typeInfo(t) { return S.schema.types.filter(function (x) { return x.cle === t; })[0] || { libelle: t, symbole: "?", aide: "", description: "" }; }
  function fondType(t) { var c = couleurType(t); return c + "26"; }
  // autocomplétion : questions, rosters, variables calculées, macros et tables du document (completion.js)
  function elementsCompletion() {
    var libelles = {}, T = (S.vue && S.vue.tableaux) || {};
    S.schema.types.forEach(function (x) { libelles[x.cle] = x.libelle; });
    var m = T.macros, macros = [];
    if (m) { var iNom = m.cles.indexOf("nom"), iContenu = m.cles.indexOf("contenu");
             macros = m.lignes.map(function (l) { return { nom: l[iNom], contenu: l[iContenu] }; }); }
    return Completion.elements((S.vue && S.vue.questions) || [], macros, (T.tables && T.tables.noms) || [], libelles);
  }

  function pageQuestions(page) {
    var Q = { recherche: "" };
    S.pages.questions = Q;
    var conteneur = h("div", { class: "questions" }); page.appendChild(conteneur); page.style.overflow = "hidden";
    var gauche = h("div", { class: "gauche" });
    var recherche = h("input", { type: "search", class: "recherche", placeholder: "🔍\ufe0e  Rechercher (texte, variable, type)…", oninput: function () { Q.recherche = recherche.value.trim(); dessinerListe(); } });
    var bAjouter = h("button", { type: "button", class: "btn", title: "Ajouter une ligne après la sélection (Ctrl+N)", onclick: function () { ouvrirMenu(menuAjout(), 0, 0, bAjouter); } }, "＋  Ajouter");
    gauche.appendChild(h("div", { class: "haut" }, recherche, bAjouter));
    var liste = h("div", { class: "liste-q", tabindex: "0", role: "listbox", "aria-label": "Lignes du questionnaire" });
    gauche.appendChild(liste);
    var bDup = boutonPlat("⧉", "Dupliquer (Ctrl+D)", dupliquer), bMonter = boutonPlat("↑", "Monter (Alt+↑)", function () { deplacer(-1); }),
        bDesc = boutonPlat("↓", "Descendre (Alt+↓)", function () { deplacer(1); }), bSuppr = boutonPlat("🗑\ufe0e", "Supprimer (Suppr)", supprimer);
    var compteur = etiquette("", "aide-champ");
    gauche.appendChild(h("div", { class: "outils-q" }, bDup, bMonter, bDesc, bSuppr, h("span", { class: "espace" }), compteur));
    var separateur = h("div", { class: "separateur", title: "Glisser pour redimensionner" });
    var droite = h("div", { class: "formulaire", id: "formulaire" });
    conteneur.appendChild(gauche); conteneur.appendChild(separateur); conteneur.appendChild(droite);
    var largeur = +R.get("largeur_liste", 430); gauche.style.width = largeur + "px";
    separateur.addEventListener("mousedown", function (e) {
      e.preventDefault(); var x0 = e.clientX, l0 = gauche.offsetWidth;
      var bouger = function (ev) { gauche.style.width = Math.max(300, l0 + ev.clientX - x0) + "px"; };
      var fin = function () { removeEventListener("mousemove", bouger); removeEventListener("mouseup", fin); R.set("largeur_liste", gauche.offsetWidth); };
      addEventListener("mousemove", bouger); addEventListener("mouseup", fin);
    });

    function lignes() { return (S.vue && S.vue.questions) || []; }
    function selection() { var i = selections.questions; return i != null && i >= 0 && i < lignes().length ? i : null; }
    function correspond(r) {
      if (!Q.recherche) return true;
      var n = function (t) { return String(t || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[\s\-]+/g, "_"); };
      var q = n(Q.recherche);
      return [r.texte, r.variable, r.type].some(function (x) { return n(x).indexOf(q) >= 0; });
    }
    function dessinerListe() {
      var err = problemesDe("questions"), sel = selection(), haut = liste.scrollTop;
      liste.innerHTML = "";
      var visibles = 0;
      lignes().forEach(function (r, i) {
        if (!correspond(r)) return;
        visibles++;
        var el = h("div", { class: "ligne-q" + (r.type === "fin" ? " fin" : "") + (i === sel ? " choisie" : "") + (err[i] ? " erreur" : "") +
                              (r.type === "section" || r.type === "couverture" ? " groupe-1" : r.type === "sous_section" || r.type === "roster" ? " groupe-2" : ""),
                            "data-i": i, draggable: "true", role: "option", "aria-selected": i === sel ? "true" : "false",
                            title: err[i] ? err[i].map(function (p) { return p.court; }).join("\n") : "" });
        var x = 8 + r.profondeur * 20;
        for (var n = 0; n < r.profondeur; n++) el.appendChild(h("span", { class: "trait", style: { left: (8 + n * 20 + 10) + "px" } }));
        if (r.type === "fin") {
          el.appendChild(h("span", { class: "fin-txt", style: { marginLeft: (x + 4) + "px" }, texte: "└  fin du groupe" }));
        } else {
          el.appendChild(h("span", { class: "pastille", style: { marginLeft: x + "px", background: fondType(r.type), color: couleurType(r.type) }, texte: typeInfo(r.type).symbole }));
          el.appendChild(h("span", { class: "txt", texte: r.texte, translate: "no" }));
          if (r.variable) el.appendChild(h("span", { class: "var", texte: r.variable, translate: "no" }));
          if (err[i]) el.appendChild(h("span", { class: "point-err" }));
        }
        el.addEventListener("click", function () { choisir(i); });
        el.addEventListener("contextmenu", function (e) { e.preventDefault(); choisir(i, false, true); menuContextuel(e.clientX, e.clientY); });
        el.addEventListener("dragstart", function (e) { e.dataTransfer.setData("text/x-excel2suso-ligne", String(i)); e.dataTransfer.effectAllowed = "move"; Q.glisse = i; });
        el.addEventListener("dragover", function (e) {
          if (Q.glisse == null) return; e.preventDefault();
          var r2 = el.getBoundingClientRect(), apres = e.clientY > r2.top + r2.height / 2;
          liste.querySelectorAll(".depot-avant,.depot-apres").forEach(function (x) { x.classList.remove("depot-avant", "depot-apres"); });
          el.classList.add(apres ? "depot-apres" : "depot-avant"); el._apres = apres;
        });
        el.addEventListener("drop", function (e) {
          if (Q.glisse == null) return; e.preventDefault(); e.stopPropagation();
          var source = Q.glisse, destination = i + (el._apres ? 1 : 0); Q.glisse = null;
          if (destination === source || destination === source + 1) return dessinerListe();
          Doc.modifier("q_deplacer_vers", { source: source, destination: destination, leger: "questions" }).then(function (j) { selections.questions = j; dessinerListe(); dessinerFormulaire(); });
        });
        el.addEventListener("dragend", function () { Q.glisse = null; liste.querySelectorAll(".depot-avant,.depot-apres").forEach(function (x) { x.classList.remove("depot-avant", "depot-apres"); }); });
        liste.appendChild(el);
      });
      liste.scrollTop = haut;
      var nq = lignes().filter(function (r) { return ["section", "couverture", "sous_section", "roster", "fin"].indexOf(r.type) < 0; }).length;
      compteur.textContent = Q.recherche ? visibles + " résultat(s) sur " + lignes().length : nq + " question(s)";
      majBoutons();
    }
    function majBoutons() {
      var i = selection();
      bDup.disabled = bSuppr.disabled = i == null; bMonter.disabled = !i; bDesc.disabled = i == null || i >= lignes().length - 1;
    }
    function choisir(i, defiler, sansDetail) {
      selections.questions = i; dessinerListe(); dessinerFormulaire();
      if (mobile() && !sansDetail) { conteneur.classList.add("detail"); droite.scrollTop = 0; }
      if (defiler) { var el = liste.querySelector('[data-i="' + i + '"]'); if (el) el.scrollIntoView({ block: "center" }); }
    }
    liste.addEventListener("keydown", function (e) {
      var i = selection(), n = lignes().length;
      if (e.altKey) return;
      if (e.key === "ArrowDown" && n) { e.preventDefault(); choisir(Math.min(n - 1, i == null ? 0 : i + 1), true, true); }
      else if (e.key === "ArrowUp" && n) { e.preventDefault(); choisir(Math.max(0, i == null ? 0 : i - 1), true, true); }
      else if (e.key === "Delete") { e.preventDefault(); supprimer(); }
    });

    // --- formulaire (FormulaireLigne)
    var formulaireCourant = { i: null, champs: {} };
    function dessinerFormulaire() {
      var i = selection();
      Completion.fermer();
      droite.innerHTML = "";
      if (i == null) {
        droite.appendChild(etatVide("☰", "Aucune ligne sélectionnée", "Choisissez une ligne dans la liste, ou ajoutez-en une avec « ＋ Ajouter »."));
        formulaireCourant = { i: null, champs: {} };
        return;
      }
      var jeton = formulaireCourant.jeton = {};
      Doc.op("ligne", { i: i }).then(function (r) {
        if (jeton !== formulaireCourant.jeton || !r.ligne) return;
        construireFormulaire(i, r.ligne, r.propositions || {});
      });
    }
    function construireFormulaire(i, ligne, propositions) {
      droite.innerHTML = "";
      droite.appendChild(h("button", { type: "button", class: "btn retour-liste", onclick: function () { conteneur.classList.remove("detail"); var el = liste.querySelector(".choisie"); if (el) el.scrollIntoView({ block: "center" }); } }, "←  Liste"));
      var t = ligne.type || "", info = typeInfo(t);
      formulaireCourant = { i: i, champs: {}, jeton: formulaireCourant.jeton };
      droite.appendChild(h("div", { class: "titre-type", style: { color: couleurType(t) }, texte: info.symbole + "  " + info.libelle }));
      droite.appendChild(etiquette(info.aide, "aide"));
      var bandeau = h("div", { class: "bandeau-ligne", id: "bandeau-ligne", hidden: true }); droite.appendChild(bandeau);
      var visibles = S.schema.visibles[t] || S.schema.champs.map(function (c) { return c.cle; });
      var defs = {}; S.schema.champs.forEach(function (c) { defs[c.cle] = c; });
      S.schema.sections.forEach(function (sec) {
        var presents = sec.champs.filter(function (c) { return visibles.indexOf(c) >= 0 && defs[c]; });
        if (!presents.length) return;
        var c = carte(); c.appendChild(etiquette(sec.titre.toUpperCase(), "titre-section"));
        var grille = h("div", { class: "grille-champs" });
        presents.forEach(function (cle) {
          var def = defs[cle], w = widget(def, ligne[cle] || "", propositions[cle], i);
          formulaireCourant.champs[cle] = w;
          grille.appendChild(h("label", { for: "c-" + cle, texte: def.libelle }));
          grille.appendChild(w);
          if (def.aide) grille.appendChild(etiquette(def.aide, "aide-champ"));
          grille.appendChild(h("div", { class: "ecart" }));
        });
        c.appendChild(grille); droite.appendChild(c);
      });
      majBandeau();
    }
    function majBandeau() {
      var b = $("#bandeau-ligne"); if (!b) return;
      var p = problemesDe("questions")[formulaireCourant.i];
      b.hidden = !p; b.innerHTML = "";
      if (p) { b.appendChild(h("b", { texte: "À corriger" })); p.forEach(function (x) { b.appendChild(h("div", { texte: "• " + x.court })); }); }
      // le bandeau décale le formulaire : le champ en cours de saisie reste visible
      var focus = document.activeElement;
      if (focus && focus !== document.body && droite.contains(focus) && focus.scrollIntoView) focus.scrollIntoView({ block: "nearest" });
    }
    function widget(def, valeur, propositions, i) {
      var g = def.genre, id = "c-" + def.cle, el;
      var signaler = function (v) {
        Doc.modifier("q_modifier", { i: i, champ: def.cle, valeur: v, leger: "questions" }).then(function (change) {
          if (!change) return;
          if (def.cle === "type") { dessinerListe(); dessinerFormulaire(); } else dessinerListe();
        });
      };
      if (g === "liste_type") {
        el = h("select", { id: id, onchange: function () { signaler(el.value); } });
        S.schema.familles.forEach(function (f) { f.types.forEach(function (t) { el.appendChild(h("option", { value: t, selected: t === valeur, texte: typeInfo(t).symbole + "   " + typeInfo(t).libelle })); }); });
      } else if (S.schema.valeurs_fixes[g]) {
        el = h("select", { id: id, onchange: function () { signaler(el.value); } }, h("option", { value: "", texte: "(par défaut)" }));
        var norm = String(valeur).normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[\s\-]+/g, "_");
        var trouve = false;
        S.schema.valeurs_fixes[g].forEach(function (v) { var s = v === norm; trouve = trouve || s; el.appendChild(h("option", { value: v, selected: s, texte: v.replace(/_/g, " ") })); });
        if (valeur && !trouve) el.appendChild(h("option", { value: valeur, selected: true, texte: valeur }));
      } else if (g.indexOf("liste_") === 0) {
        el = h("input", { type: "text", id: id, list: id + "-l", placeholder: "Choisir ou saisir…", oninput: function () { signaler(el.value.trim()); } });
        el.value = valeur;
        el = h("div", {}, el, h("datalist", { id: id + "-l" }, (propositions || []).filter(Boolean).map(function (p) { return h("option", { value: p }); })));
      } else if (g.indexOf("case") === 0) {
        var coche = g === "case_export" ? ["non", "no", "n", "0", "faux", "false"].indexOf(String(valeur).trim().toLowerCase()) < 0 : /^(oui|o|yes|y|1|vrai|true|x)$/i.test(String(valeur).trim());
        var c = h("input", { type: "checkbox", id: id, checked: coche, onchange: function () { signaler(g === "case_export" ? (c.checked ? "" : "non") : (c.checked ? "oui" : "")); } });
        el = h("label", { class: "case" }, c, def.case || "");
      } else if (g.indexOf("texte") === 0) {
        var hauteur = +(g.slice(5) || 3);
        el = h("textarea", { id: id, style: { height: (18 * hauteur + 18) + "px" }, oninput: function () { signaler(el.value); } });
        el.value = valeur;
        if (Completion.CHAMPS[def.cle]) Completion.attacher(el, Completion.CHAMPS[def.cle], elementsCompletion);
        el.addEventListener("keydown", function (e) { if (e.key === "Tab") return; });
      } else {
        var mono = ["variable", "expression", "condition", "validation", "filtre", "masque", "date_defaut"].indexOf(def.cle) >= 0;
        el = h("input", { type: "text", id: id, class: mono ? "mono" : "", spellcheck: mono ? "false" : "true", oninput: function () { signaler(el.value); } });
        el.value = valeur;
        if (Completion.CHAMPS[def.cle]) Completion.attacher(el, Completion.CHAMPS[def.cle], elementsCompletion);
      }
      return el;
    }

    // --- menus et opérations
    function menuAjout() {
      var items = [];
      S.schema.familles.forEach(function (f) {
        items.push({ section: f.nom });
        f.types.forEach(function (t) { if (t === "fin") return; var x = typeInfo(t); items.push({ texte: x.symbole + "   " + x.libelle, info: x.description, action: function () { ajouterLigne(t); } }); });
      });
      return items;
    }
    function menuContextuel(x, y) {
      if (selection() == null) return ouvrirMenu(menuAjout(), x, y);
      ouvrirMenu([{ texte: "＋  Ajouter après", sous: menuAjout() }, { texte: "⧉  Dupliquer", action: dupliquer },
        { texte: "↑  Monter", action: function () { deplacer(-1); } }, { texte: "↓  Descendre", action: function () { deplacer(1); } }, "-",
        { texte: "🗑\ufe0e  Supprimer", action: supprimer }], x, y);
    }
    function ajouterLigne(t) {
      Doc.modifier("q_ajouter", { type: t, apres: selection(), leger: "questions" }).then(function (i) {
        recherche.value = ""; Q.recherche = ""; choisir(i, true);
        setTimeout(function () { var w = $(t === "variable" ? "#c-expression" : "#c-texte"); if (w) w.focus(); }, 80);
      });
    }
    function dupliquer() {
      var i = selection(); if (i == null) return;
      Doc.modifier("q_dupliquer", { i: i, leger: "questions" }).then(function (j) { choisir(j, true); notifier("Ligne dupliquée."); });
    }
    function deplacer(delta) {
      var i = selection(); if (i == null) return;
      Doc.modifier("q_deplacer", { i: i, delta: delta, leger: "questions" }).then(function (j) { if (j != null) choisir(j, true, true); });
    }
    function supprimer() {
      var i = selection(); if (i == null) return;
      Doc.modifier("q_supprimer", { i: i, leger: "questions" }).then(function (r) {
        selections.questions = r.suivante; dessinerListe(); dessinerFormulaire();
        notifier((r.type === "sous_section" || r.type === "roster" ? "Groupe supprimé : pensez à supprimer aussi sa ligne « fin »." : "Ligne supprimée.") + "  (Ctrl+Z pour annuler)");
      });
    }
    Q.marquer = function () { dessinerListe(); majBandeau(); };
    Q.allerA = function (i) { if (i == null) return; recherche.value = ""; Q.recherche = ""; choisir(i, true); };
    Q.rafraichir = function () { dessinerListe(); dessinerFormulaire(); };
    Q.raccourci = function (e) {
      var ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
      if (ctrl && k === "d") { e.preventDefault(); dupliquer(); return true; }
      if (ctrl && k === "n" && !e.shiftKey) { e.preventDefault(); ouvrirMenu(menuAjout(), 0, 0, bAjouter); return true; }
      if (ctrl && k === "f") { e.preventDefault(); recherche.focus(); return true; }
      if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); deplacer(e.key === "ArrowUp" ? -1 : 1); return true; }
      return false;
    };
    if (selections.questions == null && lignes().length && !mobile()) selections.questions = 0;
    dessinerListe(); dessinerFormulaire();
  }

  // =================================================================== pages en tableau (page_tableau.py)
  var TABLEAUX = {
    categories: { aide: "Listes de réponses réutilisables. Chaque ligne : nom de la liste, valeur, libellé, et pour une cascade la valeur parente. Indiquez le nom de la liste dans la colonne « Liste de catégories » des questions.",
                  vide: ["≡", "Aucune liste de catégories", "Collez « valeur, libellé » depuis Excel : le nom de la liste vous sera demandé."] },
    macros: { aide: "Macros : un nom et une expression C#. Utilisez-les dans les conditions et validations avec $nom.",
              vide: ["$", "Aucune macro", "Une macro évite de répéter une même expression dans plusieurs conditions."] },
    regles: { aide: "Règles critiques : vérifiées sur l'entretien entier. Si l'expression est vraie, le message s'affiche et l'envoi peut être bloqué selon le réglage de l'enquête.",
              vide: ["⛔\ufe0e", "Aucune règle critique", "Ajoutez une règle : nom, message et expression C#."] },
    images: { aide: "Images utilisables dans les textes statiques et les catégories. Le chemin peut être relatif au dossier du classeur.",
              vide: ["🖼\ufe0e", "Aucune image", "Ajoutez des images depuis votre ordinateur (PNG, JPG, GIF…)."], videBouton: "🖼\ufe0e  Ajouter des images…" },
    tables: { aide: "Tables de correspondance (lookup tables), utilisables dans les expressions. La première colonne « rowcode » contient l'identifiant numérique de chaque ligne.",
              vide: ["⊞", "Aucune table", "Créez une table, ou collez un tableau copié depuis Excel avec sa ligne d'en-têtes (rowcode…)."], videBouton: "＋  Nouvelle table…" },
    traductions: { aide: "Une colonne par langue. « Préremplir » ajoute une ligne pour chaque texte traduisible du questionnaire (questions, modalités, catégories, messages…) ; « Traduire » remplit chaque ligne par traduction automatique. Laissez vide ce qui ne change pas.",
                   vide: ["🌐\ufe0e", "Aucune traduction", "Ajoutez une langue, puis cliquez sur « Préremplir »."], videBouton: "🌐\ufe0e  Ajouter une langue…" }
  };

  function pageTableau(page, cle) {
    var cfg = TABLEAUX[cle], P = { page: cle };
    S.pages[cle] = P;
    var cont = h("div", { class: "page-tableau" }); page.appendChild(cont); page.style.overflow = "hidden";
    cont.appendChild(etiquette(cfg.aide, "aide"));
    var barre = h("div", { class: "barre-outils" });
    var specifiques = [];
    var bMonter = boutonPlat("↑", "Monter la ligne", function () { deplacerLigne(-1); }),
        bDesc = boutonPlat("↓", "Descendre la ligne", function () { deplacerLigne(1); }),
        bSuppr = boutonPlat("🗑\ufe0e", "Supprimer les lignes sélectionnées", supprimerLignes);
    var bandeau = h("div", { class: "bandeau-err", hidden: true });
    var corps = h("div", { class: "corps-tableau" });
    var cadre = h("div", { class: "cadre-grille", tabindex: "-1" });
    corps.appendChild(cadre);
    var apercu = null;
    var sel = selections[cle] = selections[cle] || { i: null, j: 0, lignes: [] };

    function t() { return S.vue.tableaux[cle]; }
    // --- outils propres à chaque page
    if (cle === "tables") {
      var choix = h("select", { "aria-label": "Table affichée", style: { width: "auto", minWidth: "160px" }, onchange: function () { Doc.op("table_choisir", { nom: choix.value }).then(function () { sel.i = 0; sel.j = 0; dessiner(); P.marquer(); }); } });
      var bGerer = bouton("Gérer ▾", { rappel: function () {
        ouvrirMenu([{ texte: "Nouvelle table…", action: nouvelleTable }, { texte: "Renommer…", action: renommerTable }, "-",
          { texte: "Ajouter une colonne…", action: ajouterColonne }, { texte: "Supprimer une colonne…", action: supprimerColonne }, "-",
          { texte: "Supprimer la table", action: supprimerTable }], 0, 0, bGerer);
      } });
      specifiques = [etiquette("Table :", ""), choix, bGerer];
    }
    barre.appendChild(h("span", { style: { display: "contents" } }, specifiques));
    barre.appendChild(bouton("＋  Ligne", { rappel: ajouterLigne, info: "Ajouter une ligne après la sélection" }));
    barre.appendChild(bouton("📋\ufe0e  Coller depuis Excel", { rappel: collerBouton, info: "Colle les cellules copiées dans Excel à partir de la cellule sélectionnée (Ctrl+V)" }));
    if (cle === "images") {
      barre.appendChild(bouton("🖼\ufe0e  Ajouter des images…", { rappel: ajouterImages }));
      var bChanger = bouton("Changer le fichier…", { rappel: changerFichier }); barre.appendChild(bChanger);
      apercu = h("div", { class: "apercu", texte: "Aperçu" }); corps.appendChild(apercu);
    }
    if (cle === "traductions") {
      barre.appendChild(bouton("🌐\ufe0e  Ajouter une langue…", { rappel: ajouterLangue }));
      barre.appendChild(bouton("⚙  Langues…", { rappel: gestionnaireLangues, info: "Gestionnaire de langues : langues du questionnaire et modules de traduction" }));
      barre.appendChild(bouton("✨\ufe0e  Préremplir", { rappel: preremplir, info: "Ajoute les textes traduisibles du questionnaire" }));
      barre.appendChild(bouton("🌍\ufe0e  Traduire", { principal: true, rappel: traduire, info: "Traduction automatique de chaque ligne" }));
    }
    barre.appendChild(h("span", { class: "espace" }));
    barre.appendChild(bMonter); barre.appendChild(bDesc); barre.appendChild(bSuppr);
    cont.appendChild(barre); cont.appendChild(bandeau); cont.appendChild(corps);

    function toujoursTableau() { return cle === "tables" ? !!t().courante : cle === "traductions" ? t().langues.length > 0 : false; }
    function dessiner() {
      var T = t();
      if (cle === "tables") { choix.innerHTML = ""; T.noms.forEach(function (n) { choix.appendChild(h("option", { value: n, selected: n === T.courante, texte: n })); }); }
      Completion.fermer();
      cadre.innerHTML = "";
      if (!T.lignes.length && !toujoursTableau()) {
        cadre.appendChild(etatVide(cfg.vide[0], cfg.vide[1], cfg.vide[2], cfg.videBouton || "＋  Ajouter une ligne",
          { images: ajouterImages, tables: nouvelleTable, traductions: ajouterLangue }[cle] || ajouterLigne));
        majApercu(); return;
      }
      var n = T.colonnes.length;
      var largeurs = T.colonnes.map(function (_, j) { return j === n - 1 ? null : (n > 4 ? 120 : 180); });
      var table = h("table", { class: "grille" });
      var cols = h("colgroup", {}, h("col", { style: { width: "48px" } }), largeurs.map(function (l) { return h("col", { style: l ? { width: l + "px" } : { minWidth: "200px" } }); }));
      table.appendChild(cols);
      table.appendChild(h("thead", {}, h("tr", {}, h("th", { class: "coin", scope: "col" }, h("span", { class: "sr", texte: "N°" })), T.colonnes.map(function (c, j) { return h("th", { title: T.cles[j], texte: c, scope: "col" }); }))));
      var tb = h("tbody");
      T.lignes.forEach(function (ligne, i) {
        var tr = h("tr", { "data-i": i });
        tr.appendChild(h("td", { class: "num", texte: String(i + 1), onmousedown: function (e) { e.preventDefault(); choisirLigne(i, e.shiftKey); } }));
        ligne.forEach(function (v, j) {
          var ro = T.lecture_seule[j];
          var inp = h("input", { type: "text", class: "cellule", readonly: ro, "data-i": i, "data-j": j, spellcheck: "false", "aria-label": T.colonnes[j] + ", ligne " + (i + 1) });
          inp.value = v;
          inp.addEventListener("focus", function () { courante(i, j, false); });
          inp.addEventListener("input", function () {
            var val = inp.value;
            Doc.modifier("t_modifier", { page: cle, i: i, j: j, valeur: val, leger: cle }).then(function () { if (cle === "images" && j === 1) majApercu(); });
          });
          var modeCompletion = !ro && (Completion.COLONNES[cle] || {})[T.cles[j]];
          if (modeCompletion) Completion.attacher(inp, modeCompletion, elementsCompletion);
          inp.addEventListener("keydown", function (e) { cleCellule(e, i, j); });
          tr.appendChild(h("td", { class: ro ? "ro" : "" }, inp));
        });
        tb.appendChild(tr);
      });
      table.appendChild(tb);
      cadre.appendChild(table);
      P.marquer(); majSelection(); majApercu();
    }
    function cellule(i, j) { return cadre.querySelector('input[data-i="' + i + '"][data-j="' + j + '"]'); }
    function courante(i, j, focaliser) {
      sel.i = i; sel.j = j; if (!sel.ajout) sel.lignes = [i]; sel.ajout = false;
      majSelection(); majApercu();
      if (focaliser) { var c = cellule(i, j); if (c) { c.focus(); c.select(); c.scrollIntoView({ block: "nearest", inline: "nearest" }); } }
    }
    function choisirLigne(i, etendre) {
      if (etendre && sel.i != null) { var a = Math.min(sel.i, i), b = Math.max(sel.i, i); sel.lignes = []; for (var k = a; k <= b; k++) sel.lignes.push(k); sel.ajout = true; }
      else { sel.lignes = [i]; }
      sel.ajout = true; courante(i, sel.j || 0, true); sel.ajout = false;
      majSelection();
    }
    function majSelection() {
      cadre.querySelectorAll("td.sel,td.courante").forEach(function (x) { x.classList.remove("sel", "courante"); });
      (sel.lignes || []).forEach(function (i) { var tr = cadre.querySelector('tr[data-i="' + i + '"]'); if (tr && sel.lignes.length > 1) tr.querySelectorAll("td:not(.num)").forEach(function (td) { td.classList.add("sel"); }); });
      var c = sel.i != null ? cellule(sel.i, sel.j) : null; if (c) c.parentNode.classList.add("courante");
      var n = t().lignes.length;
      bMonter.disabled = !(sel.i > 0); bDesc.disabled = !(sel.i != null && sel.i < n - 1); bSuppr.disabled = sel.i == null || !n;
      if (cle === "images") bChanger.disabled = sel.i == null || !n;
    }
    function cleCellule(e, i, j) {
      var n = t().lignes.length, m = t().colonnes.length, ctrl = e.ctrlKey || e.metaKey;
      if (ctrl && e.key === "Enter") { e.preventDefault(); ajouterLigne(); }
      else if (e.key === "Enter" || (e.key === "ArrowDown" && !e.altKey)) { e.preventDefault(); if (i < n - 1) courante(i + 1, j, true); }
      else if (e.key === "ArrowUp" && !e.altKey) { e.preventDefault(); if (i > 0) courante(i - 1, j, true); }
      else if (e.key === "Tab") { e.preventDefault(); var jj = j + (e.shiftKey ? -1 : 1); if (jj >= 0 && jj < m) courante(i, jj, true); else if (!e.shiftKey && i < n - 1) courante(i + 1, 0, true); }
      else if (ctrl && e.key.toLowerCase() === "c" && (sel.lignes.length > 1 || e.target.selectionStart === e.target.selectionEnd)) { e.preventDefault(); copier(); }
      else if (e.key === "Delete" && sel.lignes.length > 1) { e.preventDefault(); effacer(); }
    }
    cadre.addEventListener("paste", function (e) {
      var texte = (e.clipboardData || window.clipboardData).getData("text");
      if (!texte || (texte.indexOf("\t") < 0 && texte.indexOf("\n") < 0)) return;     // une seule valeur : collage normal
      e.preventDefault(); coller(texte);
    });
    function lirePressePapiers(texte) {
      return (texte || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n").filter(function (l) { return l.trim(); })
        .map(function (l) { return l.split("\t").map(function (c) { return c.trim(); }); });
    }
    function collerBouton() {
      if (!navigator.clipboard || !navigator.clipboard.readText) return notifier("Sélectionnez une cellule puis Ctrl+V pour coller depuis Excel.", true);
      navigator.clipboard.readText().then(coller, function () { notifier("Sélectionnez une cellule puis Ctrl+V pour coller depuis Excel.", true); });
    }
    function coller(texte, nom, confirme) {
      var lignes = lirePressePapiers(texte);
      if (!lignes.length) return notifier("Le presse-papiers est vide : copiez d'abord des cellules dans Excel.", true);
      var i = sel.i, j = sel.j || 0;
      Doc.modifier("t_coller", { page: cle, lignes: lignes, i: i, j: j, nom: nom, confirme: confirme }).then(function (r) {
        if (r && r.demande === "nom_liste") return demanderTexte("Nom de la liste", "Ces lignes n'ont pas de nom de liste.\nNom de la liste de catégories :").then(function (n) { if (n) coller(texte, n); });
        if (r && r.demande === "nom_table") return demanderTexte("Nouvelle table", "Nom de la table collée :").then(function (n) { if (n) coller(texte, n); });
        if (r && r.demande === "remplacer_table") return confirmer("Remplacer la table", "Remplacer tout le contenu de « " + r.table + " » par le tableau collé ?", "Remplacer").then(function (ok) { if (ok) coller(texte, null, true); });
        dessiner(); if (r) notifier(r + " ligne(s) collée(s).");
      }).catch(function () {});
    }
    function copier() {
      var lignes = sel.lignes.length ? sel.lignes : (sel.i != null ? [sel.i] : []);
      if (!lignes.length) return;
      var T = t(), cols = sel.lignes.length > 1 ? T.colonnes.map(function (_, j) { return j; }) : [sel.j];
      var texte = lignes.map(function (i) { return cols.map(function (j) { return T.lignes[i][j]; }).join("\t"); }).join("\n");
      (navigator.clipboard ? navigator.clipboard.writeText(texte) : Promise.reject()).then(function () { notifier(lignes.length + " ligne(s) copiée(s)."); }, function () {});
    }
    function effacer() {
      var T = t(), cellules = [];
      sel.lignes.forEach(function (i) { T.colonnes.forEach(function (_, j) { if (!T.lecture_seule[j]) cellules.push([i, j]); }); });
      if (cellules.length) Doc.modifier("t_effacer", { page: cle, cellules: cellules }).then(dessiner);
    }
    function lignesSelectionnees() { return (sel.lignes && sel.lignes.length ? sel.lignes : (sel.i != null ? [sel.i] : [])).slice().sort(function (a, b) { return a - b; }); }
    function ajouterLigne() {
      var faire = function () {
        Doc.modifier("t_ajouter_ligne", { page: cle, apres: sel.i }).then(function (i) { dessiner(); courante(i, 0, true); }).catch(function () {});
      };
      if (cle === "tables" && !t().courante) return nouvelleTable().then(function () { if (t().courante) faire(); });
      faire();
    }
    function supprimerLignes() {
      var l = lignesSelectionnees(); if (!l.length) return;
      Doc.modifier("t_supprimer_lignes", { page: cle, lignes: l }).then(function () {
        sel.lignes = []; sel.i = Math.min(l[0], t().lignes.length - 1); if (sel.i < 0) sel.i = null; dessiner();
        notifier(l.length + " ligne(s) supprimée(s).  (Ctrl+Z pour annuler)");
      });
    }
    function deplacerLigne(delta) {
      if (sel.i == null) return;
      Doc.modifier("t_deplacer", { page: cle, i: sel.i, delta: delta }).then(function (j) { if (j != null) { dessiner(); courante(j, sel.j, true); } });
    }
    // --- tables
    function nouvelleTable() {
      return demanderTexte("Nouvelle table", "Nom de la table (lettres, chiffres, _) :").then(function (nom) {
        if (nom) return Doc.modifier("table", { action: "nouvelle", nom: nom }).then(function () { sel.i = 0; dessiner(); notifier("Table « " + nom + " » créée."); }).catch(function () {});
      });
    }
    function renommerTable() {
      if (!t().courante) return;
      demanderTexte("Renommer la table", "Nouveau nom :", t().courante).then(function (nom) { if (nom) Doc.modifier("table", { action: "renommer", nom: nom }).then(dessiner).catch(function () {}); });
    }
    function supprimerTable() {
      var nom = t().courante; if (!nom) return;
      confirmer("Supprimer la table", "Supprimer la table « " + nom + " » et son contenu ?", "Supprimer", true).then(function (ok) {
        if (ok) Doc.modifier("table", { action: "supprimer" }).then(function () { dessiner(); notifier("Table « " + nom + " » supprimée.  (Ctrl+Z pour annuler)"); });
      });
    }
    function ajouterColonne() { demanderTexte("Nouvelle colonne", "Nom de la colonne :").then(function (nom) { if (nom) Doc.modifier("table", { action: "ajouter_colonne", nom: nom }).then(dessiner).catch(function () {}); }); }
    function supprimerColonne() {
      var T = t(), propose = sel.j > 0 ? T.colonnes[sel.j] : "";
      demanderTexte("Supprimer une colonne", "Nom de la colonne à supprimer :", propose).then(function (nom) { if (nom) Doc.modifier("table", { action: "supprimer_colonne", nom: nom }).then(dessiner).catch(function () {}); });
    }
    // --- images
    function lireFichiers(fs) { return Promise.all(fs.map(function (f) { return f.arrayBuffer().then(function (b) { return { nom: f.name, fichier: b64(b) }; }); })); }
    function ajouterImages() {
      choisirFichiers(".png,.jpg,.jpeg,.gif,.bmp,.svg", true).then(function (fs) {
        if (!fs.length) return;
        lireFichiers(fs).then(function (l) { return Doc.modifier("images_ajouter", { fichiers: l }); }).then(function (i) { dessiner(); courante(i, 0, false); notifier(fs.length + " image(s) ajoutée(s)."); });
      });
    }
    function changerFichier() {
      var i = sel.i; if (i == null) return;
      choisirFichiers(".png,.jpg,.jpeg,.gif,.bmp,.svg", false).then(function (fs) {
        if (!fs.length) return;
        lireFichiers(fs).then(function (l) { return Doc.modifier("images_ajouter", { fichiers: l, ligne: i }); }).then(function () { dessiner(); courante(i, 1, false); });
      });
    }
    function majApercu() {
      if (!apercu) return;
      var i = sel.i;
      if (i == null || !t().lignes.length) { apercu.textContent = "Aperçu"; return; }
      Doc.op("image_apercu", { i: i }).then(function (r) {
        apercu.innerHTML = "";
        if (r.etat === "ok") {
          var type = r.extension === "svg" ? "image/svg+xml" : "image/" + (r.extension === "jpg" ? "jpeg" : r.extension);
          apercu.appendChild(h("img", { alt: "", src: "data:" + type + ";base64," + r.fichier }));
        } else apercu.textContent = r.etat === "introuvable" ? "Fichier introuvable" : "Aperçu";
      });
    }
    // --- traductions
    function ajouterLangue() { return dialogueLangue().then(function (nom) { if (nom) return Doc.modifier("langue", { action: "ajouter", nom: nom }).then(function () { dessiner(); notifier("Langue « " + nom + " » ajoutée."); }).catch(function () {}); }); }
    function preremplir() {
      var suite = t().langues.length ? Promise.resolve() : ajouterLangue();
      return suite.then(function () {
        if (!t().langues.length) return false;
        return Doc.modifier("preremplir").then(function (r) {
          dessiner(); courante(0, 3, false);
          var cles = r.cles ? " " + r.cles + " section(s), sous-section(s) ou texte(s) statique(s) ont reçu une variable pour être traduits." : "";
          notifier((r.ajoutees ? r.ajoutees + " texte(s) ajouté(s) à traduire." : "Tous les textes sont déjà présents.") + cles, false, cles ? 7000 : 4000);
          return true;
        }, function () { return false; });
      });
    }
    function traduire() {
      var suite = t().langues.length ? Promise.resolve(true) : ajouterLangue().then(function () { return t().langues.length > 0; });
      suite.then(function (ok) {
        if (!ok) return;
        return (t().lignes.length <= 1 ? preremplir() : Promise.resolve(true)).then(function (ok2) {
          if (ok2) dialogueTraduction().then(function (lignes) { if (lignes) { dessiner(); courante(0, 3, false); } });
        });
      });
    }
    P.dessiner = dessiner;
    P.gestionnaire = gestionnaireLangues;
    P.marquer = function () {
      var err = problemesDe(cle, cle === "tables" ? t().courante : null), tous = [];
      ((S.rapport && S.rapport.problemes) || []).concat(S.compilation).forEach(function (p) {
        if (p.page === cle && (cle !== "tables" || !p.table || p.table === t().courante)) tous.push(p);
      });
      cadre.querySelectorAll("tbody tr").forEach(function (tr) {
        var i = +tr.getAttribute("data-i"), e = err[i];
        tr.classList.toggle("erreur", !!e);
        var num = tr.firstChild; num.textContent = (e ? "⚠ " : "") + (i + 1); num.classList.toggle("erreur", !!e);
        num.title = e ? e.map(function (p) { return p.court; }).join("\n") : "";
      });
      bandeau.hidden = !tous.length; bandeau.innerHTML = "";
      tous.slice(0, 6).forEach(function (p) { bandeau.appendChild(h("div", { texte: "• " + p.message })); });
      if (tous.length > 6) bandeau.appendChild(h("div", { texte: "… et " + (tous.length - 6) + " autre(s)" }));
    };
    P.allerA = function (i) { if (i != null && i < t().lignes.length) courante(i, 0, true); };
    P.rafraichir = dessiner;
    dessiner();
  }

  // =================================================================== traduction (traduction.py)
  function langueSource() {
    var d = ((S.vue.parametres || {}).langue_par_defaut || "").trim().toLowerCase();
    var l = S.schema.langues.filter(function (x) { return x.natif.toLowerCase() === d || x.nom.toLowerCase() === d || x.code === d; })[0];
    return l ? l.code : "fr";
  }
  function codeLangue(nom) {
    var n = String(nom || "").trim().toLowerCase();
    var l = S.schema.langues.filter(function (x) { return x.natif.toLowerCase() === n || x.nom.toLowerCase() === n || x.code === n; })[0];
    return l ? l.code : null;
  }
  function nomLangue(code) { var l = S.schema.langues.filter(function (x) { return x.code === code; })[0]; return l ? l.nom : code; }
  function natif(code) { var l = S.schema.langues.filter(function (x) { return x.code === code; })[0]; return l ? l.natif : code; }
  function etatPaire(source, cible) {
    var srv = Moteur.etat.serveur, trad = srv && srv.traduction;
    if (!trad || !trad.moteur) return [false, "avec le serveur excel2suso-web"];
    var m = trad.modeles || [], a = function (s, c) { return m.indexOf(s + "_" + c) >= 0; };
    if (a(source, cible)) return [true, "✓ prêt, hors ligne"];
    if (a(source, "en") && a("en", cible)) return [true, "✓ prêt, hors ligne (par l'anglais)"];
    var manque = [];
    if (source !== "en" && !a(source, "en")) manque.push(nomLangue(source) + " → Anglais");
    if (cible !== "en" && !a("en", cible)) manque.push("Anglais → " + nomLangue(cible));
    return [false, "pack à installer : " + (manque.join(", ") || nomLangue(source) + " → " + nomLangue(cible))];
  }
  function dialogueLangue() {
    var source = langueSource(), deja = S.vue.tableaux.traductions.langues.map(codeLangue);
    return dialogue("Ajouter une langue", function (c, api) {
      c.appendChild(etiquette("Ajouter une langue", "titre-carte"));
      c.appendChild(etiquette("Langues proposées pour vos enquêtes. Celles marquées ✓ se traduisent automatiquement, sans connexion. Le nom choisi est celui que verront les enquêteurs : vous pouvez le modifier.", "aide"));
      var liste = h("div", { class: "liste-choix" }), nom = h("input", { type: "text", placeholder: "ex. English, Español, Baoulé…" }), info = etiquette("", "aide");
      S.schema.langues.forEach(function (l) {
        if (l.code === source || deja.indexOf(l.code) >= 0) return;
        var e = etatPaire(source, l.code);
        var it = h("div", { texte: (e[0] ? "✓" : "○") + "   " + l.natif + "   —   " + l.nom + "      (" + e[1] + ")" });
        it.addEventListener("click", function () { liste.querySelectorAll(".choisi").forEach(function (x) { x.classList.remove("choisi"); }); it.classList.add("choisi"); nom.value = l.natif; });
        it.addEventListener("dblclick", valider);
        liste.appendChild(it);
      });
      function valider() { if (nom.value.trim()) api.fermer(nom.value.trim()); else info.textContent = "Choisissez une langue dans la liste ou tapez son nom."; }
      nom.addEventListener("keydown", function (e) { if (e.key === "Enter") valider(); });
      c.appendChild(liste);
      c.appendChild(h("div", { class: "boutons" }, etiquette("Nom de la langue", "aide"), nom));
      c.appendChild(info);
      c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }), bouton("Ajouter", { principal: true, rappel: valider })]));
    }, 560);
  }
  function dialogueTraduction() {
    var T = S.vue.tableaux.traductions, langues = T.langues.slice();
    return dialogue("Traduire automatiquement", function (c, api) {
      c.appendChild(etiquette("Traduire automatiquement, hors ligne", "titre-carte"));
      c.appendChild(etiquette("Chaque ligne de la feuille des traductions est remplie par la traduction automatique de son texte original. Les %variables%, balises et $macros sont conservées. Relisez le résultat : une traduction automatique est un premier jet.", "aide"));
      var source = h("select", {}, S.schema.langues.map(function (l) { return h("option", { value: l.code, selected: l.code === langueSource(), texte: l.natif === l.nom ? l.nom : l.nom + " (" + l.natif + ")" }); }));
      c.appendChild(h("div", { class: "boutons" }, etiquette("Langue du questionnaire", "aide"), source));
      var grille = h("div", { style: { display: "grid", gridTemplateColumns: "auto 1fr auto", gap: "6px 12px", alignItems: "center" } }), lignes = {};
      langues.forEach(function (nom) {
        var cas = h("input", { type: "checkbox", checked: true }), code = h("select", {}, h("option", { value: "", texte: "(choisir la langue)" }),
          S.schema.langues.map(function (l) { return h("option", { value: l.code, selected: l.code === codeLangue(nom), texte: l.nom }); }));
        var etat = etiquette("", "aide");
        code.addEventListener("change", etats);
        grille.appendChild(h("label", { class: "case" }, cas, nom)); grille.appendChild(code); grille.appendChild(etat);
        lignes[nom] = { cas: cas, code: code, etat: etat };
      });
      source.addEventListener("change", etats);
      c.appendChild(grille);
      var ecraser = h("input", { type: "checkbox" });
      c.appendChild(h("label", { class: "case" }, ecraser, "Remplacer aussi les traductions déjà saisies"));
      var srv = Moteur.etat.serveur;
      var info = etiquette(srv && srv.traduction && srv.traduction.moteur ? "" :
        "La traduction automatique s'exécute avec le serveur excel2suso-web et ses modules de langue (installés une fois, utilisés sans connexion). Dans le navigateur seul, saisissez les traductions ou collez-les depuis Excel.", "aide");
      c.appendChild(info);
      var bOk = bouton("Traduire", { principal: true, rappel: lancer });
      var avancement = h("div", { class: "progression indeterminee", hidden: true }, h("i"));
      c.appendChild(avancement);
      var bArret = bouton("Arrêter", { rappel: function () { if (tacheId) { Moteur.api("taches/" + tacheId + "/arreter", {}); bArret.disabled = true; info.textContent = "Arrêt demandé : le lot en cours se termine…"; } } }); bArret.hidden = true;
      var bAnnuler = bouton("Annuler", { rappel: function () { api.fermer(null); } });
      c.appendChild(boutonsBas(null, [bArret, bAnnuler, bOk]));
      var prets = {}, tacheId = null;
      function etats() {
        prets = {};
        langues.forEach(function (nom) {
          var l = lignes[nom], cible = l.code.value, e;
          if (!cible) e = [false, "langue à préciser"]; else if (cible === source.value) e = [false, "même langue que le questionnaire"]; else e = etatPaire(source.value, cible);
          l.etat.textContent = e[1]; l.cas.disabled = !e[0]; if (!e[0]) l.cas.checked = false; else prets[nom] = true;
        });
        bOk.disabled = !Object.keys(prets).length;
      }
      function lancer() {
        var cibles = langues.filter(function (n) { return prets[n] && lignes[n].cas.checked; }).map(function (n) { return [n, lignes[n].code.value]; });
        if (!cibles.length) return notifier("Aucune langue prête : installez le pack de langues correspondant.", true);
        bOk.disabled = true; avancement.hidden = false; bArret.hidden = false; bAnnuler.disabled = true; api.dialogue._bloque = true;
        activite("actif", "Traduction en cours…");
        Doc.instantane().then(function (inst) {
          Stats.signaler("traduction_auto");
          return Moteur.tache("traduire", { etat: inst.etat, source: source.value, cibles: cibles, ecraser: ecraser.checked }, function (t) {
            if (t.id) tacheId = t.id;
            if (t.max) { avancement.classList.remove("indeterminee"); avancement.firstChild.style.width = Math.round(100 * t.progres / t.max) + "%"; info.textContent = t.progres + "/" + t.max + " ligne(s)"; }
            else if (t.messages && t.messages.length) info.textContent = t.messages[t.messages.length - 1].texte;
          });
        }).then(function (t) {
          var r = t.resultat;
          return Doc.modifier("traductions_remplacer", { lignes: r.lignes }).then(function () {
            var total = 0, resume = [], aVerifier = {};
            Object.keys(r.bilans).forEach(function (col) { total += r.bilans[col].traduites; resume.push(col + " : " + r.bilans[col].traduites); r.bilans[col].a_verifier.forEach(function (i) { aVerifier[i] = 1; }); });
            var av = Object.keys(aVerifier).map(Number).sort(function (a, b) { return a - b; });
            var message = total + " ligne(s) traduite(s) (" + resume.join(", ") + "). Relisez-les avant l'envoi." +
              (av.length ? " À vérifier en priorité : ligne(s) " + av.slice(0, 12).map(function (i) { return i + 1; }).join(", ") + (av.length > 12 ? "…" : "") + " (variables ou balises replacées)." : "");
            activite("ok", message); notifierSysteme("Traduction terminée", message);
            notifier(message, false, 9000);
            api.dialogue._bloque = false; api.fermer(r.lignes);
          });
        }).catch(function (e) {
          activite("err", e.message); api.dialogue._bloque = false; api.fermer(null); erreur("Traduction impossible", e.message);
        });
      }
      etats();
    }, 660);
  }
  function gestionnaireLangues() {
    return dialogue("Gestionnaire de langues", function (c, api) {
      c.appendChild(etiquette("Gestionnaire de langues", "titre-carte"));
      var onglets = h("div", { class: "onglets" }), zone = h("div", { style: { minHeight: "380px", display: "flex", flexDirection: "column", gap: "10px" } });
      var info = etiquette("", "aide");
      var tabs = [["Langues du questionnaire", ongletLangues], ["Modules de traduction (hors ligne)", ongletModules]];
      tabs.forEach(function (o, k) { onglets.appendChild(h("button", { type: "button", class: k === 0 ? "actif" : "", onclick: function (e) { onglets.querySelectorAll("button").forEach(function (b) { b.classList.remove("actif"); }); e.target.classList.add("actif"); o[1](); } }, o[0])); });
      c.appendChild(onglets); c.appendChild(zone); c.appendChild(info);
      c.appendChild(boutonsBas(null, bouton("Fermer", { rappel: function () { api.fermer(); } })));
      var choisie = null;
      function ongletLangues() {
        zone.innerHTML = ""; choisie = null;
        var T = S.vue.tableaux.traductions, source = langueSource();
        var origine = h("select", { onchange: function () {
          Doc.modifier("langue_origine", { nom: natif(origine.value) }).then(function () { info.textContent = "Langue d'origine : " + natif(origine.value) + " (paramètre langue_par_defaut)."; ongletLangues(); });
        } }, S.schema.langues.map(function (l) { return h("option", { value: l.code, selected: l.code === source, texte: l.natif === l.nom ? l.nom : l.natif + "  —  " + l.nom }); }));
        zone.appendChild(h("div", { class: "boutons" }, etiquette("Langue d'origine du questionnaire", "aide"), origine));
        var tableau = h("div", { class: "arbre", style: { flex: "1" } }), table = h("table", {}, h("thead", {}, h("tr", {}, ["Langue (nom vu par les enquêteurs)", "Code", "Lignes traduites", "Traduction automatique"].map(function (x) { return h("th", { texte: x }); }))));
        var tb = h("tbody");
        T.langues.forEach(function (nom) {
          var code = codeLangue(nom), e = code ? etatPaire(source, code) : [false, "langue à préciser"], r = T.remplies[nom] || [0, 0];
          var tr = h("tr", { style: { cursor: "pointer" }, onclick: function () { tb.querySelectorAll("tr").forEach(function (x) { x.style.background = ""; }); tr.style.background = "var(--selection)"; choisie = nom; } },
            h("td", { texte: nom }), h("td", { texte: code || "?" }), h("td", { texte: r[0] + " / " + r[1] }), h("td", { texte: e[1] }));
          tb.appendChild(tr);
        });
        if (!T.langues.length) tb.appendChild(h("tr", {}, h("td", { colspan: "4", texte: "(aucune langue : cliquez sur « Ajouter… »)" })));
        table.appendChild(tb); tableau.appendChild(table); zone.appendChild(tableau);
        var page = function () { return S.pages.traductions; };
        zone.appendChild(h("div", { class: "boutons" },
          bouton("🌐\ufe0e  Ajouter…", { rappel: function () { dialogueLangue().then(function (n) { if (n) Doc.modifier("langue", { action: "ajouter", nom: n }).then(function () { ongletLangues(); if (page()) page().dessiner(); }).catch(function () {}); }); } }),
          bouton("Renommer…", { rappel: function () {
            if (!choisie) return (info.textContent = "Sélectionnez une langue dans la liste.");
            var ancien = choisie;
            demanderTexte("Renommer la langue", "Nouveau nom (vu par les enquêteurs) :", ancien).then(function (n) { if (n && n !== ancien) Doc.modifier("langue", { action: "renommer", nom: ancien, nouveau: n }).then(function () { notifier("« " + ancien + " » renommée « " + n + " »."); ongletLangues(); if (page()) page().dessiner(); }).catch(function () {}); });
          } }),
          bouton("Retirer…", { rappel: function () {
            if (!choisie) return (info.textContent = "Sélectionnez une langue dans la liste.");
            var nom = choisie;
            confirmer("Retirer une langue", "Retirer la langue « " + nom + " » et ses traductions ?", "Retirer", true).then(function (ok) { if (ok) Doc.modifier("langue", { action: "supprimer", nom: nom }).then(function () { notifier("« " + nom + " » retirée."); ongletLangues(); if (page()) page().dessiner(); }); });
          } }),
          h("span", { class: "espace" }),
          bouton("🌍\ufe0e  Traduire…", { principal: true, rappel: function () { api.fermer(); dialogueTraduction().then(function () { if (page()) page().dessiner(); }); } })));
      }
      function ongletModules() {
        zone.innerHTML = "";
        var srv = Moteur.etat.serveur, trad = srv && srv.traduction;
        zone.appendChild(etiquette(trad && trad.moteur ? "Moteur de traduction : prêt (serveur excel2suso-web)  ·  " + (trad.modeles || []).length + " module(s). Le français et les autres langues passent par l'anglais : français → anglais est toujours nécessaire."
          : "Moteur de traduction : absent. La traduction automatique s'exécute avec le serveur excel2suso-web ; ses modules s'installent une fois (excel2suso --installer-langues) puis servent sans connexion.", "aide"));
        var tableau = h("div", { class: "arbre", style: { flex: "1" } }), table = h("table", {}, h("thead", {}, h("tr", {}, ["Module", "Origine"].map(function (x) { return h("th", { texte: x }); }))));
        var tb = h("tbody");
        ((trad && trad.modeles) || []).forEach(function (p) { var x = p.split("_"); tb.appendChild(h("tr", {}, h("td", { texte: nomLangue(x[0]) + " → " + nomLangue(x[1]) + "   (" + p + ")" }), h("td", { texte: "serveur" }))); });
        if (!tb.children.length) tb.appendChild(h("tr", {}, h("td", { colspan: "2", texte: "(aucun module installé)" })));
        table.appendChild(tb); tableau.appendChild(table); zone.appendChild(tableau);
      }
      ongletLangues();
    }, 820);
  }

  // =================================================================== page Envoyer (page_envoi.py)
  var MODES = [
    ["nouveau", "✚", "Nouveau questionnaire", "Crée un questionnaire dans votre compte."],
    ["remplacer", "⟳", "Mettre à jour", "Remplace tout le contenu d'un questionnaire existant. Les scénarios de test sont conservés ; les identifiants restent les mêmes."],
    ["ajouter", "⤓", "Ajouter à la fin", "Ajoute les sections à un questionnaire existant ; les annexes de même nom sont mises à jour."]
  ];
  var ENVOI = { mode: null, titre: "", variable: "", variableAuto: true, mdp: "", lien: null, encours: false, compilation: false, journal: [], progres: 0, max: 0, etat: null, puceCompil: null, connexion: null };
  function suggererVariable(titre) {
    var v = String(titre).normalize("NFKD").replace(/[̀-ͯ]/g, "").trim().toLowerCase().replace(/[\s\-]+/g, "_").replace(/[^a-z0-9_]/g, "").replace(/^_+|_+$/g, "");
    if (!v || !/^[a-z]/.test(v)) v = "q_" + v;
    return v.slice(0, 32);
  }
  function extraireId(texte) { var m = /([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})/.exec(texte || ""); return m ? m[1].replace(/-/g, "") : null; }

  function pageEnvoi(page) {
    var E = ENVOI, P = {};
    S.pages.envoi = P;
    if (!E.mode) E.mode = R.get("last_questionnaire", "") ? "remplacer" : "nouveau";
    var col = h("div", { class: "envoi" }); page.appendChild(col);
    function titreEtape(n, t) { return h("div", { class: "titre-etape" }, h("span", { class: "etape-num", texte: String(n) }), etiquette(t, "titre-carte")); }

    // 1. connexion
    var c1 = carte(); c1.appendChild(titreEtape(1, "Connexion au Designer"));
    var url = h("input", { type: "url", id: "e-url", value: R.get("designer", DESIGNER_URL) }), login = h("input", { type: "text", id: "e-login", value: R.get("login", ""), placeholder: "Nom d'utilisateur ou e-mail", autocomplete: "username" });
    var mdp = h("input", { type: "password", id: "e-mdp", placeholder: "Jamais enregistré", autocomplete: "current-password" }); mdp.value = E.mdp;
    c1.appendChild(h("div", { class: "formulaire-2col" }, h("label", { texte: "Adresse" }), url, h("label", { texte: "Identifiant" }), login, h("label", { texte: "Mot de passe" }), mdp));
    var memoire = caseMemoire("designer", url, login, mdp); c1.appendChild(memoire.el);
    var bTester = bouton("Tester la connexion", { rappel: tester }), puceConnexion = h("span", { class: "puce neutre", hidden: true });
    c1.appendChild(h("div", { class: "ligne-boutons" }, bTester, puceConnexion));
    var avisReseau = h("div", { class: "avis", hidden: true }); c1.appendChild(avisReseau);
    col.appendChild(c1);

    // 2. destination
    var c2 = carte(); c2.appendChild(titreEtape(2, "Destination"));
    var modes = h("div", { class: "modes" }), cartesModes = {};
    MODES.forEach(function (m) { var c = carteCliquable(m[1], m[2], m[3], "carte-mode", function () { choisirMode(m[0]); }); cartesModes[m[0]] = c; modes.appendChild(c); });
    c2.appendChild(modes);
    var titreQ = h("input", { type: "text", placeholder: "Ex. : Enquête ménages 2027", value: E.titre }), variableQ = h("input", { type: "text", placeholder: "proposée à partir du titre", value: E.variable });
    var publicQ = h("input", { type: "checkbox" });
    var zoneNouveau = h("div", { class: "formulaire-2col", style: { marginTop: "8px" } }, h("label", { texte: "Titre" }), titreQ, h("label", { texte: "Variable" }), variableQ, h("span"), h("label", { class: "case" }, publicQ, "Rendre le questionnaire public"));
    var qid = h("input", { type: "text", placeholder: "Collez le lien du questionnaire (…/q/details/…) ou son identifiant", value: R.get("last_questionnaire", "") });
    var puceQid = h("span", { class: "puce neutre", hidden: true });
    var bChoisirQ = bouton("Choisir…", { info: "Liste de vos questionnaires du Designer, avec recherche", rappel: function () {
      choisirDansDesigner(connexion()).then(function (q) { if (q) { qid.value = q.id; majEtat(); } });
    } });
    var zoneExistant = h("div", { class: "formulaire-2col", style: { marginTop: "8px" } }, h("label", { texte: "Questionnaire" }), h("div", { class: "ligne-boutons", style: { flexWrap: "nowrap" } }, qid, bChoisirQ, puceQid));
    c2.appendChild(zoneNouveau); c2.appendChild(zoneExistant);
    col.appendChild(c2);

    // 3. contenu
    var c3 = carte(); c3.appendChild(titreEtape(3, "Contenu envoyé"));
    var puceContenu = h("span", { class: "puce neutre" }), bProblemes = bouton("Voir les problèmes", { rappel: montrerProblemes });
    c3.appendChild(h("div", { class: "ligne-boutons" }, puceContenu, h("span", { class: "espace" }), bProblemes));
    var resume = etiquette("", "aide"); c3.appendChild(resume);
    var arbre = h("div", { class: "arbre", tabindex: "0", role: "region", "aria-label": "Contenu envoyé" }); c3.appendChild(arbre);
    col.appendChild(c3);

    // 4. envoi
    var c4 = carte(); c4.appendChild(titreEtape(4, "Envoi"));
    var bEnvoyer = bouton("🚀\ufe0e  Envoyer vers le Designer", { principal: true, rappel: envoyer }); bEnvoyer.style.minHeight = "40px";
    var bArreter = bouton("Arrêter", { nom: "danger", rappel: arreter }); bArreter.hidden = true;
    var bCompiler = bouton("⚙  Compiler", { rappel: compiler, info: "Demande au Designer de compiler le questionnaire (comme le bouton COMPILE) et affiche les erreurs sur les lignes du classeur" });
    var bOuvrir = bouton("↗  Ouvrir dans le Designer", { rappel: function () { if (E.lien) open(E.lien, "_blank", "noopener"); } }); bOuvrir.hidden = !E.lien || E.encours;
    c4.appendChild(h("div", { class: "ligne-boutons" }, bEnvoyer, bArreter, bCompiler, bOuvrir));
    var progression = h("div", { class: "progression", hidden: !E.encours }, h("i", { style: { width: "0%" } }));
    var etatEnvoi = etiquette("", "aide");
    var puceCompil = h("button", { type: "button", class: "puce neutre", hidden: true, onclick: montrerProblemes });
    var journal = h("div", { class: "journal", hidden: !E.journal.length });
    E.journal.forEach(function (m) { journal.appendChild(h("div", { class: m.style || "", texte: m.texte })); });
    c4.appendChild(progression); c4.appendChild(etatEnvoi); c4.appendChild(puceCompil); c4.appendChild(journal);
    c4.appendChild(h("div", { class: "ligne-boutons" }, etiquette("Aussi :", "aide"),
      boutonPlat("Envoyer vers KoboToolbox…", "Convertit le questionnaire en XLSForm, l'envoie sur votre compte KoboToolbox et le déploie", function () { envoyerKobo(); }),
      boutonPlat("Exporter en XLSForm…", "Télécharge un formulaire XLSForm (KoboToolbox, ODK, SurveyCTO…)", function () { exporterXlsform(); })));
    col.appendChild(c4);
    if (E.puceCompil) puce(puceCompil, E.puceCompil[0], E.puceCompil[1]);

    // --- état
    function choisirMode(mode) {
      E.mode = mode;
      Object.keys(cartesModes).forEach(function (k) { cartesModes[k].classList.toggle("actif", k === mode); });
      zoneNouveau.hidden = mode !== "nouveau"; zoneExistant.hidden = mode === "nouveau";
      majEtat();
    }
    titreQ.addEventListener("input", function () { E.titre = titreQ.value; if (E.variableAuto) { variableQ.value = E.titre.trim() ? suggererVariable(E.titre) : ""; E.variable = variableQ.value; } majEtat(); });
    variableQ.addEventListener("input", function () { E.variable = variableQ.value; E.variableAuto = false; majEtat(); });
    [url, login].forEach(function (x) { x.addEventListener("input", majEtat); });
    mdp.addEventListener("input", function () { E.mdp = mdp.value; majEtat(); });
    mdp.addEventListener("keydown", function (e) { if (e.key === "Enter") envoyer(); });
    qid.addEventListener("input", majEtat);
    function identifiants() { return !!(url.value.trim() && login.value.trim() && mdp.value); }
    function manque() {
      var r = S.rapport;
      if (!r || !r.ok) return "Le questionnaire contient des problèmes à corriger.";
      if (!identifiants()) return "Renseignez l'adresse, l'identifiant et le mot de passe.";
      if (E.mode === "nouveau" && (!titreQ.value.trim() || !variableQ.value.trim())) return "Indiquez le titre et la variable du nouveau questionnaire.";
      if (E.mode !== "nouveau" && !extraireId(qid.value)) return "Indiquez le questionnaire à mettre à jour.";
      if (!Moteur.voieReseau()) return "Installez l'extension excel2suso pour joindre le Designer depuis le navigateur (voir ci-dessus).";
      return null;
    }
    function majEtat() {
      if (E.mode !== "nouveau") {
        if (!qid.value.trim()) puceQid.hidden = true;
        else { var ok = !!extraireId(qid.value); puce(puceQid, ok ? "✓ identifiant reconnu" : "✗ lien non reconnu", ok ? "ok" : "err"); }
      }
      var m = manque();
      bEnvoyer.disabled = E.encours || m != null; bEnvoyer.title = m || "";
      bCompiler.disabled = E.encours || E.compilation || !identifiants() || E.mode === "nouveau" || !extraireId(qid.value) || !Moteur.voieReseau();
      bTester.disabled = !!E.connexion || !Moteur.voieReseau();
      if (!E.encours) etatEnvoi.textContent = m || E.etat || "Tout est prêt.";
      majAvis();
    }
    function majAvis() {
      var v = Moteur.voieReseau(), et = Moteur.etat;
      avisReseau.className = "avis"; avisReseau.innerHTML = "";
      if (v === "serveur") { avisReseau.hidden = true; return; }
      avisReseau.hidden = false;
      if (v === "navigateur") { avisReseau.classList.add("ok"); ajouter(avisReseau, "✓ Extension excel2suso " + et.extension + " : le navigateur joint directement le Designer, Headquarters et KoboToolbox. À la première connexion à une adresse, l'extension vous demande de l'autoriser."); return; }
      if (et.extension && !et.envoiDirect && et.local === "pret") { ajouter(avisReseau, "Extension présente, mais ce navigateur ne permet pas encore l'envoi direct : utilisez Chrome ou Edge à jour (version 137 ou plus)."); return; }
      if (et.local !== "pret" && et.extension) { ajouter(avisReseau, "Préparation du moteur…"); return; }
      ajouter(avisReseau, [h("b", { texte: "Une étape avant le premier envoi : l'extension excel2suso. " }),
        "Le Designer et Headquarters n'acceptent pas les requêtes envoyées par un autre site ; l'extension (Chrome, Edge) les transmet pour l'application, sans serveur. ",
        h("a", { href: "https://pinger1234.github.io/excel2suso/extension.html", target: "_blank", rel: "noopener", texte: "Installer l'extension" }), " · ",
        h("a", { href: "https://pinger1234.github.io/excel2suso/docs/application-web.html", target: "_blank", rel: "noopener", texte: "En savoir plus" })]);
    }
    P.actualiser = function () {
      var r = S.rapport; if (!r) return;
      if (r.ok) { puce(puceContenu, "✓ Prêt", "ok"); bProblemes.hidden = true; }
      else if (r.vide) { puce(puceContenu, "Vide", "neutre"); bProblemes.hidden = true; }
      else { puce(puceContenu, "✗ " + r.problemes.length + " problème(s)", "err"); bProblemes.hidden = false; }
      resume.textContent = r.resume;
      if (!titreQ.value && S.vue.entete.titre_propose) { titreQ.value = E.titre = S.vue.entete.titre_propose; if (E.variableAuto) variableQ.value = E.variable = suggererVariable(E.titre); }
      remplirArbre(r);
      majEtat();
    };
    P.majEtat = majEtat;
    function remplirArbre(r) {
      arbre.innerHTML = "";
      var table = h("table", {}, h("thead", {}, h("tr", {}, h("th", { texte: "Élément" }), h("th", { texte: "Variable" }))));
      var tb = h("tbody");
      if (r.ok) {
        var niveau = 0;
        S.vue.questions.forEach(function (q) {
          var t = q.type;
          if (t === "fin") { if (niveau > 1) niveau--; return; }
          if (t === "section" || t === "couverture") niveau = 0;
          tb.appendChild(h("tr", { translate: "no" }, h("td", { style: { paddingLeft: (8 + niveau * 20) + "px" }, texte: (t === "section" || t === "couverture" ? "▾ " : "") + typeInfo(t).symbole + "  " + q.texte }), h("td", { class: "var", texte: q.variable })));
          if (t === "section" || t === "couverture") niveau = 1;
          else if (t === "sous_section" || t === "roster") niveau++;
        });
      }
      table.appendChild(tb); arbre.appendChild(table);
    }

    // --- actions
    function memoriser() { R.set("designer", url.value.trim()); R.set("login", login.value.trim()); }
    function connexion() { return { url: url.value.trim(), login: login.value.trim(), mdp: mdp.value }; }
    function tester() {
      if (E.connexion) return;
      E.connexion = true; bTester.disabled = true; puce(puceConnexion, "Connexion…", "neutre");
      Moteur.reseau("connexion", connexion()).then(function (r) {
        puce(puceConnexion, (r.ok ? "✓ " : "✗ ") + (r.ok ? "Connecté" : "Échec"), r.ok ? "ok" : "err"); puceConnexion.title = r.message;
        if (!r.ok) notifier(r.message, true, 6000); else { memoriser(); memoire.apresConnexion(); }
      }).catch(function (e) { puce(puceConnexion, "✗ Échec", "err"); notifier(e.message, true, 6000); })
        .then(function () { E.connexion = null; majEtat(); });
    }
    function journaliser(m) {
      E.journal.push(m); journal.hidden = false;
      journal.appendChild(h("div", { class: m.style || "", texte: m.texte })); journal.scrollTop = journal.scrollHeight;
      if (m.style === "err") etatEnvoi.textContent = m.texte;
    }
    function envoyer(forcer) {
      var m = manque();
      if (m || E.encours) { if (m) notifier(m, true); return; }
      var suite = E.mode === "remplacer" && forcer !== "deja" ? confirmer("Mettre à jour le questionnaire", "Tout le contenu actuel du questionnaire sera supprimé puis recréé à partir de ce classeur.\nLes scénarios de test sont conservés.", "Mettre à jour", true) : Promise.resolve(true);
      suite.then(function (ok) {
        if (!ok) return;
        memoriser();
        E.encours = true; E.journal = []; E.etat = null; E.lien = null; journal.innerHTML = ""; journal.hidden = false;
        progression.hidden = false; progression.classList.add("indeterminee"); bOuvrir.hidden = true; bArreter.hidden = false;
        etatEnvoi.textContent = "Envoi en cours…"; activite("actif", "Envoi en cours…"); majEtat();
        var cible = { mode: E.mode, compiler: true };
        if (E.mode === "nouveau") Object.assign(cible, { titre: titreQ.value.trim(), variable: variableQ.value.trim(), public: publicQ.checked, forcer: forcer === true });
        else cible.qid = extraireId(qid.value);
        Doc.instantane().then(function (inst) {
          return Moteur.tache("envoi", Object.assign({ etat: inst.etat, images: inst.images }, connexion(), cible), function (t) {
            if (t.id) E.tache = t.id;
            (t.messages || []).forEach(journaliser);
            if (t.max) { E.max = t.max; E.progres = t.progres; progression.classList.remove("indeterminee"); progression.firstChild.style.width = Math.round(100 * t.progres / t.max) + "%"; etatEnvoi.textContent = "Envoi en cours… " + t.progres + "/" + t.max; }
          });
        }).then(function (t) { fin(t); }, function (e) { fin({ ok: false, erreur: e.message, resultat: null }); });
      });
    }
    function proposerHomonyme(q) {
      return dialogue("Questionnaire déjà présent", function (c, api) {
        c.appendChild(h("div", { class: "titre-carte", texte: "Votre compte Designer a déjà un questionnaire « " + q.titre + " »" + (q.date ? " (modifié le " + q.date + ")" : "") + "." }));
        c.appendChild(etiquette("Le mettre à jour avec ce classeur évite d'avoir deux copies. Son contenu sera remplacé ; ses scénarios de test sont conservés.", "aide"));
        c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }),
          bouton("Créer un second questionnaire", { rappel: function () { api.fermer("creer"); } }),
          bouton("Mettre à jour ce questionnaire", { principal: true, rappel: function () { api.fermer("maj"); } })]));
      }, 520).then(function (choix) {
        if (choix === "maj") { qid.value = q.id; choisirMode("remplacer"); envoyer("deja"); }
        else if (choix === "creer") envoyer(true);
      });
    }
    function fin(t) {
      var r = t.resultat || {}, annule = E.arret;
      E.encours = false; E.arret = false; E.tache = null; bArreter.hidden = true; progression.hidden = true;
      if (r.homonymes && r.homonymes.length) {
        E.etat = "Un questionnaire de même titre existe déjà dans votre compte."; activite("ok", E.etat); majEtat();
        return proposerHomonyme(r.homonymes[0]);
      }
      if (r.link) E.lien = r.link;
      bOuvrir.hidden = !E.lien;
      if (r.qid) { qid.value = r.qid; R.set("last_questionnaire", r.qid); }
      if (t.erreur && !(t.messages && t.messages.length)) journaliser({ texte: "Erreur : " + t.erreur, style: "err" });
      var comp = r.compilation;
      if (comp) afficherCompilation(comp);
      if (t.ok) {
        memoire.apresConnexion();
        Stats.signaler(E.mode === "nouveau" ? "envoi_designer" : "mise_a_jour_designer");
        E.etat = "✓ Envoi terminé."; notifier("Questionnaire envoyé au Designer 🎉\ufe0e");
        if (E.mode === "nouveau") choisirMode("remplacer");
        else if (E.mode === "remplacer") R.set("last_questionnaire", extraireId(qid.value));
        var suite = !comp ? "" : comp.ok ? " Compilation réussie." : " " + comp.nb_erreurs + " erreur(s) de compilation à corriger.";
        activite(!comp || comp.ok ? "ok" : "err", "Le questionnaire est dans le Designer." + suite);
        notifierSysteme("Questionnaire envoyé", "Le questionnaire est dans le Designer." + suite);
      } else if (annule) {
        E.etat = "Envoi arrêté. Le questionnaire est incomplet : relancez en mode « Mettre à jour ».";
        activite("err", E.etat); notifierSysteme("Envoi arrêté", E.etat);
      } else {
        E.etat = "✗ L'envoi a échoué : voir le journal ci-dessous."; notifier("L'envoi a échoué : voir le journal.", true);
        activite("err", "L'envoi a échoué : voir le journal ci-dessous."); notifierSysteme("Envoi échoué", "L'envoi a échoué : voir le journal.");
      }
      sauverBrouillon(true); majEtat();
    }
    function arreter() {
      if (!E.encours) return;
      E.arret = true;
      if (Moteur.voieReseau() === "navigateur") Moteur.arreter(E.tache); else if (E.tache) Moteur.api("taches/" + E.tache + "/arreter", {});
      etatEnvoi.textContent = "Arrêt demandé : la commande en cours se termine…";
    }
    function compiler() {
      var id = extraireId(qid.value); if (E.compilation || !id) return;
      E.compilation = true; puce(puceCompil, "Compilation…", "neutre"); activite("actif", "Compilation en cours…"); majEtat();
      Doc.instantane().then(function (inst) {
        return Moteur.tache("compiler", Object.assign({ etat: inst.etat, images: inst.images, qid: id }, connexion()));
      }).then(function (t) {
        var comp = (t.resultat || {}).compilation;
        if (!comp) throw new Error(t.erreur || "Compilation impossible");
        Stats.signaler("compilation");
        afficherCompilation(comp);
        activite(comp.ok ? "ok" : "err", comp.ok ? "Compilation réussie." : comp.nb_erreurs + " erreur(s) de compilation à corriger.");
        notifierSysteme("Compilation terminée", comp.ok ? "Compilation réussie." : comp.nb_erreurs + " erreur(s) de compilation à corriger.");
      }).catch(function (e) {
        puce(puceCompil, "✗ Compilation impossible", "err"); E.puceCompil = ["✗ Compilation impossible", "err"];
        activite("err", e.message); notifier(e.message, true, 6000);
      }).then(function () { E.compilation = false; majEtat(); });
    }
    function afficherCompilation(comp) {
      var texte = comp.ok ? "✓ Compilation réussie" + (comp.nb_avertissements ? " — " + comp.nb_avertissements + " avertissement(s)" : "")
                          : "✗ " + comp.nb_erreurs + " erreur(s) de compilation — voir les problèmes";
      E.puceCompil = [texte, comp.ok ? "ok" : "err"]; puce(puceCompil, texte, comp.ok ? "ok" : "err");
      S.compilation = (comp.problemes || []).map(function (p) { return Object.assign({ compilation: true }, p); });
      panneau.remplir(); construireNavigation();
      if (S.compilation.length && !comp.ok) { $("#problemes").hidden = false; notifier(comp.resume + " Cliquez sur une erreur pour aller à la ligne.", true, 6000); }
      else if (comp.ok) notifier(comp.resume + " Le questionnaire est prêt à être testé.", false, 5000);
    }
    choisirMode(E.mode);
    P.actualiser();
    P.qid = function (v) { qid.value = v; };
    P.choisirMode = choisirMode;
  }

  // =================================================================== imports (import_pdf.py)
  function dialogueProgression(titre, etape) {
    var api2 = {};
    dialogue("Import", function (c, api) {
      api.dialogue._bloque = true;
      c.appendChild(etiquette("Lecture de « " + titre + " »…", "titre-carte"));
      var etat = etiquette(etape || "Connexion…", "aide"), barre = h("div", { class: "progression indeterminee" }, h("i"));
      c.appendChild(etat); c.appendChild(barre);
      api2.avancer = function (k, n, texte) { if (n) { barre.classList.remove("indeterminee"); barre.firstChild.style.width = Math.round(100 * k / n) + "%"; etat.textContent = (texte || "Lecture des éléments…") + " " + k + "/" + n; } };
      api2.fermer = function () { api.dialogue._bloque = false; api.fermer(); };
    }, 440);
    return api2;
  }
  function dialogueRapport(r) {
    if (!r) return Promise.resolve();
    return dialogue("Rapport d'import", function (c, api) {
      c.appendChild(etiquette(r.titre || "Questionnaire importé", "titre-page"));
      var comptes = Object.keys(r.comptes || {}).map(function (k) { var x = r.comptes[k]; return k.replace(/_/g, "-") + " : " + x[0] + (x[1] == null ? "" : (x[0] === x[1] ? " ✓" : " ✗ (" + x[1] + " annoncés)")); }).join("   ·   ");
      var controle = Object.keys(r.comptes || {}).some(function (k) { return r.comptes[k][1] != null; });
      c.appendChild(etiquette((controle ? (r.comptes_ok ? "✓ Tous les éléments annoncés par le PDF ont été retrouvés.   " : "✗ Des éléments manquent : voir « À revoir ».   ") : "Éléments importés : ") + comptes, "aide"));
      var liste = h("div", { class: "liste-choix", style: { maxHeight: "360px" } });
      [["À compléter avant l'envoi", "✎", r.a_completer], ["Hypothèses à vérifier", "?", r.hypotheses], ["À revoir", "⚠", r.a_revoir]].forEach(function (g) {
        if (!g[2] || !g[2].length) return;
        liste.appendChild(h("div", { class: "entete-liste", texte: g[0].toUpperCase() }));
        g[2].forEach(function (m) { liste.appendChild(h("div", { style: { whiteSpace: "normal" }, texte: g[1] + "   " + m })); });
      });
      if (!liste.children.length) liste.appendChild(h("div", { texte: "Rien à signaler." }));
      c.appendChild(liste);
      if (r.non_repris) c.appendChild(etiquette("Non repris : " + r.non_repris + ".", "aide-champ"));
      c.appendChild(boutonsBas(bouton("Copier le rapport", { rappel: function () { if (navigator.clipboard) navigator.clipboard.writeText(r.texte || ""); notifier("Rapport copié."); } }),
        [r.a_completer && r.a_completer.some(function (m) { return /macro/i.test(m); }) ? bouton("Compléter les macros", { rappel: function () { api.fermer(); afficher("macros"); } }) : null,
         bouton("Fermer", { principal: true, rappel: function () { api.fermer(); } })]));
    }, 760);
  }
  function exigerReseau() {
    if (Moteur.voieReseau()) return true;
    erreur("Connexion impossible", "Pour joindre le Designer ou Headquarters depuis le navigateur, installez l'extension excel2suso (Chrome, Edge).\nLe Designer et Headquarters n'acceptent pas les requêtes venues d'un autre site : l'extension les transmet pour l'application.");
    return false;
  }
  function chargerImport(t, nom, apres) {
    var r = t.resultat;
    return Doc.op("charger", { etat: r.etat, images: r.images, nom: nom, enregistre: false, modifie: true }).then(function () {
      nouveauDoc(); apresChargement("questions"); if (apres) apres(r); return dialogueRapport(r.rapport);
    });
  }
  function importerDesigner() {
    if (!exigerReseau()) return;
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      dialogue("Importer depuis le Designer", function (c, api) {
        c.appendChild(etiquette("Importer un questionnaire du Designer", "titre-carte"));
        c.appendChild(etiquette("Tout le paramétrage est lu (macros, cascades, listes complètes, étiquettes, traductions, règles critiques, tables, images) et converti en classeur.", "aide"));
        var url = h("input", { type: "url", value: R.get("designer", DESIGNER_URL) }), login = h("input", { type: "text", value: R.get("login", "") }),
            mdp = h("input", { type: "password", placeholder: "Jamais enregistré" }), lien = h("input", { type: "text", value: R.get("last_questionnaire", ""), placeholder: "Lien du questionnaire (…/q/details/…) ou identifiant" });
        if (ENVOI.mdp) mdp.value = ENVOI.mdp;
        var memoireI = caseMemoire("designer", url, login, mdp);
        var bChoisir = bouton("Choisir dans mes questionnaires…", { rappel: function () {
          choisirDansDesigner({ url: url.value.trim(), login: login.value.trim(), mdp: mdp.value }).then(function (q) { if (q) lien.value = q.id; });
        } });
        c.appendChild(h("div", { class: "formulaire-2col" }, h("label", { texte: "Adresse" }), url, h("label", { texte: "Identifiant" }), login, h("label", { texte: "Mot de passe" }), mdp, h("span"), memoireI.el,
          h("label", { texte: "Questionnaire" }), h("div", { class: "ligne-boutons", style: { flexWrap: "nowrap" } }, lien, bChoisir)));
        var message = etiquette("", "aide"); c.appendChild(message);
        c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }), bouton("Importer", { principal: true, rappel: function () {
          if (!(url.value.trim() && login.value.trim() && mdp.value)) return (message.textContent = "Renseignez l'adresse, l'identifiant et le mot de passe.");
          if (!extraireId(lien.value)) return (message.textContent = "Lien ou identifiant du questionnaire non reconnu.");
          api.fermer({ url: url.value.trim(), login: login.value.trim(), mdp: mdp.value, lien: lien.value.trim(), memoire: memoireI });
        } })]));
      }, 540).then(function (d) {
        if (!d) return;
        R.set("designer", d.url); R.set("login", d.login);
        var qid = extraireId(d.lien), prog = dialogueProgression("questionnaire du Designer", "Connexion…"), memoireI = d.memoire;
        delete d.memoire;
        Moteur.tache("import/designer", d, function (t) { if (t.max) prog.avancer(t.progres, t.max, "Lecture des éléments…"); })
          .then(function (t) {
            prog.fermer();
            if (t.ok !== false) memoireI.apresConnexion();
            Stats.signaler("import_designer");
            return chargerImport(t, "questionnaire.xlsx", function () { R.set("last_questionnaire", qid); ENVOI.mode = "remplacer"; });
          }).catch(function (e) { prog.fermer(); erreur("Import impossible", e.message); });
      });
    });
  }
  function importerHeadquarters() {
    if (!exigerReseau()) return;
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      dialogue("Récupérer depuis Headquarters", function (c, api) {
        c.appendChild(etiquette("Récupérer un questionnaire depuis Headquarters", "titre-carte"));
        c.appendChild(etiquette("Pour un questionnaire importé sur votre serveur Headquarters, même s'il n'est pas dans votre compte Designer. Avec un compte administrateur, tout est récupéré, traductions et images comprises ; un compte « utilisateur API » donne le questionnaire sans les traductions complètes ni les images. Si le questionnaire est aussi accessible dans votre Designer, les tables et images en pleine qualité en sont reprises automatiquement.", "aide"));
        var url = h("input", { type: "url", value: R.get("hq_url", ""), placeholder: "https://monserveur.mysurvey.solutions" }), espace = h("input", { type: "text", value: R.get("hq_espace", "primary") }),
            login = h("input", { type: "text", value: R.get("hq_login", "") }), mdp = h("input", { type: "password", placeholder: "Jamais enregistré" });
        var questionnaires = [], valider = null, memoireH = caseMemoire("hq", url, login, mdp);
        var choix = listeRecherche("Rechercher : titre, variable, version, identifiant…", function () { if (valider) valider(); });
        var message = etiquette("", "aide");
        var bLister = bouton("Afficher les questionnaires", { rappel: function () {
          if (!(url.value.trim() && login.value.trim() && mdp.value)) return (message.textContent = "Renseignez l'adresse du serveur, l'identifiant et le mot de passe.");
          bLister.disabled = true; message.textContent = "Connexion…";
          Moteur.reseau("hq/lister", { url: url.value.trim(), espace: espace.value.trim() || "primary", login: login.value.trim(), mdp: mdp.value }).then(function (r) {
            questionnaires = r.questionnaires || []; memoireH.apresConnexion();
            message.textContent = questionnaires.length ? "✓ " + questionnaires.length + " questionnaire(s) et version(s) dans l'espace « " + (espace.value.trim() || "primary") + " »." : "Aucun questionnaire dans cet espace.";
          }, function (e) { questionnaires = []; message.textContent = "✗ " + e.message; }).then(function () {
            bLister.disabled = false; choix.remplir(questionnaires, libelleHq);
            if (questionnaires.length) choix.champ.focus();
          });
        } });
        c.appendChild(h("div", { class: "formulaire-2col" }, h("label", { texte: "Adresse du serveur" }), url, h("label", { texte: "Espace de travail" }), espace,
          h("label", { texte: "Identifiant API" }), login, h("label", { texte: "Mot de passe" }), mdp, h("span"), memoireH.el, h("span"), h("div", {}, bLister)));
        c.appendChild(choix.el);
        c.appendChild(message);
        valider = function () {
          if (!(url.value.trim() && login.value.trim() && mdp.value)) return (message.textContent = "Renseignez l'adresse du serveur, l'identifiant et le mot de passe.");
          var q = choix.selection(); if (!q) return (message.textContent = "Affichez les questionnaires puis choisissez-en un.");
          api.fermer({ url: url.value.trim(), espace: espace.value.trim() || "primary", login: login.value.trim(), mdp: mdp.value, choix: q });
        };
        c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }), bouton("Récupérer", { principal: true, rappel: valider })]));
      }, 620).then(function (d) {
        if (!d) return;
        R.set("hq_url", d.url); R.set("hq_espace", d.espace); R.set("hq_login", d.login);
        var demande = { url: d.url, espace: d.espace, login: d.login, mdp: d.mdp, qid: d.choix.id, version: d.choix.version };
        if (ENVOI.mdp && R.get("login", "")) Object.assign(demande, { designer_url: R.get("designer", DESIGNER_URL), designer_login: R.get("login", ""), designer_mdp: ENVOI.mdp });
        var prog = dialogueProgression("questionnaire de Headquarters", "Connexion…");
        Moteur.tache("import/hq", demande, function (t) { if (t.max) prog.avancer(t.progres, t.max, "Lecture des éléments…"); })
          .then(function (t) {
            prog.fermer(); Stats.signaler("import_headquarters");
            return chargerImport(t, (d.choix.variable || "questionnaire") + "_v" + d.choix.version + ".xlsx", function (r) {
              ENVOI.mode = "nouveau"; ENVOI.titre = (r.rapport && r.rapport.titre_questionnaire) || d.choix.titre || ""; ENVOI.variable = (r.rapport && r.rapport.variable_questionnaire) || d.choix.variable || ""; ENVOI.variableAuto = false;
            });
          }).catch(function (e) { prog.fermer(); erreur("Import impossible", e.message); });
      });
    });
  }
  // =================================================================== KoboToolbox (kobo.py)
  var KOBO_SERVEURS = [["https://kf.kobotoolbox.org", "Serveur global (kf.kobotoolbox.org)"], ["https://eu.kobotoolbox.org", "Serveur européen (eu.kobotoolbox.org)"]];
  function libelleKobo(f) { return [f.titre, "modifié le " + (f.date || "?") + (f.deploye ? "" : " · non déployé")]; }
  function questionnaireValide() {
    return verifier().then(function () {
      if (S.rapport && S.rapport.ok) return true;
      erreur("Questionnaire à corriger", "Corrigez d'abord les problèmes signalés.");
      return false;
    });
  }
  function nomQuestionnaire() {
    var nom = (ENVOI.titre || (S.vue && S.vue.entete && S.vue.entete.nom) || "Questionnaire").replace(/\.xlsx$/i, "");
    return nom === "Nouveau questionnaire" ? T(nom) : nom;     // nom par défaut d'une page blanche : dans la langue de l'interface
  }
  /* Connexion à KoboToolbox et choix d'un formulaire. mode : "envoi" ou "import". -> {connexion, formulaire, titre, deployer, memoire} */
  function dialogueKobo(mode) {
    return dialogue(mode === "envoi" ? "Envoyer vers KoboToolbox" : "Récupérer depuis KoboToolbox", function (c, api) {
      c.appendChild(etiquette(mode === "envoi" ? "Envoyer vers KoboToolbox" : "Récupérer depuis KoboToolbox", "titre-carte"));
      c.appendChild(etiquette(mode === "envoi" ? "Le questionnaire est converti en XLSForm (le format de KoboToolbox et d'ODK), envoyé avec ses tables et images, puis déployé. Ce qui n'a pas d'équivalent est listé à la fin."
        : "Le formulaire est téléchargé en XLSForm avec ses fichiers joints, puis converti en questionnaire Survey Solutions. Le rapport d'import liste ce qui reste à compléter.", "aide"));
      var liste = h("datalist", { id: "kobo-serveurs" }, KOBO_SERVEURS.map(function (s) { return h("option", { value: s[0], label: s[1] }); }));
      var url = h("input", { type: "url", list: "kobo-serveurs", value: R.get("kobo_url", KOBO_SERVEURS[0][0]), "aria-label": "Serveur KoboToolbox" });
      var jeton = h("input", { type: "password", placeholder: "Paramètres du compte → Sécurité → Clé d’API (ou laissez vide)", autocomplete: "off", "aria-label": "Clé d'API KoboToolbox" });
      var login = h("input", { type: "text", value: R.get("kobo_login", ""), autocomplete: "username", "aria-label": "Identifiant KoboToolbox" });
      var mdp = h("input", { type: "password", autocomplete: "current-password", "aria-label": "Mot de passe KoboToolbox" });
      var memoire = caseMemoire("kobo", url, login, mdp);
      var formulaires = [], valider = null, message = etiquette("", "aide");
      var choix = listeRecherche("Rechercher un formulaire (titre, identifiant, date)…", function () { if (valider) valider(); }, "formulaire");
      function connexion() { return { url: url.value.trim() || KOBO_SERVEURS[0][0], jeton: jeton.value.trim(), login: login.value.trim(), mdp: mdp.value }; }
      function complet() { var k = connexion(); return k.jeton || (k.login && k.mdp); }
      var nouveau = h("input", { type: "radio", name: "kobo-mode", checked: true }), remplacer = h("input", { type: "radio", name: "kobo-mode" });
      var titre = h("input", { type: "text", value: nomQuestionnaire(), "aria-label": "Titre du formulaire" });
      var deployer = h("input", { type: "checkbox", checked: true });
      var bLister = bouton("Afficher mes formulaires", { rappel: function () {
        if (!complet()) return (message.textContent = "Indiquez la clé d'API, ou l'identifiant et le mot de passe.");
        bLister.disabled = true; message.textContent = "Connexion…";
        Moteur.reseau("kobo/lister", connexion()).then(function (r) {
          formulaires = r.formulaires || []; memoire.apresConnexion();
          message.textContent = formulaires.length ? "✓ " + formulaires.length + " formulaire(s)." : "Aucun formulaire.";
        }, function (e) { formulaires = []; message.textContent = "✗ " + e.message; }).then(function () {
          bLister.disabled = false; choix.remplir(formulaires, libelleKobo);
          if (formulaires.length) choix.champ.focus();
        });
      } });
      c.appendChild(liste);
      c.appendChild(h("div", { class: "formulaire-2col" }, h("label", { texte: "Serveur" }), url, h("label", { texte: "Clé d'API" }), jeton,
        h("label", { texte: "ou identifiant" }), login, h("label", { texte: "et mot de passe" }), mdp, h("span"), memoire.el, h("span"), h("div", {}, bLister)));
      if (mode === "envoi") {
        c.appendChild(h("div", { class: "ligne-boutons" }, h("label", { class: "case" }, nouveau, "Nouveau formulaire"), h("label", { class: "case" }, remplacer, "Remplacer le formulaire choisi ci-dessous")));
        c.appendChild(h("div", { class: "formulaire-2col" }, h("label", { texte: "Titre du formulaire" }), titre));
        c.appendChild(h("label", { class: "case" }, deployer, "Déployer le formulaire (prêt pour la collecte)"));
        choix.el.addEventListener("click", function () { if (choix.selection()) remplacer.checked = true; });
      }
      c.appendChild(choix.el); c.appendChild(message);
      valider = function () {
        if (!complet()) return (message.textContent = "Indiquez la clé d'API, ou l'identifiant et le mot de passe.");
        var f = choix.selection();
        if (mode === "import" && !f) return (message.textContent = "Affichez vos formulaires puis choisissez-en un.");
        if (mode === "envoi" && remplacer.checked && !f) return (message.textContent = "Choisissez le formulaire à remplacer, ou cochez « Nouveau formulaire ».");
        if (mode === "envoi" && nouveau.checked && !titre.value.trim()) return (message.textContent = "Indiquez le titre du nouveau formulaire.");
        api.fermer({ connexion: connexion(), formulaire: mode === "import" || remplacer.checked ? f : null, titre: titre.value.trim(), deployer: deployer.checked, memoire: memoire });
      };
      c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }), bouton(mode === "envoi" ? "Envoyer" : "Récupérer", { principal: true, rappel: valider })]));
    }, 640).then(function (d) { if (d) { R.set("kobo_url", d.connexion.url); R.set("kobo_login", d.connexion.login); } return d; });
  }
  function dialogueRemarques(titre, remarques, lien) {
    return dialogue(titre, function (c, api) {
      c.appendChild(etiquette(titre, "titre-carte"));
      c.appendChild(etiquette(remarques.length ? "À vérifier : ce qui n'a pas d'équivalent exact dans XLSForm." : "Tout a été converti.", "aide"));
      var l = h("div", { class: "liste-choix", style: { maxHeight: "340px" } });
      remarques.forEach(function (m) { l.appendChild(h("div", { style: { whiteSpace: "normal" }, texte: "•   " + m })); });
      if (remarques.length) c.appendChild(l);
      c.appendChild(boutonsBas(null, [lien ? bouton("↗  Ouvrir dans KoboToolbox", { rappel: function () { open(lien, "_blank", "noopener"); } }) : null,
        bouton("Fermer", { principal: true, rappel: function () { api.fermer(); } })]));
    }, 640);
  }
  function exporterXlsform() {
    questionnaireValide().then(function (ok) {
      if (!ok) return;
      Doc.op("exporter_xlsform", { titre: nomQuestionnaire(), variable: ENVOI.variable || "" }).then(function (r) {
        if (r.erreur) return erreur("Export impossible", r.erreur);
        telecharger(r.nom, r.fichier, /\.zip$/.test(r.nom) ? "application/zip" : XLSX); Stats.signaler("export_xlsform");
        notifier(/\.zip$/.test(r.nom) ? "XLSForm téléchargé avec ses fichiers à joindre (zip)." : "XLSForm téléchargé.");
        return dialogueRemarques("Export en XLSForm", r.remarques || []);
      }).catch(function (e) { erreur("Export impossible", e.message); });
    });
  }
  function envoyerKobo(choisi) {
    if (!exigerReseau()) return;
    questionnaireValide().then(function (ok) {
      if (!ok) return;
      (choisi ? Promise.resolve(choisi) : dialogueKobo("envoi")).then(function (d) {
        if (!d) return;
        var prog = dialogueProgression("KoboToolbox", "Conversion en XLSForm, envoi et déploiement…");
        Doc.instantane().then(function (inst) {
          return Moteur.tache("kobo/envoi", Object.assign({ etat: inst.etat, images: inst.images, uid: d.formulaire ? d.formulaire.id : "", titre: d.titre,
            variable: ENVOI.variable || "", deployer: d.deployer, forcer: !!d.forcer }, d.connexion));
        }).then(function (t) {
          prog.fermer();
          var r = t.resultat || {};
          if (t.erreur && !r.uid && !r.homonymes) throw new Error(t.erreur);
          if (r.homonymes && r.homonymes.length) {
            var hm = r.homonymes[0];
            return dialogue("Formulaire déjà présent", function (c, api) {
              c.appendChild(h("div", { class: "titre-carte", texte: "Votre compte KoboToolbox a déjà un formulaire « " + hm.titre + " »." }));
              c.appendChild(etiquette("Le remplacer évite d'avoir deux copies ; s'il est déployé, il est redéployé dans sa nouvelle version.", "aide"));
              c.appendChild(boutonsBas(null, [bouton("Annuler", { rappel: function () { api.fermer(null); } }),
                bouton("Créer un second formulaire", { rappel: function () { api.fermer("creer"); } }),
                bouton("Remplacer ce formulaire", { principal: true, rappel: function () { api.fermer("maj"); } })]));
            }, 520).then(function (rep) {
              if (rep === "maj") envoyerKobo(Object.assign({}, d, { formulaire: hm }));
              else if (rep === "creer") envoyerKobo(Object.assign({}, d, { forcer: true }));
            });
          }
          d.memoire.apresConnexion(); Stats.signaler("envoi_kobo");
          notifier("Formulaire envoyé à KoboToolbox" + (d.deployer ? " et déployé" : "") + ".");
          return dialogueRemarques("Envoyé vers KoboToolbox", r.remarques || [], r.lien);
        }).catch(function (e) { prog.fermer(); erreur("Envoi impossible", e.message); });
      });
    });
  }
  function importerKobo() {
    if (!exigerReseau()) return;
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      dialogueKobo("import").then(function (d) {
        if (!d) return;
        var prog = dialogueProgression("formulaire KoboToolbox", "Téléchargement…");
        Moteur.tache("kobo/import", Object.assign({ uid: d.formulaire.id }, d.connexion))
          .then(function (t) {
            prog.fermer();
            if (!t.resultat) throw new Error(t.erreur || "Récupération impossible");
            d.memoire.apresConnexion(); Stats.signaler("import_kobo");
            return chargerImport(t, (d.formulaire.titre || "formulaire").replace(/[\\/:*?"<>|]+/g, " ").trim().slice(0, 60) + ".xlsx", function (r) {
              ENVOI.mode = "nouveau"; ENVOI.titre = (r.rapport && r.rapport.titre_questionnaire) || d.formulaire.titre || ""; ENVOI.variable = (r.rapport && r.rapport.variable_questionnaire) || ""; ENVOI.variableAuto = !ENVOI.variable;
            });
          }).catch(function (e) { prog.fermer(); erreur("Récupération impossible", e.message); });
      });
    });
  }

  function importerPdf(fichier) {
    var srv = Moteur.etat.serveur;
    if (Moteur.etat.local !== "pret" && !(srv && srv.pdf)) return erreur("Import impossible", "Le moteur de l'application n'est pas encore prêt : réessayez dans un instant.");
    peutAbandonner().then(function (ok) {
      if (!ok) return;
      (fichier ? Promise.resolve([fichier]) : choisirFichiers(".pdf", false)).then(function (fs) {
        var f = fs[0]; if (!f) return;
        var prog = dialogueProgression(f.name, "Ouverture du PDF");
        f.arrayBuffer().then(function (b) { return Moteur.tache("import/pdf", { fichier: b64(b) }, function (t) { if (t.max) prog.avancer(t.progres, t.max, "Lecture des pages…"); }); })
          .then(function (t) { prog.fermer(); Stats.signaler("import_pdf"); notifier("PDF importé : enregistrez le classeur (Ctrl+S) puis complétez les points signalés.", false, 5000); return chargerImport(t, f.name.replace(/\.pdf$/i, ".xlsx")); })
          .catch(function (e) { prog.fermer(); erreur("Import impossible", e.message); });
      });
    });
  }

  // =================================================================== activité, notifications, divers (demarrage.py)
  function activite(etat, texte) {
    var a = $("#activite"); a.hidden = false; a.className = "activite " + etat; a.title = texte || "";
  }
  function notifierSysteme(titre, message) {
    if (document.visibilityState === "visible" || !("Notification" in window)) return;
    if (Notification.permission === "granted") { var n = new Notification(titre, { body: message, icon: "icone-192.png" }); n.onclick = function () { focus(); afficher("envoi"); }; }
  }
  function basculerTheme() { appliquerTheme(R.get("theme", "clair") === "sombre" ? "clair" : "sombre"); }
  function appliquerTheme(nom) {
    R.set("theme", nom);
    document.documentElement.classList.toggle("sombre", nom === "sombre");
    $("#b-theme").textContent = nom === "sombre" ? "☀   Thème clair" : "☾   Thème sombre";
    if (S.page === "questions" && S.pages.questions) S.pages.questions.rafraichir();
  }
  function aideRaccourcis() {
    dialogue("Raccourcis clavier", function (c, api) {
      c.appendChild(etiquette("Raccourcis clavier", "titre-carte"));
      c.appendChild(h("div", { style: { whiteSpace: "pre-wrap" }, texte:
        "Ctrl+O  ouvrir    ·    Ctrl+S  enregistrer    ·    Ctrl+Shift+S  enregistrer sous\n" +
        "Ctrl+Z / Ctrl+Y  annuler / rétablir\n" +
        "Ctrl+1 … Ctrl+9  changer de page    ·    Ctrl+E  envoyer\n" +
        "F8  problème suivant\n\n" +
        "Page Questions :\n" +
        "Ctrl+N  ajouter    ·    Ctrl+D  dupliquer    ·    Suppr  supprimer\n" +
        "Alt+↑ / Alt+↓  déplacer    ·    Ctrl+F  rechercher    ·    glisser-déposer pour réordonner\n\n" +
        "Saisie des expressions et des textes :\n" +
        "Ctrl+Espace  noms existants    ·    ↑ / ↓  choisir    ·    Entrée ou Tab  insérer    ·    Échap  fermer\n\n" +
        "Tableaux :\n" +
        "Ctrl+V  coller depuis Excel    ·    Ctrl+C  copier    ·    Suppr  effacer    ·    Ctrl+Entrée  nouvelle ligne" }));
      c.appendChild(boutonsBas(null, bouton("OK", { principal: true, rappel: function () { api.fermer(); } })));
    }, 620);
  }
  function aPropos() {
    dialogue("À propos d'excel2suso", function (c, api) {
      c.appendChild(h("div", { style: { display: "flex", gap: "16px", alignItems: "center" } }, h("img", { src: "icone-192.png", alt: "", width: 64, height: 64, style: { borderRadius: "14px" } }),
        h("div", {}, etiquette("excel2suso", "grand-titre"), etiquette("Version " + (S.schema.version || ""), "aide"))));
      c.appendChild(etiquette("Rédigez vos questionnaires Survey Solutions dans Excel ou dans excel2suso, vérifiez-les, puis envoyez-les au Designer. Vos identifiants ne servent qu'à vous connecter au serveur indiqué ; votre mot de passe n'est gardé, chiffré dans ce navigateur, que si vous cochez la case (2 jours au plus sans utilisation)." + (Stats.configure() ? " Statistiques anonymes d'utilisation : " + (Stats.choix() === false ? "refusées." : "envoyées (nom des fonctions utilisées seulement), refus possible dans le menu ⋯.") : " Aucune autre donnée n'est envoyée."), "aide"));
      c.appendChild(h("div", {}, h("a", { href: "https://pinger1234.github.io/excel2suso/", target: "_blank", rel: "noopener", texte: "Site et documentation" })));
      c.appendChild(etiquette("Moteur : " + (Moteur.etat.local === "pret" ? "dans le navigateur, hors ligne" : "serveur excel2suso-web") +
        "   ·   Liaison au Designer : " + ({ serveur: "serveur excel2suso-web", navigateur: "extension excel2suso " + Moteur.etat.extension }[Moteur.voieReseau()] || "extension à installer"), "aide-champ"));
      c.appendChild(boutonsBas(null, bouton("Fermer", { principal: true, rappel: function () { api.fermer(); } })));
    }, 520);
  }
  var VISITE = [
    ["1", "Rédigez", "Une ligne par question, ici ou dans Excel : sections, rosters, conditions, validations, catégories, traductions… Le formulaire ne montre que les champs utiles au type choisi."],
    ["2", "Vérifiez", "Chaque modification est vérifiée en direct. Les problèmes s'affichent en bas de la fenêtre, avec la ligne à corriger et souvent une suggestion. F8 passe au problème suivant."],
    ["3", "Envoyez", "Un clic sur « Envoyer » crée ou met à jour le questionnaire dans votre compte Designer, puis le compile : les erreurs du Designer reviennent sur vos lignes."]
  ];
  function visite() {
    var pas = 0;
    dialogue("Bienvenue dans excel2suso", function (c, api) {
      c.appendChild(etiquette("Bienvenue dans excel2suso", "grand-titre"));
      var zone = h("div", { style: { minHeight: "150px" } }), points = h("div", { class: "points" });
      var bPrec = bouton("← Précédent", { rappel: function () { aller(-1); } }), bSuiv = bouton("Suivant →", { principal: true, rappel: function () { aller(1); } });
      var bVierge = bouton("Questionnaire vierge", { rappel: function () { api.fermer("vierge"); } }), bEx = bouton("Partir de l'exemple", { principal: true, rappel: function () { api.fermer("exemple"); } });
      c.appendChild(zone); c.appendChild(points);
      c.appendChild(boutonsBas(bPrec, [bSuiv, bVierge, bEx]));
      function aller(d) {
        pas = Math.max(0, Math.min(VISITE.length - 1, pas + d));
        var v = VISITE[pas]; zone.innerHTML = "";
        zone.appendChild(h("div", { class: "titre-etape" }, h("span", { class: "etape-num", texte: v[0] }), etiquette(v[1], "titre-carte")));
        zone.appendChild(h("p", { class: "aide", style: { fontSize: "14.5px" }, texte: v[2] }));
        points.textContent = VISITE.map(function (_, i) { return i === pas ? "●" : "○"; }).join("   ");
        bPrec.disabled = pas === 0; bSuiv.hidden = pas === VISITE.length - 1; bVierge.hidden = bEx.hidden = pas !== VISITE.length - 1;
      }
      aller(0);
    }, 560).then(function (choix) { R.set("visite_vue", true); if (choix === "exemple") exemple(); });
  }

  // =================================================================== menu ⋯ et raccourcis
  function menuFichier() {
    return [
      { texte: "Nouveau questionnaire", raccourci: "Ctrl+Shift+N", action: nouveau },
      { texte: "Ouvrir…", raccourci: "Ctrl+O", action: function () { ouvrir(); } },
      { texte: "Fichiers récents", sous: [] , _recents: true },
      "-",
      { texte: "Enregistrer", raccourci: "Ctrl+S", action: enregistrer },
      { texte: "Enregistrer sous…", raccourci: "Ctrl+Shift+S", action: enregistrerSous },
      { texte: "Enregistrer le projet complet (.zip)…", action: enregistrerProjet, info: "Le classeur et ses images, à rouvrir tel quel" },
      "-",
      { texte: "Importer depuis le Designer…", action: importerDesigner },
      { texte: "Récupérer depuis Headquarters…", action: importerHeadquarters },
      { texte: "Importer un PDF du Designer…", action: function () { importerPdf(); } },
      { texte: "Convertir un formulaire ODK / KoboToolbox…", action: function () { convertirOdk(); } },
      { texte: "Récupérer depuis KoboToolbox…", action: function () { importerKobo(); } },
      { texte: "Exporter en XLSForm (KoboToolbox, ODK)…", action: function () { exporterXlsform(); } },
      { texte: "Envoyer vers KoboToolbox…", action: function () { envoyerKobo(); } },
      { texte: "Partir de l'exemple", action: exemple },
      { texte: "Télécharger le modèle Excel…", action: telechargerModele },
      "-",
      { texte: "Thème clair / sombre", action: basculerTheme },
      { texte: "Raccourcis clavier", action: aideRaccourcis },
      { texte: "Gestionnaire de langues…", action: function () { afficher("traductions"); S.pages.traductions.gestionnaire(); } },
      { texte: "Visite guidée", action: visite },
      { texte: "Langue de l'interface / Interface language", sous: [
        { texte: (Langue.code() === "fr" ? "✓ " : "   ") + "Français", action: function () { Langue.changer("fr"); } },
        { texte: (Langue.code() === "en" ? "✓ " : "   ") + "English", action: function () { Langue.changer("en"); } }] },
      Stats.configure() ? { texte: (Stats.choix() === false ? "☐" : "☑") + "  Statistiques anonymes d'utilisation", info: Stats.AVIS, action: function () {
        var actif = Stats.choix() === false; Stats.definir(actif);
        notifier(actif ? "Statistiques anonymes envoyées. Merci !" : "Statistiques anonymes : plus rien n'est envoyé.");
      } } : null,
      { texte: "À propos d'excel2suso", action: aPropos }
    ];
  }
  $("#b-plus").addEventListener("click", function (e) {
    e.stopPropagation();
    var b = this;
    Recents.liste().then(function (l) {
      var items = menuFichier();
      items[2].sous = l.length ? l.slice(0, 8).map(function (x) { return { texte: x.nom + "   (" + dateRelative(x.date) + ")", action: function () { reprendre(x.id); } }; }) : [{ texte: "(aucun)", desactive: true }];
      ouvrirMenu(items, 0, 0, b);
    });
  });
  $("#b-menu-nav").onclick = function () { var o = document.body.classList.toggle("nav-ouverte"); this.setAttribute("aria-expanded", o ? "true" : "false"); };
  $("#voile-nav").onclick = fermerNav;
  $("#b-annuler").onclick = annuler; $("#b-retablir").onclick = retablir;
  $("#b-enregistrer").onclick = function () { enregistrer(); };
  $("#b-apercu").onclick = function () { apercu(); };
  $("#b-envoyer").onclick = function () { afficher("envoi"); };
  $("#b-theme").onclick = basculerTheme;
  $("#puce").onclick = montrerProblemes;
  $("#activite").onclick = function () { afficher("envoi"); };
  $("#fermer-problemes").onclick = function () { $("#problemes").hidden = true; };
  function annuler() {
    Doc.op("annuler").then(function (ok) { if (ok) apresAnnulation("Modification annulée."); });
  }
  function retablir() {
    Doc.op("retablir").then(function (ok) { if (ok) apresAnnulation("Modification rétablie."); });
  }
  function apresAnnulation(message) {
    var p = S.pages[S.page]; if (p && p.rafraichir) p.rafraichir();
    documentModifie(); verifier(); notifier(message, false, 1500);
  }
  document.addEventListener("keydown", function (e) {
    if (document.querySelector("dialog[open]")) return;
    var ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase(), champ = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    if (S.page === "questions" && S.pages.questions && S.pages.questions.raccourci(e)) return;
    if (ctrl && e.shiftKey && k === "s") { e.preventDefault(); enregistrerSous(); }
    else if (ctrl && k === "s") { e.preventDefault(); enregistrer(); }
    else if (ctrl && k === "o") { e.preventDefault(); ouvrir(); }
    else if (ctrl && e.shiftKey && k === "n") { e.preventDefault(); nouveau(); }
    else if (ctrl && k === "e") { e.preventDefault(); afficher("envoi"); }
    else if (ctrl && !e.shiftKey && k === "z" && !champ) { e.preventDefault(); annuler(); }
    else if (ctrl && (k === "y" || (e.shiftKey && k === "z")) && !champ) { e.preventDefault(); retablir(); }
    else if (e.key === "F8") { e.preventDefault(); panneau.suivant(); }
    else if (e.key === "F1") { e.preventDefault(); aideRaccourcis(); }
    else if (ctrl && /^[1-9]$/.test(e.key)) {
      var pages = NAVIGATION.filter(function (n) { return n[0]; }).map(function (n) { return n[0]; });
      if (pages[+e.key - 1]) { e.preventDefault(); afficher(pages[+e.key - 1]); }
    }
  });
  // glisser un fichier sur la fenêtre
  document.addEventListener("dragover", function (e) { if (e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types, "Files") >= 0) e.preventDefault(); });
  document.addEventListener("drop", function (e) {
    var f = e.dataTransfer && e.dataTransfer.files[0]; if (!f) return;
    e.preventDefault();
    if (/\.pdf$/i.test(f.name)) importerPdf(f); else if (/\.(xlsx|zip)$/i.test(f.name)) ouvrir(f);
  });
  window.addEventListener("beforeunload", function (e) { sauverBrouillon(true); if (ENVOI.encours) { e.preventDefault(); e.returnValue = ""; } });
  function majReseau() { $("#reseau").hidden = navigator.onLine !== false; }
  addEventListener("online", function () { majReseau(); Moteur.sonderServeur(); }); addEventListener("offline", majReseau);
  var installation = null;
  addEventListener("beforeinstallprompt", function (e) { e.preventDefault(); installation = e; $("#b-installer").hidden = false; });
  $("#b-installer").onclick = function () { if (installation) { installation.prompt(); installation = null; $("#b-installer").hidden = true; } };
  if ("Notification" in window && Notification.permission === "default") document.addEventListener("click", function demander() { Notification.requestPermission(); }, { once: true });
  Moteur.ecouter(function () { if (S.page === "envoi" && S.pages.envoi) S.pages.envoi.majEtat(); });
  Moteur.etat.surAutorisation = function (origine) { notifier("Autorisez l'accès à " + origine + " dans la fenêtre de l'extension excel2suso.", false, 8000); };

  // =================================================================== démarrage (EcranDemarrage)
  function etape(texte, pourcent) { $("#dem-etape").textContent = texte; $("#dem-jauge").style.width = pourcent + "%"; }
  appliquerTheme(R.get("theme", "clair"));
  majReseau();
  if ("serviceWorker" in navigator && location.protocol !== "file:") navigator.serviceWorker.register("sw.js").catch(function () {});
  Moteur.ecouter(function (e) { if (e.local === "chargement" && $("#demarrage") && !$("#demarrage").classList.contains("fini")) etape(e.localTexte || "Préparation…", Math.max(5, e.localPourcent || 5)); });
  Moteur.demarrerLocal();
  etape("Préparation du moteur…", 5);
  Langue.pret().then(function () { return Moteur.sonderServeur(); }).then(function () { return Moteur.pret(); }).then(function () {
    etape("Chargement de l'interface…", 92);
    return Moteur.appeler("schema", {});
  }).then(function (schema) {
    S.schema = schema;
    $("#dem-version").textContent = "Version " + schema.version;
    return Recents.lire(R.get("dernier", ""));
  }).then(function (b) {
    var suite;
    if (b && new URLSearchParams(location.search).get("brouillon") !== "non") {
      suite = Doc.op("charger", { etat: b.etat, images: b.images, nom: b.nom, enregistre: b.enregistre, modifie: b.modifie }).then(function () { S.docId = b.id; return "questions"; });
    } else suite = Doc.op("nouveau").then(function () { nouveauDoc(); return "accueil"; });
    return suite.then(function (page) {
      $("#fenetre").hidden = false;
      verifier(); afficher(page);
      etape("Prêt", 100);
      setTimeout(function () { $("#demarrage").classList.add("fini"); setTimeout(function () { $("#demarrage").remove(); }, 400); }, 250);
      if (!R.get("visite_vue", false) && !b) setTimeout(visite, 700);
      setTimeout(Stats.avis, 1500);
    });
  }).catch(function (e) {
    etape("Démarrage impossible : " + e.message, 100);
  });
  window.excel2suso = { S: S, afficher: afficher, verifier: verifier, Doc: Doc, ENVOI: ENVOI, Stats: Stats, Langue: Langue };
})();
