// Banc d'essai de l'aperçu : fonctions de Survey Solutions et logique de l'entretien, sans navigateur.
// Lancé par tests/apercu_banc.py : node tests/apercu_banc.mjs modele.json
// Les résultats attendus viennent du code source de Survey Solutions (LevelFunctions, ExpressionExtensions,
// SubstitutionText, AnswerUtils, RosterManager, InterviewTreeQuestion).
import { createRequire } from "module";
import { readFileSync } from "fs";

const require = createRequire(import.meta.url);
const { Expr, Entretien } = require("../excel2suso/moteur/ressources/apercu.js");
let echecs = 0, essais = 0;
function verifier(libelle, obtenu, attendu) {
  essais++;
  const ok = typeof attendu === "number" && typeof obtenu === "number" && !Number.isInteger(attendu)
    ? Math.abs(obtenu - attendu) < 1e-6 * Math.max(1, Math.abs(attendu))
    : JSON.stringify(obtenu) === JSON.stringify(attendu);
  if (!ok) { echecs++; console.log("ÉCHEC", libelle, "— obtenu", JSON.stringify(obtenu), "attendu", JSON.stringify(attendu)); }
}

// ================================================================ 1. fonctions, hors questionnaire
const seul = new Entretien({ sections: [], tables: {} });
function calc(source) {
  try { return Expr.evaluer(Expr.analyser(source), seul.env(null, [])); } catch (e) { return "ERREUR " + e.message; }
}
const RAYON = 6372800, RAD = Math.PI / 180;
for (const [source, attendu] of [
  // LevelFunctions
  ["IsAnswered(\"  \")", false], ["IsAnswered(\"a\")", true], ["IsAnswered((int?)null)", false],
  ["IsAnswered(new GeoLocation(0, 0, 0, 0))", false], ["IsAnswered(new GeoLocation(5.3, -4, 10, 0))", true],
  ["IsAnswered(new int[]{})", false],
  ["FullYearsBetween(new DateTime(2000, 5, 10), new DateTime(2027, 5, 9))", 26],
  ["FullYearsBetween(new DateTime(2000, 5, 10), new DateTime(2027, 5, 10))", 27],
  ["FullYearsBetween(new DateTime(2028, 1, 1), new DateTime(2027, 1, 1))", -9998],
  ["FullYearsBetween(null, new DateTime(2027, 1, 1))", -9999],
  ["new DateTime(2027, 6, 30).FullYearsSince(new DateTime(2000, 7, 1))", 26],
  ["DaysBetweenDates(new DateTime(2027, 1, 1), new DateTime(2027, 3, 1))", 59],
  ["DaysBetweenDates(new DateTime(2027, 3, 1), new DateTime(2027, 1, 1))", -9998],
  ["DaysInMonth(new DateTime(2028, 2, 10))", 29], ["DaysInMonth(1527)", 31],
  ["CenturyMonthCode(3, 2027)", 1527], ["CenturyMonthCode(13, 2027)", -1], ["CenturyMonthCode(3, 1899)", -1],
  ["YearOfCmc(1527)", 2027], ["MonthOfCmc(1527)", 3], ["YearOfCmc(1524)", 2026], ["MonthOfCmc(1524)", 12],
  ["IsDate(2027, 2, 29)", false], ["IsDate(2028, 2, 29)", true], ["IsDate(2027, 13, 1)", false],
  ["IsMilitaryTime(\"0630\")", true], ["IsMilitaryTime(\"06:30\")", false], ["IsMilitaryTime(\"2460\")", false],
  ["IsMilitaryTimeZ(\"2315Z\")", true], ["IsMilitaryTimeZ(\"2315\")", false],
  ["BracketIndexLeft(5, 1, 5, 10)", 1], ["BracketIndexRight(5, 1, 5, 10)", 2], ["BracketIndexLeft(50, 1, 5, 10)", 3],
  ["Bmi(70, 1.75)", 70 / (1.75 * 1.75)], ["Bmi(null, 1.75) == null", true],
  ["CountValue(1, 1, 2, 1, null)", 2], ["Concat(\"a\", \"b\", \"c\")", "abc"],
  ["SelectKish1949(8, 6)", 6], ["SelectKish1949(8, 9)", 6], ["SelectKish1949(9, 3)", -9998], ["SelectKish1949(1, 0)", -9997],
  ["SelectKishIlo(130, 4)", 1], ["SelectKishIlo(7, 9)", 4], ["SelectKishIlo(25, 3)", 3],
  // ExpressionExtensions et Extensions
  ["InRange(5, 1, 10)", true], ["InRange((int?)null, 1, 10)", false], ["5.InRange(6, 10)", false],
  ["new DateTime(2027, 1, 5).InRange(new DateTime(2027, 1, 1), new DateTime(2027, 1, 31))", true],
  ["InList(2, 1, 2, 3)", true], ["\"b\".InList(\"a\", \"b\")", true], ["InList(4, 1, 2, 3)", false],
  ["IsNoneOf((int?)null, 1, 2)", true], ["IsNoneOf(3, 1, 2)", true], ["IsNoneOf(1, 1, 2)", false],
  ["new[]{1, 2}.ContainsAny()", true], ["new int[]{}.ContainsAny(1)", false], ["new int[]{}.ContainsAll()", false],
  ["new[]{1, 2, 3}.ContainsAll(1, 3)", true], ["new[]{1, 2}.ContainsAll(1, 3)", false],
  ["new[]{1, 2}.ContainsOnly(2, 1)", true], ["new[]{1, 2, 3}.ContainsOnly(2, 1)", false],
  ["new[]{1, 2}.ContainsAnyOtherThan(1)", true], ["new[]{1}.ContainsAnyOtherThan(1)", false],
  ["new[]{1, 2, 3}.CountValues(2, 3, 4)", 2], ["ContainsAny(new[]{1, 2}, 2)", true],
  ["\"abcdef\".Left(2)", "ab"], ["\"abcdef\".Right(10)", "abcdef"], ["\"abcdef\".Right(2)", "ef"], ["\"abc\".Left(-1)", ""],
  ["\"AB12\".IsLike(\"AB??\")", true], ["\"ABC123\".IsLike(\"AB*3\")", true], ["\"ABC124\".IsLike(\"AB*3\")", false],
  ["\"Hello, world.\".IsAlphaLatinOrDelimiter()", true], ["\"Élan\".IsAlphaLatin()", false], ["\"1101\".ConsistsOf(\"01\")", true],
  ["\"12\".IsIntegerNumber()", true], ["\"1.5e3\".IsNumber()", true], ["\"abc\".IsNumber()", false],
  ["IsValidEmail(\"a.b@exemple.org\")", true], ["IsValidEmail(\"a@b\")", false], ["IsValidEmail(\"a b@c.org\")", false],
  ["new GeoLocation(0, 0, 0, 0).GpsDistance(0, 1)", RAYON * RAD], ["new GeoLocation(0, 0, 0, 0).GpsDistanceKm(new GeoLocation(0, 1, 0, 0))", RAYON * RAD / 1000],
  ["new GeoLocation(5.3, -4, 10, 0).InRectangle(6, -5, 5, -3)", true], ["new GeoLocation(7, -4, 10, 0).InRectangle(6, -5, 5, -3)", false],
  ["((bool?)null).IsMissing()", true],
]) verifier(source, calc(source), attendu);

