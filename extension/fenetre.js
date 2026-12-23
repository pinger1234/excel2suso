"use strict";
var api = typeof browser !== "undefined" ? browser : chrome;
api.permissions.getAll().then(function (p) {
  var ul = document.getElementById("liste");
  (p.origins || []).forEach(function (o) { var li = document.createElement("li"); li.textContent = o.replace("/*", ""); ul.appendChild(li); });
});

function afficherApplis(liste) {
  var ul = document.getElementById("applis");
  ul.textContent = "";
  if (!liste.length) { var v = document.createElement("li"); v.textContent = "aucune"; ul.appendChild(v); return; }
  liste.forEach(function (o) {
    var li = document.createElement("li"), b = document.createElement("button");
    li.textContent = o + " ";
    b.textContent = "Retirer"; b.title = "Cette application devra être approuvée à nouveau";
    b.onclick = function () { api.runtime.sendMessage({ type: "applis", retirer: o }).then(afficherApplis); };
    li.appendChild(b); ul.appendChild(li);
  });
}
api.runtime.sendMessage({ type: "applis" }).then(afficherApplis);
