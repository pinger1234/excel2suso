/* excel2suso — aperçu interactif du questionnaire, comme le Testeur web du Designer.
   Page autonome, sans réseau : le modèle du questionnaire (JSON produit par excel2suso/moteur/apercu.py) est
   joint à la page. Trois parties :
     1. Expr      : lecture et évaluation des expressions C# de Survey Solutions (sous-ensemble courant) ;
     2. Entretien : réponses, conditions, variables, rosters, validations, substitutions (sans DOM) ;
     3. Interface : rendu à la manière de l'application Interviewer.
   Sous Node (tests), seules les parties 1 et 2 servent : module.exports = { Expr, Entretien }. */
(function () {
  "use strict";

  // ================================================================ 1. expressions
  class NonPrisEnCharge extends Error {}   // limite de l'aperçu (pas du questionnaire)
  class ErreurExecution extends Error {}   // erreur à l'exécution, comme sur la tablette

  const TYPES = { int: "int", long: "int", short: "int", byte: "int", uint: "int", ulong: "int", double: "double",
    decimal: "double", float: "double", string: "string", bool: "bool", DateTime: "date", object: "object", char: "string" };
  const CLASSES = new Set(["Math", "DateTime", "string", "String", "Convert", "Int32", "Int64", "Double", "Decimal",
    "MidpointRounding", "Regex", "Enumerable", "TimeSpan", "DayOfWeek", "int", "long", "double", "decimal", "bool"]);
  const OPS2 = ["=>", "==", "!=", "<=", ">=", "&&", "||", "??", "?.", "<<", ">>"];
  const OPS1 = "+-*/%<>!?:.,()[]{}&|^~=";

  function lexer(s) {
    const out = [];
    let i = 0;
    while (i < s.length) {
      const c = s[i], p = i;
      if (/\s/.test(c)) { i++; continue; }
      if (c === "/" && s[i + 1] === "/") { while (i < s.length && s[i] !== "\n") i++; continue; }
      if (c === "/" && s[i + 1] === "*") { const f = s.indexOf("*/", i + 2); i = f < 0 ? s.length : f + 2; continue; }
      if (/[0-9]/.test(c) || (c === "." && /[0-9]/.test(s[i + 1] || ""))) {
        const m = /^(?:\d+\.\d+|\.\d+|\d+)(?:[eE][+-]?\d+)?/.exec(s.slice(i));
        let j = i + m[0].length;
        const suf = /^[mMdDfFlLuU]{0,2}/.exec(s.slice(j))[0];
        j += suf.length;
        out.push({ t: "num", v: parseFloat(m[0]), int: !/[.eE]/.test(m[0]) && !/[mMdDfF]/.test(suf), p: p });
        i = j;
        continue;
      }
      if (c === "@" && s[i + 1] === '"') {
        let j = i + 2, v = "";
        for (;;) {
          if (j >= s.length) throw new NonPrisEnCharge("chaîne non fermée");
          if (s[j] === '"') { if (s[j + 1] === '"') { v += '"'; j += 2; continue; } break; }
          v += s[j++];
        }
        out.push({ t: "str", v: v, p: p });
        i = j + 1;
        continue;
      }
      if (c === '"' || c === "'") {
        let j = i + 1, v = "";
        const echappes = { n: "\n", t: "\t", r: "\r", 0: "\0", "\\": "\\", '"': '"', "'": "'" };
        for (;;) {
          if (j >= s.length) throw new NonPrisEnCharge("chaîne non fermée");
          if (s[j] === c) break;
          if (s[j] === "\\") {
            const e = s[j + 1];
            if (e === "u") { v += String.fromCharCode(parseInt(s.substr(j + 2, 4), 16)); j += 6; continue; }
            v += echappes[e] !== undefined ? echappes[e] : e;
            j += 2;
            continue;
          }
          v += s[j++];
        }
        out.push({ t: "str", v: v, p: p });
        i = j + 1;
        continue;
      }
      if (c === "$" && s[i + 1] === '"') throw new NonPrisEnCharge("chaînes interpolées $\"…\"");
      if (/[A-Za-z_]/.test(c)) {
        const m = /^[A-Za-z_][A-Za-z0-9_]*/.exec(s.slice(i));
        out.push({ t: "id", v: m[0], p: p });
        i += m[0].length;
        continue;
      }
      if (c === "@" && /[A-Za-z_]/.test(s[i + 1] || "")) {
        const m = /^[A-Za-z_][A-Za-z0-9_]*/.exec(s.slice(i + 1));
        out.push({ t: "at", v: m[0], p: p });
        i += 1 + m[0].length;
        continue;
      }
      const deux = s.substr(i, 2);
      if (OPS2.indexOf(deux) >= 0) { out.push({ t: "op", v: deux, p: p }); i += 2; continue; }
      if (OPS1.indexOf(c) >= 0) { out.push({ t: "op", v: c, p: p }); i++; continue; }
      throw new NonPrisEnCharge("caractère inattendu « " + c + " »");
    }
    out.push({ t: "fin", p: s.length });
    return out;
  }

  const NIVEAUX = [["||"], ["&&"], ["|"], ["^"], ["&"], ["==", "!="], ["<", ">", "<=", ">="], ["<<", ">>"], ["+", "-"],
    ["*", "/", "%"]];

  class Analyseur {
    constructor(source) { this.k = lexer(source); this.i = 0; }
    voir(d) { return this.k[this.i + (d || 0)]; }
    estOp(v, d) { const t = this.voir(d); return t && t.t === "op" && t.v === v; }
    prendre(v) { if (this.estOp(v)) { this.i++; return true; } return false; }
    attendre(v) { if (!this.prendre(v)) throw new NonPrisEnCharge("« " + v + " » attendu"); }
    ident() {
      const t = this.voir();
      if (t.t !== "id") throw new NonPrisEnCharge("nom attendu");
      this.i++;
      return t.v;
    }
    tout() {
      const e = this.expr();
      if (this.voir().t !== "fin") throw new NonPrisEnCharge("suite inattendue à la position " + this.voir().p);
      return e;
    }
    expr() {
      const t = this.voir();
      if (t.t === "id" && this.estOp("=>", 1)) { this.i += 2; return { k: "lam", ps: [t.v], b: this.expr() }; }
      if (this.estOp("(")) {               // (x, y) => …
        let j = 1;
        const ps = [];
        while (this.voir(j).t === "id") { ps.push(this.voir(j).v); j++; if (this.estOp(",", j)) j++; else break; }
        if (this.estOp(")", j) && this.estOp("=>", j + 1)) { this.i += j + 2; return { k: "lam", ps: ps, b: this.expr() }; }
      }
      return this.conditionnel();
    }
    conditionnel() {
      const c = this.coalescence();
      if (this.prendre("?")) {
        const a = this.expr();
        this.attendre(":");
        return { k: "cond", c: c, a: a, b: this.expr() };
      }
      return c;
    }
    coalescence() {
      const g = this.binaire(0);
      if (this.prendre("??")) return { k: "bin", op: "??", l: g, r: this.coalescence() };
      return g;
    }
    binaire(niv) {
      if (niv === NIVEAUX.length) return this.unaire();
      let g = this.binaire(niv + 1);
      for (;;) {
        const t = this.voir();
        if (t.t === "op" && NIVEAUX[niv].indexOf(t.v) >= 0) {
          this.i++;
          g = { k: "bin", op: t.v, l: g, r: this.binaire(niv + 1) };
        } else if (niv === 6 && t.t === "id" && (t.v === "is" || t.v === "as")) {
          throw new NonPrisEnCharge("opérateur « " + t.v + " »");
        } else return g;
      }
    }
    unaire() {
      if (this.prendre("!")) return { k: "un", op: "!", e: this.unaire() };
      if (this.prendre("-")) return { k: "un", op: "-", e: this.unaire() };
      if (this.prendre("+")) return this.unaire();
      if (this.prendre("~")) throw new NonPrisEnCharge("opérateur ~");
      if (this.estOp("(") && this.voir(1).t === "id" && TYPES[this.voir(1).v]) {
        const nul = this.estOp("?", 2);
        if (this.estOp(")", nul ? 3 : 2)) {
          const ty = this.voir(1).v;
          this.i += nul ? 4 : 3;
          return { k: "cast", ty: ty, nul: nul, e: this.unaire() };
        }
      }
      return this.postfixe(this.primaire());
    }
    postfixe(e) {
      for (;;) {
        if (this.estOp(".") || this.estOp("?.")) {
          const nc = this.voir().v === "?.";
          this.i++;
          const n = this.ident();
          if (this.estOp("<") && this.voir(1).t === "id" && this.estOp(">", 2) && this.estOp("(", 3)) this.i += 3;
          if (this.estOp("(")) e = { k: "appel", o: e, n: n, a: this.args(), nc: nc };
          else e = { k: "mem", o: e, n: n, nc: nc };
        } else if (this.estOp("(") && e.k === "id") {
          e = { k: "appel", o: null, n: e.n, a: this.args() };
        } else if (this.prendre("[")) {
          const ix = this.expr();
          this.attendre("]");
          e = { k: "idx", o: e, i: ix };
        } else return e;
      }
    }
    args() {
      this.attendre("(");
      const a = [];
      if (this.prendre(")")) return a;
      for (;;) {
        a.push(this.expr());
        if (this.prendre(")")) return a;
        this.attendre(",");
      }
    }
    elements() {
      this.attendre("{");
      const a = [];
      if (this.prendre("}")) return a;
      for (;;) {
        a.push(this.expr());
        if (this.prendre("}")) return a;
        this.attendre(",");
      }
    }
    primaire() {
      const t = this.voir();
      if (t.t === "num") { this.i++; return { k: "lit", v: t.v, int: t.int }; }
      if (t.t === "str") { this.i++; return { k: "lit", v: t.v }; }
      if (t.t === "at") { this.i++; return { k: "at", n: t.v }; }
      if (t.t === "id") {
        this.i++;
        if (t.v === "true" || t.v === "false") return { k: "lit", v: t.v === "true" };
        if (t.v === "null") return { k: "lit", v: null };
        if (t.v === "self") return { k: "self" };
        if (t.v === "new") return this.nouveau();
        return { k: "id", n: t.v };
      }
      if (this.prendre("(")) {
        const e = this.expr();
        this.attendre(")");
        return e;
      }
      throw new NonPrisEnCharge(t.t === "fin" ? "expression incomplète" : "« " + t.v + " » inattendu");
    }
    nouveau() {
      if (this.prendre("[")) { this.attendre("]"); return { k: "tab", el: this.elements() }; }
      const ty = this.ident();
      if (this.prendre("<")) { let n = 1; while (n > 0) { if (this.voir().t === "fin") throw new NonPrisEnCharge("type générique"); if (this.prendre("<")) n++; else if (this.prendre(">")) n--; else this.i++; } }
      this.prendre("?");
      if (this.prendre("[")) { this.attendre("]"); return { k: "tab", el: this.elements() }; }
      const a = this.estOp("(") ? this.args() : [];
      if (this.estOp("{")) return { k: "tab", el: this.elements() };
      return { k: "new", ty: ty, a: a };
    }
  }

  function analyser(source) { return new Analyseur(String(source)).tout(); }

  // ---- valeurs
  function estDate(v) { return v instanceof Date; }
  function duree(ms) { return { __duree: ms }; }
  function egal(a, b) {
    if (a === null || a === undefined || b === null || b === undefined) return (a === null || a === undefined) && (b === null || b === undefined);
    if (estDate(a) && estDate(b)) return a.getTime() === b.getTime();
    if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every(function (x, i) { return egal(x, b[i]); });
    if (a instanceof Ligne && b instanceof Ligne) return a.rv.join(".") === b.rv.join(".");
    if (a.__duree !== undefined && b.__duree !== undefined) return a.__duree === b.__duree;
    return a === b;
  }
  function comparer(a, b) {
    if (estDate(a) && estDate(b)) return a.getTime() - b.getTime();
    if (a && a.__duree !== undefined && b && b.__duree !== undefined) return a.__duree - b.__duree;
    if (typeof a === "number" && typeof b === "number") return a - b;
    if (typeof a === "string" && typeof b === "string") return a < b ? -1 : a > b ? 1 : 0;
    throw new ErreurExecution("comparaison impossible entre " + typeLisible(a) + " et " + typeLisible(b));
  }
  function typeLisible(v) {
    if (v === null || v === undefined) return "une valeur vide";
    if (estDate(v)) return "une date";
    if (Array.isArray(v)) return "une liste";
    return typeof v === "number" ? "un nombre" : typeof v === "string" ? "un texte" : typeof v === "boolean" ? "un booléen" : "un objet";
  }
  function vrai(v) { return v === true; }
  function texteCs(v) {        // ToString() à la manière de C#
    if (v === null || v === undefined) return "";
    if (typeof v === "boolean") return v ? "True" : "False";
    if (typeof v === "number") return nombreCourt(v);
    if (estDate(v)) return formatDate(v, true);
    if (Array.isArray(v)) return "System.Array";
    return String(v);
  }
  function nombreCourt(x) {
    if (!isFinite(x)) return x > 0 ? "∞" : x < 0 ? "-∞" : "NaN";
    if (Number.isInteger(x)) return String(x);
    return String(parseFloat(x.toPrecision(15)));
  }
  function deux(n) { return (n < 10 ? "0" : "") + n; }
  function formatDate(d, heure) {
    const s = deux(d.getDate()) + "/" + deux(d.getMonth() + 1) + "/" + d.getFullYear();
    return heure ? s + " " + deux(d.getHours()) + ":" + deux(d.getMinutes()) : s;
  }
  function lireDate(s) {
    s = String(s || "").trim();
    let m = /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?)?/.exec(s);
    if (m) return new Date(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0));
    m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?$/.exec(s);
    if (m) return new Date(+m[3], +m[2] - 1, +m[1], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0));
    return null;
  }
  function arrondir(x, d, mode) {
    if (x === null || x === undefined) return null;
    const f = Math.pow(10, d || 0), v = x * f;
    let r;
    if (mode === "AwayFromZero") r = Math.sign(v) * Math.round(Math.abs(v));
    else {
      const fl = Math.floor(v), ecart = v - fl;
      if (Math.abs(ecart - 0.5) < 1e-9) r = fl % 2 === 0 ? fl : fl + 1;       // au pair le plus proche, comme C#
      else r = Math.round(v);
    }
    return r / f;
  }
  /* Fonctions de Survey Solutions, reprises de leur code source (LevelFunctions, ExpressionExtensions, Extensions)
     avec les mêmes cas limites : -9999 pour une date manquante, ensemble vide, etc. */
  function point(a, i) {        // un point GPS, ou deux nombres (latitude, longitude)
    return typeof a[i] === "number" ? { Latitude: a[i], Longitude: a[i + 1] } : a[i];
  }
  function distanceGps(a, b) {
    if (!a || !b) throw new ErreurExecution("GpsDistance sur un point GPS vide");
    const R = 6372800, rad = Math.PI / 180;        // rayon utilisé par Survey Solutions (formule de haversine)
    const dLat = (b.Latitude - a.Latitude) * rad, dLon = (b.Longitude - a.Longitude) * rad;
    const h = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(a.Latitude * rad) * Math.cos(b.Latitude * rad) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
  }
  function anneesPleines(d1, d2) {
    if (!estDate(d1) || !estDate(d2)) return -9999;
    if (d1 > d2) return -9998;
    let a = d2.getFullYear() - d1.getFullYear();
    if (d2.getMonth() < d1.getMonth() || (d2.getMonth() === d1.getMonth() && d2.getDate() < d1.getDate())) a--;
    return a;
  }
  function jourSeul(d) { return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours(), d.getMinutes(), d.getSeconds()); }
  function estRepondu(v) {
    if (v === null || v === undefined) return false;
    if (typeof v === "string") return v.trim() !== "";
    if (Array.isArray(v)) return v.length > 0;
    if (v.__yn) return v.Yes.length + v.No.length > 0;
    if (v.__gps) return !(v.Latitude === 0 && v.Longitude === 0 && !v.Accuracy && !v.Altitude);
    if (v.__audio) return !!v.FileName && v.Length.__duree > 0;
    return true;
  }
  function valeursListe(args) { return args.length === 1 && Array.isArray(args[0]) ? args[0] : args; }
  function choixMultiple(t) {
    if (t === null || t === undefined) return [];
    if (t.__yn) throw new ErreurExecution("question oui/non : utilisez .Yes, .No ou .Missing");
    return t;
  }
  function estDateValide(y, m, d) {
    if ([y, m, d].some(function (x) { return x === null || x === undefined || typeof x !== "number" || x !== Math.floor(x) || x < 0; })) return false;
    if (y < 1 || y > 9999) return false;
    const t = new Date(2000, 0, 1);
    t.setFullYear(y, m - 1, d);
    return t.getFullYear() === y && t.getMonth() === m - 1 && t.getDate() === d;
  }
  function anneeCmc(c) { return c < 0 ? -9999 : Math.floor((c - 1) / 12) + 1900; }
  function moisCmc(c) { return c < 0 ? -9999 : c - (anneeCmc(c) - 1900) * 12; }
  function joursDuMois(y, m) { return new Date(y, m, 0).getDate(); }
  function tranche(a, strict) {
    const x = a[0], cuts = valeursListe(a.slice(1));
    let c = 0;
    while (c < cuts.length && (strict ? x > cuts[c] : x >= cuts[c])) c++;
    return c;
  }
  function kish(t, ligne, h) { return t[ligne][h - 1]; }
  const KISH_1949 = [[1, 1, 1, 1, 1, 1], [1, 1, 1, 1, 2, 2], [1, 1, 1, 2, 2, 2], [1, 1, 2, 2, 3, 3], [1, 2, 2, 3, 4, 4],
    [1, 2, 3, 3, 3, 5], [1, 2, 3, 4, 5, 5], [1, 2, 3, 4, 5, 6]];
  const KISH_ILO = [[1, 1, 1, 1, 1, 1, 1, 1], [1, 2, 1, 2, 1, 2, 1, 2], [1, 2, 3, 1, 2, 3, 1, 2], [1, 2, 3, 4, 1, 2, 3, 4],
    [1, 2, 3, 4, 5, 3, 4, 5], [1, 2, 3, 4, 5, 6, 3, 6], [1, 2, 3, 4, 5, 6, 7, 4], [1, 2, 3, 4, 5, 6, 7, 8], [1, 2, 3, 4, 5, 6, 7, 8]];
  function texteRequis(s, nom) {
    if (s === null || s === undefined) throw new ErreurExecution(nom + " sur un texte vide");
    return String(s);
  }
  function compose(s, chars) {
    if (s === null || s === undefined || s === "") return true;
    for (const c of String(s)) if (chars.indexOf(c) < 0) return false;
    return true;
  }
  const LATIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
  function section(v, nom) {
    if (!v || !v.__section) throw new NonPrisEnCharge(nom + " attend le nom d'une section ou d'un sous-groupe");
    return v.__section();
  }
  const CAR_COURRIEL = "a-z0-9!#$%&'*+\\/=?^_`{|}~\\u00A0-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFEF-";
  const LETTRE_COURRIEL = "a-z\\u00A0-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFEF";
  const ALNUM_COURRIEL = "a-z0-9\\u00A0-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFEF";
  const MILIEU_COURRIEL = "a-z0-9\\-._~\\u00A0-\\uD7FF\\uF900-\\uFDCF\\uFDF0-\\uFFEF";
  const COURRIEL = new RegExp("^[" + CAR_COURRIEL + "]+(\\.[" + CAR_COURRIEL + "]+)*@(([" + ALNUM_COURRIEL + "]|[" + ALNUM_COURRIEL + "][" +
    MILIEU_COURRIEL + "]*[" + ALNUM_COURRIEL + "])\\.)+([" + LETTRE_COURRIEL + "]|[" + LETTRE_COURRIEL + "][" + MILIEU_COURRIEL + "]*[" +
    LETTRE_COURRIEL + "])\\.?$", "i");

  const GLOBALES = {
    IsAnswered: function (a) { return estRepondu(a[0]); },
    InRange: function (a) {
      if (a.slice(0, 3).some(function (x) { return x === null || x === undefined; })) return false;
      return comparer(a[0], a[1]) >= 0 && comparer(a[0], a[2]) <= 0;
    },
    InList: function (a) { return a.slice(1).some(function (x) { return egal(a[0], x); }); },
    IsNoneOf: function (a) {
      const v = valeursListe(a.slice(1));
      if (!v.length || a[0] === null || a[0] === undefined) return true;
      return !v.some(function (x) { return egal(a[0], x); });
    },
    CountValue: function (a) { return a.slice(1).filter(function (x) { return x !== null && x !== undefined && egal(x, a[0]); }).length; },
    CountValues: function (a) {
      const t = choixMultiple(a[0]), v = valeursListe(a.slice(1));
      if (!t.length) return 0;
      return v.filter(function (x) { return t.some(function (y) { return egal(x, y); }); }).length;
    },
    ContainsAny: function (a) { return METHODES_LISTE.ContainsAny(choixMultiple(a[0]), a.slice(1)); },
    ContainsAll: function (a) { return METHODES_LISTE.ContainsAll(choixMultiple(a[0]), a.slice(1)); },
    ContainsOnly: function (a) { return METHODES_LISTE.ContainsOnly(choixMultiple(a[0]), a.slice(1)); },
    ContainsAnyOtherThan: function (a) { return METHODES_LISTE.ContainsAnyOtherThan(choixMultiple(a[0]), a.slice(1)); },
    GpsDistance: function (a) { return distanceGps(a[0], point(a, 1)); },
    GpsDistanceKm: function (a) { return distanceGps(a[0], point(a, 1)) / 1000; },
    InRectangle: function (a) {
      const p = a[0];
      if (!p) throw new ErreurExecution("InRectangle sur un point GPS vide");
      return p.Latitude <= a[1] && p.Longitude >= a[2] && p.Latitude >= a[3] && p.Longitude <= a[4];
    },
    FullYearsBetween: function (a) { return anneesPleines(a[0], a[1]); },
    FullYearsSince: function (a) { return anneesPleines(a.length > 1 ? a[1] : null, a[0]); },
    DaysBetweenDates: function (a) {
      if (!estDate(a[0]) || !estDate(a[1])) return -9999;
      if (a[0] > a[1]) return -9998;
      return Math.floor((jourSeul(a[1]) - jourSeul(a[0])) / 864e5);
    },
    DaysInMonth: function (a) {
      if (estDate(a[0])) return joursDuMois(a[0].getFullYear(), a[0].getMonth() + 1);
      if (a[0] === null || a[0] === undefined) return -9999;
      if (typeof a[0] === "number") return a[0] < 0 ? -9999 : joursDuMois(anneeCmc(a[0]), moisCmc(a[0]));
      throw new ErreurExecution("DaysInMonth attend une date ou un code siècle-mois");
    },
    CenturyMonthCode: function (a) {
      const m = a[0], y = a[1];
      if (m === null || m === undefined || y === null || y === undefined) return -1;
      if (m !== Math.floor(m) || y !== Math.floor(y)) return -1;
      if (m < 1 || m > 12 || y < 1900) return -1;
      return (y - 1900) * 12 + m;
    },
    YearOfCmc: function (a) { return anneeCmc(a[0]); },
    MonthOfCmc: function (a) { return moisCmc(a[0]); },
    IsDate: function (a) {
      if (a.length >= 3) return estDateValide(a[0], a[1], a[2]);
      return lireDate(a[0]) !== null;
    },
    IsMilitaryTime: function (a) { return /^([01]\d|2[0-3])[0-5]\d$/.test(a[0] || ""); },
    IsMilitaryTimeZ: function (a) { return /^([01]\d|2[0-3])[0-5]\d[A-Z]$/.test(a[0] || ""); },
    BracketIndexLeft: function (a) { return tranche(a, true); },
    BracketIndexRight: function (a) { return tranche(a, false); },
    Bmi: function (a) { return a[0] === null || a[0] === undefined || a[1] === null || a[1] === undefined ? null : a[0] / (a[1] * a[1]); },
    Concat: function (a) { return valeursListe(a).map(texteCs).join(""); },
    SelectKish1949: function (a) {
      if (a[1] === null || a[1] === undefined) return -9999;
      if (a[0] < 1 || a[0] > 8) return -9998;
      if (a[1] < 1) return -9997;
      return kish(KISH_1949, a[0] - 1, Math.min(a[1], 6));
    },
    SelectKishIlo: function (a) {
      if (a[1] === null || a[1] === undefined) return -9999;
      if (a[0] < 1) return -9998;
      if (a[1] < 1) return -9997;
      const r = +String(Math.trunc(a[0])).replace(/0+$/, "").slice(-1);
      return kish(KISH_ILO, r - 1, Math.min(a[1], 8));
    },
    IsSectionAnswered: function (a) { const s = section(a[0], "IsSectionAnswered"); return s.questions === s.repondues; },
    NumberUnansweredQuestions: function (a) { const s = section(a[0], "NumberUnansweredQuestions"); return s.questions - s.repondues; },
    EnabledAnsweredQuestionsCount: function (a) { return section(a[0], "EnabledAnsweredQuestionsCount").repondues; },
    EnabledQuestionsCount: function (a) { return section(a[0], "EnabledQuestionsCount").questions; },
    IsValidEmail: function (a) { return COURRIEL.test(texteRequis(a[0], "IsValidEmail")); },
    IsNumber: function (a) { return /^\s*[-+]?(\d+([.,]\d*)?|[.,]\d+)([eE][-+]?\d+)?\s*$/.test(a[0] || ""); },
    IsIntegerNumber: function (a) { return /^\s*[-+]?\d+\s*$/.test(a[0] || ""); },
    IsAlphaLatin: function (a) { return compose(a[0], LATIN); },
    IsAlphaLatinOrDelimiter: function (a) { return compose(a[0], LATIN + " ,;."); },
    ConsistsOf: function (a) { return compose(a[0], String(a[1] || "")); },
    IsLike: function (a) {
      const s = a[0], m = a[1];
      if ((s === null || s === undefined || s === "") && (m === null || m === undefined || m === "")) return true;
      if (s === null || s === undefined || s === "") return false;
      const q = m.indexOf("*");
      if (q >= 0 && m.indexOf("*", q + 1) >= 0) throw new ErreurExecution("IsLike : une seule * est permise dans le masque");
      let msk;
      if (q < 0) { if (m.length !== s.length) return false; msk = m; }
      else {
        const nb = s.length - (m.length - 1);
        if (nb < 0) return false;
        msk = m.slice(0, q) + "?".repeat(nb) + m.slice(q + 1);
      }
      for (let i = 0; i < s.length; i++) if (msk[i] !== "?" && msk[i] !== s[i]) return false;
      return true;
    },
    Left: function (a) {
      const s = texteRequis(a[0], "Left");
      if (a[1] === null || a[1] === undefined) return null;
      const n = Math.floor(a[1]);
      return n < 0 ? "" : s.slice(0, n);
    },
    Right: function (a) {
      const s = texteRequis(a[0], "Right");
      if (a[1] === null || a[1] === undefined) return null;
      const n = Math.floor(a[1]);
      return n < 0 ? "" : n > s.length ? s : s.slice(s.length - n);
    },
    IsYes: function (a) { return a[0] === true; },
    IsNo: function (a) { return a[0] === false; },
    IsMissing: function (a) { return a[0] === null || a[0] === undefined; }
  };

  const METHODES_LISTE = {
    Contains: function (t, a) { return t.some(function (x) { return egal(x, a[0]); }); },
    // ensemble vide : faux ; aucune valeur demandée : vrai (comme ExpressionExtensions de Survey Solutions)
    ContainsAny: function (t, a) {
      const v = valeursListe(a);
      if (!t.length) return false;
      return !v.length || v.some(function (y) { return t.some(function (x) { return egal(x, y); }); });
    },
    ContainsAll: function (t, a) {
      const v = valeursListe(a);
      if (!t.length) return false;
      return v.every(function (y) { return t.some(function (x) { return egal(x, y); }); });
    },
    ContainsOnly: function (t, a) {
      const v = valeursListe(a);
      return t.length === v.length && v.every(function (y) { return t.some(function (x) { return egal(x, y); }); });
    },
    ContainsAnyOtherThan: function (t, a) {
      const v = valeursListe(a);
      if (!t.length) return false;
      return !v.length || t.some(function (x) { return !v.some(function (y) { return egal(x, y); }); });
    }
  };

  function selecteur(a) { return typeof a[0] === "function" ? a[0] : null; }
  function methodeListe(t, nom, a) {
    if (METHODES_LISTE[nom]) return METHODES_LISTE[nom](t, a);
    const f = selecteur(a);
    const valeurs = function () { return f ? t.map(function (x) { return f(x); }) : t.slice(); };
    switch (nom) {
      case "Count": return f ? t.filter(function (x) { return vrai(f(x)); }).length : t.length;
      case "LongCount": return f ? t.filter(function (x) { return vrai(f(x)); }).length : t.length;
      case "Any": return f ? t.some(function (x) { return vrai(f(x)); }) : t.length > 0;
      case "All": return t.every(function (x) { return vrai(f(x)); });
      case "Sum": return valeurs().reduce(function (s, v) { return s + (v === null || v === undefined ? 0 : +v); }, 0);
      case "Max": case "Min": case "Average": {
        const v = valeurs(), pleines = v.filter(function (x) { return x !== null && x !== undefined; });
        if (!pleines.length) {
          if (v.length) return null;
          throw new ErreurExecution(nom + " sur un ensemble vide");
        }
        if (nom === "Average") return pleines.reduce(function (s, x) { return s + x; }, 0) / pleines.length;
        return pleines.reduce(function (m, x) { return (nom === "Max" ? comparer(x, m) > 0 : comparer(x, m) < 0) ? x : m; });
      }
      case "Where": return t.filter(function (x) { return vrai(f(x)); });
      case "Select": return t.map(function (x, i) { return f(x, i); });
      case "SelectMany": return [].concat.apply([], t.map(function (x) { return f(x) || []; }));
      case "First": case "FirstOrDefault": case "Last": case "LastOrDefault": case "Single": case "SingleOrDefault": {
        const r = f ? t.filter(function (x) { return vrai(f(x)); }) : t;
        if (!r.length) { if (/OrDefault$/.test(nom)) return null; throw new ErreurExecution(nom + " : aucun élément"); }
        return /^Last/.test(nom) ? r[r.length - 1] : r[0];
      }
      case "OrderBy": case "OrderByDescending": {
        const s = t.map(function (x, i) { return [f ? f(x) : x, i, x]; });
        s.sort(function (p, q) { const c = comparer(p[0], q[0]); return c || p[1] - q[1]; });
        if (nom === "OrderByDescending") s.reverse();
        return s.map(function (p) { return p[2]; });
      }
      case "Distinct": return t.filter(function (x, i) { return t.findIndex(function (y) { return egal(x, y); }) === i; });
      case "ToList": case "ToArray": case "AsEnumerable": return t.slice();
      case "Reverse": return t.slice().reverse();
      case "Skip": return t.slice(a[0]);
      case "Take": return t.slice(0, a[0]);
      case "Concat": return t.concat(a[0] || []);
      case "Union": return methodeListe(t.concat(a[0] || []), "Distinct", []);
      case "Intersect": return methodeListe(t.filter(function (x) { return (a[0] || []).some(function (y) { return egal(x, y); }); }), "Distinct", []);
      case "Except": return t.filter(function (x) { return !(a[0] || []).some(function (y) { return egal(x, y); }); });
      case "SequenceEqual": return egal(t, a[0] || []);
      case "ElementAt": if (a[0] < 0 || a[0] >= t.length) throw new ErreurExecution("ElementAt hors limites"); return t[a[0]];
      case "ElementAtOrDefault": return a[0] >= 0 && a[0] < t.length ? t[a[0]] : null;
      case "IndexOf": return t.findIndex(function (x) { return egal(x, a[0]); });
      default: throw new NonPrisEnCharge("méthode « " + nom + " » sur une liste");
    }
  }
  function methodeTexte(s, nom, a) {
    switch (nom) {
      case "Contains": return s.indexOf(String(a[0])) >= 0;
      case "StartsWith": return s.indexOf(String(a[0])) === 0;
      case "EndsWith": return s.length >= String(a[0]).length && s.slice(s.length - String(a[0]).length) === String(a[0]);
      case "ToUpper": case "ToUpperInvariant": return s.toUpperCase();
      case "ToLower": case "ToLowerInvariant": return s.toLowerCase();
      case "Trim": return s.trim();
      case "TrimStart": return s.replace(/^\s+/, "");
      case "TrimEnd": return s.replace(/\s+$/, "");
      case "Substring":
        if (a[0] < 0 || a[0] > s.length || (a.length > 1 && a[0] + a[1] > s.length)) throw new ErreurExecution("Substring hors limites");
        return a.length > 1 ? s.substr(a[0], a[1]) : s.slice(a[0]);
      case "IndexOf": return s.indexOf(String(a[0]));
      case "LastIndexOf": return s.lastIndexOf(String(a[0]));
      case "Replace": return s.split(String(a[0])).join(String(a[1]));
      case "Split": return s.split(new RegExp("[" + valeursListe(a).join("").replace(/[\]\\^-]/g, "\\$&") + "]"));
      case "Equals": return s === a[0];
      case "CompareTo": return comparer(s, a[0]);
      case "PadLeft": return s.padStart(a[0], a[1] || " ");
      case "PadRight": return s.padEnd(a[0], a[1] || " ");
      case "ToString": return s;
      case "ToCharArray": return s.split("");
      default: throw new NonPrisEnCharge("méthode « " + nom + " » sur un texte");
    }
  }
  function ajouterMois(d, n) {
    const r = new Date(d.getTime()), j = r.getDate();
    r.setDate(1);
    r.setMonth(r.getMonth() + n);
    r.setDate(Math.min(j, new Date(r.getFullYear(), r.getMonth() + 1, 0).getDate()));
    return r;
  }
  function methodeDate(d, nom, a) {
    switch (nom) {
      case "AddDays": return new Date(d.getTime() + a[0] * 864e5);
      case "AddHours": return new Date(d.getTime() + a[0] * 36e5);
      case "AddMinutes": return new Date(d.getTime() + a[0] * 6e4);
      case "AddSeconds": return new Date(d.getTime() + a[0] * 1e3);
      case "AddMonths": return ajouterMois(d, a[0]);
      case "AddYears": return ajouterMois(d, 12 * a[0]);
      case "Subtract": return estDate(a[0]) ? duree(d - a[0]) : new Date(d.getTime() - a[0].__duree);
      case "CompareTo": return Math.sign(comparer(d, a[0]));
      case "Equals": return egal(d, a[0]);
      case "ToString": return a.length ? formatPerso(d, a[0]) : formatDate(d, true);
      case "ToShortDateString": return formatDate(d, false);
      default: throw new NonPrisEnCharge("méthode « " + nom + " » sur une date");
    }
  }
  function formatPerso(d, f) {
    const v = { yyyy: d.getFullYear(), MM: deux(d.getMonth() + 1), dd: deux(d.getDate()), HH: deux(d.getHours()), mm: deux(d.getMinutes()), ss: deux(d.getSeconds()) };
    return String(f).replace(/yyyy|MM|dd|HH|mm|ss/g, function (k) { return v[k]; });
  }
  function membreDate(d, n) {
    switch (n) {
      case "Year": return d.getFullYear();
      case "Month": return d.getMonth() + 1;
      case "Day": return d.getDate();
      case "Hour": return d.getHours();
      case "Minute": return d.getMinutes();
      case "Second": return d.getSeconds();
      case "Date": return new Date(d.getFullYear(), d.getMonth(), d.getDate());
      case "DayOfWeek": return d.getDay();
      case "DayOfYear": return Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(d.getFullYear(), 0, 1)) / 864e5) + 1;
      default: throw new NonPrisEnCharge("propriété « " + n + " » d'une date");
    }
  }
  function membreDuree(t, n) {
    const ms = t.__duree;
    switch (n) {
      case "TotalDays": return ms / 864e5;
      case "TotalHours": return ms / 36e5;
      case "TotalMinutes": return ms / 6e4;
      case "TotalSeconds": return ms / 1e3;
      case "Days": return Math.trunc(ms / 864e5);
      case "Hours": return Math.trunc(ms / 36e5) % 24;
      case "Minutes": return Math.trunc(ms / 6e4) % 60;
      default: throw new NonPrisEnCharge("propriété « " + n + " » d'une durée");
    }
  }
  function statique(classe, n, a) {
    switch (classe) {
      case "Math":
        switch (n) {
          case "Round": return arrondir(a[0], typeof a[1] === "number" ? a[1] : 0, typeof a[1] === "string" ? a[1] : a[2]);
          case "Floor": return Math.floor(a[0]);
          case "Ceiling": return Math.ceil(a[0]);
          case "Truncate": return Math.trunc(a[0]);
          case "Abs": return Math.abs(a[0]);
          case "Pow": return Math.pow(a[0], a[1]);
          case "Sqrt": return Math.sqrt(a[0]);
          case "Max": return Math.max(a[0], a[1]);
          case "Min": return Math.min(a[0], a[1]);
          case "Sign": return Math.sign(a[0]);
          case "Log": return a.length > 1 ? Math.log(a[0]) / Math.log(a[1]) : Math.log(a[0]);
          case "Log10": return Math.log10(a[0]);
          case "Exp": return Math.exp(a[0]);
        }
        break;
      case "DateTime":
        switch (n) {
          case "Parse": case "ParseExact": {
            const d = lireDate(a[0]);
            if (!d) throw new ErreurExecution("DateTime.Parse : date illisible « " + a[0] + " »");
            return d;
          }
          case "DaysInMonth": return new Date(a[0], a[1], 0).getDate();
          case "IsLeapYear": return new Date(a[0], 1, 29).getMonth() === 1;
          case "Compare": return Math.sign(comparer(a[0], a[1]));
        }
        break;
      case "string": case "String":
        switch (n) {
          case "IsNullOrEmpty": return a[0] === null || a[0] === undefined || a[0] === "";
          case "IsNullOrWhiteSpace": return a[0] === null || a[0] === undefined || String(a[0]).trim() === "";
          case "Join": return valeursListe(a.slice(1)).map(texteCs).join(a[0]);
          case "Concat": return valeursListe(a).map(texteCs).join("");
          case "Format": return String(a[0]).replace(/\{(\d+)(?::[^}]*)?\}/g, function (_, i) { return texteCs(a[+i + 1]); });
          case "Compare": return comparer(a[0], a[1]);
          case "Equals": return a[0] === a[1];
        }
        break;
      case "Convert":
        switch (n) {
          case "ToInt32": case "ToInt64": return typeof a[0] === "string" ? parseInt(a[0], 10) : arrondir(a[0], 0);
          case "ToDouble": case "ToDecimal": case "ToSingle": return +a[0];
          case "ToString": return texteCs(a[0]);
          case "ToBoolean": return a[0] === true || a[0] === "True" || a[0] === "true";
          case "ToDateTime": return estDate(a[0]) ? a[0] : statique("DateTime", "Parse", a);
        }
        break;
      case "Int32": case "Int64": case "int": case "long":
        if (n === "Parse") { if (!/^\s*[-+]?\d+\s*$/.test(a[0])) throw new ErreurExecution("nombre entier illisible"); return parseInt(a[0], 10); }
        break;
      case "Double": case "Decimal": case "double": case "decimal":
        if (n === "Parse") { const x = parseFloat(String(a[0]).replace(",", ".")); if (isNaN(x)) throw new ErreurExecution("nombre illisible"); return x; }
        break;
      case "Regex":
        if (n === "IsMatch") return new RegExp(a[1]).test(a[0] || "");
        if (n === "Replace") return String(a[0]).replace(new RegExp(a[1], "g"), a[2]);
        break;
      case "Enumerable":
        if (n === "Range") return Array.from({ length: a[1] }, function (_, i) { return a[0] + i; });
        if (n === "Repeat") return Array.from({ length: a[1] }, function () { return a[0]; });
        break;
    }
    throw new NonPrisEnCharge(classe + "." + n);
  }
  function membreStatique(classe, n) {
    if (classe === "Math" && n === "PI") return Math.PI;
    if (classe === "Math" && n === "E") return Math.E;
    if (classe === "MidpointRounding") return n;
    if (classe === "DateTime" && (n === "Now" || n === "Today")) {
      const d = new Date();
      return n === "Today" ? new Date(d.getFullYear(), d.getMonth(), d.getDate()) : d;
    }
    if (/^(Int32|Int64|int|long)$/.test(classe) && n === "MaxValue") return Number.MAX_SAFE_INTEGER;
    if (/^(Int32|Int64|int|long)$/.test(classe) && n === "MinValue") return Number.MIN_SAFE_INTEGER;
    if (classe === "string" && n === "Empty") return "";
    if (classe === "DayOfWeek") return ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"].indexOf(n);
    throw new NonPrisEnCharge(classe + "." + n);
  }

  function membre(o, n) {
    if (o === null || o === undefined) {
      if (n === "HasValue") return false;
      throw new ErreurExecution("« ." + n + " » sur une valeur vide (question sans réponse ou désactivée)");
    }
    if (o.__classe) return membreStatique(o.__classe, n);
    if (o instanceof Ligne) return o.membre(n);
    if (n === "HasValue") return true;
    if (n === "Value") return typeof o === "object" && Object.prototype.hasOwnProperty.call(o, "Value") ? o.Value : o;   // ligne de liste ou Nullable
    if (typeof o === "string" && n === "Length") return o.length;
    if (Array.isArray(o) && (n === "Length" || n === "Count")) return o.length;
    if (estDate(o)) return membreDate(o, n);
    if (o.__duree !== undefined) return membreDuree(o, n);
    if (o.__ligneTable) {
      if (n in o.valeurs) return o.valeurs[n];
      const k = Object.keys(o.valeurs).find(function (c) { return c.toLowerCase() === n.toLowerCase(); });
      if (k) return o.valeurs[k];
      throw new ErreurExecution("colonne « " + n + " » absente de la table");
    }
    if (typeof o === "object" && n in o && n.slice(0, 2) !== "__") return o[n];
    throw new NonPrisEnCharge("propriété « " + n + " »");
  }
  function methode(o, n, a) {
    if (o && o.__classe) return statique(o.__classe, n, a);
    if (o === null || o === undefined) {
      if (n === "GetValueOrDefault") return a.length ? a[0] : 0;
      if (GLOBALES[n]) return GLOBALES[n]([o].concat(a));
      throw new ErreurExecution("« ." + n + "() » sur une valeur vide (question sans réponse ou désactivée)");
    }
    if (n === "GetValueOrDefault") return o;
    if (Array.isArray(o)) {
      try { return methodeListe(o, n, a); } catch (e) { if (!(e instanceof NonPrisEnCharge) || !GLOBALES[n]) throw e; }
    } else if (typeof o === "string") {
      try { return methodeTexte(o, n, a); } catch (e) { if (!(e instanceof NonPrisEnCharge) || !GLOBALES[n]) throw e; }
    } else if (estDate(o)) {
      try { return methodeDate(o, n, a); } catch (e) { if (!(e instanceof NonPrisEnCharge) || !GLOBALES[n]) throw e; }
    } else if (typeof o === "number" || typeof o === "boolean") {
      if (n === "ToString") return a.length && typeof o === "number" ? formatNombre(o, a[0]) : texteCs(o);
      if (n === "Equals") return egal(o, a[0]);
      if (n === "CompareTo") return Math.sign(comparer(o, a[0]));
    } else if (o.__table) {
      if (n === "ContainsKey") return Object.prototype.hasOwnProperty.call(o.__table.lignes, String(a[0]));
    }
    if (GLOBALES[n]) return GLOBALES[n]([o].concat(a));
    throw new NonPrisEnCharge("méthode « " + n + " »");
  }
  function formatNombre(x, f) {
    const m = /^[FfNn](\d*)$/.exec(String(f));
    if (m) return x.toFixed(m[1] === "" ? 2 : +m[1]);
    return nombreCourt(x);
  }
  function indexer(o, i) {
    if (o === null || o === undefined) throw new ErreurExecution("[…] sur une valeur vide");
    if (o.__table) {
      const l = o.__table.lignes[String(i)];
      if (!l) throw new ErreurExecution("ligne « " + i + " » absente de la table " + o.__table.nom);
      return { __ligneTable: true, valeurs: l };
    }
    if (Array.isArray(o) || typeof o === "string") {
      if (i < 0 || i >= o.length) throw new ErreurExecution("index " + i + " hors limites");
      return o[i];
    }
    if (o.__yn) return o.No.some(function (c) { return egal(c, i); }) ? false : o.Yes.some(function (c) { return egal(c, i); }) ? true : null;
    if (typeof o === "object" && i in o) return o[i];
    throw new NonPrisEnCharge("indexation");
  }
  function convertir(v, ty, nul) {
    if (v === null || v === undefined) {
      if (nul || ty === "string" || ty === "object") return null;
      throw new ErreurExecution("conversion d'une valeur vide en " + ty);
    }
    switch (TYPES[ty]) {
      case "int": return Math.trunc(+v);
      case "double": return +v;
      case "string": return texteCs(v);
      default: return v;
    }
  }
  const PROPS_ENTIERES = new Set(["Length", "Count", "Year", "Month", "Day", "Hour", "Minute", "Second", "Days", "Hours",
    "Minutes", "DayOfYear", "PointsCount"]);
  function estEntier(n, env) {
    switch (n.k) {
      case "lit": return n.int === true;
      case "at": return true;
      case "id": return env.typeNom(n.n) === "int";
      case "self": return env.typeSoi() === "int";
      case "mem": return PROPS_ENTIERES.has(n.n) || (n.n === "Value" ? estEntier(n.o, env) : env.typeNom(n.n) === "int");
      case "cast": return TYPES[n.ty] === "int";
      case "un": return n.op === "-" && estEntier(n.e, env);
      case "bin": return ("+-*/%".indexOf(n.op) >= 0 || n.op === "??") && estEntier(n.l, env) && estEntier(n.r, env);
      case "cond": return estEntier(n.a, env) && estEntier(n.b, env);
      case "appel":
        if (/^(Count|LongCount|CountValue|CountValues|FullYearsBetween|FullYearsSince|DaysBetweenDates|DaysInMonth|YearOfCmc|MonthOfCmc|CenturyMonthCode|BracketIndexLeft|BracketIndexRight|SelectKish1949|SelectKishIlo|NumberUnansweredQuestions|EnabledAnsweredQuestionsCount|EnabledQuestionsCount|IndexOf|LastIndexOf)$/.test(n.n)) return true;
        if (/^(Sum|Max|Min|First|Last|FirstOrDefault|LastOrDefault|ElementAt)$/.test(n.n) && n.a[0] && n.a[0].k === "lam") return estEntier(n.a[0].b, env);
        if (/^(Max|Min|Abs)$/.test(n.n) && n.o && n.o.k === "id" && n.o.n === "Math") return n.a.every(function (x) { return estEntier(x, env); });
        return false;
      default: return false;
    }
  }

  function evaluer(n, env) {
    switch (n.k) {
      case "lit": return n.v;
      case "self": return env.soi();
      case "id": return env.nom(n.n);
      case "at": return env.arobase(n.n);
      case "mem": {
        const o = evaluer(n.o, env);
        if ((o === null || o === undefined) && n.nc) return null;
        return membre(o, n.n);
      }
      case "appel": {
        if (n.o === null) {
          const g = GLOBALES[n.n];
          if (!g) throw new NonPrisEnCharge("fonction « " + n.n + " »");
          return g(n.a.map(function (x) { return evaluer(x, env); }));
        }
        const o = evaluer(n.o, env);
        if ((o === null || o === undefined) && n.nc) return null;
        return methode(o, n.n, n.a.map(function (x) { return evaluer(x, env); }));
      }
      case "idx": return indexer(evaluer(n.o, env), evaluer(n.i, env));
      case "un": {
        const v = evaluer(n.e, env);
        if (v === null || v === undefined) return null;
        if (n.op === "!") return !vrai(v);
        return -v;
      }
      case "cond": return vrai(evaluer(n.c, env)) ? evaluer(n.a, env) : evaluer(n.b, env);
      case "lam": return function () {
        const e2 = env.avec(n.ps, arguments);
        return evaluer(n.b, e2);
      };
      case "cast": return convertir(evaluer(n.e, env), n.ty, n.nul);
      case "tab": return n.el.map(function (x) { return evaluer(x, env); });
      case "new": {
        const a = n.a.map(function (x) { return evaluer(x, env); });
        if (n.ty === "DateTime") {
          const d = new Date(a[0], (a[1] || 1) - 1, a[2] || 1, a[3] || 0, a[4] || 0, a[5] || 0);
          if (d.getMonth() !== (a[1] || 1) - 1 || d.getDate() !== (a[2] || 1)) throw new ErreurExecution("date impossible : new DateTime(" + a.join(", ") + ")");
          return d;
        }
        if (n.ty === "GeoLocation") return { __gps: true, Latitude: a[0], Longitude: a[1], Accuracy: a.length > 2 ? a[2] : null, Altitude: a.length > 3 ? a[3] : null };
        if (n.ty === "TimeSpan") return duree(a.length === 3 ? ((a[0] * 60 + a[1]) * 60 + a[2]) * 1e3 : ((((a[0] * 24 + a[1]) * 60 + a[2]) * 60 + a[3]) * 1e3));
        throw new NonPrisEnCharge("new " + n.ty);
      }
      case "bin": return binaire(n, env);
    }
    throw new NonPrisEnCharge("expression");
  }
  function binaire(n, env) {
    switch (n.op) {
      case "&&": return vrai(evaluer(n.l, env)) && vrai(evaluer(n.r, env));
      case "||": return vrai(evaluer(n.l, env)) || vrai(evaluer(n.r, env));
      case "??": { const a = evaluer(n.l, env); return a !== null && a !== undefined ? a : evaluer(n.r, env); }
    }
    const a = evaluer(n.l, env), b = evaluer(n.r, env);
    const vide = a === null || a === undefined || b === null || b === undefined;
    switch (n.op) {
      case "==": return egal(a, b);
      case "!=": return !egal(a, b);
      case "<": return !vide && comparer(a, b) < 0;
      case ">": return !vide && comparer(a, b) > 0;
      case "<=": return !vide && comparer(a, b) <= 0;
      case ">=": return !vide && comparer(a, b) >= 0;
      case "+":
        if (typeof a === "string" || typeof b === "string") return texteCs(a) + texteCs(b);
        if (vide) return null;
        if (estDate(a) && b.__duree !== undefined) return new Date(a.getTime() + b.__duree);
        if (a.__duree !== undefined && b.__duree !== undefined) return duree(a.__duree + b.__duree);
        return a + b;
      case "-":
        if (vide) return null;
        if (estDate(a) && estDate(b)) return duree(a - b);
        if (estDate(a) && b.__duree !== undefined) return new Date(a.getTime() - b.__duree);
        return a - b;
      case "*": return vide ? null : a * b;
      case "/":
        if (vide) return null;
        if (estEntier(n.l, env) && estEntier(n.r, env)) {
          if (b === 0) throw new ErreurExecution("division par zéro");
          return Math.trunc(a / b);
        }
        return a / b;
      case "%":
        if (vide) return null;
        if (b === 0 && estEntier(n.r, env)) throw new ErreurExecution("division par zéro");
        return a % b;
      case "&": return typeof a === "boolean" ? vrai(a) && vrai(b) : a & b;
      case "|": return typeof a === "boolean" ? vrai(a) || vrai(b) : a | b;
      case "^": return typeof a === "boolean" ? vrai(a) !== vrai(b) : a ^ b;
      case "<<": return a << b;
      case ">>": return a >> b;
    }
    throw new NonPrisEnCharge("opérateur « " + n.op + " »");
  }

  const Expr = { analyser: analyser, evaluer: evaluer, egal: egal, vrai: vrai, texteCs: texteCs, lireDate: lireDate,
    formatDate: formatDate, nombreCourt: nombreCourt, estRepondu: estRepondu, NonPrisEnCharge: NonPrisEnCharge,
    ErreurExecution: ErreurExecution, distanceGps: distanceGps, arrondir: arrondir };

  // ================================================================ 2. entretien (sans DOM)
  const QUESTIONS = new Set(["texte", "entier", "decimal", "choix_unique", "choix_multiple", "oui_non", "liste", "date",
    "gps", "geographie", "code_barres", "photo", "audio"]);
  const MAX_LIGNES = 200;

  class Ligne {             // une ligne de roster, vue depuis une expression (x => x.age)
    constructor(E, roster, rv) { this.E = E; this.roster = roster; this.rv = rv; this.chaine = roster.chaine.concat([roster]); }
    membre(n) { return this.E.resoudre(n, this); }
  }

  class Env {
    constructor(E, ctx, soi, at, noeud) { this.E = E; this.ctx = ctx; this.vars = {}; this.s = soi; this.at = at || {}; this.noeud = noeud; }
    avec(ps, valeurs) {
      const e = Object.create(this);
      e.vars = Object.assign({}, this.vars);
      ps.forEach(function (p, i) { e.vars[p] = valeurs[i]; });
      return e;
    }
    nom(n) {
      if (Object.prototype.hasOwnProperty.call(this.vars, n)) return this.vars[n];
      if (this.E.parNom[n] || this.E.tables[n]) return this.E.resoudre(n, this.ctx);
      if (CLASSES.has(n)) return { __classe: n };
      throw new NonPrisEnCharge("nom inconnu « " + n + " »");
    }
    soi() {
      if (this.s === undefined) throw new NonPrisEnCharge("« self » hors d'une question");
      return this.s;
    }
    typeSoi() { return this.noeud ? this.E.typeNoeud(this.noeud) : null; }
    typeNom(n) {
      if (Object.prototype.hasOwnProperty.call(this.vars, n)) return null;
      const q = this.E.parNom[n];
      return q ? this.E.typeNoeud(q) : null;
    }
    arobase(n) {
      const k = n.toLowerCase();
      if (Object.prototype.hasOwnProperty.call(this.at, k)) return this.at[k];
      if (k === "rowcode" || k === "rowindex" || k === "rowname") {
        if (!this.ctx.rv.length) throw new ErreurExecution("@" + n + " hors d'un roster");
        const r = this.ctx.chaine[this.ctx.chaine.length - 1], rv = this.ctx.rv;
        if (k === "rowcode") return rv[rv.length - 1];
        const lignes = this.E.lignes(r, rv.slice(0, -1));
        const i = lignes.findIndex(function (l) { return l.code === rv[rv.length - 1]; });
        return k === "rowindex" ? i : (lignes[i] ? lignes[i].titre : "");
      }
      throw new NonPrisEnCharge("@" + n);
    }
  }

  function prefixe(court, long) { return court.length <= long.length && court.every(function (x, i) { return x === long[i]; }); }
  function cle(n, rv) { return n.id + "#" + rv.join("."); }

  class Entretien {
    constructor(modele) {
      this.M = modele;
      this.parNom = {};
      this.noeuds = [];
      this.tables = {};
      this.reponses = new Map();
      this.calcul = new Map();
      this.actifs = new Map();
      this.alertes = new Map();         // id du nœud -> {messages}
      this.langue = "";
      this.memo = new Map();
      const self = this;
      Object.keys(modele.tables || {}).forEach(function (t) { self.tables[t] = { __table: { nom: t, lignes: modele.tables[t].lignes } }; });
      this.preparer(modele.sections, null, []);
      this.regles = (modele.regles || []).map(function (r) { return Object.assign({}, r, { ast: self.lire(r.expression, null, "règle " + r.nom) }); });
      this.recalculer();          // conditions et variables d'un entretien vide
    }

    // ---- préparation du modèle
    preparer(noeuds, parent, chaine) {
      const self = this;
      noeuds.forEach(function (n) {
        n.parent = parent;
        n.chaine = chaine;
        self.noeuds[n.id] = n;
        if (n.v) self.parNom[n.v] = n;
        n.ast = {
          cond: n.cond ? self.lire(n.cond, n, "condition") : null,
          vals: (n.vals || []).map(function (v, k) { return v[0] ? self.lire(v[0], n, "validation " + (k + 1)) : null; }),
          expr: n.expression ? self.lire(n.expression, n, "expression") : null,
          filtre: n.filtre ? self.lire(n.filtre, n, "filtre") : null
        };
        if (n.enfants) self.preparer(n.enfants, n, n.t === "roster" ? chaine.concat([n]) : chaine);
      });
    }
    lire(source, noeud, quoi) {
      try { return Expr.analyser(source); } catch (e) {
        this.alerter(noeud, quoi, e);
        return null;
      }
    }
    alerter(noeud, quoi, e) {
      if (!(e instanceof NonPrisEnCharge)) return;      // erreur d'exécution : la tablette réagit de même, sans message
      const id = noeud ? noeud.id : "regles";
      if (!this.alertes.has(id)) this.alertes.set(id, new Map());
      this.alertes.get(id).set(quoi, quoi + " : " + e.message);
    }
    typeNoeud(n) {
      if (n.t === "entier") return "int";
      if (n.t === "decimal") return "double";
      if (n.t === "choix_unique" && (!n.liee || (this.parNom[n.liee] && this.parNom[n.liee].t === "liste"))) return "int";
      if (n.t === "variable") return n.vtype === "Long" ? "int" : n.vtype === "Double" ? "double" : null;
      return null;
    }

    // ---- réponses
    cle(n, rv) { return cle(n, rv); }
    reponse(n, rv) { const r = this.reponses.get(cle(n, rv)); return r === undefined ? null : r; }
    repondre(n, rv, valeur) {
      if (typeof n === "string") n = this.parNom[n];
      const k = cle(n, rv);
      if (valeur === null || valeur === undefined || valeur === "" || (Array.isArray(valeur) && !valeur.length)) this.reponses.delete(k);
      else this.reponses.set(k, valeur);
      this.recalculer();
    }
    actif(n, rv) { return this.actifs.get(cle(n, rv)) !== false; }

    valeurBrute(n, rv) {       // réponse -> valeur des expressions
      const r = this.reponse(n, rv);
      if (r === null) return this.vide(n);
      switch (n.t) {
        case "date": return Expr.lireDate(r);
        case "gps": return Object.assign({ __gps: true, Altitude: 0 }, r, { Timestamp: r.Timestamp ? Expr.lireDate(r.Timestamp) : null });
        case "geographie": return Object.assign({ __aire: true }, r);
        case "oui_non": {
          const opts = (n.options || []).map(function (o) { return o[0]; });
          return { __yn: true, All: opts, Yes: r.Yes.slice(), No: r.No.slice(), Missing: opts.filter(function (c) { return r.Yes.indexOf(c) < 0 && r.No.indexOf(c) < 0; }) };
        }
        case "liste": return r.map(function (it) { return { Value: it[0], Text: it[1], Item1: it[0], Item2: it[1] }; });
        case "photo": return r.nom || "photo.jpg";
        case "audio": return { __audio: true, FileName: r.nom || "enregistrement.m4a", Length: duree((r.duree || 5) * 1000) };
        case "choix_multiple": return r.map(function (x) { return Array.isArray(x) ? x.slice() : x; });
        default: return Array.isArray(r) ? r.slice() : r;
      }
    }
    vide(n) {                  // sans réponse : null, ou ensemble vide pour les choix multiples et les listes
      if (n.t === "choix_multiple" || n.t === "liste") return [];
      if (n.t === "oui_non") { const opts = (n.options || []).map(function (o) { return o[0]; }); return { __yn: true, All: opts, Yes: [], No: [], Missing: opts.slice() }; }
      return null;
    }
    valeur(n, rv) {
      if (this.actifs.get(cle(n, rv)) === false) return this.vide(n);
      if (n.t === "variable") { const v = this.calcul.get(cle(n, rv)); return v === undefined ? null : v; }
      if (n.t === "roster") throw new NonPrisEnCharge("roster");
      return this.valeurBrute(n, rv);
    }

    resoudre(nom, ctx) {
      const n = this.parNom[nom];
      if (!n) {
        if (this.tables[nom]) return this.tables[nom];
        throw new NonPrisEnCharge("nom inconnu « " + nom + " »");
      }
      if (n.t === "roster") {
        if (!prefixe(n.chaine, ctx.chaine)) throw new NonPrisEnCharge("roster « " + nom + " » hors de portée");
        const rvParent = ctx.rv.slice(0, n.chaine.length), self = this;
        return this.lignes(n, rvParent).map(function (l) { return new Ligne(self, n, rvParent.concat([l.code])); });
      }
      if (n.t === "section" || n.t === "sous_section") {      // IsSectionAnswered(section), EnabledQuestionsCount(…)
        if (!prefixe(n.chaine, ctx.chaine)) throw new NonPrisEnCharge("« " + nom + " » est dans un roster hors de portée");
        const self = this, rvg = ctx.rv.slice(0, n.chaine.length);
        return { __section: function () { return self.compterQuestions(n, rvg); } };
      }
      if (!prefixe(n.chaine, ctx.chaine)) {
        const r = n.chaine[n.chaine.length - 1];
        throw new NonPrisEnCharge("« " + nom + " » est dans le roster « " + (r && r.v) + " » : passez par " + (r && r.v) + ".…");
      }
      return this.valeur(n, ctx.rv.slice(0, n.chaine.length));
    }
    env(n, rv, extra) {
      const ctx = { rv: rv, chaine: n ? n.chaine : [] };     // un roster s'évalue au niveau de son parent
      return new Env(this, ctx, extra && "soi" in extra ? extra.soi : undefined, extra && extra.at, n);
    }
    calculer(ast, n, rv, quoi, extra) {
      return Expr.evaluer(ast, this.env(n, rv, extra));
    }

    // ---- rosters
    lignes(r, rvParent) {
      const k = cle(r, rvParent);
      if (this.memo.has(k)) return this.memo.get(k);
      const self = this;
      let sortie = [];
      if (r.fixes && r.fixes.length) {
        sortie = r.fixes.map(function (f) { return { code: f[0], titre: self.tr(r.v + "|liste_fixe:" + f[0], f[1]) }; });
      } else if (r.taille && this.parNom[r.taille]) {
        const src = this.parNom[r.taille];
        let v = null;
        try { v = prefixe(src.chaine, r.chaine) ? this.valeur(src, rvParent.slice(0, src.chaine.length)) : null; } catch (e) { v = null; }
        if (v !== null && v !== undefined) {
          if (src.t === "entier") {
            const nb = Math.max(0, Math.min(MAX_LIGNES, v | 0));
            for (let i = 0; i < nb; i++) sortie.push({ code: i, titre: r.titreRoster ? null : String(i + 1) });   // sans question titre : 1, 2, 3…
          } else if (src.t === "choix_multiple") {
            sortie = (src.ordonne ? v : self.trierOptions(src, v)).map(function (c) { return { code: c, titre: self.libelleOption(src, c) }; });
          } else if (src.t === "oui_non") {
            sortie = (src.ordonne ? v.Yes : self.trierOptions(src, v.Yes)).map(function (c) { return { code: c, titre: self.libelleOption(src, c) }; });
          } else if (src.t === "liste") {
            sortie = v.map(function (it) { return { code: it.Item1, titre: it.Item2 }; });
          }
        }
        if (src.t === "entier" && r.titreRoster && this.parNom[r.titreRoster]) {
          const tq = this.parNom[r.titreRoster];
          sortie.forEach(function (l) {
            const rv = rvParent.concat([l.code]);
            const val = self.actifs.get(cle(tq, rv)) === false ? null : self.valeurBrute(tq, rv);
            l.titre = val === null ? null : self.afficher(tq, val, rv);
          });
        }
      }
      sortie.forEach(function (l, i) {
        l.index = i;
        if (l.titre === null || l.titre === undefined || l.titre === "") { l.titre = "Ligne " + (i + 1); l.provisoire = true; }
      });
      this.memo.set(k, sortie);
      return sortie;
    }
    trierOptions(n, codes) {
      const ordre = (n.options || []).map(function (o) { return o[0]; });
      return codes.slice().sort(function (a, b) { return ordre.indexOf(a) - ordre.indexOf(b); });
    }
    titreLigne(ctx) {
      if (!ctx.rv.length) return "";
      const r = ctx.chaine[ctx.chaine.length - 1], rv = ctx.rv;
      const l = this.lignes(r, rv.slice(0, -1)).find(function (x) { return x.code === rv[rv.length - 1]; });
      return l && !l.provisoire ? l.titre : "";
    }

    // ---- traductions et affichage
    tr(k, original) {
      if (!this.langue) return original;
      const t = (this.M.traductions || {})[this.langue] || {};
      return t[k] ? t[k] : original;
    }
    texte(n, element, original) { return n && n.v ? this.tr(n.v + "|" + element, original) : original; }
    libelleOption(n, code) {
      const o = (n.options || []).find(function (x) { return x[0] === code; });
      if (!o) return String(code);
      return this.tr(n.v + "|" + o[3], this.tr(n.categorie ? n.categorie + "|" + o[3] : "", o[1]));
    }
    /* Réponse ou variable en texte, comme la tablette dans une substitution (GetAnswerAsString,
       VariableToUIString) : dates AAAA-MM-JJ, nombres sans séparateur, libellé des valeurs spéciales, oui|non. */
    afficher(n, v, rv) {
      const self = this;
      if (v === null || v === undefined) return "";
      const lib = function (c) { return n.liee ? self.libelleLie(n, c, rv) : self.libelleOption(n, c); };
      switch (n.t) {
        case "choix_unique": return lib(v);
        case "choix_multiple": return v.map(lib).join(", ");
        case "oui_non": return v.Yes.map(lib).join(", ") + "|" + v.No.map(lib).join(", ");
        case "date": return dateIso(v, !!n.heureActuelle);
        case "entier": case "decimal": {
          const sp = (n.speciales || []).find(function (x) { return x[0] === v; });
          return sp ? this.libelleSpeciale(n, sp) : Expr.nombreCourt(v);
        }
        case "liste": return v.map(function (it) { return it.Text; }).join(", ");
        case "gps": return [v.Latitude, ",", v.Longitude, "[", v.Accuracy, "]", v.Altitude].map(function (x) { return typeof x === "number" ? Expr.nombreCourt(x) : x === null || x === undefined ? "" : x; }).join("");
        case "audio": return v.FileName;
        case "geographie": return Expr.nombreCourt(v.Area) + " m²";
        case "variable":
          if (typeof v === "boolean") return v ? "True" : "False";
          if (v instanceof Date) return dateIso(v, false);
          return Expr.texteCs(v);
        default: return Expr.texteCs(v);
      }
    }
    libelleSpeciale(n, sp) { return this.tr(n.v + "|valeur_speciale:" + sp[0], sp[1]); }
    libelleLie(n, code, rv) {
      const o = this.optionsLiees(n, rv || [], true).find(function (x) { return Expr.egal(x.code, code); });
      return o ? o.libelle : (Array.isArray(code) ? "ligne " + code.map(function (c) { return c + 1; }).join(".") : String(code));
    }
    substituer(texte, n, rv) {
      if (!texte || texte.indexOf("%") < 0) return texte || "";
      const self = this, ctx = { rv: rv, chaine: n ? (n.t === "roster" ? n.chaine.concat([n]) : n.chaine) : [] };
      return texte.replace(/%(\w+)%/g, function (m, nom) {
        if (nom.toLowerCase() === "rostertitle") return echapper(self.titreLigne(ctx) || VIDE);
        const q = self.parNom[nom];
        if (!q || q.t === "roster") return m;
        try {
          const v = self.resoudre(nom, ctx);
          const s = self.afficher(q, v, ctx.rv.slice(0, q.chaine.length));
          return s === "" ? VIDE : echapper(s);
        } catch (e) { return VIDE; }
      });
    }

    // ---- options (cascades, filtres, questions liées)
    options(n, rv, sansFiltre) {
      if (n.liee) return this.optionsLiees(n, rv, sansFiltre);
      const self = this;
      let opts = n.options || [];
      if (n.cascade && this.parNom[n.cascade]) {
        const p = this.parNom[n.cascade];
        const pv = this.valeur(p, rv.slice(0, p.chaine.length));
        opts = pv === null ? [] : opts.filter(function (o) { return o[2] === pv; });
      }
      if (n.ast.filtre && !sansFiltre) {
        opts = opts.filter(function (o) {
          try { return Expr.vrai(self.calculer(n.ast.filtre, n, rv, "filtre", { at: { optioncode: o[0] } })); } catch (e) { self.alerter(n, "filtre", e); return e instanceof NonPrisEnCharge; }
        });
      }
      return opts.map(function (o) { return { code: o[0], libelle: self.libelleOption(n, o[0]), image: o[4] || null }; });
    }
    optionsLiees(n, rv, sansFiltre) {
      const src = this.parNom[n.liee];
      if (!src) return [];
      if (src.t === "liste") return this.optionsListe(n, src, rv, sansFiltre);
      const R = src.t === "roster" ? src : src.chaine[src.chaine.length - 1], q = src.t === "roster" ? null : src;
      if (!R) return [];
      let k = 0;
      while (k < R.chaine.length && k < n.chaine.length && R.chaine[k] === n.chaine[k]) k++;
      const sortie = [], self = this;
      const parcourir = function (niv, rvc, prefixeTitre) {
        if (niv === R.chaine.length) {
          if (!self.actif(R, rvc)) return;
          self.lignes(R, rvc).forEach(function (l) {
            const rl = rvc.concat([l.code]);
            let libelle = l.titre;
            if (!q && l.provisoire) return;           // ligne sans titre : pas encore une réponse possible
            if (q) {
              const v = self.valeur(q, rl);
              if (!Expr.estRepondu(v)) return;
              libelle = self.afficher(q, v, rl);
            }
            sortie.push({ code: rl, libelle: prefixeTitre + libelle, ligne: new Ligne(self, R, rl) });
          });
          return;
        }
        const Ri = R.chaine[niv];
        self.lignes(Ri, rvc).forEach(function (l) { parcourir(niv + 1, rvc.concat([l.code]), prefixeTitre + l.titre + " : "); });
      };
      parcourir(k, rv.slice(0, k), "");
      if (n.ast.filtre && !sansFiltre) {
        return sortie.filter(function (o) {
          try { return Expr.vrai(self.calculer(n.ast.filtre, n, rv, "filtre", { at: { current: o.ligne } })); } catch (e) { self.alerter(n, "filtre", e); return e instanceof NonPrisEnCharge; }
        });
      }
      return sortie;
    }

    /* Question liée à une question liste : les éléments de la liste (codes entiers), comme la tablette. */
    optionsListe(n, src, rv, sansFiltre) {
      if (!prefixe(src.chaine, n.chaine)) return [];
      const self = this, v = this.valeur(src, rv.slice(0, src.chaine.length)) || [];
      let sortie = v.map(function (it) { return { code: it.Value, libelle: it.Text }; });
      if (n.ast.filtre && !sansFiltre) {
        sortie = sortie.filter(function (o) {
          try { return Expr.vrai(self.calculer(n.ast.filtre, n, rv, "filtre", { at: { optioncode: o.code } })); } catch (e) { self.alerter(n, "filtre", e); return e instanceof NonPrisEnCharge; }
        });
      }
      return sortie;
    }

    // ---- recalcul (conditions, variables, réponses devenues impossibles), jusqu'à stabilité
    recalculer() {
      for (let tour = 0; tour < 6; tour++) {
        for (let passe = 0; passe < 12; passe++) {
          this.memo = new Map();
          this.change = false;
          this.vus = new Set();
          this.visiter(this.M.sections, [], true);
          if (!this.change) break;
        }
        const self = this;
        let purge = false;
        Array.from(this.reponses.keys()).forEach(function (k) { if (!self.vus.has(k)) { self.reponses.delete(k); purge = true; } });
        if (!purge) break;
      }
      this.memo = new Map();
    }
    visiter(noeuds, rv, parentActif) {
      const self = this;
      noeuds.forEach(function (n) {
        const k = cle(n, rv);
        self.vus.add(k);
        let act = parentActif;
        if (act && n.cond) {
          if (!n.ast.cond) act = true;
          else {
            try { act = Expr.vrai(self.calculer(n.ast.cond, n, rv, "condition")); } catch (e) {
              self.alerter(n, "condition", e);
              act = !(e instanceof ErreurExecution);
            }
          }
        }
        if ((self.actifs.get(k) !== false) !== act) { self.actifs.set(k, act); self.change = true; }
        else self.actifs.set(k, act);
        if (n.t === "variable") {
          let v = null;
          if (act && n.ast.expr) {
            try { v = self.calculer(n.ast.expr, n, rv, "expression"); if (v === undefined) v = null; } catch (e) { self.alerter(n, "expression", e); v = null; }
            v = normaliserVariable(v, n.vtype);
          }
          if (!Expr.egal(self.calcul.has(k) ? self.calcul.get(k) : null, v)) { self.calcul.set(k, v); self.change = true; }
        }
        if (act && (n.t === "choix_unique" || n.t === "choix_multiple") && self.reponses.has(k) && (n.cascade || n.filtre || n.liee)) self.controlerOptions(n, rv, k);
        if (n.t === "roster") {
          self.lignes(n, rv).forEach(function (l) { self.visiter(n.enfants || [], rv.concat([l.code]), act); });
        } else if (n.enfants) self.visiter(n.enfants, rv, act);
      });
    }
    controlerOptions(n, rv, k) {
      const permis = this.options(n, rv);
      const dans = function (c) { return permis.some(function (o) { return Expr.egal(o.code, c); }); };
      const r = this.reponses.get(k);
      if (n.t === "choix_unique") {
        if (!dans(r)) { this.reponses.delete(k); this.change = true; }
      } else {
        const garde = r.filter(dans);
        if (garde.length !== r.length) {
          if (garde.length) this.reponses.set(k, garde); else this.reponses.delete(k);
          this.change = true;
        }
      }
    }

    // ---- validations et bilan
    messages(n, rv) {
      if (!this.actif(n, rv)) return [];
      const self = this, sortie = [];
      let soi;
      if (QUESTIONS.has(n.t)) {
        soi = this.valeur(n, rv);
        if (!Expr.estRepondu(soi)) return [];
      } else if (n.t !== "texte_statique") return [];
      (n.vals || []).forEach(function (v, i) {
        const ast = n.ast.vals[i];
        if (!ast) return;
        let ok;
        try { ok = Expr.vrai(self.calculer(ast, n, rv, "validation", { soi: soi })); } catch (e) {
          self.alerter(n, "validation " + (i + 1), e);
          if (e instanceof NonPrisEnCharge) return;      // limite de l'aperçu : pas de message
          ok = false;                                     // erreur d'exécution : la tablette considère la condition non remplie
        }
        if (!ok) sortie.push({ grave: v[2] !== "Warning", texte: self.substituer(self.texte(n, "validation:" + (i + 1), v[1]), n, rv) });
      });
      return sortie;
    }
    reglesEnEchec() {
      const self = this, sortie = [];
      this.regles.forEach(function (r) {
        if (!r.ast) return;
        let ok;
        try { ok = Expr.vrai(Expr.evaluer(r.ast, new Env(self, { rv: [], chaine: [] }))); } catch (e) {
          self.alerter(null, "règle « " + r.nom + " »", e);
          if (e instanceof NonPrisEnCharge) return;
          ok = false;                                     // comme InterviewTreeCriticalRulesRunner
        }
        if (!ok) sortie.push({ nom: r.nom, texte: self.substituer(self.tr(r.nom + "|message", r.message), null, []) });
      });
      return sortie;
    }
    visible(n, vue) {
      if (n.portee === "superviseur" && !(vue && vue.superviseur)) return false;
      if (n.portee === "cachee" && !(vue && vue.cachees)) return false;
      return true;
    }
    /* Parcourt les éléments d'une section (ou de tout le questionnaire) tels qu'ils existent : f(n, rv, actif). */
    parcourirInstances(noeuds, rv, f) {
      const self = this;
      noeuds.forEach(function (n) {
        const act = self.actif(n, rv);
        f(n, rv, act);
        if (n.t === "roster") self.lignes(n, rv).forEach(function (l) { self.parcourirInstances(n.enfants || [], rv.concat([l.code]), f); });
        else if (n.enfants) self.parcourirInstances(n.enfants, rv, f);
      });
    }
    /* Questions de l'enquêteur activées (et répondues) dans un groupe, rosters imbriqués compris. */
    compterQuestions(groupe, rv) {
      const self = this, c = { questions: 0, repondues: 0 };
      if (!this.actif(groupe, rv)) return c;
      this.parcourirInstances(groupe.enfants || [], rv, function (n, rvn, act) {
        if (!act || !QUESTIONS.has(n.t) || n.portee === "superviseur" || n.portee === "cachee") return;
        c.questions++;
        if (Expr.estRepondu(self.valeur(n, rvn))) c.repondues++;
      });
      return c;
    }
    bilanSection(section, vue) {
      const self = this, b = { questions: 0, repondues: 0, erreurs: [], avertissements: [], sansReponse: [], critiques: [] };
      this.parcourirInstances([section], [], function (n, rv, act) {
        if (!act || !self.visible(n, vue)) return;
        if (QUESTIONS.has(n.t)) {
          b.questions++;
          const rep = Expr.estRepondu(self.valeur(n, rv));
          if (rep) b.repondues++;
          else b.sansReponse.push({ n: n, rv: rv });
          if (n.critique && !rep) b.critiques.push({ n: n, rv: rv, texte: "question critique sans réponse" });
        }
        self.messages(n, rv).forEach(function (m) {
          const e = { n: n, rv: rv, texte: m.texte };
          if (m.grave) { b.erreurs.push(e); if (n.critique) b.critiques.push({ n: n, rv: rv, texte: m.texte }); } else b.avertissements.push(e);
        });
      });
      return b;
    }

    // ---- sauvegarde des réponses
    exporter() {         // par nom de variable : les réponses survivent aux modifications du questionnaire
      const self = this, sortie = [];
      this.reponses.forEach(function (v, k) {
        const i = k.indexOf("#"), n = self.noeuds[+k.slice(0, i)];
        if (n && n.v) sortie.push([n.v, n.t, k.slice(i + 1), v]);
      });
      return sortie;
    }
    importer(lignes) {
      const self = this;
      this.reponses = new Map();
      (lignes || []).forEach(function (l) {
        const n = self.parNom[l[0]];
        if (n && n.t === l[1]) self.reponses.set(n.id + "#" + l[2], l[3]);
      });
      this.recalculer();
    }
  }
  function normaliserVariable(v, vtype) {
    if (v === null || v === undefined) return null;
    if (vtype === "Long" && typeof v === "number") return isFinite(v) ? Math.trunc(v) : null;
    if (vtype === "Double" && typeof v === "number") return isFinite(v) ? v : null;
    return v;
  }
  const VIDE = "[...]";        // texte de la tablette pour une substitution sans valeur
  function dateIso(d, heure) {
    const p = function (x) { return (x < 10 ? "0" : "") + x; };
    const s = d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
    return heure ? s + " " + p(d.getHours()) + ":" + p(d.getMinutes()) + ":" + p(d.getSeconds()) : s;
  }
  function formatAffiche(v, milliers) {
    if (typeof v !== "number") return Expr.texteCs(v);
    const s = Expr.nombreCourt(v);
    if (!milliers) return s;
    const p = s.split(".");
    p[0] = p[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ");
    return p.join(",");
  }
  function echapper(s) {
    return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; });
  }

  // ================================================================ 3. interface
  const BALISES = new Set(["u", "s", "i", "b", "br", "font", "tt", "big", "strong", "small", "sup", "sub", "blockquote", "cite", "dfn", "p", "em"]);

  function demarrerInterface() {
    const source = document.getElementById("modele-apercu");
    if (!source) return;
    const M = JSON.parse(source.textContent);
    const E = new Entretien(M);
    const S = { lieu: { s: 0, g: null, rv: [] }, vue: { superviseur: false, cachees: false, variables: false }, saisies: new Map(), brouillons: new Map(), gps: {}, filtres: {},
      fichiers: {}, instructions: {}, cible: null };
    const empreinte = (function () {
      let h = 0;
      const s = M.titre;
      for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
      return "excel2suso-apercu:" + h;
    })();

    // ---- utilitaires DOM
    function h(tag, attrs, enfants) {
      const e = document.createElement(tag);
      Object.keys(attrs || {}).forEach(function (k) {
        const v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === "class") e.className = v;
        else if (k === "texte") e.textContent = v;
        else if (k === "html") e.appendChild(fragment(v));
        else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), v);
        else if (k === "checked" || k === "disabled" || k === "value" || k === "open" || k === "selected") e[k] = v;
        else if (k === "focus") e.dataset.focus = v;
        else e.setAttribute(k, v === true ? "" : v);
      });
      (enfants || []).forEach(function (c) {
        if (c === null || c === undefined || c === false) return;
        e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
      });
      return e;
    }
    function fragment(texte) {     // HTML des textes, réduit aux balises que garde le Designer
      const doc = new DOMParser().parseFromString("<div>" + (texte || "") + "</div>", "text/html");
      const frag = document.createDocumentFragment();
      const copier = function (src, dst) {
        Array.prototype.forEach.call(src.childNodes, function (c) {
          if (c.nodeType === 3) dst.appendChild(document.createTextNode(c.nodeValue));
          else if (c.nodeType === 1) {
            const t = c.tagName.toLowerCase();
            if (t === "script" || t === "style") return;
            if (BALISES.has(t)) {
              const e = document.createElement(t);
              ["color", "size"].forEach(function (a) { if (c.hasAttribute(a)) e.setAttribute(a, c.getAttribute(a)); });
              copier(c, e);
              dst.appendChild(e);
            } else copier(c, dst);
          }
        });
      };
      copier(doc.body.firstChild, frag);
      return frag;
    }
    function texteSeul(html) {
      const d = document.createElement("div");
      d.appendChild(fragment(html));
      return d.textContent;
    }
    const $ = function (s) { return document.querySelector(s); };

    // ---- textes
    function titreNoeud(n, rv) { return E.substituer(E.texte(n, "texte", n.texte || ""), n, rv); }
    function masque(n) { return n.masquer || M.masquerSiDesactive; }
    function sectionDe(n) { while (n.parent) n = n.parent; return M.sections.indexOf(n); }

    // ---- sauvegarde locale (facultative : peut être refusée par le navigateur)
    function sauver() {
      try { localStorage.setItem(empreinte, JSON.stringify({ r: E.exporter(), l: E.langue, v: S.vue, p: S.lieu })); } catch (e) { /* stockage indisponible */ }
    }
    function restaurer() {
      try {
        const d = JSON.parse(localStorage.getItem(empreinte) || "null");
        if (!d) return;
        if (d.l && (M.langues || []).indexOf(d.l) >= 0) E.langue = d.l;
        if (d.v) Object.assign(S.vue, d.v);
        if (d.p && (d.p.s === "fin" || typeof d.p.s === "number")) S.lieu = { s: d.p.s, g: d.p.g === undefined ? null : d.p.g, rv: d.p.rv || [] };
        E.importer(d.r);
      } catch (e) { /* données illisibles : on repart de zéro */ }
    }

    // ---- rendu différé pendant un clic (sinon le clic tomberait sur un élément remplacé)
    let pointeurBas = false, rendreApres = false;
    document.addEventListener("pointerdown", function (e) {
      pointeurBas = true;
      const menu = document.querySelector(".ap-affichage[open]");
      if (menu && !menu.contains(e.target)) { menu.open = false; S.affichageOuvert = false; }
    }, true);
    document.addEventListener("pointerup", function () {
      pointeurBas = false;
      if (rendreApres) { rendreApres = false; setTimeout(rendre, 0); }
    }, true);
    function planifier() { if (pointeurBas) rendreApres = true; else setTimeout(rendre, 0); }

    function repondre(n, rv, valeur, differe) {
      S.saisies.delete(E.cle(n, rv));
      S.brouillons.delete(E.cle(n, rv));
      E.repondre(n, rv, valeur);
      sauver();
      if (differe) planifier(); else rendre();
    }
    function refuser(n, rv, message, texte) {      // saisie refusée : message, et le texte tapé reste affiché
      S.saisies.set(E.cle(n, rv), message);
      if (texte !== undefined) S.brouillons.set(E.cle(n, rv), texte);
      planifier();
    }
    function brouillon(k, valeur) { return S.brouillons.has(k) ? S.brouillons.get(k) : valeur; }

    // ---- squelette de la page
    const racine = h("div", { class: "ap" });
    const tete = h("header", { class: "ap-tete" });
    const nav = h("nav", { class: "ap-nav", "aria-label": "Sections" });
    let page = h("main", { class: "ap-page" });
    racine.appendChild(tete);
    racine.appendChild(h("div", { class: "ap-corps" }, [nav, page]));
    document.body.appendChild(racine);

    function construireTete() {
      tete.textContent = "";
      const titre = E.tr("|titre", M.titre);
      const langue = h("select", { "aria-label": "Langue", onchange: function (e) { E.langue = e.target.value; E.memo = new Map(); sauver(); rendre(); } },
        [h("option", { value: "", texte: M.langueOriginale || "Original" })].concat((M.langues || []).map(function (l) { return h("option", { value: l, texte: l }); })));
      langue.value = E.langue;
      const coche = function (cle, lib) {
        return h("label", { class: "ap-coche" }, [h("input", { type: "checkbox", checked: S.vue[cle], onchange: function (e) { S.vue[cle] = e.target.checked; sauver(); rendre(); } }), lib]);
      };
      tete.appendChild(h("div", { class: "ap-titre" }, [h("b", { texte: titre }), h("span", { texte: "Testeur du questionnaire · rien n'est envoyé" })]));
      tete.appendChild(h("div", { class: "ap-compteur", id: "ap-compteur" }));
      tete.appendChild(h("div", { class: "ap-outils" }, [
        (M.langues || []).length ? langue : null,
        h("details", { class: "ap-affichage", open: !!S.affichageOuvert, ontoggle: function (e) { S.affichageOuvert = e.target.open; } }, [h("summary", { texte: "Affichage" }), h("div", { class: "ap-menu" }, [
          coche("superviseur", "Questions du superviseur"), coche("cachees", "Questions cachées"), coche("variables", "Variables calculées")])]),
        h("button", { type: "button", class: "ap-bouton", onclick: function () {
          if (!confirm("Effacer toutes les réponses de l'aperçu ?")) return;
          E.importer([]); S.saisies.clear(); S.brouillons.clear(); S.fichiers = {}; S.filtres = {}; S.instructions = {}; S.gps = {}; S.note = "";
          S.termine = false; aller({ s: 0, g: null, rv: [] });
        } }, ["Recommencer"])
      ]));
    }

    // ---- lieux : section, sous-section ou ligne de roster (chacun est une page, comme dans le Testeur)
    function estPage(n) { return n.t === "section" || n.t === "sous_section" || (n.t === "roster" && (n.affichage || "SubSection") === "SubSection"); }
    function rvPage(n, rv) { return rv.slice(0, n.t === "roster" ? n.chaine.length + 1 : n.chaine.length); }
    function lieuDe(n, rv) {              // page qui affiche l'élément n
      let p = n.parent;
      while (p && !estPage(p)) p = p.parent;
      if (!p || p.t === "section") return { s: sectionDe(n), g: null, rv: [] };
      return { s: sectionDe(n), g: p.id, rv: rvPage(p, rv) };
    }
    function chemin(lieu) {               // pages de la section jusqu'au lieu : [{ n, rv }]
      if (lieu.s === "fin") return [];
      const sortie = [], s = M.sections[lieu.s];
      let n = lieu.g === null ? null : E.noeuds[lieu.g];
      while (n && n !== s) { if (estPage(n)) sortie.unshift({ n: n, rv: rvPage(n, lieu.rv) }); n = n.parent; }
      sortie.unshift({ n: s, rv: [] });
      return sortie;
    }
    function existe(etape) {              // la page existe-t-elle encore (groupe actif, ligne présente) ?
      const n = etape.n, rv = etape.rv;
      if (n.t === "roster") {
        const parent = rv.slice(0, -1);
        if (!E.actif(n, parent)) return false;
        return E.lignes(n, parent).some(function (l) { return l.code === rv[rv.length - 1]; });
      }
      return E.actif(n, rv);
    }
    function titreLigne(n, rv) {
      const brut = E.texte(n, "texte", n.texte || ""), l = E.lignes(n, rv.slice(0, -1)).find(function (x) { return x.code === rv[rv.length - 1]; });
      if (/%rostertitle%/i.test(brut)) return texteSeul(E.substituer(brut, n, rv));
      return (l ? l.titre : "") + " — " + (texteSeul(E.substituer(brut, n.parent, rv.slice(0, -1))) || n.v);
    }
    function titrePage(etape) {
      if (etape.n.t === "roster") return titreLigne(etape.n, etape.rv);
      return texteSeul(titreNoeud(etape.n, etape.rv)) || (etape.n.couverture ? "Couverture" : "Section");
    }
    function bilanGroupe(noeuds, rv) {
      let q = 0, r = 0, e = 0;
      E.parcourirInstances(noeuds, rv, function (n, rvi, act) {
        if (!act || !E.visible(n, {}) || (!QUESTIONS.has(n.t) && n.t !== "texte_statique")) return;   // enquêteur seulement
        if (QUESTIONS.has(n.t)) { q++; if (Expr.estRepondu(E.valeur(n, rvi))) r++; }
        if (E.messages(n, rvi).some(function (m) { return m.grave; })) e++;     // textes statiques compris
      });
      return { q: q, r: r, e: e };
    }
    function etat(b, act) {
      if (act === false) return { c: "off", t: "Désactivé" };
      if (b.e) return { c: "err", t: b.e + " " + (b.e > 1 ? "erreurs" : "erreur") };
      if (b.q && b.r === b.q) return { c: "ok", t: "Terminé" };
      if (b.r) return { c: "encours", t: "Commencé · " + b.r + "/" + b.q };
      return { c: "vide", t: b.q ? "Non commencé" : "Aucune question" };
    }
    function aller(lieu) { S.lieu = lieu; S.termine = false; page.scrollTop = 0; rendre(); }
    function memeLieu(a, b) { return a.s === b.s && a.g === b.g && a.rv.join(".") === b.rv.join("."); }

    function rendreNav(bilans) {
      nav.textContent = "";
      nav.appendChild(h("div", { class: "ap-marque" }, [M.logo ? h("img", { src: M.logo, alt: "", width: "34", height: "34" }) : null, h("span", { texte: "excel2suso" })]));
      nav.appendChild(h("div", { class: "ap-sous-logo", texte: "Aperçu interactif" + (M.version ? " · " + M.version : "") }));
      let total = 0, repondues = 0, erreurs = 0;
      const route = chemin(S.lieu), surRoute = {};
      route.forEach(function (e) { surRoute[E.cle(e.n, e.rv)] = true; });
      const entree = function (texte, st, courant, profondeur, action, desactive) {
        nav.appendChild(h("button", { type: "button", class: "ap-nav-item" + (courant ? " courant" : "") + (desactive ? " desactive" : "") + " niv" + Math.min(profondeur, 4), disabled: !!desactive, onclick: action }, [
          h("span", { class: "ap-nav-puce " + (st ? st.c : "") }), h("span", { class: "ap-nav-nom", texte: texte }), st && st.c === "err" ? h("span", { class: "ap-nav-etat err", texte: st.t }) : null]));
      };
      const groupes = function (noeuds, rv, profondeur, section) {   // sous-sections et lignes du chemin courant
        noeuds.forEach(function (n) {
          if (!E.visible(n, S.vue) || (!estPage(n) && n.t !== "roster")) return;
          if (n.t === "sous_section") {
            const act = E.actif(n, rv);
            if (!act && masque(n)) return;
            const lieu = { s: section, g: n.id, rv: rv }, cle = E.cle(n, rv);
            entree(titrePage({ n: n, rv: rv }), etat(bilanGroupe(n.enfants || [], rv), act), memeLieu(lieu, S.lieu), profondeur, function () { aller(lieu); }, !act);
            if (surRoute[cle]) groupes(n.enfants || [], rv, profondeur + 1, section);
          } else if (n.t === "roster" && estPage(n) && E.actif(n, rv)) {
            E.lignes(n, rv).forEach(function (l) {
              const rvl = rv.concat([l.code]), lieu = { s: section, g: n.id, rv: rvl };
              entree(titreLigne(n, rvl), etat(bilanGroupe(n.enfants || [], rvl)), memeLieu(lieu, S.lieu), profondeur, function () { aller(lieu); });
              if (surRoute[E.cle(n, rvl)]) groupes(n.enfants || [], rvl, profondeur + 1, section);
            });
          }
        });
      };
      M.sections.forEach(function (s, i) {
        const act = E.actif(s, []);
        if (!act && masque(s)) return;
        const b = bilans[i];
        if (act) { total += b.questions; repondues += b.repondues; erreurs += b.erreurs.length; }
        const st = act ? etat({ q: b.questions, r: b.repondues, e: b.erreurs.length }) : etat({}, false);
        entree(titrePage({ n: s, rv: [] }), st, S.lieu.s === i && S.lieu.g === null, 0, function () { aller({ s: i, g: null, rv: [] }); }, !act);
        if (act && S.lieu.s === i) groupes(s.enfants || [], [], 1, i);
      });
      entree("Terminer", null, S.lieu.s === "fin", 0, function () { aller({ s: "fin", g: null, rv: [] }); });
      nav.lastChild.classList.add("ap-nav-fin");
      nav.appendChild(h("p", { class: "ap-note", texte: "Aperçu approximatif : la compilation et le Testeur du Designer restent la référence." }));
      const c = $("#ap-compteur");
      if (c) c.textContent = repondues + " / " + total + " réponses" + (erreurs ? " · " + erreurs + " " + (erreurs > 1 ? "erreurs" : "erreur") : "");
    }

    // ---- rendu des éléments
    function rendreListe(noeuds, rv, conteneur) { noeuds.forEach(function (n) { rendreNoeud(n, rv, conteneur); }); }
    function rendreNoeud(n, rv, conteneur) {
      if (!E.visible(n, S.vue)) return;
      const act = E.actif(n, rv);
      if (!act && masque(n)) return;
      switch (n.t) {
        case "sous_section": return conteneur.appendChild(groupe(n, rv, act));
        case "roster": return conteneur.appendChild(roster(n, rv, act));
        case "texte_statique": return conteneur.appendChild(statique(n, rv, act));
        case "variable": if (S.vue.variables) conteneur.appendChild(variable(n, rv, act)); return;
        default: if (QUESTIONS.has(n.t)) conteneur.appendChild(question(n, rv, act));
      }
    }
    function alertes(n) {
      const a = E.alertes.get(n.id);
      if (!a || !a.size) return null;
      return h("div", { class: "ap-alerte", title: "Ces expressions n'ont pas pu être évaluées par l'aperçu. Le Designer les vérifie à la compilation." },
        Array.from(a.values()).map(function (m) { return h("div", { texte: "⚠ Aperçu : " + m }); }));
    }
    function boutonGroupe(texte, st, action, desactive) {
      return h("button", { type: "button", class: "ap-groupe-btn " + st.c, disabled: !!desactive, onclick: action }, [
        h("span", { class: "ap-groupe-texte" }, [h("b", { texte: texte }), h("span", { class: "ap-groupe-etat", texte: st.t })]), h("span", { class: "ap-chevron", texte: "›" })]);
    }
    function groupe(n, rv, act) {
      const lieu = { s: S.lieu.s, g: n.id, rv: rv };
      return h("div", { class: "ap-bloc-groupe" }, [boutonGroupe(titrePage({ n: n, rv: rv }), etat(bilanGroupe(n.enfants || [], rv), act), function () { aller(lieu); }, !act), alertes(n)]);
    }
    function sansTitreLigne(t) { return t.replace(/%rostertitle%/gi, "").replace(/\s*[:—-]?\s*$/, ""); }
    function roster(n, rv, act) {
      const titreBrut = E.texte(n, "texte", n.texte || "");
      const titre = texteSeul(E.substituer(sansTitreLigne(titreBrut), n.parent, rv)) || n.v;
      const g = h("section", { class: "ap-roster" + (act ? "" : " desactive") }, [h("h2", { texte: titre }), alertes(n)]);
      if (!act) return g;
      const lignes = E.lignes(n, rv);
      if (!lignes.length) {
        const src = n.taille && E.parNom[n.taille];
        g.appendChild(h("p", { class: "ap-vide", texte: src ? "Aucune ligne pour l'instant : les lignes viennent de la réponse à « " + texteSeul(E.texte(src, "texte", src.texte || src.v)) + " »." : "Aucune ligne." }));
        return g;
      }
      const libelle = function (l) {
        const rvl = rv.concat([l.code]);
        return /%rostertitle%/i.test(titreBrut) ? texteSeul(E.substituer(titreBrut, n, rvl)) : l.titre;
      };
      if (n.affichage === "Table") g.appendChild(tableau(n, rv, lignes, libelle));
      else if (n.affichage === "Matrix") g.appendChild(matrice(n, rv, lignes, libelle));
      else if (n.affichage === "Flat") lignes.forEach(function (l) {
        const rvl = rv.concat([l.code]);
        const bloc = h("div", { class: "ap-ligne-plate" }, [h("h3", { texte: libelle(l) })]);
        rendreListe(n.enfants || [], rvl, bloc);
        g.appendChild(bloc);
      });
      else lignes.forEach(function (l) {
        const rvl = rv.concat([l.code]), lieu = { s: S.lieu.s, g: n.id, rv: rvl };
        g.appendChild(boutonGroupe(libelle(l), etat(bilanGroupe(n.enfants || [], rvl)), function () { aller(lieu); }));
      });
      return g;
    }
    function tableau(n, rv, lignes, libelle) {
      const cols = (n.enfants || []).filter(function (c) { return QUESTIONS.has(c.t) && E.visible(c, S.vue); });
      const t = h("table", { class: "ap-tableau" });
      t.appendChild(h("thead", {}, [h("tr", {}, [h("th")].concat(cols.map(function (c) { return h("th", { html: E.substituer(sansTitreLigne(E.texte(c, "texte", c.texte || "")), c, rv.concat([lignes[0].code])) }); })))]));
      const tb = h("tbody");
      lignes.forEach(function (l) {
        const rvl = rv.concat([l.code]);
        tb.appendChild(h("tr", {}, [h("th", { texte: libelle(l) })].concat(cols.map(function (c) {
          const act = E.actif(c, rvl);
          const td = h("td", { class: act ? "" : "desactive", id: "q-" + E.cle(c, rvl) });
          if (act) { td.appendChild(widget(c, rvl, true)); messages(c, rvl).forEach(function (m) { td.appendChild(m); }); }
          return td;
        }))));
      });
      t.appendChild(tb);
      return h("div", { class: "ap-defile" }, [t]);
    }
    function matrice(n, rv, lignes, libelle) {
      const qs = (n.enfants || []).filter(function (c) { return (c.t === "choix_unique" || c.t === "choix_multiple") && E.visible(c, S.vue); });
      const t = h("table", { class: "ap-tableau ap-matrice" });
      const r0 = rv.concat([lignes[0].code]);
      t.appendChild(h("thead", {}, [
        h("tr", {}, [h("th")].concat(qs.map(function (q) { return h("th", { class: "ap-matrice-q", colspan: String(Math.max(1, E.options(q, r0).length)), html: E.substituer(E.texte(q, "texte", q.texte || ""), q, r0) }); }))),
        h("tr", {}, [h("th")].concat([].concat.apply([], qs.map(function (q) {
          return E.options(q, r0).map(function (o) { return h("th", { texte: o.libelle }); });
        }))))]));
      const tb = h("tbody");
      lignes.forEach(function (l) {
        const rvl = rv.concat([l.code]);
        const cellules = [h("th", { texte: libelle(l) })];
        qs.forEach(function (q) {
          const act = E.actif(q, rvl), brute = E.reponse(q, rvl), k = E.cle(q, rvl);
          E.options(q, r0).forEach(function (o) {
            const coche = q.t === "choix_unique" ? Expr.egal(brute, o.code) : (brute || []).some(function (x) { return Expr.egal(x, o.code); });
            cellules.push(h("td", { class: act ? "" : "desactive", id: "q-" + k }, [act ? h("input", { type: q.t === "choix_unique" ? "radio" : "checkbox", name: k, checked: coche, focus: k + ":" + o.code,
              "aria-label": libelle(l) + " — " + o.libelle,
              onchange: function (e) {
                if (q.t === "choix_unique") repondre(q, rvl, o.code);
                else repondre(q, rvl, e.target.checked ? (brute || []).concat([o.code]) : (brute || []).filter(function (x) { return !Expr.egal(x, o.code); }));
              } }) : null]));
          });
        });
        tb.appendChild(h("tr", {}, cellules));
      });
      t.appendChild(tb);
      const bloc = h("div", { class: "ap-defile" }, [t]);
      lignes.forEach(function (l) {
        qs.forEach(function (q) { messages(q, rv.concat([l.code])).forEach(function (m) { bloc.appendChild(m); }); });
      });
      return bloc;
    }
    function statique(n, rv, act) {
      const d = h("div", { class: "ap-statique" + (act ? "" : " desactive"), id: "q-" + E.cle(n, rv) }, [h("div", { class: "ap-texte", html: titreNoeud(n, rv) })]);
      if (n.image && M.images[n.image]) d.appendChild(h("img", { class: "ap-image", src: M.images[n.image], alt: "" }));
      if (act) messages(n, rv).forEach(function (m) { d.appendChild(m); });
      d.appendChild(alertes(n) || document.createTextNode(""));
      return d;
    }
    function variable(n, rv, act) {
      const v = E.valeur(n, rv);
      return h("div", { class: "ap-variable" + (act ? "" : " desactive") }, [
        h("code", { texte: n.v }), n.etiquette ? h("span", { class: "ap-etiq", texte: n.etiquette }) : null,
        h("b", { texte: v === null || v === undefined ? "—" : E.afficher(n, v, rv) }), alertes(n)]);
    }
    function messages(n, rv) {
      const sortie = [], k = E.cle(n, rv);
      if (S.saisies.has(k)) sortie.push(h("div", { class: "ap-msg err", texte: S.saisies.get(k) }));
      E.messages(n, rv).forEach(function (m) { sortie.push(h("div", { class: "ap-msg " + (m.grave ? "err" : "avert"), html: m.texte })); });
      return sortie;
    }
    function question(n, rv, act) {
      const k = E.cle(n, rv), msgs = act ? messages(n, rv) : [];
      const repondu = Expr.estRepondu(E.valeur(n, rv));
      const carte = h("div", { class: "ap-q" + (act ? "" : " desactive") + (msgs.some(function (m) { return m.classList.contains("err"); }) ? " erreur" : msgs.length ? " avert" : "") + (S.cible === k ? " cible" : ""), id: "q-" + k });
      const badges = [];
      if (n.critique) badges.push(h("span", { class: "ap-badge critique", texte: "critique" }));
      if (n.portee === "superviseur") badges.push(h("span", { class: "ap-badge", texte: "superviseur" }));
      if (n.portee === "cachee") badges.push(h("span", { class: "ap-badge", texte: "cachée" }));
      if (n.portee === "identification") badges.push(h("span", { class: "ap-badge", texte: "identification" }));
      if (badges.length) carte.appendChild(h("div", { class: "ap-badges" }, badges));
      carte.appendChild(h("div", { class: "ap-texte", html: titreNoeud(n, rv) }));
      if (n.instruction) {
        const instr = h("div", { class: "ap-instr", html: E.substituer(E.texte(n, "instruction", n.instruction), n, rv) });
        if (n.masquerInstr && !S.instructions[k]) carte.appendChild(h("button", { type: "button", class: "ap-lien", onclick: function () { S.instructions[k] = true; rendre(); } }, ["Afficher l'instruction"]));
        else carte.appendChild(instr);
      }
      if (act) {
        carte.appendChild(widget(n, rv, false));
        msgs.forEach(function (m) { carte.appendChild(m); });
        if (repondu || S.saisies.has(k)) carte.appendChild(h("button", { type: "button", class: "ap-lien ap-effacer", onclick: function () { delete S.fichiers[k]; repondre(n, rv, null); } }, ["Effacer la réponse"]));
      }
      const a = alertes(n);
      if (a) carte.appendChild(a);
      return carte;
    }

    // ---- saisie
    function masqueRegex(m) {      // comme la tablette : # chiffre, ~ lettre (accents compris), * caractère quelconque
      return new RegExp("^" + Array.from(m).map(function (c) { return c === "#" ? "\\p{Nd}" : c === "~" ? "\\p{L}" : c === "*" ? "." : c.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("") + "$", "u");
    }
    function lireNombre(n, rv, texte) {
      const s = String(texte).replace(/[\s  ]/g, "").replace(",", ".");
      if (s === "") return { valeur: null };
      if (n.t === "entier" && !/^-?\d+$/.test(s)) return { erreur: "Nombre entier attendu" };
      if (n.t === "decimal" && !/^-?(\d+\.?\d*|\.\d+)$/.test(s)) return { erreur: "Nombre attendu" };
      const x = +s;
      if (n.nonNegatif && x < 0 && !(n.speciales || []).some(function (sp) { return sp[0] === x; })) return { erreur: "Le nombre ne peut pas être négatif" };
      if (n.t === "decimal" && n.decimales && (s.split(".")[1] || "").length > n.decimales) return { erreur: "Au plus " + n.decimales + " décimale(s)" };
      if (n.t === "entier" && Math.abs(x) > 2147483647) return { erreur: "Nombre trop grand : un entier va de −2 147 483 647 à 2 147 483 647" };
      if (Math.abs(x) > 9007199254740991) return { erreur: "Nombre trop grand" };
      return { valeur: x };
    }
    function maintenant() {
      const d = new Date();
      return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2) + "T" + ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2) + ":" + ("0" + d.getSeconds()).slice(-2);
    }
    function widget(n, rv, compact) {
      const k = E.cle(n, rv), brute = E.reponse(n, rv);
      const zone = h("div", { class: "ap-saisie" });
      const ajouter = function (e) { zone.appendChild(e); return e; };
      switch (n.t) {
        case "texte": case "code_barres": {
          ajouter(h("input", { type: "text", class: "ap-champ", value: brouillon(k, brute || ""), focus: k, placeholder: n.masque || (n.t === "code_barres" ? "Code lu par le scanner" : ""),
            onchange: function (e) {
              const v = e.target.value.trim();
              if (v && n.masque && !masqueRegex(n.masque).test(v)) return refuser(n, rv, "La réponse doit respecter le masque « " + n.masque + " » (# chiffre, ~ lettre, * n'importe quel caractère).", v);
              repondre(n, rv, v || null, true);
            } }));
          break;
        }
        case "entier": case "decimal": {
          const speciale = (n.speciales || []).some(function (sp) { return sp[0] === brute; });
          ajouter(h("input", { type: "text", inputmode: n.t === "entier" ? "numeric" : "decimal", class: "ap-champ ap-nombre", focus: k,
            value: brouillon(k, brute === null || speciale ? "" : (n.milliers ? formatAffiche(brute, true) : Expr.nombreCourt(brute))),
            onchange: function (e) {
              const r = lireNombre(n, rv, e.target.value);
              if (r.erreur) return refuser(n, rv, r.erreur, e.target.value);
              repondre(n, rv, r.valeur, true);
            } }));
          if (n.speciales && !compact) {
            const l = ajouter(h("div", { class: "ap-options ap-speciales" }));
            n.speciales.forEach(function (sp) {
              l.appendChild(h("label", { class: "ap-option" }, [h("input", { type: "radio", name: k + ":sp", checked: brute === sp[0], focus: k + ":sp" + sp[0],
                onchange: function () { repondre(n, rv, sp[0]); } }), E.tr(n.v + "|valeur_speciale:" + sp[0], sp[1])]));
            });
          }
          break;
        }
        case "choix_unique": case "choix_multiple": {
          const opts = E.options(n, rv);
          if (!opts.length) { ajouter(h("p", { class: "ap-vide", texte: n.cascade ? "Répondez d'abord à la question précédente de la cascade." : n.liee ? "Aucune réponse possible pour l'instant." : "Aucune réponse possible." })); break; }
          if (compact && n.t === "choix_unique") {          // cellule de tableau : liste déroulante native
            ajouter(h("select", { class: "ap-champ", focus: k, onchange: function (e) {
              const o = opts[+e.target.value];
              repondre(n, rv, o ? o.code : null);
            } }, [h("option", { value: "", texte: "—" })].concat(opts.map(function (o, i) { return h("option", { value: String(i), texte: o.libelle, selected: Expr.egal(o.code, brute) }); }))));
            break;
          }
          ajouter(listeChoix(n, rv, k, opts, n.t === "choix_multiple", brute));
          break;
        }
        case "oui_non": {
          const r = brute || { Yes: [], No: [] }, opts = E.options(n, rv);
          const t = ajouter(h("table", { class: "ap-ouinon" }));
          opts.forEach(function (o, i) {
            const etat = r.Yes.indexOf(o.code) >= 0 ? "o" : r.No.indexOf(o.code) >= 0 ? "n" : "";
            const choisir = function (val) {
              const nv = { Yes: r.Yes.filter(function (c) { return c !== o.code; }), No: r.No.filter(function (c) { return c !== o.code; }) };
              if (val === "o") nv.Yes.push(o.code); else if (val === "n") nv.No.push(o.code);
              repondre(n, rv, nv.Yes.length + nv.No.length ? nv : null);
            };
            const pos = r.Yes.indexOf(o.code);
            t.appendChild(h("tr", {}, [h("td", {}, [o.libelle, n.ordonne && pos >= 0 ? h("span", { class: "ap-ordre", texte: String(pos + 1) }) : null]),
              h("td", {}, [h("label", {}, [h("input", { type: "radio", name: k + ":" + i, checked: etat === "o", disabled: etat !== "o" && n.max && r.Yes.length >= n.max, focus: k + ":o" + i, onchange: function () { choisir("o"); } }), " Oui"])]),
              h("td", {}, [h("label", {}, [h("input", { type: "radio", name: k + ":" + i, checked: etat === "n", focus: k + ":n" + i, onchange: function () { choisir("n"); } }), " Non"])]),
              h("td", {}, [etat ? h("button", { type: "button", class: "ap-lien", title: "Effacer", onclick: function () { choisir(""); } }, ["✕"]) : null])]));
          });
          break;
        }
        case "liste": {
          const items = brute || [];
          const l = ajouter(h("div", { class: "ap-liste" }));
          items.forEach(function (it, i) {
            l.appendChild(h("div", { class: "ap-liste-item" }, [h("input", { type: "text", class: "ap-champ", value: it[1], focus: k + ":" + it[0],
              onchange: function (e) { const v = e.target.value.trim(); const nv = items.map(function (x) { return x.slice(); }); if (v) nv[i][1] = v; else nv.splice(i, 1); repondre(n, rv, nv, true); } }),
              h("button", { type: "button", class: "ap-lien", title: "Retirer", onclick: function () { repondre(n, rv, items.filter(function (_, j) { return j !== i; })); } }, ["✕"])]));
          });
          if (!n.max || items.length < n.max) l.appendChild(h("input", { type: "text", class: "ap-champ", placeholder: "Ajouter un élément…", focus: k + ":nouveau",
            onchange: function (e) {
              const v = e.target.value.trim();
              if (!v) return;
              const code = items.reduce(function (m, x) { return Math.max(m, x[0]); }, 0) + 1;
              repondre(n, rv, items.concat([[code, v]]), true);
            } }));
          break;
        }
        case "date": {
          if (n.heureActuelle) {
            ajouter(h("button", { type: "button", class: "ap-bouton", focus: k, onclick: function () { repondre(n, rv, maintenant()); } }, [brute ? "Horodater à nouveau" : "Enregistrer la date et l'heure actuelles"]));
            if (brute) ajouter(h("span", { class: "ap-valeur", texte: Expr.formatDate(Expr.lireDate(brute), true) }));
          } else {
            ajouter(h("input", { type: "date", class: "ap-champ", value: brute ? String(brute).slice(0, 10) : "", focus: k,
              onchange: function (e) { repondre(n, rv, e.target.value ? e.target.value + "T00:00:00" : null, true); } }));
            if (n.dateDefaut && !brute) ajouter(h("button", { type: "button", class: "ap-lien", onclick: function () { repondre(n, rv, n.dateDefaut + "T00:00:00"); } }, ["Date proposée : " + Expr.formatDate(Expr.lireDate(n.dateDefaut), false)]));
          }
          break;
        }
        case "gps": {         // comme sur la tablette : la position vient de l'appareil, jamais d'une saisie
          const encours = S.gps[k] === "recherche";
          if (brute) {
            const d = Expr.lireDate(brute.Timestamp);
            ajouter(h("div", { class: "ap-gps" }, [
              h("div", { class: "ap-gps-coord", texte: brute.Latitude.toFixed(6) + ", " + brute.Longitude.toFixed(6) }),
              h("div", { class: "ap-aide", texte: "Précision " + Math.round(brute.Accuracy) + " m" + (brute.Altitude ? " · altitude " + Math.round(brute.Altitude) + " m" : "") + (d ? " · " + Expr.formatDate(d, true) : "") }),
              h("a", { class: "ap-lien", href: "https://www.openstreetmap.org/?mlat=" + brute.Latitude + "&mlon=" + brute.Longitude + "#map=18/" + brute.Latitude + "/" + brute.Longitude, target: "_blank", rel: "noopener noreferrer" }, ["Voir sur la carte ↗"])]));
          }
          ajouter(h("button", { type: "button", class: "ap-bouton" + (brute ? "" : " principal"), focus: k, disabled: encours, onclick: function () { capterPosition(n, rv, k); } },
            [encours ? "Recherche de la position…" : brute ? "Reprendre la position" : "📍 Enregistrer la position de l'appareil"]));
          if (!brute && !encours) ajouter(h("p", { class: "ap-aide", texte: "Le navigateur demande l'autorisation d'utiliser la position. Sur un ordinateur sans GPS, elle vient du réseau (Wi-Fi) et n'est précise qu'à quelques dizaines de mètres." }));
          break;
        }
        case "geographie": {
          const r = brute || {};
          const champ = function (cle, lib) {
            return h("label", { class: "ap-mini" }, [lib, h("input", { type: "text", inputmode: "decimal", class: "ap-champ", value: r[cle] === undefined ? "" : String(r[cle]), focus: k + ":" + cle,
              onchange: function (e) {
                const x = parseFloat(String(e.target.value).replace(",", "."));
                const nv = Object.assign({ Area: 0, Length: 0, PointsCount: 0 }, r);
                if (isNaN(x) || x < 0) return refuser(n, rv, lib + " : nombre positif attendu");
                nv[cle] = cle === "PointsCount" ? Math.round(x) : x;
                repondre(n, rv, nv, true);
              } })]);
          };
          ajouter(h("p", { class: "ap-aide", texte: "Pas de carte dans l'aperçu : saisissez les mesures du tracé." }));
          ajouter(h("div", { class: "ap-ligne-champs" }, [champ("Area", "Surface (m²)"), champ("Length", "Longueur ou périmètre (m)"), champ("PointsCount", "Nombre de points")]));
          break;
        }
        case "photo": {
          if (n.signature) { ajouter(signature(n, rv, k, brute)); break; }
          if (brute && S.fichiers[k]) ajouter(h("img", { class: "ap-vignette", src: S.fichiers[k], alt: "" }));
          else if (brute) ajouter(h("span", { class: "ap-valeur", texte: "📷 " + (brute.nom || "photo") }));
          ajouter(h("label", { class: "ap-bouton" }, [brute ? "Changer de photo" : "Choisir une photo",
            h("input", { type: "file", accept: "image/*", hidden: true, onchange: function (e) {
              const f = e.target.files[0];
              if (!f) return;
              const lecteur = new FileReader();
              lecteur.onload = function () { S.fichiers[k] = lecteur.result; repondre(n, rv, { nom: f.name }); };
              lecteur.readAsDataURL(f);
            } })]));
          break;
        }
        case "audio": {
          ajouter(h("button", { type: "button", class: "ap-bouton", focus: k, onclick: function () { repondre(n, rv, { nom: "enregistrement.m4a", duree: 5 }); } }, [brute ? "🎙 Enregistrer à nouveau" : "🎙 Simuler un enregistrement"]));
          if (brute) ajouter(h("span", { class: "ap-valeur", texte: "Enregistrement simulé (5 s)" }));
          break;
        }
      }
      return zone;
    }
    function sansAccents(t) { return String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
    /* Réponses d'une question à choix, toujours visibles. Liste déroulante (combobox) ou longue liste : champ de
       filtre au-dessus d'une liste qui défile, comme la recherche de la tablette. */
    function listeChoix(n, rv, k, opts, multiple, brute) {
      const zone = h("div", { class: "ap-choix" });
      const sel = multiple ? (brute || []) : brute;
      const coche = function (code) { return multiple ? sel.some(function (x) { return Expr.egal(x, code); }) : Expr.egal(sel, code); };
      const enListe = n.enListe === true || (typeof n.enListe === "number" && opts.length <= n.enListe);
      const filtrable = (n.combobox && !enListe) || opts.length > 12;
      if (filtrable && !multiple && brute !== null && brute !== undefined) {
        const c = opts.find(function (o) { return Expr.egal(o.code, brute); });
        if (c) zone.appendChild(h("div", { class: "ap-choisi", texte: "✓ " + c.libelle }));
      }
      const l = h("div", { class: "ap-options" + (filtrable ? " ap-defilante" : ""), role: multiple ? "group" : "radiogroup" });
      let compteur = null;
      const appliquer = function () {
        const v = sansAccents((S.filtres[k] || "").trim());
        let nb = 0;
        Array.prototype.forEach.call(l.children, function (c) { const ok = !v || c.dataset.cherche.indexOf(v) >= 0; c.hidden = !ok; if (ok) nb++; });
        if (compteur) compteur.textContent = !v ? opts.length + " réponses" : nb ? nb + " réponse(s) sur " + opts.length : "Aucune réponse ne contient « " + S.filtres[k] + " ».";
      };
      if (filtrable) zone.appendChild(h("input", { type: "search", class: "ap-champ ap-cherche", placeholder: "Tapez pour filtrer…", focus: k + ":filtre", value: S.filtres[k] || "",
        "aria-label": "Filtrer les réponses", oninput: function (e) { S.filtres[k] = e.target.value; appliquer(); } }));
      zone.appendChild(l);
      opts.forEach(function (o, i) {
        const pos = multiple ? sel.findIndex(function (x) { return Expr.egal(x, o.code); }) : -1, oui = coche(o.code);
        l.appendChild(h("label", { class: "ap-option" + (o.image ? " avec-image" : "") + (oui ? " coche" : ""), "data-cherche": sansAccents(o.libelle) }, [
          h("input", { type: multiple ? "checkbox" : "radio", name: k, checked: oui, focus: k + ":" + i, disabled: multiple && !oui && n.max && sel.length >= n.max,
            onchange: function (e) {
              if (!multiple) { if (filtrable) delete S.filtres[k]; return repondre(n, rv, o.code); }
              repondre(n, rv, e.target.checked ? sel.concat([o.code]) : sel.filter(function (x) { return !Expr.egal(x, o.code); }));
            } }),
          o.image && M.images[o.image] ? h("img", { src: M.images[o.image], alt: "" }) : null,
          h("span", { texte: o.libelle }), n.ordonne && pos >= 0 ? h("span", { class: "ap-ordre", texte: String(pos + 1) }) : null]));
      });
      if (filtrable) { compteur = h("p", { class: "ap-aide" }); zone.appendChild(compteur); }
      if (multiple && n.max) zone.appendChild(h("p", { class: "ap-aide", texte: "Au plus " + n.max + " réponse(s)." }));
      appliquer();
      if (filtrable) requestAnimationFrame(function () {       // réponse choisie visible dans la liste
        const c = l.querySelector(".coche:not([hidden])");
        if (c && (c.offsetTop < l.scrollTop || c.offsetTop > l.scrollTop + l.clientHeight - 30)) l.scrollTop = Math.max(0, c.offsetTop - 40);
      });
      return zone;
    }
    const ERREURS_POSITION = {
      1: "Accès à la position refusé. Autorisez la localisation pour cette page (icône à gauche de la barre d'adresse du navigateur), puis cliquez de nouveau.",
      2: "Position indisponible. Vérifiez que la localisation de l'ordinateur est activée (Windows : Paramètres › Confidentialité et sécurité › Localisation ; macOS : Réglages › Confidentialité et sécurité › Service de localisation) et qu'il est connecté au réseau.",
      3: "La position n'a pas été obtenue à temps. Réessayez, de préférence près d'une fenêtre ou en Wi-Fi."
    };
    function capterPosition(n, rv, k) {
      if (!navigator.geolocation || window.isSecureContext === false) {
        return refuser(n, rv, "Ce navigateur ne donne pas accès à la position de l'appareil depuis cette page. Ouvrez l'aperçu dans Chrome, Edge ou Firefox.");
      }
      S.saisies.delete(k);
      S.gps[k] = "recherche";
      rendre();
      navigator.geolocation.getCurrentPosition(function (p) {
        delete S.gps[k];
        const c = p.coords;
        repondre(n, rv, { Latitude: +c.latitude.toFixed(7), Longitude: +c.longitude.toFixed(7), Accuracy: Math.round(c.accuracy * 10) / 10,
          Altitude: c.altitude === null || c.altitude === undefined ? 0 : Math.round(c.altitude * 10) / 10, Timestamp: maintenant() });
      }, function (e) {
        delete S.gps[k];
        refuser(n, rv, ERREURS_POSITION[e.code] || "Position indisponible : " + e.message);
      }, { enableHighAccuracy: true, timeout: 30000, maximumAge: 0 });
    }
    function signature(n, rv, k, brute) {
      const c = h("canvas", { class: "ap-signature", width: 480, height: 150, "aria-label": "Zone de signature" });
      const ctx = c.getContext("2d");
      ctx.lineWidth = 2.2; ctx.lineCap = "round"; ctx.strokeStyle = "#1f2430";
      if (S.fichiers[k]) { const img = new Image(); img.onload = function () { ctx.drawImage(img, 0, 0); }; img.src = S.fichiers[k]; }
      let trace = false, dessine = false;
      const pos = function (e) { const r = c.getBoundingClientRect(); return [(e.clientX - r.left) * c.width / r.width, (e.clientY - r.top) * c.height / r.height]; };
      c.addEventListener("pointerdown", function (e) { trace = true; c.setPointerCapture(e.pointerId); const p = pos(e); ctx.beginPath(); ctx.moveTo(p[0], p[1]); e.stopPropagation(); });
      c.addEventListener("pointermove", function (e) { if (!trace) return; const p = pos(e); ctx.lineTo(p[0], p[1]); ctx.stroke(); dessine = true; });
      c.addEventListener("pointerup", function () {
        trace = false;
        if (dessine) { S.fichiers[k] = c.toDataURL(); E.repondre(n, rv, { nom: "signature.png" }); sauver(); setTimeout(rendre, 0); }
      });
      return h("div", { class: "ap-signature-zone" }, [c, h("p", { class: "ap-aide", texte: brute ? "Signature enregistrée. « Effacer la réponse » pour recommencer." : "Signez avec la souris ou le doigt." })]);
    }

    // ---- page « Terminer »
    function allerA(n, rv) {
      S.cible = E.cle(n, rv);
      aller(lieuDe(n, rv));
      const el = document.getElementById("q-" + S.cible);
      if (el) el.scrollIntoView({ block: "center" });
      setTimeout(function () { S.cible = null; const e2 = document.getElementById("q-" + E.cle(n, rv)); if (e2) e2.classList.remove("cible"); }, 2500);
    }
    function lienQuestion(e) {
      const lieu = e.n.chaine.map(function (r, i) {
        const l = E.lignes(r, e.rv.slice(0, i)).find(function (x) { return x.code === e.rv[i]; });
        return l ? l.titre : String(e.rv[i]);
      }).join(" › ");
      return h("li", {}, [h("button", { type: "button", class: "ap-lien", onclick: function () { allerA(e.n, e.rv); } }, [texteSeul(titreNoeud(e.n, e.rv)) || e.n.v]),
        h("span", { class: "ap-lieu", texte: (lieu ? lieu + " · " : "") + (e.n.v || "") }), e.texte ? h("div", { class: "ap-detail", html: e.texte }) : null]);
    }
    function rendreFin(bilans) {
      const actives = M.sections.map(function (s, i) { return E.actif(s, []) ? i : -1; }).filter(function (i) { return i >= 0; });
      const tout = { erreurs: [], avertissements: [], critiques: [], sansReponse: [], questions: 0, repondues: 0 };
      actives.forEach(function (i) {
        const b = bilans[i];
        tout.erreurs = tout.erreurs.concat(b.erreurs); tout.avertissements = tout.avertissements.concat(b.avertissements);   // sans chaîne : l'aperçu anglais remplace les textes
        tout.critiques = tout.critiques.concat(b.critiques); tout.sansReponse = tout.sansReponse.concat(b.sansReponse);
        tout.questions += b.questions; tout.repondues += b.repondues;
      });
      const regles = E.reglesEnEchec();
      const bloquants = tout.critiques.length + regles.length;
      page.appendChild(h("h1", { class: "ap-section", texte: "Terminer l'entretien" }));
      const tuile = function (n, lib, c) { return h("div", { class: "ap-tuile " + c }, [h("b", { texte: String(n) }), h("span", { texte: lib })]); };
      page.appendChild(h("div", { class: "ap-tuiles" }, [tuile(tout.repondues, "Questions répondues", "ok"), tuile(tout.questions - tout.repondues, "Questions sans réponse", "vide"),
        tuile(tout.erreurs.length, "Erreurs", tout.erreurs.length ? "err" : "ok"), tuile(bloquants, "Points bloquants", bloquants ? "err" : "ok")]));
      const liste = function (titre, elements, rendu) {
        if (!elements.length) return;
        page.appendChild(h("h2", { class: "ap-fin-titre", texte: titre + " (" + elements.length + ")" }));
        page.appendChild(h("ul", { class: "ap-fin-liste" }, elements.slice(0, 200).map(rendu)));
      };
      liste("Règles critiques non respectées", regles, function (r) { return h("li", {}, [h("b", { texte: r.nom }), " — ", h("span", { html: r.texte })]); });
      liste("Questions critiques à corriger", tout.critiques, lienQuestion);
      liste("Erreurs", tout.erreurs, lienQuestion);
      liste("Avertissements", tout.avertissements, lienQuestion);
      liste("Questions sans réponse", tout.sansReponse, lienQuestion);
      const al = [];
      E.alertes.forEach(function (m, id) { m.forEach(function (t) { al.push({ n: E.noeuds[id], t: t }); }); });
      liste("Expressions non évaluées par l'aperçu", al, function (a) { return h("li", {}, [h("code", { texte: a.n ? a.n.v || "?" : "règles" }), " — " + a.t]); });
      page.appendChild(h("h2", { class: "ap-fin-titre", texte: "Note pour le superviseur" }));
      page.appendChild(h("textarea", { class: "ap-champ ap-note-sup", rows: "3", focus: "note", placeholder: "Commentaire sur l'entretien (facultatif)", value: S.note || "",
        oninput: function (e) { S.note = e.target.value; } }));
      page.appendChild(h("div", { class: "ap-bas" }, [h("button", { type: "button", class: "ap-bouton terminer", onclick: function () { S.termine = true; rendre(); } }, ["✓ Terminer l'entretien"])]));
      if (S.termine) page.appendChild(h("div", { class: "ap-bilan " + (bloquants ? "err" : "ok") }, [
        h("b", { texte: bloquants ? "L'entretien ne peut pas être terminé : " + bloquants + " point(s) bloquant(s) ci-dessus." : "Entretien terminé." }),
        h("span", { texte: bloquants ? "Corrigez les questions et règles critiques, puis terminez de nouveau." : "Dans l'aperçu, rien n'est envoyé : les réponses restent dans ce navigateur." })]));
    }

    // ---- rendu général
    function rendre() {
      const actif = document.activeElement;
      const focus = actif && actif.dataset ? actif.dataset.focus : null;
      const selection = focus && actif.type === "text" ? [actif.selectionStart, actif.selectionEnd] : null;
      const y = page.scrollTop;
      const bilans = M.sections.map(function (s) { return E.bilanSection(s, {}); });
      // lieu toujours valable : section active, groupe actif, ligne existante ; sinon on remonte
      if (S.lieu.s !== "fin") {
        if (!M.sections[S.lieu.s] || !E.actif(M.sections[S.lieu.s], [])) {
          const i = M.sections.findIndex(function (s) { return E.actif(s, []); });
          S.lieu = i < 0 ? { s: "fin", g: null, rv: [] } : { s: i, g: null, rv: [] };
        } else {
          const route = chemin(S.lieu);
          let k = route.findIndex(function (e) { return !existe(e); });
          if (k >= 0) {
            const e = route[Math.max(0, k - 1)];
            S.lieu = e.n.t === "section" ? { s: S.lieu.s, g: null, rv: [] } : { s: S.lieu.s, g: e.n.id, rv: e.rv };
          }
        }
      }
      construireTete();
      rendreNav(bilans);
      page.textContent = "";
      const corps = h("div", { class: "ap-contenu" });
      page.appendChild(corps);
      const ajouterPage = function (e) { corps.appendChild(e); };
      if (S.lieu.s === "fin") { const p0 = page; page = corps; rendreFin(bilans); page = p0; }
      else {
        const route = chemin(S.lieu), ici = route[route.length - 1];
        if (route.length > 1) ajouterPage(h("nav", { class: "ap-ariane", "aria-label": "Fil d'Ariane" }, [].concat.apply([], route.slice(0, -1).map(function (e) {
          const lieu = e.n.t === "section" ? { s: S.lieu.s, g: null, rv: [] } : { s: S.lieu.s, g: e.n.id, rv: e.rv };
          return [h("button", { type: "button", class: "ap-lien", onclick: function () { aller(lieu); } }, [titrePage(e)]), h("span", { texte: " › " })];
        }))));
        ajouterPage(h("h1", { class: "ap-section", texte: titrePage(ici) }));
        const a = alertes(ici.n);
        if (a) ajouterPage(a);
        rendreListe(ici.n.enfants || [], ici.n.t === "section" ? [] : ici.rv, corps);
        const boutons = [];
        if (route.length > 1) {
          const parent = route[route.length - 2];
          const lieuParent = parent.n.t === "section" ? { s: S.lieu.s, g: null, rv: [] } : { s: S.lieu.s, g: parent.n.id, rv: parent.rv };
          boutons.push(h("button", { type: "button", class: "ap-bouton", onclick: function () { aller(lieuParent); } }, ["↑ Retour : " + titrePage(parent)]));
          if (ici.n.t === "roster") {
            const lignes = E.lignes(ici.n, ici.rv.slice(0, -1)), i = lignes.findIndex(function (l) { return l.code === ici.rv[ici.rv.length - 1]; });
            if (lignes[i + 1]) boutons.push(h("button", { type: "button", class: "ap-bouton principal", onclick: function () { aller({ s: S.lieu.s, g: ici.n.id, rv: ici.rv.slice(0, -1).concat([lignes[i + 1].code]) }); } }, ["Ligne suivante : " + lignes[i + 1].titre + " →"]));
          }
        } else {
          const suivantes = M.sections.map(function (x, i) { return i; }).filter(function (i) { return i > S.lieu.s && E.actif(M.sections[i], []); });
          boutons.push(h("button", { type: "button", class: "ap-bouton principal", onclick: function () { aller(suivantes.length ? { s: suivantes[0], g: null, rv: [] } : { s: "fin", g: null, rv: [] }); } },
            [suivantes.length ? "Section suivante →" : "Terminer →"]));
        }
        ajouterPage(h("div", { class: "ap-bas" }, boutons));
      }
      page.scrollTop = y;
      sauver();
      if (focus) {
        const el = page.querySelector('[data-focus="' + (window.CSS && CSS.escape ? CSS.escape(focus) : focus) + '"]');
        if (el) { el.focus({ preventScroll: true }); if (selection) try { el.setSelectionRange(selection[0], selection[1]); } catch (e) { /* champ sans sélection */ } }
      }
    }
    restaurer();
    E.recalculer();
    rendre();
    window.apercu = { entretien: E, rendre: rendre, etat: S };
  }

  if (typeof document !== "undefined" && typeof module === "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", demarrerInterface);
    else demarrerInterface();
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { Expr: Expr, Entretien: Entretien, QUESTIONS: QUESTIONS };
  else if (typeof window !== "undefined") window.Excel2susoApercu = { Expr: Expr, Entretien: Entretien };
})();
