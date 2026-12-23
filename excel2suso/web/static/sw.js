/* excel2suso — service worker : l'application, Pyodide et le moteur sont gardés en cache après la première
   visite, si bien que l'application s'ouvre et fonctionne ensuite sans connexion. */
"use strict";
var VERSION = "excel2suso-web-__VERSION__";
var COQUILLE = ["./", "index.html", "app.css", "app.js", "moteur.js", "completion.js", "travailleur.js", "moteur.zip", "integrite.json", "en.json",
                "manifest.webmanifest", "icone-192.png", "icone-512.png", "icone-masquable.png", "favicon.png",
                "polices/icones.css", "polices/x2s-icones-1.ttf", "polices/x2s-icones-2.ttf", "polices/x2s-icones-3.ttf",
                "polices/x2s-icones-4.ttf", "polices/x2s-icones-5.ttf"];
var PYODIDE = "https://cdn.jsdelivr.net/pyodide/";
var CACHE_PYODIDE = "excel2suso-pyodide-v0.27.7";   // indépendant des versions de l'application

self.addEventListener("install", function (ev) {
  ev.waitUntil(caches.open(VERSION).then(function (c) { return c.addAll(COQUILLE); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (ev) {
  ev.waitUntil(caches.keys().then(function (cles) {
    return Promise.all(cles.filter(function (k) { return k.indexOf("excel2suso-web-") === 0 && k !== VERSION; })
      .map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener("fetch", function (ev) {
  var req = ev.request;
  if (req.method !== "GET") return;
  var url = new URL(req.url);
  if (url.pathname.indexOf("/api/") >= 0) return;                     // serveur : jamais de cache
  var local = url.origin === self.location.origin && url.pathname.indexOf("/pyodide/") >= 0;
  if (local || url.href.indexOf(PYODIDE) === 0 || url.hostname === "files.pythonhosted.org") {
    // Pyodide et paquets : immuables, gardés après le premier téléchargement
    ev.respondWith(caches.open(CACHE_PYODIDE).then(function (c) {
      return c.match(req).then(function (r) {
        // la requête garde son attribut « integrity » : une réponse altérée est refusée, donc jamais mise en cache
        return r || fetch(req).then(function (rep) { if (rep.ok) c.put(req, rep.clone()); return rep; });
      });
    }));
    return;
  }
  if (url.origin !== self.location.origin) return;
  // application : réseau d'abord (pour les mises à jour), cache si hors ligne
  ev.respondWith(fetch(req).then(function (rep) {
    if (rep.ok) { var copie = rep.clone(); caches.open(VERSION).then(function (c) { c.put(req, copie); }); }
    return rep;
  }).catch(function () {
    return caches.match(req, { ignoreSearch: true }).then(function (r) {
      return r || (req.mode === "navigate" ? caches.match("index.html") : Response.error());
    });
  }));
});
