/* Autocomplétion de l'application web (excel2suso/web/static/completion.js) : mêmes résultats que l'application
   de bureau sur les cas partagés de tests/completion_cas.json.

   node tests/completion_test.mjs */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const ici = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const C = require(path.join(ici, "..", "excel2suso", "web", "static", "completion.js"));
const D = JSON.parse(fs.readFileSync(path.join(ici, "completion_cas.json"), "utf8"));

let echecs = 0, total = 0;
function verifier(nom, f) {
  total++;
  try { f(); console.log("  ok  " + nom); }
  catch (e) { echecs++; console.log("ÉCHEC " + nom + "\n      " + String(e.message).split("\n").join("\n      ")); }
}

verifier("mêmes champs et colonnes que l'application de bureau", () => {
  assert.deepEqual(C.CHAMPS, D.champs);
  assert.deepEqual(C.COLONNES, D.colonnes);
  assert.deepEqual(C.TYPES_REFERENCABLES, D.types_referencables);
});
const elts = C.elements(D.questions, D.macros, D.tables, D.libelles);
verifier("mêmes noms proposables (ordre, doublons, détails)", () => assert.deepEqual(elts, D.elements));

for (const c of D.cas) {
  verifier(c.nom, () => {
    const p = C.propositions(c.texte, c.curseur, c.mode, D.elements, c.force);
    if (c.attendu === null) { assert.equal(p, null); return; }
    assert.ok(p, "aucune proposition");
    const obtenu = { debut: p.debut, fin: p.fin, prefixe: p.prefixe, genre: p.genre, avant: p.avant, apres: p.apres,
                     noms: p.liste.map((e) => e.nom) };
    const { choix, resultat, ...attendu } = c.attendu;
    assert.deepEqual(obtenu, attendu);
    assert.deepEqual(C.completer(c.texte, p, choix), resultat);
  });
}

console.log(`\n${total - echecs}/${total} vérifications passées.`);
process.exit(echecs ? 1 : 0);
