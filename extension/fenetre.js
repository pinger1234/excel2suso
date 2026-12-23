"use strict";
var api = typeof browser !== "undefined" ? browser : chrome;
var t = window.excel2susoT;
var manifeste = api.runtime.getManifest();          // adresses fixes (applications locales, site) : non retirables
var FIXES = (manifeste.host_permissions || []).concat.apply([], (manifeste.content_scripts || []).map(function (c) { return c.matches; }));
function fixe(o) {
  return FIXES.some(function (m) { return m === o || o.indexOf(m.replace(/\*$/, "").replace(/\/$/, "")) === 0 || m.indexOf(o.replace(/\*$/, "")) === 0; });
}

function liste(ul, elements, vide, retirer, info) {
  ul.textContent = "";
  if (!elements.length) { var v = document.createElement("li"); v.textContent = t(vide); ul.appendChild(v); return; }
  elements.forEach(function (o) {
    var li = document.createElement("li"), b = document.createElement("button");
    li.textContent = o.replace("/*", "") + " ";
    b.type = "button"; b.textContent = t("retirer"); b.title = t(info);
    b.setAttribute("aria-label", t("retirer") + " " + o.replace("/*", ""));
    b.onclick = function () { retirer(o); };
    li.appendChild(b); ul.appendChild(li);
  });
}
function afficherServeurs() {
  api.permissions.getAll().then(function (p) {
    var serveurs = (p.origins || []).filter(function (o) { return !fixe(o); });
    liste(document.getElementById("liste"), serveurs, "aucun", function (o) {
      api.permissions.remove({ origins: [o] }).then(afficherServeurs);
    }, "retirerServeurInfo");
  });
}
function afficherApplis(applis) {
  liste(document.getElementById("applis"), applis, "aucune", function (o) {
    api.runtime.sendMessage({ type: "applis", retirer: o }).then(afficherApplis);
  }, "retirerAppliInfo");
}
afficherServeurs();
afficherApplis([]);
api.runtime.sendMessage({ type: "applis" }).then(function (a) { if (Array.isArray(a)) afficherApplis(a); });
