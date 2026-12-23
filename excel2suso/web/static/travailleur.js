/* excel2suso — moteur du navigateur : le moteur Python d'excel2suso exécuté par Pyodide.
   Chargé une fois (Pyodide, openpyxl et le code d'excel2suso sont gardés en cache par le service worker), il
   fonctionne ensuite sans connexion.
   Messages reçus : {id, nom, donnees} (opération rapide) ; {id, tache, donnees} (envoi, import…) ;
                    {httpReponse, reponse} ; {arreter: id}.
   Messages émis  : {id, resultat} ou {id, erreur} ; {id, suivi: {...}} pendant une tâche ;
                    {http, requete} quand le moteur doit joindre le Designer ou Headquarters (relayé par la page
                    vers l'extension excel2suso, seule à pouvoir le faire depuis le navigateur). */
"use strict";
// Pyodide et les roues viennent du dossier « pyodide/ » de l'application elle-même (préparé au déploiement du site,
// ou servi par excel2suso-web), chaque fichier vérifié par son empreinte SHA-256 (integrite.json ; paquets : pyodide-lock.json).
var PYODIDE = new URL("pyodide/", self.location.href).href;
var INTEGRITE = null;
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

function sri(hex) {          // empreinte hexadécimale -> attribut d'intégrité « sha256-base64 »
  var s = ""; for (var i = 0; i < hex.length; i += 2) s += String.fromCharCode(parseInt(hex.substr(i, 2), 16));
  return "sha256-" + btoa(s);
}
async function chargerVerifie(chemin, hex) {
  // fetch avec « integrity » : le navigateur refuse la réponse si son empreinte diffère
  var r = await fetch(PYODIDE + chemin, { integrity: sri(hex) });
  if (!r.ok) throw new Error(chemin + " : HTTP " + r.status);
  return r.arrayBuffer();
}
async function installerRoues(noms) {
  // roues pures (sans code compilé) : vérifiées puis décompressées dans site-packages, sans micropip
  for (var nom of noms) {
    var info = INTEGRITE.roues[nom];
    if (!info) throw new Error("roue inconnue : " + nom);
    py.unpackArchive(await chargerVerifie("roues/" + nom, info.sha256), "wheel");
  }
}

async function demarrer() {
  etape("Chargement de Python…", 10);
  INTEGRITE = await (await fetch("integrite.json", { cache: "no-cache" }).catch(function () { return caches.match("integrite.json"); })).json();
  var F = INTEGRITE.pyodide.fichiers;
  // le chargeur et le verrou (qui contient l'empreinte de chaque paquet) sont vérifiés avant usage ;
  // les autres fichiers de base sont vérifiés en amont (déploiement ou excel2suso-web) et préchargés ici avec contrôle
  var chargeur = await chargerVerifie("pyodide.js", F["pyodide.js"]);
  var verrou = await chargerVerifie("pyodide-lock.json", F["pyodide-lock.json"]);
  await Promise.all(["pyodide.asm.js", "pyodide.asm.wasm", "python_stdlib.zip"].map(function (n) { return chargerVerifie(n, F[n]); }));
  importScripts(URL.createObjectURL(new Blob([chargeur], { type: "text/javascript" })));
  py = await loadPyodide({ indexURL: PYODIDE, lockFileURL: URL.createObjectURL(new Blob([verrou], { type: "application/json" })) });
  etape("Chargement d'openpyxl…", 55);
  await installerRoues(["et_xmlfile-2.0.0-py3-none-any.whl", "openpyxl-3.1.5-py2.py3-none-any.whl"]);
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
    "        if nom in _taches.COURTES:",
    "            return json.dumps({'fini': True, 'ok': True, 'resultat': _taches.COURTES[nom](d)}, ensure_ascii=False)",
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
      await py.loadPackage(["cryptography", "charset-normalizer"]);      // empreintes du verrou de Pyodide
      await installerRoues(["pdfminer_six-20260107-py3-none-any.whl", "pdfplumber-0.11.10-py3-none-any.whl"]);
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
