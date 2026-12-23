"use strict";
var api = typeof browser !== "undefined" ? browser : chrome;
var origine = decodeURIComponent(location.hash.slice(1));
var repondu = false;
document.getElementById("origine").textContent = origine;
function fin(accordee) {
  repondu = true;
  api.runtime.sendMessage({ type: "appairage", origine: origine, accordee: accordee }).finally(function () { window.close(); });
}
document.getElementById("oui").onclick = function () { fin(true); };
document.getElementById("non").onclick = function () { fin(false); };
window.addEventListener("beforeunload", function () { if (!repondu) api.runtime.sendMessage({ type: "appairage", origine: origine, accordee: false }); });
