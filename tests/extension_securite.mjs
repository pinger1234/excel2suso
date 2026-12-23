/* Tests d'intrusion de l'extension excel2suso.
   On charge le vrai code de extension/arriere-plan.js dans Node, avec des API navigateur simulées, et on se met
   à la place d'une page hostile et d'un réseau hostile. Objectif : vérifier qu'aucune page autre que l'application,
   et aucune adresse non autorisée par l'utilisateur, ne peut faire parler l'extension au Designer ou à Headquarters,
   et que les cookies de session (httpOnly) ne sortent jamais vers la page.

   node tests/extension_securite.mjs */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const ici = path.dirname(fileURLToPath(import.meta.url));
const RACINE = path.resolve(ici, "..");
const source = fs.readFileSync(path.join(RACINE, "extension", "arriere-plan.js"), "utf8");
const manifeste = JSON.parse(fs.readFileSync(path.join(RACINE, "extension", "manifest.json"), "utf8"));

let cas = 0, echecs = 0;
function vrai(nom, condition) {
  cas++;
  if (condition) { console.log("  ok  " + nom); }
  else { echecs++; console.log("ÉCHEC " + nom); }
}

/* --- API navigateur simulée. L'état (permissions accordées, cookies, réponse réseau) est pilotable par test. --- */
function environnement(options = {}) {
  const accordees = new Set(options.permissions || []);     // motifs d'hôte déjà autorisés par l'utilisateur
  const journal = { fetch: [], popups: [], ecouteurs: [] };
  const stockage = { applis: options.applis || {} };
  const api = {
    runtime: { id: "EXT", getURL: (p) => "chrome-extension://EXT/" + p, onMessage: { addListener(f) { journal.ecouteurs.push(f); } } },
    storage: { local: { get: (k) => Promise.resolve({ [k]: stockage[k] }), set: (o) => { Object.assign(stockage, o); return Promise.resolve(); } } },
    webRequest: { onBeforeRedirect: { addListener() {} } },
    windows: { create: (o) => journal.popups.push(o) },
    permissions: {
      contains: ({ origins }) => Promise.resolve(origins.every((o) => accordees.has(o))),
      request: ({ origins }) => { origins.forEach((o) => accordees.add(o)); return Promise.resolve(true); },
    },
    cookies: { getAll: () => Promise.resolve(options.cookies || []) },
  };
  const fetchSimule = async (url, init) => {
    journal.fetch.push({ url, init });
    const r = options.reponse || {};
    return {
      status: r.status || 200, statusText: r.statusText || "OK", type: r.type || "basic",
      url: r.url || url, headers: { forEach(f) { Object.entries(r.entetes || {}).forEach(([k, v]) => f(v, k)); } },
      arrayBuffer: async () => new TextEncoder().encode(r.corps || "").buffer,
    };
  };
  // On exécute le fichier de l'extension dans une portée où api et fetch sont nos versions simulées,
  // et on récupère les fonctions internes à éprouver.
  const charger = new Function(
    "browser", "chrome", "fetch", "console",
    source + "\n;return { origineAppli, requete, autorise, motif };");
  const ext = charger(api, api, fetchSimule, console);
  // message envoyé à l'extension comme par une page (via le relais) ou par une fenêtre de l'extension
  const envoyer = (m, expediteur) => new Promise((resoudre) => {
    const asynchrone = journal.ecouteurs[0](m, expediteur, resoudre);
    if (asynchrone !== true) resoudre(undefined);
  });
  return { ext, api, journal, accordees, stockage, envoyer };
}

/* ======================= 1. Qui peut faire parler l'extension (origineAppli) ======================= */
{
  const { ext } = environnement();
  const app = "https://pinger1234.github.io";
  vrai("application officielle (bon chemin) acceptée",
       ext.origineAppli({ origin: app, url: app + "/excel2suso/index.html" }));
  vrai("pinger1234.github.io hors du chemin /excel2suso refusé (ex. une autre page du même hébergeur)",
       !ext.origineAppli({ origin: app, url: app + "/autre-projet/evil.html" }));
  vrai("site hostile en https refusé",
       !ext.origineAppli({ origin: "https://evil.example", url: "https://evil.example/x" }));
  vrai("sous-domaine ressemblant refusé",
       !ext.origineAppli({ origin: "https://pinger1234.github.io.evil.example", url: "https://pinger1234.github.io.evil.example/excel2suso/" }));
  vrai("application auto-hébergée en localhost acceptée",
       ext.origineAppli({ origin: "http://localhost:8765", url: "http://localhost:8765/" }));
}

/* ======================= 2. Aucune adresse n'est joignable sans autorisation ======================= */
await (async () => {
  // Rien d'accordé : une requête vers le Designer DOIT réclamer une autorisation, pas partir en silence.
  const { ext, journal } = environnement({ permissions: [] });
  const r = await ext.requete({ methode: "GET", url: "https://designer.mysurvey.solutions/questionnaire/my", entetes: {} });
  vrai("Designer non pré-autorisé : la requête réclame une autorisation", r && r.permission === "https://designer.mysurvey.solutions");
  vrai("Designer non pré-autorisé : AUCUNE requête réseau n'est partie", journal.fetch.length === 0);

  vrai("manifest : le Designer n'est pas dans host_permissions (pas d'accès silencieux au lancement)",
       !(manifeste.host_permissions || []).some((h) => h.includes("designer")));
  vrai("manifest : host_permissions se limite à localhost / 127.0.0.1",
       (manifeste.host_permissions || []).every((h) => h.includes("localhost") || h.includes("127.0.0.1")));
})();

