/* excel2suso — accès au moteur : dans le navigateur (Pyodide, hors ligne) ou par le serveur excel2suso-web.
   Le moteur du navigateur est préféré dès qu'il est prêt ; le serveur sert en attendant, et pour tout ce qui
   doit joindre le Designer ou Headquarters. */
"use strict";
var Moteur = (function () {
  var travailleur = null, attente = {}, compteur = 0, auditeurs = [];
  var etat = { local: "arret", localTexte: "", localPourcent: 0, serveur: null, version: "" };

  function notifier() { auditeurs.forEach(function (f) { f(etat); }); }

  function demarrerLocal() {
    if (travailleur || demarrerLocal.enAttente) return;
    // à la première visite, attendre que le service worker contrôle la page : Pyodide est alors mis en cache
    if ("serviceWorker" in navigator && !navigator.serviceWorker.controller && location.protocol !== "file:") {
      demarrerLocal.enAttente = true;
      var lancer = function () { if (!demarrerLocal.enAttente) return; demarrerLocal.enAttente = false; demarrerLocal(); };
      navigator.serviceWorker.addEventListener("controllerchange", lancer);
      setTimeout(lancer, 5000);
      return;
    }
    try { travailleur = new Worker("travailleur.js"); }
    catch (e) { etat.local = "echec"; etat.localTexte = String(e); notifier(); return; }
    etat.local = "chargement"; notifier();
    travailleur.onmessage = function (ev) {
      var m = ev.data;
      if (m.etat === "chargement") { etat.localTexte = m.texte; etat.localPourcent = m.pourcentage; notifier(); return; }
      if (m.etat === "pret") { etat.local = "pret"; etat.version = m.version; notifier(); return; }
      if (m.etat === "echec") { etat.local = "echec"; etat.localTexte = m.erreur; notifier(); return; }
      var p = attente[m.id]; if (!p) return;
      delete attente[m.id];
      if (m.erreur) p.rejeter(new Error(m.erreur)); else p.resoudre(m.resultat);
    };
    travailleur.onerror = function (e) { etat.local = "echec"; etat.localTexte = e.message || "erreur"; notifier(); };
    travailleur.postMessage({ nom: "__demarrer" });
  }

  function local(nom, donnees) {
    return new Promise(function (resoudre, rejeter) {
      var id = ++compteur;
      attente[id] = { resoudre: resoudre, rejeter: rejeter };
      travailleur.postMessage({ id: id, nom: nom, donnees: donnees });
    });
  }

  function api(chemin, donnees, methode) {
    return fetch("api/" + chemin, {
      method: methode || "POST", headers: { "Content-Type": "application/json" },
      body: methode === "GET" ? undefined : JSON.stringify(donnees || {})
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) {
          var e = new Error(j.erreur || ("Erreur " + r.status));
          e.messages = j.messages; throw e;
        }
        return j;
      });
    });
  }

  function sonderServeur() {
    return fetch("api/etat", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; })
      .then(function (j) { etat.serveur = j && j.serveur ? j : null; notifier(); return etat.serveur; });
  }

  /* Opération du moteur : navigateur si prêt, sinon serveur, sinon on attend le navigateur. */
  function appeler(nom, donnees) {
    if (etat.local === "pret") return local(nom, donnees);
    if (etat.serveur && navigator.onLine !== false) {
      return api("moteur/" + nom, donnees).catch(function (e) {
        if (etat.local === "chargement" && /Failed to fetch|NetworkError/.test(e.message)) return attendreLocal().then(function () { return local(nom, donnees); });
        throw e;
      });
    }
    return attendreLocal().then(function () { return local(nom, donnees); });
  }

  function attendreLocal() {
    if (etat.local === "pret") return Promise.resolve();
    if (etat.local === "echec") return Promise.reject(new Error("Le moteur hors ligne n'a pas pu démarrer : " + etat.localTexte));
    return new Promise(function (resoudre, rejeter) {
      var f = function (e) {
        if (e.local === "pret") { auditeurs.splice(auditeurs.indexOf(f), 1); resoudre(); }
        else if (e.local === "echec") { auditeurs.splice(auditeurs.indexOf(f), 1); rejeter(new Error("Le moteur hors ligne n'a pas pu démarrer : " + e.localTexte)); }
      };
      auditeurs.push(f);
    });
  }

  /* Tâche longue sur le serveur (envoi, import, traduction) : suivi jusqu'à la fin. */
  function tache(chemin, donnees, suivi) {
    return api(chemin, donnees).then(function (r) {
      var id = r.tache, vus = 0, arret = false;
      if (suivi) suivi({ id: id, debut: true });
      return new Promise(function (resoudre, rejeter) {
        (function sonder() {
          api("taches/" + id + "?depuis=" + vus, null, "GET").then(function (t) {
            vus = t.total;
            if (suivi) suivi(t);
            if (t.fini) { if (t.ok === false && !t.resultat) rejeter(new Error(t.erreur || "Échec")); else resoudre(t); }
            else setTimeout(sonder, 600);
          }).catch(function (e) { if (!arret) setTimeout(sonder, 1500); });
        })();
      });
    });
  }

  return {
    etat: etat, demarrerLocal: demarrerLocal, sonderServeur: sonderServeur, appeler: appeler, api: api, tache: tache,
    ecouter: function (f) { auditeurs.push(f); f(etat); }
  };
})();