// ================================================================ 2. le questionnaire du banc
const M = JSON.parse(readFileSync(process.argv[2], "utf8"));
const E = new Entretien(M);
const N = (nom) => { if (!E.parNom[nom]) throw new Error("inconnu : " + nom); return E.parNom[nom]; };
const R = (nom, val, rv = []) => E.repondre(N(nom), rv, val);
const V = (nom, rv = []) => E.valeur(N(nom), rv);
const A = (nom, rv = []) => E.actif(N(nom), rv);
const MSG = (nom, rv = []) => E.messages(N(nom), rv).map((m) => (m.grave ? "E: " : "A: ") + m.texte);
const X = (source, rv = [], noeud = null) => {
  try { return Expr.evaluer(Expr.analyser(source), E.env(noeud, rv)); } catch (e) { return "ERREUR " + e.message; }
};
const SUB = (nom, rv = []) => E.substituer(N(nom).texte, N(nom), rv);
const OPT = (nom, rv = []) => E.options(N(nom), rv).map((o) => [o.code, o.libelle]);
const LIGNES = (nom, rv = []) => E.lignes(N(nom), rv).map((l) => [l.code, l.titre]);
verifier("aucune alerte de l'aperçu au départ", [...E.alertes.values()].map((m) => [...m.values()]).flat(), []);

