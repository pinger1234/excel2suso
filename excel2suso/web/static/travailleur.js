/* excel2suso — moteur hors ligne : le moteur Python d'excel2suso exécuté dans le navigateur par Pyodide.
   Chargé une fois (Pyodide, openpyxl et le code d'excel2suso sont gardés en cache par le service worker),
   il fonctionne ensuite sans connexion. Messages : {id, nom, donnees} -> {id, resultat} ou {id, erreur}. */
"use strict";
var PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/";
var py = null, pret = null;

function etape(texte, pourcentage) { postMessage({ etat: "chargement", texte: texte, pourcentage: pourcentage }); }

async function demarrer() {
  etape("Chargement de Python…", 10);
  importScripts(PYODIDE + "pyodide.js");
  py = await loadPyodide({ indexURL: PYODIDE });
  etape("Chargement d'openpyxl…", 55);
  try { await py.loadPackage(["openpyxl"]); }
  catch (e) { await py.loadPackage("micropip"); await py.pyimport("micropip").install("openpyxl"); }
  etape("Chargement du moteur d'excel2suso…", 80);
  var reponse = await fetch("moteur.zip", { cache: "no-cache" }).catch(function () { return caches.match("moteur.zip"); });
  if (!reponse || !reponse.ok) reponse = await caches.match("moteur.zip");
  py.unpackArchive(await reponse.arrayBuffer(), "zip", { extractDir: "/excel2suso_paquet" });
  py.runPython([
    "import sys, types, json",
    "sys.path.insert(0, '/excel2suso_paquet')",
    "for _nom in ('requests', 'keyring'):",
    "    try:",
    "        __import__(_nom)",
    "    except ImportError:",
    "        _m = types.ModuleType(_nom)",
    "        class _Hors(Exception): pass",
    "        def _refus(*a, **k): raise _Hors('Connexion impossible depuis le moteur hors ligne.')",
    "        _m.Session = _refus; _m.get = _refus; _m.post = _refus",
    "        _m.RequestException = _Hors; _m.ConnectionError = _Hors; _m.Timeout = _Hors; _m.HTTPError = _Hors",
    "        _m.exceptions = types.SimpleNamespace(RequestException=_Hors, ConnectionError=_Hors, Timeout=_Hors, HTTPError=_Hors)",
    "        sys.modules[_nom] = _m",
    "from excel2suso.web.operations import moteur as _moteur",
    "def appeler(nom, donnees):",
    "    return json.dumps(_moteur(nom, json.loads(donnees)), ensure_ascii=False)",
  ].join("\n"));
  etape("Moteur prêt", 100);
  postMessage({ etat: "pret", version: py.runPython("from excel2suso.web import pont; pont.version()") });
}

onmessage = async function (ev) {
  var m = ev.data;
  if (m.nom === "__demarrer") {
    if (!pret) {
      pret = demarrer();
      pret.catch(function (e) {
        var hors = /importScripts|fetch|network|réseau/i.test(String(e));
        postMessage({ etat: "echec", erreur: hors ? "Connexion nécessaire au premier chargement" : String(e) });
      });
    }
    return;
  }
  try {
    await pret;
    var appeler = py.globals.get("appeler");
    var sortie = appeler(m.nom, JSON.stringify(m.donnees || {}));
    postMessage({ id: m.id, resultat: JSON.parse(sortie) });
  } catch (e) {
    var texte = String(e && e.message || e);
    var derniere = texte.trim().split("\n").pop();
    postMessage({ id: m.id, erreur: derniere.replace(/^[\w.]+(Error|Exception|Validation\w*): /, "") || texte });
  }
};
