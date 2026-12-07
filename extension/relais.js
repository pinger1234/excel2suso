/* excel2suso — relais entre la page de l'application web et l'arrière-plan de l'extension.
   Seuls les messages de la page elle-même (même fenêtre, même origine) sont transmis. */
(function () {
  var api = typeof browser !== "undefined" ? browser : chrome;
  var version = api.runtime.getManifest().version;
  function annoncer() { window.postMessage({ source: "excel2suso-extension", type: "presente", version: version }, location.origin); }
  window.addEventListener("message", function (ev) {
    if (ev.source !== window || ev.origin !== location.origin) return;
    var m = ev.data;
    if (!m || m.source !== "excel2suso-page") return;
    if (m.type === "ping") { annoncer(); return; }
    Promise.resolve(api.runtime.sendMessage({ type: m.type, donnees: m.donnees })).then(function (reponse) {
      window.postMessage({ source: "excel2suso-extension", id: m.id, reponse: reponse }, location.origin);
    }, function (e) {
      window.postMessage({ source: "excel2suso-extension", id: m.id, reponse: { erreur: "Extension excel2suso : " + (e && e.message || e) } }, location.origin);
    });
  });
  annoncer();
  document.addEventListener("DOMContentLoaded", annoncer);
})();