// ---- 2.1 types de questions
verifier("choix multiple sans réponse = ensemble vide", V("cm_ordre"), []);
verifier("variable booléenne sur un ensemble vide", V("v_bool"), false);
verifier("texte statique conditionnel désactivé", A("ts_html"), false);
R("d_poids", 160);
verifier("avertissement seul", MSG("d_poids"), ["A: poids élevé, vérifiez"]);
R("d_poids", 400);
verifier("erreur et avertissement", MSG("d_poids"), ["E: Poids impossible", "A: poids élevé, vérifiez"]);
R("d_poids", 120);
verifier("validation d'un texte statique", MSG("ts_html"), ["E: Texte statique : poids ≥ 100"]);
R("d_poids", 60.5);
verifier("texte statique valide", MSG("ts_html"), []);
verifier("variable décimale", V("v_double"), 15.125);
verifier("substitution dans un texte statique", SUB("ts_html").endsWith(": 60.5 kg"), true);
R("e_special", -98);
verifier("valeur spéciale : la validation passe", MSG("e_special"), []);
verifier("valeur spéciale substituée par son libellé", E.substituer("%e_special%", N("x_resume"), []), "Refus");
R("e_special", 130);
verifier("validation d'un entier", MSG("e_special"), ["E: Âge entre 0 et 120 ans"]);
R("e_nombre", 1234567);
verifier("variable entière", V("v_long"), 2469134);
verifier("substitution d'un nombre sans séparateur (comme la tablette)", E.substituer("%v_long%", N("x_resume"), []), "2469134");
R("t_courriel", "awa@exemple");
verifier("IsValidEmail en validation", MSG("t_courriel"), ["E: Adresse invalide"]);
R("t_courriel", "awa@exemple.ci");
verifier("IsValidEmail valide", MSG("t_courriel"), []);
R("cu_simple", 1);
verifier("filtre : D permis si « Un »", OPT("cm_filtre").map((o) => o[0]), [1, 2, 3, 4]);
R("cm_filtre", [1, 4]);
R("cu_simple", 2);
verifier("filtre : D retiré des options", OPT("cm_filtre").map((o) => o[0]), [1, 2, 3]);
verifier("réponse devenue impossible retirée", V("cm_filtre"), [1]);
verifier("cascade : sans parent, aucune ville", OPT("cu_ville"), []);
R("cu_combo", 4);
verifier("cascade : villes du pays", OPT("cu_ville").map((o) => o[0]), [41, 42, 43]);
R("cu_ville", 42);
R("cu_combo", 1);
verifier("cascade : la ville d'un autre pays est effacée", V("cu_ville"), null);
R("cm_ordre", [3, 1]);
verifier("choix multiple ordonné : ordre de saisie", V("cm_ordre"), [3, 1]);
verifier("substitution d'un choix multiple ordonné", E.substituer("%cm_ordre%", N("x_resume"), []), "C, A");
R("cm_ordre", [2]);
verifier("variable booléenne", V("v_bool"), true);
R("yn", { Yes: [2], No: [1] });
verifier("oui/non : Yes, No, Missing, All", X("yn.Yes.Length == 1 && yn.No.Contains(1) && yn.Missing.Length == 1 && yn.All.Length == 3"), true);
verifier("oui/non : indexeur yn[code]", [X("yn[2]"), X("yn[1]"), X("yn[3]")], [true, false, null]);
verifier("oui/non : IsYes / IsNo / IsMissing", X("yn[2].IsYes() && yn[1].IsNo() && yn[3].IsMissing()"), true);
verifier("substitution d'un oui/non (oui|non)", E.substituer("%yn%", N("x_resume"), []), "Électricité|Eau");
R("l_items", [[1, "Awa"], [2, "Ali"]]);
verifier("liste : Value et Text", X("l_items.Length == 2 && l_items[0].Text == \"Awa\" && l_items[1].Value == 2 && l_items[1].Item2 == \"Ali\""), true);
verifier("substitution d'une liste", E.substituer("%l_items%", N("x_resume"), []), "Awa, Ali");
R("dt_simple", "2027-01-15T00:00:00");
verifier("variable date", Expr.formatDate(V("v_date"), false), "22/01/2027");
verifier("substitution d'une date (AAAA-MM-JJ)", E.substituer("%dt_simple% / %v_date%", N("x_resume"), []), "2027-01-15 / 2027-01-22");
R("dt_heure", "2027-01-15T08:05:09");
verifier("substitution d'un horodatage", E.substituer("%dt_heure%", N("x_resume"), []), "2027-01-15 08:05:09");
R("g_point", { Latitude: 0, Longitude: 0, Accuracy: 0, Altitude: 0 });
verifier("GPS à zéro = sans réponse", X("IsAnswered(g_point)"), false);
R("g_point", { Latitude: 5.3364, Longitude: -4.0267, Accuracy: 12, Altitude: 18, Timestamp: "2027-01-15T10:00:00" });
verifier("GPS : propriétés", X("g_point.Latitude > 5 && g_point.Accuracy <= 15 && g_point.Altitude == 18 && g_point.Timestamp.Value.Year == 2027"), true);
verifier("GPS : GpsDistance vers un point", X("Math.Round(g_point.GpsDistance(5.3364, -4.0167))"),
  Math.round(2 * RAYON * Math.asin(Math.sqrt(Math.cos(5.3364 * RAD) ** 2 * Math.sin(0.01 * RAD / 2) ** 2))));
