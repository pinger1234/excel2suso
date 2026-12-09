/* excel2suso — arrière-plan de l'extension.
   Le Designer et Headquarters refusent les requêtes venues d'un autre site (CORS). L'extension, autorisée pour
   ces adresses, fait les requêtes à la place de l'application web et lui rend les réponses.
   - Seules les pages de l'application excel2suso peuvent l'utiliser (vérifié sur l'expéditeur).
   - Seules les adresses autorisées par l'utilisateur sont jointes (permissions d'hôte du navigateur).
   - Rien n'est enregistré : ni identifiants, ni contenus. */
"use strict";
var api = typeof browser !== "undefined" ? browser : chrome;
var ORIGINES_APPLI = [/^https:\/\/pinger1234\.github\.io$/, /^http:\/\/localhost(:\d+)?$/, /^http:\/\/127\.0\.0\.1(:\d+)?$/];
var redirections = {};     // url demandée -> {statut, location}, pour les requêtes sans suivi des redirections

api.webRequest.onBeforeRedirect.addListener(function (d) {
  if (d.tabId !== -1) return;                        // uniquement les requêtes de l'extension
  redirections[d.method + " " + d.url] = { statut: d.statusCode, location: d.redirectUrl, instant: Date.now() };
}, { urls: ["<all_urls>"] });

function origineAppli(expediteur) {
  var o = expediteur.origin || (expediteur.url ? new URL(expediteur.url).origin : "");
  if (o === "https://pinger1234.github.io" && expediteur.url && expediteur.url.indexOf("https://pinger1234.github.io/excel2suso/") !== 0) return false;
  return ORIGINES_APPLI.some(function (r) { return r.test(o); });
}

function enB64(tampon) {
  var u = new Uint8Array(tampon), s = "";
  for (var i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
  return btoa(s);
}
function deB64(t) { var s = atob(t), u = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }

function motif(url) { var u = new URL(url); return u.protocol + "//" + u.hostname + "/*"; }

function autorise(url) {
  return api.permissions.contains({ origins: [motif(url)] });
}

async function requete(r) {
  var url = new URL(r.url);
  if (url.protocol !== "https:" && url.hostname !== "localhost" && url.hostname !== "127.0.0.1")
    return { erreur: "Adresse refusée : seules les adresses https sont acceptées (" + url.origin + ")." };
  if (!(await autorise(r.url))) return { permission: url.origin, erreur: "Accès à " + url.origin + " non autorisé." };
  var controle = new AbortController();
  var minuteur = setTimeout(function () { controle.abort(); }, (r.delai || 120) * 1000);
  var cle = r.methode + " " + r.url;
  delete redirections[cle];
  try {
    var rep = await fetch(r.url, {
      method: r.methode, headers: r.entetes || {}, body: r.corps ? deB64(r.corps) : undefined,
      credentials: "include", redirect: r.redirections ? "follow" : "manual", signal: controle.signal, cache: "no-store"
    });
    var entetes = {};
    rep.headers.forEach(function (v, k) { entetes[k] = v; });
    var statut = rep.status, corps = "";
    if (rep.type === "opaqueredirect") {
      var red = redirections[cle] || {};
      statut = red.statut || 302;
      if (red.location) entetes.location = red.location;
    } else {
      corps = enB64(await rep.arrayBuffer());
    }
    // On ne rend à la page que les cookies lisibles par un script (non httpOnly), comme le jeton anti-CSRF.
    // Les cookies de session / d'authentification (httpOnly) ne sont jamais exposés : le navigateur les
    // renvoie lui-même aux requêtes suivantes, la page n'a pas à les connaître.
    var cookies = {};
    (await api.cookies.getAll({ url: rep.url || r.url })).forEach(function (c) { if (!c.httpOnly) cookies[c.name] = c.value; });
    return { statut: statut, raison: rep.statusText, url: rep.url || r.url, entetes: entetes, corps: corps, cookies: cookies };
  } catch (e) {
    if (e.name === "AbortError") return { erreur: "Délai dépassé (" + url.origin + ")", delai_depasse: true };
    return { erreur: "Serveur injoignable : " + url.origin + " (" + (e.message || e) + ")" };
  } finally {
    clearTimeout(minuteur);
    delete redirections[cle];
  }
}

var attentes = {};         // origine -> [fonctions à rappeler quand l'utilisateur a répondu]
function demanderAutorisation(origine) {
  return new Promise(function (resoudre) {
    (attentes[origine] = attentes[origine] || []).push(resoudre);
    if (attentes[origine].length > 1) return;
    api.windows.create({ url: api.runtime.getURL("autoriser.html#" + encodeURIComponent(origine)), type: "popup", width: 460, height: 380 });
  });
}

api.runtime.onMessage.addListener(function (m, expediteur, repondre) {
  if (m && m.type === "decision" && expediteur.id === api.runtime.id && (expediteur.url || "").indexOf(api.runtime.getURL("autoriser.html")) === 0) {
    (attentes[m.origine] || []).forEach(function (f) { f({ ok: !!m.accordee }); });
    delete attentes[m.origine];
    return;
  }
  if (!origineAppli(expediteur)) return;
  var traitement;
  if (m.type === "http") traitement = requete(m.donnees);
  else if (m.type === "autoriser") {
    traitement = autorise(m.donnees.origine + "/").then(function (ok) { return ok ? { ok: true } : demanderAutorisation(m.donnees.origine); });
  } else if (m.type === "autorise") traitement = autorise(m.donnees.origine + "/").then(function (ok) { return { ok: ok }; });
  else return;
  traitement.then(repondre, function (e) { repondre({ erreur: String(e && e.message || e) }); });
  return true;
});
