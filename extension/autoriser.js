"use strict";
var api = typeof browser !== "undefined" ? browser : chrome;
var origine = decodeURIComponent(location.hash.slice(1));
document.getElementById("origine").textContent = origine;
function fin(accordee) { api.runtime.sendMessage({ type: "decision", origine: origine, accordee: accordee }).finally(function () { window.close(); }); }
document.getElementById("oui").onclick = function () {
  var u = new URL(origine);
  api.permissions.request({ origins: [u.protocol + "//" + u.hostname + "/*"] }).then(fin, function () { fin(false); });
};
document.getElementById("non").onclick = function () { fin(false); };
window.addEventListener("beforeunload", function () { api.runtime.sendMessage({ type: "decision", origine: origine, accordee: false }); });
