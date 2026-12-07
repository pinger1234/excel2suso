"use strict";
var api = typeof browser !== "undefined" ? browser : chrome;
api.permissions.getAll().then(function (p) {
  var ul = document.getElementById("liste");
  (p.origins || []).forEach(function (o) { var li = document.createElement("li"); li.textContent = o.replace("/*", ""); ul.appendChild(li); });
});