verifier("substitution d'un point GPS", E.substituer("%g_point%", N("x_resume"), []), "5.3364,-4.0267[12]18");
R("geo_surface", { Area: 1500, Length: 160, PointsCount: 4 });
verifier("géographie : Area, Length, PointsCount", X("geo_surface.Area > 1000 && geo_surface.Length == 160 && geo_surface.PointsCount == 4"), true);
R("au_son", { nom: "son.m4a", duree: 5 });
verifier("audio : durée et réponse", X("IsAnswered(au_son) && au_son.Length.TotalSeconds == 5"), true);
R("ph_photo", { nom: "facade.jpg" });
verifier("photo : nom du fichier", X("ph_photo"), "facade.jpg");
R("cb_code", "CI-0042");
verifier("code-barres", X("cb_code.StartsWith(\"CI\")"), true);
R("t_masque", "12-AB");
verifier("variable texte (concaténation d'un nombre)", V("v_texte"), "12-AB/2");

// ---- 2.2 conditions et groupes
verifier("groupe désactivé sans réponse", [A("k_groupe"), A("k_dans"), A("k_grise"), A("k_masquee")], [false, false, false, false]);
verifier("IsSectionAnswered sur un groupe désactivé", V("k_sec_ok"), true);
verifier("EnabledQuestionsCount : questions de l'enquêteur activées", V("k_sec_nb"), 3);
R("k_mode", 1);
verifier("groupe activé", [A("k_groupe"), A("k_dans"), A("k_grise")], [true, true, true]);
verifier("IsSectionAnswered : question sans réponse", V("k_sec_ok"), false);
verifier("EnabledQuestionsCount après activation", V("k_sec_nb"), 6);
R("k_dans", "oui");
verifier("IsSectionAnswered : tout est répondu", V("k_sec_ok"), true);
R("k_dans", "   ");
verifier("texte blanc = sans réponse (IsAnswered)", V("k_sec_ok"), false);
const bilanCond = E.bilanSection(N("s_cond"), {});
verifier("bilan : question critique sans réponse", bilanCond.critiques.map((c) => c.n.v), ["k_critique"]);
verifier("bilan : questions du superviseur et cachées exclues", bilanCond.questions, 6);
verifier("bilan vu du superviseur", E.bilanSection(N("s_cond"), { superviseur: true, cachees: true }).questions, 8);
R("k_critique", -1);
verifier("question critique invalide", E.bilanSection(N("s_cond"), {}).critiques.map((c) => c.texte), ["Doit être positif"]);
R("k_mode", 2);
verifier("réponse d'une question désactivée ignorée", X("k_dans"), null);
R("k_mode", 1);
verifier("réponse gardée quand la question se réactive", X("k_dans"), "   ");

