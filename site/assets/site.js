/* excel2suso — comportements du site (menu, recherche, sommaire, copie du code). Sans dépendance. */
(function () {
  "use strict";
  var racine = document.documentElement.getAttribute("data-racine") || "";
  var en = document.documentElement.lang === "en";
  var T = en ? { copier: "Copy", copie: "Copied ✓", aucun: "No results for “", fin: "”" }
             : { copier: "Copier", copie: "Copié ✓", aucun: "Aucun résultat pour « ", fin: " »" };

  // menu principal sur petit écran
  var entete = document.querySelector(".entete");
  var menu = document.querySelector(".menu-mobile");
  if (menu && entete) {
    menu.addEventListener("click", function () {
      var ouvert = entete.classList.toggle("ouvert");
      menu.setAttribute("aria-expanded", ouvert ? "true" : "false");
    });
  }

  // barre de la documentation sur petit écran
  var barre = document.querySelector(".barre-doc");
  var bouton = document.querySelector(".bouton-barre");
  if (barre && bouton) {
    bouton.addEventListener("click", function () {
      var ouverte = barre.classList.toggle("ouverte");
      bouton.setAttribute("aria-expanded", ouverte ? "true" : "false");
    });
    var actif = barre.querySelector("a.actif");
    if (actif) { actif.scrollIntoView({ block: "center" }); window.scrollTo(0, 0); }
  }

  // bouton « Copier » sur les blocs de code
  document.querySelectorAll(".doc pre").forEach(function (pre) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "copier"; b.textContent = T.copier;
    b.addEventListener("click", function () {
      var texte = pre.querySelector("code") ? pre.querySelector("code").innerText : pre.innerText;
      navigator.clipboard.writeText(texte.replace(/\n$/, "")).then(function () {
        b.textContent = T.copie; setTimeout(function () { b.textContent = T.copier; }, 1600);
      });
    });
    pre.appendChild(b);
  });

  // sommaire : met en évidence le titre visible
  var liens = Array.prototype.slice.call(document.querySelectorAll(".sommaire a"));
  if (liens.length && "IntersectionObserver" in window) {
    var cibles = liens.map(function (a) { return document.getElementById(decodeURIComponent(a.hash.slice(1))); }).filter(Boolean);
    var obs = new IntersectionObserver(function (entrees) {
      entrees.forEach(function (e) {
        if (e.isIntersecting) {
          liens.forEach(function (a) { a.classList.toggle("actif", a.hash === "#" + e.target.id); });
        }
      });
    }, { rootMargin: "-80px 0px -70% 0px" });
    cibles.forEach(function (c) { obs.observe(c); });
  }

  // recherche dans la documentation
  var champ = document.getElementById("recherche");
  var liste = document.getElementById("resultats");
  if (!champ || !liste) return;
  var index = null, choix = -1;
  function charger(fn) {
    if (index) return fn();
    fetch(racine + (en ? "en/docs/" : "docs/") + "recherche.json").then(function (r) { return r.json(); }).then(function (d) { index = d; fn(); })
      .catch(function () { index = []; fn(); });
  }
  function norm(t) { return (t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
  function echapper(t) { return t.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function chercher() {
    var q = norm(champ.value.trim());
    if (!q) { liste.classList.remove("ouvert"); return; }
    var mots = q.split(/\s+/);
    var trouves = index.map(function (e) {
      var titre = norm(e.titre + " " + e.page), corps = norm(e.texte), score = 0;
      for (var i = 0; i < mots.length; i++) {
        if (titre.indexOf(mots[i]) >= 0) score += 5; else if (corps.indexOf(mots[i]) >= 0) score += 1; else return null;
      }
      return { e: e, score: score };
    }).filter(Boolean).sort(function (a, b) { return b.score - a.score; }).slice(0, 12);
    choix = -1;
    liste.innerHTML = trouves.length ? trouves.map(function (t) {
      return '<a href="' + racine + t.e.url + '">' + echapper(t.e.titre) + "<small>" + echapper(t.e.page) + "</small></a>";
    }).join("") : '<div class="vide">' + T.aucun + echapper(champ.value) + T.fin + "</div>";
    liste.classList.add("ouvert");
  }
  champ.addEventListener("input", function () { charger(chercher); });
  champ.addEventListener("focus", function () { charger(function () {}); });
  champ.addEventListener("keydown", function (ev) {
    var items = liste.querySelectorAll("a");
    if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      ev.preventDefault();
      choix = Math.max(0, Math.min(items.length - 1, choix + (ev.key === "ArrowDown" ? 1 : -1)));
      items.forEach(function (a, i) { a.classList.toggle("choisi", i === choix); });
    } else if (ev.key === "Enter" && items.length) {
      window.location.href = items[Math.max(0, choix)].href;
    } else if (ev.key === "Escape") { champ.value = ""; liste.classList.remove("ouvert"); champ.blur(); }
  });
  document.addEventListener("click", function (ev) { if (!liste.contains(ev.target) && ev.target !== champ) liste.classList.remove("ouvert"); });
  document.addEventListener("keydown", function (ev) {
    if ((ev.key === "k" && (ev.ctrlKey || ev.metaKey)) || (ev.key === "/" && document.activeElement.tagName !== "INPUT")) {
      ev.preventDefault();
      if (barre && window.innerWidth <= 860) barre.classList.add("ouverte");
      champ.focus();
    }
  });

  // téléchargements comptés de façon anonyme (sans cookie ni identifiant), si un compteur est configuré
  var compteur = document.documentElement.getAttribute("data-statistiques");
  if (compteur && /^https:\/\//.test(compteur) && navigator.doNotTrack !== "1") {
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest && ev.target.closest("a[href]");
      if (!a) return;
      var lien = a.getAttribute("href");
      var nom = /\/releases/.test(lien) ? "versions" : (lien.match(/([^\/?#]+\.(?:zip|whl))(?:$|[?#])/) || [])[1];
      if (!nom) return;
      var u = compteur + "/count?p=" + encodeURIComponent("/site/telechargement/" + nom) + "&t=" +
        encodeURIComponent("Téléchargement") + "&e=true&rnd=" + Math.random().toString(36).slice(2);
      try { if (!(navigator.sendBeacon && navigator.sendBeacon(u))) fetch(u, { mode: "no-cors", keepalive: true, credentials: "omit" }); } catch (e) { /* rien */ }
    });
  }
})();
