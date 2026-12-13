// Aperçu interactif : expressions C# et logique de l'entretien, sans navigateur.
// Lancé par tests/apercu_test.py, qui produit le modèle de l'exemple : node tests/apercu_test.mjs modele.json
import { createRequire } from "module";
import { readFileSync } from "fs";

const require = createRequire(import.meta.url);
const { Expr, Entretien } = require("../excel2suso/moteur/ressources/apercu.js");
let echecs = 0, essais = 0;
function verifier(libelle, obtenu, attendu) {
  essais++;
  const ok = JSON.stringify(obtenu) === JSON.stringify(attendu);
  if (!ok) { echecs++; console.log("ÉCHEC", libelle, "obtenu", JSON.stringify(obtenu), "attendu", JSON.stringify(attendu)); }
}

// ---- expressions seules
const vide = new Entretien({ sections: [], tables: {} });
function calc(source) {
  try { return Expr.evaluer(Expr.analyser(source), vide.env(null, [])); } catch (e) { return "ERREUR " + e.message; }
}
for (const [source, attendu] of [
  ["7 / 2", 3], ["7.0 / 2", 3.5], ["(double)7 / 2", 3.5], ["-7 / 2", -3], ["5 % 3", 2], ["1 + 2 * 3", 7],
  ["true && !false", true], ["null ?? 5", 5], ["3 > 2 ? \"a\" : \"b\"", "a"], ["(int?)null == null", true],
  ["new[] {1,2,3}.Contains(2)", true], ["new[] {1,2,3}.Sum(x => x * 2)", 12], ["new[]{3,1,2}.OrderBy(x => x).First()", 1],
  ["new[]{1,2,3}.Where(x => x > 1).Count()", 2], ["new[]{1,2,3}.Max()", 3], ["new[]{1,2,3}.ContainsAny(3,4)", true],
  ["new[]{1,2}.ContainsOnly(2,1)", true], ["Math.Round(2.5)", 2], ["Math.Round(3.5)", 4], ["Math.Round(1.2345, 2)", 1.23],
  ["Math.Max(2, 7) / 2", 3], ["\"abc\".Length", 3], ["@\"a\"\"b\"", "a\"b"], ["string.IsNullOrEmpty(\"\")", true],
  ["new DateTime(2027, 9, 30) < new DateTime(2027, 10, 1)", true], ["(new DateTime(2027,1,10) - new DateTime(2027,1,1)).TotalDays", 9],
  ["FullYearsBetween(new DateTime(2000,5,10), new DateTime(2027,5,9))", 26], ["DateTime.Parse(\"2026-11-15\").Month", 11],
  ["InRange(5, 1, 10)", true], ["CountValue(1, 1, 2, 1)", 2], ["1 / 0", "ERREUR division par zéro"],
  ["new int[]{}.Max()", "ERREUR Max sur un ensemble vide"], ["x > 1", "ERREUR nom inconnu « x »"],
  ["GpsDistance(null, null)", "ERREUR GpsDistance sur un point GPS vide"]
]) verifier(source, calc(source), attendu);

// ---- entretien sur l'exemple du modèle Excel
const M = JSON.parse(readFileSync(process.argv[2], "utf8"));
const E = new Entretien(M);
E.recalculer();
const n = (v) => E.parNom[v];
E.repondre("region", [], 2);
verifier("cascade : communes de la région 2", E.options(n("commune"), []).map((o) => o.code), [21, 22]);
E.repondre("commune", [], 21);
E.repondre("region", [], 1);
verifier("cascade : réponse retirée quand la région change", E.reponse(n("commune"), []), null);
E.repondre("nom_chef", [], "A");
verifier("validation : nom trop court", E.messages(n("nom_chef"), []).map((m) => m.texte), ["Nom trop court"]);
E.repondre("taille_menage", [], 18);
verifier("validation : avertissement", E.messages(n("taille_menage"), []).map((m) => m.grave), [false]);
E.repondre("taille_menage", [], 3);
verifier("roster : 3 lignes", E.lignes(n("membres"), []).map((l) => l.code), [0, 1, 2]);
[["Awa", 40], ["Koffi", 8], ["Ama", 16]].forEach(([nom, age], i) => { E.repondre("nom_membre", [i], nom); E.repondre("age", [i], age); });
verifier("titres des lignes", E.lignes(n("membres"), []).map((l) => l.titre), ["Awa", "Koffi", "Ama"]);
verifier("substitution", E.substituer(n("age").texte, n("age"), [1]), "Quel âge a Koffi ?");
verifier("condition dans le roster", [0, 1, 2].map((i) => E.actif(n("scolarise"), [i])), [false, true, true]);
verifier("macro dans une condition", [0, 1, 2].map((i) => E.actif(n("profession"), [i])), [true, false, false]);
verifier("variable de roster", E.valeur(n("nb_adultes"), []), 1);
verifier("question liée filtrée par @current", E.options(n("repondant"), []).map((o) => o.libelle), ["Awa", "Ama"]);
verifier("règle critique respectée", E.reglesEnEchec(), []);
E.repondre("age", [0], 12);
verifier("règle critique en échec", E.reglesEnEchec().map((r) => r.nom), ["chef_present"]);
E.repondre("taille_menage", [], 2);
verifier("ligne supprimée : réponses retirées", E.reponse(n("nom_membre"), [2]), null);
E.repondre("pieces", [], [[1, "Salon"], [2, "Chambre"]]);
verifier("roster liste (tableau)", E.lignes(n("r_pieces"), []).map((l) => [l.code, l.titre]), [[1, "Salon"], [2, "Chambre"]]);
verifier("roster fixe", E.lignes(n("r_repas"), []).length, 3);
E.repondre("aliments", [2], { Yes: [1, 3], No: [2] });
verifier("oui/non : manquants", E.valeur(n("aliments"), [2]).Missing, [4]);
verifier("filtre @optioncode", E.options(n("sources_eau"), []).map((o) => o.code), [2, 3, 4, 5]);
E.repondre("equipements", [], [3]);
verifier("filtre @optioncode (Contains)", E.options(n("sources_eau"), []).map((o) => o.code), [1, 2, 3, 4, 5]);
E.repondre("sources_eau", [], [1, 4]);
E.repondre("equipements", [], [2]);
verifier("filtre : choix retiré", E.reponse(n("sources_eau"), []), [4]);
E.repondre("depense", [], 70);
verifier("table de correspondance", E.messages(n("depense"), []).map((m) => m.texte), ["Montant hors limites"]);
E.repondre("type_toit", [], 99);
verifier("condition « Autre »", E.actif(n("toit_autre"), []), true);
E.langue = "English";
verifier("traduction du texte", E.texte(n("taille_menage"), "texte", "?") !== "?", true);
verifier("aucune expression non prise en charge", Array.from(E.alertes.values()).map((m) => Array.from(m.values())), []);

console.log(`${essais - echecs}/${essais} vérifications de l'aperçu réussies`);
if (echecs) process.exit(1);