// ---- 2.3 rosters
R("r_nb", 3);
verifier("roster numérique : codes 0, 1, 2 ; titre attendu", LIGNES("r_pers"), [[0, "Ligne 1"], [1, "Ligne 2"], [2, "Ligne 3"]]);
verifier("%rostertitle% sans titre", E.substituer("%rostertitle%", N("r_age"), [0]), "[...]");
["Awa", "Ali", "Ina"].forEach((nom, i) => R("r_nom", nom, [i]));
[30, 12, 45].forEach((age, i) => R("r_age", age, [i]));
verifier("titres tirés de la question titre", LIGNES("r_pers"), [[0, "Awa"], [1, "Ali"], [2, "Ina"]]);
verifier("@rowcode / @rowindex", [V("r_code", [1]), V("r_index", [2])], [1, 2]);
verifier("Sum et Count sur un roster, macro", [V("r_somme"), V("r_adultes")], [87, 2]);
verifier("substitution d'une question du roster", SUB("r_age", [1]), "Âge de Ali");
verifier("roster imbriqué à liste fixe", LIGNES("r_enf", [0]), [[1, "Filles"], [2, "Garçons"]]);
verifier("titre d'un roster imbriqué", E.substituer(N("r_enf").texte, N("r_enf"), [0]), "Enfants de Awa");
verifier("%rostertitle% dans un roster imbriqué", SUB("r_enf_nb", [0, 1]), "Nombre de Filles");
R("r_enf_nb", 2, [0, 1]);
verifier("expression vers un roster imbriqué", X("r_pers.Sum(p => p.r_enf.Sum(e => e.r_enf_nb ?? 0))"), 2);
verifier("question liée filtrée (@current)", OPT("r_lie"), [[[0], "Awa"], [[2], "Ina"]]);
R("r_lie", [2]);
verifier("substitution d'une question liée", E.substituer("%r_lie%", N("x_resume"), []), "Ina");
R("r_age", 10, [2]);
verifier("réponse liée retirée quand le filtre l'exclut", V("r_lie"), null);
verifier("liée à un roster : titres des lignes", OPT("r_lie_roster"), [[[0], "Awa"], [[1], "Ali"], [[2], "Ina"]]);
R("r_lie_roster", [[0], [2]]);
R("r_nb", 2);
verifier("lignes supprimées : réponses liées retirées", V("r_lie_roster"), [[0]]);
verifier("lignes supprimées : réponses du roster effacées", E.reponse(N("r_nom"), [2]), null);
R("r_nb", 4);
verifier("ligne recréée vide", [LIGNES("r_pers")[2], E.reponse(N("r_nom"), [2])], [[2, "Ligne 3"], null]);
verifier("liée à un roster : ligne sans titre exclue", OPT("r_lie_roster").map((o) => o[1]), ["Awa", "Ali"]);
R("r_nb", -1);
verifier("taille négative : aucune ligne", LIGNES("r_pers"), []);
R("r_nb", 2);
R("r_biens", [3, 1]);
verifier("roster d'un choix multiple : ordre des options", LIGNES("r_r_biens"), [[1, "Vélo"], [3, "Voiture"]]);
verifier("%rostertitle% d'un choix multiple", SUB("r_valeur", [3]), "Valeur : Voiture");
R("r_valeur", 500, [3]);
R("r_yn", { Yes: [3, 2], No: [1] });
verifier("roster d'un oui/non : les « oui »", LIGNES("r_r_yn"), [[2, "Riz"], [3, "Manioc"]]);
R("r_lst", [[1, "Nord"], [2, "Sud"]]);
verifier("roster d'une liste", LIGNES("r_r_lst"), [[1, "Nord"], [2, "Sud"]]);
verifier("roster conditionnel", A("r_r_lst"), true);
verifier("liée à une liste : éléments de la liste", OPT("r_lie_liste"), [[1, "Nord"], [2, "Sud"]]);
R("r_lie_liste", 2);
verifier("liée à une liste : réponse entière", [X("r_lie_liste == 2"), E.substituer("%r_lie_liste%", N("x_resume"), [])], [true, "Sud"]);
R("r_lst", [[1, "Nord"]]);
verifier("liée à une liste : élément supprimé, réponse retirée", V("r_lie_liste"), null);
R("r_nb", 0);
verifier("roster conditionnel désactivé", A("r_r_lst"), false);
R("r_nb", 2);

