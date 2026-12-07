/* excel2suso — moteur du navigateur : le moteur Python d'excel2suso exécuté par Pyodide.
   Chargé une fois (Pyodide, openpyxl et le code d'excel2suso sont gardés en cache par le service worker), il
   fonctionne ensuite sans connexion.
   Messages reçus : {id, nom, donnees} (opération rapide) ; {id, tache, donnees} (envoi, import…) ;
                    {httpReponse, reponse} ; {arreter: id}.
   Messages émis  : {id, resultat} ou {id, erreur} ; {id, suivi: {...}} pendant une tâche ;
                    {http, requete} quand le moteur doit joindre le Designer ou Headquarters (relayé par la page
                    vers l'extension excel2suso, seule à pouvoir le faire depuis le navigateur). */
"use strict";
var PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
var py = null, pret = null, nHttp = 0, attentesHttp = {}, arrets = {};
var file = Promise.resolve();      // les appels au moteur Python passent un par un

function etape(texte, pourcentage) { postMessage({ etat: "chargement", texte: texte, pourcentage: pourcentage }); }

// requête HTTP confiée à la page (puis à l'extension) ; le moteur Python l'attend grâce à run_sync (JSPI)
self.excel2susoHttp = function (requeteJson) {
  return new Promise(function (resoudre) {
    var id = ++nHttp;
    attentesHttp[id] = resoudre;
    postMessage({ http: id, requete: JSON.parse(requeteJson) });
  });
};
self.excel2susoArret = function (id) { return !!arrets[id]; };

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
    "from excel2suso.web import requetes_navigateur as _requetes",
    "sys.modules['requests'] = _requetes",
    "_k = types.ModuleType('keyring')",
    "_k.get_password = lambda *a: None",
    "def _refus(*a, **k): raise RuntimeError('Trousseau indisponible dans le navigateur.')",
    "_k.set_password = _refus; _k.delete_password = _refus",
    "sys.modules['keyring'] = _k",
    "import js",
    "from pyodide.ffi import run_sync, can_run_sync",
    "def _transport(requete):",
    "    if not can_run_sync():",
    "        return {'erreur': \"Ce navigateur ne permet pas encore l'envoi direct (JSPI) : utilisez Chrome ou Edge récents.\"}",
    "    return json.loads(run_sync(js.excel2susoHttp(json.dumps(requete))))",
    "_requetes.definir_transport(_transport)",
    "from excel2suso.web.operations import moteur as _moteur",
    "from excel2suso.web import taches as _taches",
    "def appeler(nom, donnees):",
    "    return json.dumps(_moteur(nom, json.loads(donnees)), ensure_ascii=False)",
    "class _Arret:",
    "    def __init__(self, ident): self.ident = ident",
    "    def is_set(self): return bool(js.excel2susoArret(self.ident))",
    "    def set(self): pass",
    "class _Suivi:",
    "    def __init__(self, ident, rappel):",
    "        object.__setattr__(self, '_rappel', rappel)",
    "        object.__setattr__(self, 'arret', _Arret(ident))",
    "        for k, v in (('max', 0), ('progres', 0), ('ok', None)): object.__setattr__(self, k, v)",
    "    def __setattr__(self, k, v):",
    "        object.__setattr__(self, k, v)",
    "        if k in ('max', 'progres'): self._rappel(json.dumps({'max': self.max, 'progres': self.progres}))",
    "    def journal(self, texte, style=None):",
    "        self._rappel(json.dumps({'message': {'texte': str(texte), 'style': style}}, ensure_ascii=False))",
    "def tache(ident, nom, donnees, rappel):",
    "    t = _Suivi(ident, rappel)",
    "    d = json.loads(donnees)",
    "    try:",
    "        if nom in ('connexion', 'hq/lister'):",
    "            return json.dumps({'fini': True, 'ok': True, 'resultat': (_taches.connexion if nom == 'connexion' else _taches.lister_hq)(d)}, ensure_ascii=False)",
    "        resultat = _taches.TACHES[nom](d, t)",
    "        return json.dumps({'fini': True, 'ok': True if t.ok is None else bool(t.ok), 'resultat': resultat}, ensure_ascii=False)",
    "    except Exception as e:",
    "        texte = str(e) or e.__class__.__name__",
    "        t.journal('Erreur : ' + texte, 'err')",
    "        return json.dumps({'fini': True, 'ok': False, 'erreur': texte, 'messages': getattr(e, 'messages', None)}, ensure_ascii=False)",
  ].join("\n"));
  etape("Moteur prêt", 100);
  postMessage({ etat: "pret", version: py.runPython("from excel2suso.web import pont; pont.version()"),
                envoiDirect: typeof WebAssembly.Suspending === "function" });
}

// lecture des PDF : pdfminer.six et pdfplumber, installés à la première utilisation puis gardés en cache
// (pypdfium2, qui sert seulement à dessiner les pages, n'est pas nécessaire)
var pdfPret = null;
function chargerPdf(id) {
  if (!pdfPret) {
    postMessage({ id: id, suivi: { message: { texte: "Préparation de la lecture des PDF (première utilisation)…", style: null } } });
    pdfPret = (async function () {
      await py.loadPackage(["micropip", "cryptography"]);
      var micropip = py.pyimport("micropip");
      await micropip.install(["charset-normalizer", "pdfminer.six==20260107"]);
      await micropip.install.callKwargs("pdfplumber==0.11.10", { deps: false });
      micropip.destroy();
    })();
    pdfPret.catch(function () { pdfPret = null; });
  }
  return pdfPret;
}

function message(e) {
  var texte = String(e && e.message || e);
  var derniere = texte.trim().split("\n").pop();
  return derniere.replace(/^[\w.]+(Error|Exception|Validation\w*): /, "") || texte;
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
  if (m.httpReponse) {
    var f = attentesHttp[m.httpReponse]; delete attentesHttp[m.httpReponse];
    if (f) f(JSON.stringify(m.reponse || { erreur: "Pas de réponse de l'extension" }));
    return;
  }
  if (m.arreter) { arrets[m.arreter] = true; return; }
  file = file.then(function () { return executer(m); });
};

async function executer(m) {
  try {
    await pret;
    if (m.tache === "import/pdf") {
      try { await chargerPdf(m.id); }
      catch (e) { throw new Error("La lecture des PDF n'a pas pu être préparée : une connexion est nécessaire la première fois. (" + message(e) + ")"); }
    }
    if (m.tache) {
      var fonction = py.globals.get("tache");
      var rappel = function (texte) { postMessage({ id: m.id, suivi: JSON.parse(texte) }); };
      var sortie = await fonction.callPromising(m.id, m.tache, JSON.stringify(m.donnees || {}), rappel);
      fonction.destroy();
      delete arrets[m.id];
      postMessage({ id: m.id, resultat: JSON.parse(sortie) });
      return;
    }
    var appeler = py.globals.get("appeler");
    var resultat = appeler(m.nom, JSON.stringify(m.donnees || {}));
    appeler.destroy();
    postMessage({ id: m.id, resultat: JSON.parse(resultat) });
  } catch (e) {
    postMessage({ id: m.id, erreur: message(e) });
  }
}