/* ======================= 3. Un réseau hostile ne détourne pas l'extension vers http ======================= */
await (async () => {
  const { ext, journal } = environnement({ permissions: ["https://designer.mysurvey.solutions/*"] });
  const r = await ext.requete({ methode: "POST", url: "http://designer.mysurvey.solutions/vol", entetes: {} });
  vrai("adresse http distante refusée (pas de dégradation vers du clair)", r && r.erreur && !journal.fetch.length);
})();

/* ======================= 4. Les cookies de session (httpOnly) ne sortent jamais vers la page ======================= */
await (async () => {
  const { ext, journal } = environnement({
    permissions: ["https://hq.exemple.org/*"],
    cookies: [
      { name: ".AspNetCore.Session", value: "SECRET-DE-SESSION", httpOnly: true },
      { name: "auth", value: "jeton-auth-secret", httpOnly: true },
      { name: "CSRF-TOKEN-D", value: "abc", httpOnly: false },
    ],
    reponse: { status: 200, corps: "ok", url: "https://hq.exemple.org/api/x" },
  });
  const r = await ext.requete({ methode: "GET", url: "https://hq.exemple.org/api/x", entetes: {} });
  vrai("le cookie anti-CSRF (non httpOnly) est bien rendu au client", r.cookies["CSRF-TOKEN-D"] === "abc");
  vrai("le cookie de session httpOnly n'est PAS rendu à la page", !("auth" in r.cookies) && !(".AspNetCore.Session" in r.cookies));
  vrai("la requête réelle est bien partie avec les identifiants du navigateur (credentials: include)",
       journal.fetch.length === 1 && journal.fetch[0].init.credentials === "include");
})();

/* ======================= 5. Une adresse autorisée fonctionne normalement ======================= */
await (async () => {
  const { ext } = environnement({
    permissions: ["https://designer.mysurvey.solutions/*"],
    reponse: { status: 200, corps: "bonjour", url: "https://designer.mysurvey.solutions/x" },
  });
  const r = await ext.requete({ methode: "GET", url: "https://designer.mysurvey.solutions/x", entetes: {} });
  vrai("adresse autorisée : réponse transmise", r.statut === 200 && atob(r.corps) === "bonjour");
})();

/* ======================= 6. Applications locales : appairage obligatoire (une par adresse et port) ======================= */
await (async () => {
  const { journal, envoyer, stockage } = environnement({
    permissions: ["http://127.0.0.1/*"], reponse: { status: 200, corps: "ok", url: "http://127.0.0.1:8766/x" },
  });
  const page = (o) => ({ origin: o, url: o + "/", tab: { id: 1 } });
  const demande = { type: "http", donnees: { methode: "GET", url: "http://127.0.0.1:8766/x", entetes: {} } };
  // page locale inconnue : fenêtre d'appairage, et rien ne part tant que l'utilisateur n'a pas répondu
  const enAttente = envoyer(demande, page("http://localhost:3000"));
  await new Promise((r) => setTimeout(r, 10));
  vrai("page locale non appairée : fenêtre d'appairage ouverte", journal.popups.some((p) => p.url.includes("appairer.html")));
  vrai("page locale non appairée : aucune requête partie avant la réponse", journal.fetch.length === 0);
  // refus de l'utilisateur
  await envoyer({ type: "appairage", origine: "http://localhost:3000", accordee: false },
                { id: "EXT", url: "chrome-extension://EXT/appairer.html#x" });
  const refus = await enAttente;
  vrai("appairage refusé : requête rejetée", refus && refus.appli_refusee && journal.fetch.length === 0);
  // une page ne peut pas s'appairer elle-même en imitant la fenêtre de l'extension
  await envoyer({ type: "appairage", origine: "http://localhost:3000", accordee: true }, page("http://localhost:3000"));
  vrai("une page ne peut pas s'approuver elle-même", !stockage.applis["http://localhost:3000"]);
  // acceptation : la requête part, un jeton est attribué
  const accepte = envoyer(demande, page("http://localhost:8765"));
  await new Promise((r) => setTimeout(r, 10));
  await envoyer({ type: "appairage", origine: "http://localhost:8765", accordee: true },
                { id: "EXT", url: "chrome-extension://EXT/appairer.html#x" });
  const r = await accepte;
  vrai("appairage accepté : la requête est transmise", r && r.statut === 200 && journal.fetch.length === 1);
  vrai("appairage accepté : jeton propre à l'application", /^[0-9a-f]{32}$/.test(stockage.applis["http://localhost:8765"].jeton));
  // autre port : nouvelle demande
  const popups = journal.popups.length;
  envoyer(demande, page("http://localhost:9999"));
  await new Promise((r) => setTimeout(r, 10));
  vrai("autre port : nouvel appairage demandé", journal.popups.length === popups + 1);
  // le site de l'application n'a pas besoin d'être appairé
  const site = await envoyer(demande, { origin: "https://pinger1234.github.io", url: "https://pinger1234.github.io/excel2suso/app/", tab: { id: 2 } });
  vrai("site de l'application : pas d'appairage", site && site.statut === 200);
})();

console.log(`\n${cas - echecs}/${cas} vérifications passées.`);
process.exit(echecs ? 1 : 0);