// ---- 2.4 expressions, tables, substitutions
verifier("erreur d'exécution dans une validation = condition non remplie", MSG("x_err"), ["E: Année manquante ou trop ancienne"]);
verifier("erreur d'exécution dans un filtre = option exclue", OPT("x_filtre"), []);
verifier("opérateurs sur null (comme C#)", [X("(int?)null + 1 == null"), X("(int?)null > 5"), X("(int?)null == null"), X("!((int?)null < 5)")], [true, false, true, true]);
R("x_annee", 2000);
verifier("validation sans erreur d'exécution", MSG("x_err"), []);
verifier("filtre sans erreur d'exécution", OPT("x_filtre").map((o) => o[0]), [1, 2]);
verifier("FullYearsBetween dans une variable", V("x_age"), 26);
verifier("table de correspondance", V("x_table"), 80);
verifier("substitution de variables (booléen, date)", E.substituer("%v_bool% %v_date%", N("x_resume"), []), "True 2027-01-22");
verifier("variable désactivée substituée par [...]", (R("x_annee", null), E.substituer("%x_age%", N("x_resume"), [])), "[...]");

// ---- 2.5 règles critiques, traductions, sauvegarde
const E2 = new Entretien(M);
verifier("règle critique en échec", E2.reglesEnEchec().map((r) => r.nom), ["regle_poids"]);
verifier("règle critique satisfaite", E.reglesEnEchec(), []);
E2.langue = "English";
verifier("traduction : titre de section", E2.texte(E2.parNom.s_types, "texte", "Types de questions"), "Question types");
verifier("traduction : titre de groupe", E2.texte(E2.parNom.k_groupe, "texte", "Groupe conditionnel"), "Conditional group");
verifier("traduction : modalité", E2.libelleOption(E2.parNom.cu_simple, 1), "One");
verifier("traduction : liste de catégories", E2.libelleOption(E2.parNom.cu_combo, 4), "Ivory Coast");
verifier("traduction : liste fixe d'un roster", E2.lignes(E2.parNom.r_enf, [0]).map((l) => l.titre), ["Girls", "Garçons"]);
verifier("traduction : valeur spéciale", E2.libelleSpeciale(E2.parNom.e_special, [-98, "Refus"]), "Refused");
E2.repondre(E2.parNom.d_poids, [], 400);
verifier("traduction : message de validation", E2.messages(E2.parNom.d_poids, []).map((m) => m.texte)[0], "Impossible weight");
verifier("traduction : instruction", E2.texte(E2.parNom.k_instr, "instruction", "x"), "Interviewer instruction");
E2.repondre(E2.parNom.d_poids, [], null);
verifier("traduction : message d'une règle", E2.reglesEnEchec().map((r) => r.texte), ["Weight is required"]);
verifier("traduction : titre du questionnaire", E2.tr("|titre", "x"), "Test bench");
const E3 = new Entretien(M);
E3.importer(JSON.parse(JSON.stringify(E.exporter())));
verifier("sauvegarde et reprise des réponses", [E3.valeur(E3.parNom.r_lst, []), E3.valeur(E3.parNom.v_long, []), E3.valeur(E3.parNom.cm_ordre, []),
  E3.valeur(E3.parNom.yn, []).Yes, E3.valeur(E3.parNom.r_valeur, [3])], [V("r_lst"), 2469134, [2], [2], V("r_valeur", [3])]);
verifier("aucune alerte de l'aperçu après le scénario", [...E.alertes.values()].map((m) => [...m.values()]).flat(), []);

console.log(`${essais - echecs}/${essais} vérifications du banc d'essai réussies`);
if (echecs) process.exit(1);
