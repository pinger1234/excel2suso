/* excel2suso — accès au moteur : dans le navigateur (Pyodide, hors ligne) ou par le serveur excel2suso-web.
   Le moteur du navigateur est préféré dès qu'il est prêt ; le serveur sert en attendant, et pour tout ce qui
   doit joindre le Designer ou Headquarters. */
"use strict";
var Moteur = (function () {
  var travailleur = null, attente = {}, compteur = 0, auditeurs = [];
  var etat = { local: "arret", localTexte: "", localPourcent: 0, serveur: null, version: "", extension: null, envoiDirect: false };
  var suivis = {};

  /* ---- extension excel2suso : seule voie, dans un navigateur, vers le Designer et Headquarters (CORS) ---- */
  var Extension = (function () {
    var n = 0, attentes = {};
    window.addEventListener("message", function (ev) {
      if (ev.source !== window || !ev.data || ev.data.source !== "excel2suso-extension") return;
      var m = ev.data;
      if (m.type === "presente") { if (etat.extension !== m.version) { etat.extension = m.version; notifier(); } return; }
      var f = attentes[m.id]; delete attentes[m.id]; if (f) f(m.reponse);
    });
    function envoyer(type, donnees) {
      return new Promise(function (resoudre) {
        var id = "x" + (++n); attentes[id] = resoudre;
        window.postMessage({ source: "excel2suso-page", id: id, type: type, donnees: donnees }, location.origin);
      });
    }
    window.postMessage({ source: "excel2suso-page", type: "ping" }, location.origin);
    return { envoyer: envoyer };
  })();

  function relayerHttp(id, requete) {
    var essai = function () {
      return Extension.envoyer("http", requete).then(function (r) {
        if (r && r.permission) {
          // première connexion à cette adresse : l'utilisateur l'autorise dans une fenêtre de l'extension
          if (etat.surAutorisation) etat.surAutorisation(r.permission);
          return Extension.envoyer("autoriser", { origine: r.permission }).then(function (a) {
            return a && a.ok ? essai() : { erreur: "Accès à " + r.permission + " refusé dans l'extension excel2suso." };
          });
        }
        return r;
      });
    };
    if (!etat.extension) { travailleur.postMessage({ httpReponse: id, reponse: { erreur: "Extension excel2suso absente : installez-la pour joindre le Designer et Headquarters." } }); return; }
    essai().then(function (r) { travailleur.postMessage({ httpReponse: id, reponse: r }); });
  }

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
      if (m.etat === "pret") { etat.local = "pret"; etat.version = m.version; etat.envoiDirect = !!m.envoiDirect; notifier(); return; }
      if (m.http) { relayerHttp(m.http, m.requete); return; }
      if (m.suivi) { var s = suivis[m.id]; if (s) s(m.suivi); return; }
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

  /* Où joindre le Designer et Headquarters : "serveur", "navigateur" (moteur + extension) ou null. */
  function voieReseau() {
    if (etat.serveur && navigator.onLine !== false) return "serveur";
    if (etat.local === "pret" && etat.extension && etat.envoiDirect) return "navigateur";
    return null;
  }

  /* Tâche dans le moteur du navigateur, les requêtes passant par l'extension. Même forme de suivi que le serveur. */
  function tacheLocale(nom, donnees, suivi) {
    return new Promise(function (resoudre, rejeter) {
      var id = ++compteur, messages = [], max = 0, progres = 0;
      if (suivi) suivi({ id: id, debut: true });
      suivis[id] = function (x) {
        if (x.message) messages.push(x.message);
        if (x.max != null) { max = x.max; progres = x.progres; }
        if (suivi) suivi({ messages: x.message ? [x.message] : [], max: max, progres: progres, fini: false });
      };
      attente[id] = {
        resoudre: function (t) {
          delete suivis[id];
          t.messages = []; t.max = max; t.progres = progres;
          if (suivi) suivi(t);
          if (t.ok === false && !t.resultat) { var e = new Error(t.erreur || "Échec"); e.messages = t.messages_erreur; rejeter(e); } else resoudre(t);
        },
        rejeter: function (e) { delete suivis[id]; rejeter(e); }
      };
      travailleur.postMessage({ id: id, tache: nom, donnees: donnees });
    });
  }

  /* Appel réseau court (test de connexion, liste Headquarters). */
  function reseau(nom, donnees) {
    if (voieReseau() === "navigateur") return tacheLocale(nom, donnees).then(function (t) { return t.resultat; });
    return api(nom, donnees);
  }

  /* Tâche longue (envoi, import, traduction) : sur le serveur s'il est là, sinon dans le navigateur. */
  function tache(chemin, donnees, suivi) {
    if (chemin === "import/pdf" && etat.local === "pret") return tacheLocale(chemin, donnees, suivi);   // PDF : dans le navigateur
    if (voieReseau() === "navigateur" && chemin !== "traduire" && chemin !== "import/pdf") return tacheLocale(chemin, donnees, suivi);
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

  /* Le moteur d'édition est prêt : celui du navigateur, ou à défaut le serveur. */
  function pret() {
    if (etat.local === "pret") return Promise.resolve();
    return attendreLocal().catch(function (e) { if (etat.serveur) return; throw e; });
  }

  return {
    pret: pret,
    etat: etat, demarrerLocal: demarrerLocal, sonderServeur: sonderServeur, appeler: appeler, api: api, tache: tache,
    reseau: reseau, voieReseau: voieReseau,
    arreter: function (id) { if (travailleur) travailleur.postMessage({ arreter: id }); },
    ecouter: function (f) { auditeurs.push(f); f(etat); }
  };
})();
