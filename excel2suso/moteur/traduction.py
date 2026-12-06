"""Traduction automatique hors ligne des textes du questionnaire.

Moteur : les modèles libres d'Argos Translate (fichiers .argosmodel), exécutés avec CTranslate2 et
SentencePiece, sans aucune connexion. Les modèles se téléchargent une fois (pack de langues), puis
s'installent depuis le fichier. Quand il n'y a pas de modèle direct entre deux langues, la traduction
passe par l'anglais (français → anglais → espagnol, par exemple).

Ce qui ne doit pas changer est protégé : %variable% (substitutions), balises <b>…</b>, $macro et
@optioncode. Une ligne où une protection n'a pas survécu est retraduite morceau par morceau et signalée.
"""

import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

# ------------------------------------------------------------------ langues
# code Argos -> (nom français, autres noms reconnus dans l'en-tête d'une colonne de traduction)
LANGUES = {
    "fr": ("Français", ["french", "francais", "français", "fra", "fre"]),
    "en": ("Anglais", ["english", "anglais", "eng", "inglés", "ingles"]),
    "es": ("Espagnol", ["spanish", "espagnol", "español", "espanol", "spa"]),
    "pt": ("Portugais", ["portuguese", "portugais", "português", "portugues", "por"]),
    "pb": ("Portugais (Brésil)", ["portuguese (brazil)", "portugais (brésil)", "português (brasil)", "pt-br"]),
    "ar": ("Arabe", ["arabic", "arabe", "العربية", "ara"]),
    "sw": ("Swahili", ["swahili", "kiswahili", "swa"]),
    "de": ("Allemand", ["german", "allemand", "deutsch", "deu", "ger"]),
    "it": ("Italien", ["italian", "italien", "italiano", "ita"]),
    "nl": ("Néerlandais", ["dutch", "néerlandais", "neerlandais", "nederlands", "nld"]),
    "ru": ("Russe", ["russian", "russe", "русский", "rus"]),
    "uk": ("Ukrainien", ["ukrainian", "ukrainien", "українська", "ukr"]),
    "tr": ("Turc", ["turkish", "turc", "türkçe", "turkce", "tur"]),
    "fa": ("Persan", ["persian", "persan", "farsi", "فارسی", "fas", "per"]),
    "ur": ("Ourdou", ["urdu", "ourdou", "اردو", "urd"]),
    "hi": ("Hindi", ["hindi", "हिन्दी", "hin"]),
    "bn": ("Bengali", ["bengali", "bangla", "বাংলা", "ben"]),
    "id": ("Indonésien", ["indonesian", "indonésien", "indonesien", "bahasa indonesia", "ind"]),
    "vi": ("Vietnamien", ["vietnamese", "vietnamien", "tiếng việt", "vie"]),
    "th": ("Thaï", ["thai", "thaï", "ไทย", "tha"]),
    "zh": ("Chinois", ["chinese", "chinois", "中文", "zho", "chi"]),
    "ja": ("Japonais", ["japanese", "japonais", "日本語", "jpn"]),
    "ko": ("Coréen", ["korean", "coréen", "coreen", "한국어", "kor"]),
    "pl": ("Polonais", ["polish", "polonais", "polski", "pol"]),
}
# langues proposées en premier pour des enquêtes (ordre d'affichage)
PROPOSEES = ["en", "es", "pt", "ar", "sw", "fr", "ru", "fa", "ur", "hi", "bn", "tr", "uk", "vi", "zh", "de", "it"]
# packs à télécharger une fois (index libre d'Argos Translate) ; le français et les autres langues passent par l'anglais
SOURCE_PACKS = "https://argos-net.com/v1/"
PACKS = {"fr_en": "translate-fr_en-1_9", "en_fr": "translate-en_fr-1_9", "en_es": "translate-en_es-1_0",
         "en_pt": "translate-en_pt-1_9", "en_pb": "translate-en_pb-1_9", "en_ar": "translate-en_ar-1_0",
         "en_sw": "translate-en_sw-1_11", "en_de": "translate-en_de-1_3", "en_it": "translate-en_it-1_0",
         "en_nl": "translate-en_nl-1_8", "en_ru": "translate-en_ru-1_9", "en_uk": "translate-en_uk-1_4",
         "en_tr": "translate-en_tr-1_5", "en_fa": "translate-en_fa-1_5", "en_ur": "translate-en_ur-1_9",
         "en_hi": "translate-en_hi-1_1", "en_bn": "translate-en_bn-1_9", "en_vi": "translate-en_vi-1_9", "en_th": "translate-en_th-1_9", "en_zh": "translate-en_zh-1_9",
         "en_ja": "translate-en_ja-1_1", "en_ko": "translate-en_ko-1_1"}


def _norm(t):
    t = "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


def code_langue(nom):
    """Code de la langue d'une colonne (« English », « Anglais », « en », « Español »…), ou None."""
    n = _norm(nom)
    if not n:
        return None
    for code, (francais, autres) in LANGUES.items():
        if n == code or n == _norm(francais) or n in {_norm(a) for a in autres}:
            return code
    m = re.match(r"^([a-z]{2})([-_ (].*)?$", n)                     # « en-US », « fr (Côte d'Ivoire) »
    if m and m.group(1) in LANGUES:
        return m.group(1)
    for code, (francais, autres) in LANGUES.items():               # « English (UK) », « Anglais - version 2 »
        if any(n.startswith(_norm(x) + " ") or n.startswith(_norm(x) + "(") for x in [francais] + autres):
            return code
    return None


def nom_langue(code):
    return LANGUES.get(code, (code, []))[0]


# ------------------------------------------------------------------ où sont les modèles
def dossiers_langues():
    """Dossiers lus, du plus prioritaire au moins prioritaire : EXCEL2SUSO_LANGUES, « langues » à côté de
    l'exécutable Windows (pack fourni avec l'outil), puis le dossier personnel (packs installés)."""
    dossiers = []
    if os.environ.get("EXCEL2SUSO_LANGUES"):
        dossiers.append(Path(os.environ["EXCEL2SUSO_LANGUES"]))
    if getattr(sys, "frozen", False):
        dossiers.append(Path(sys.executable).resolve().parent / "langues")
    dossiers.append(dossier_installation())
    return dossiers


def dossier_installation():
    return Path(os.environ.get("EXCEL2SUSO_LANGUES") or Path.home() / ".excel2suso" / "langues")


def moteur_disponible():
    """Les bibliothèques du moteur (CTranslate2, SentencePiece) sont-elles installées ?"""
    try:
        import ctranslate2  # noqa: F401
        import sentencepiece  # noqa: F401
        return True
    except ImportError:
        return False


MESSAGE_MOTEUR = ("La traduction automatique a besoin de CTranslate2 et SentencePiece :\n"
                  "    pip install \"excel2suso[traduction]\"\n"
                  "(ils sont déjà inclus dans la version Windows).")


@dataclass
class Modele:
    source: str
    cible: str
    dossier: Path
    version: str = ""
    prefixe: str = ""

    @property
    def paire(self):
        return f"{self.source}_{self.cible}"

    def taille(self):
        """Taille du modèle sur le disque, en octets."""
        return sum(f.stat().st_size for f in self.dossier.rglob("*") if f.is_file())

    @property
    def amovible(self):
        """Installé par l'utilisateur (dossier personnel) : il peut le supprimer depuis excel2suso."""
        try:
            self.dossier.resolve().relative_to(dossier_installation().resolve())
            return True
        except ValueError:
            return False

    @property
    def origine(self):
        return "installé par vous" if self.amovible else "fourni avec excel2suso"


def modeles_installes():
    """{(source, cible): Modele} pour chaque modèle trouvé dans les dossiers de langues."""
    trouves = {}
    for racine in reversed(dossiers_langues()):            # les plus prioritaires écrasent les autres
        if not racine.is_dir():
            continue
        for meta in racine.glob("*/metadata.json"):
            try:
                m = json.loads(meta.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            dossier = meta.parent
            if not (dossier / "model").is_dir() or not (dossier / "sentencepiece.model").exists():
                continue                                      # anciens modèles BPE : non pris en charge
            trouves[(m.get("from_code"), m.get("to_code"))] = Modele(
                m.get("from_code"), m.get("to_code"), dossier, str(m.get("package_version", "")),
                m.get("target_prefix", "") or "")
    return trouves


def chemin(source, cible, modeles=None):
    """Suite de modèles pour aller de source à cible (directe, ou par l'anglais) ; None si impossible."""
    modeles = modeles_installes() if modeles is None else modeles
    if source == cible:
        return []
    if (source, cible) in modeles:
        return [modeles[(source, cible)]]
    if (source, "en") in modeles and ("en", cible) in modeles:
        return [modeles[(source, "en")], modeles[("en", cible)]]
    return None


def manquants(source, cible, modeles=None):
    """Packs à installer pour traduire de source vers cible."""
    modeles = modeles_installes() if modeles is None else modeles
    if chemin(source, cible, modeles) is not None:
        return []
    besoin = [f"{source}_{cible}"] if "en" in (source, cible) else [f"{source}_en", f"en_{cible}"]
    return [p for p in besoin if tuple(p.split("_")) not in modeles]


# ------------------------------------------------------------------ installation des packs
def installer(fichier):
    """Installe un ou plusieurs modèles depuis un .argosmodel, un .zip de .argosmodel ou un dossier.
    Hors ligne. Renvoie la liste des paires installées (« fr_en »…)."""
    fichier = Path(fichier)
    if fichier.is_dir():
        paires = []
        for f in sorted(fichier.glob("*.argosmodel")) + sorted(fichier.glob("*.zip")):
            paires += installer(f)
        return paires
    with zipfile.ZipFile(fichier) as z:
        noms = z.namelist()
        internes = [n for n in noms if n.lower().endswith(".argosmodel")]
        if internes:                                           # un zip qui contient des .argosmodel
            with tempfile.TemporaryDirectory() as tmp:
                paires = []
                for n in internes:
                    cible = Path(tmp) / Path(n).name
                    with z.open(n) as src, open(cible, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    paires += installer(cible)
                return paires
        metas = [n for n in noms if n.endswith("metadata.json") and n.count("/") == 1]
        if not metas:
            raise ValueError(f"{fichier.name} n'est pas un modèle de traduction (.argosmodel).")
        dest_racine = dossier_installation()
        dest_racine.mkdir(parents=True, exist_ok=True)
        paires = []
        for meta in metas:
            haut = meta.split("/")[0]
            m = json.loads(z.read(meta).decode("utf-8"))
            for n in noms:
                if not n.startswith(haut + "/") or n.endswith("/"):
                    continue
                relatif = Path(*Path(n).parts[1:])
                if ".." in relatif.parts:                      # archive piégée : refusée
                    raise ValueError(f"Chemin refusé dans {fichier.name} : {n}")
            dest = dest_racine / haut
            if dest.exists():
                shutil.rmtree(dest)
            for n in noms:
                if n.startswith(haut + "/") and not n.endswith("/"):
                    sortie = dest / Path(*Path(n).parts[1:])
                    sortie.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(n) as src, open(sortie, "wb") as dst:
                        shutil.copyfileobj(src, dst)
            paires.append(f"{m.get('from_code')}_{m.get('to_code')}")
        _Traducteur.oublier()
        return paires


def lien_telechargement(paire):
    """Adresse où télécharger une fois le pack d'une paire (« fr_en »), ou None."""
    return SOURCE_PACKS + PACKS[paire] + ".argosmodel" if paire in PACKS else None


def couverture(langues, source, modeles=None):
    """Pour chaque nom de colonne : (code, prêt ?, détail) — état de la traduction automatique."""
    modeles = modeles_installes() if modeles is None else modeles
    sortie = {}
    for nom in langues:
        code = code_langue(nom)
        if code is None:
            sortie[nom] = (None, False, "langue non reconnue : traduction à la main")
        elif code == source:
            sortie[nom] = (code, False, "même langue que le questionnaire")
        elif chemin(source, code, modeles) is not None:
            sortie[nom] = (code, True, "traduction automatique prête" + ("" if "en" in (source, code) else " (par l'anglais)"))
        else:
            sortie[nom] = (code, False, "à installer : " + ", ".join(manquants(source, code, modeles)))
    return sortie


def desinstaller(paire):
    m = modeles_installes().get(tuple(paire.split("_")))
    if m and m.amovible:
        shutil.rmtree(m.dossier)
        _Traducteur.oublier()
        return True
    return False


# ------------------------------------------------------------------ protection des textes
PROTEGES = re.compile(r"%[A-Za-z_][A-Za-z0-9_.]*%|<[^<>]+>|\$[A-Za-z_][A-Za-z0-9_]*|@[A-Za-z_][A-Za-z0-9_]*")


def proteger(texte):
    """Remplace les parties à garder par des jetons [0], [1]… ; renvoie (texte, parties)."""
    parties = []

    def remplacer(m):
        parties.append(m.group(0))
        return f"[{len(parties) - 1}]"

    return PROTEGES.sub(remplacer, texte), parties


def restaurer(texte, parties):
    """Remet les parties protégées ; None si un jeton a disparu ou a été dupliqué."""
    for k in range(len(parties)):
        if len(re.findall(rf"\[\s*{k}\s*\]", texte)) != 1:
            return None
    for k, p in enumerate(parties):
        texte = re.sub(rf"\[\s*{k}\s*\]", lambda _m, p=p: p, texte)
    return texte


def phrases(texte):
    """Découpe en phrases (fin par . ! ? … suivie d'un espace), en gardant les espaces entre elles."""
    morceaux = re.split(r"(?<=[.!?…])(\s+)(?=\S)", texte)
    return [m for m in morceaux if m]


# ------------------------------------------------------------------ le moteur
class _Traducteur:
    """Un modèle chargé (gardé en mémoire : le chargement prend quelques secondes)."""
    _caches = {}
    _verrou = threading.Lock()

    def __init__(self, modele):
        import ctranslate2
        import sentencepiece
        self.modele = modele
        self.sp = sentencepiece.SentencePieceProcessor(model_file=str(modele.dossier / "sentencepiece.model"))
        fils = max(1, min(8, (os.cpu_count() or 2) - 1))
        self.ct2 = ctranslate2.Translator(str(modele.dossier / "model"), device="cpu", inter_threads=1,
                                          intra_threads=fils)

    @classmethod
    def charger(cls, modele):
        with cls._verrou:
            cle = str(modele.dossier)
            if cle not in cls._caches:
                cls._caches[cle] = cls(modele)
            return cls._caches[cle]

    @classmethod
    def oublier(cls):
        with cls._verrou:
            cls._caches.clear()

    def traduire(self, segments):
        """Liste de phrases -> liste de traductions (même ordre)."""
        if not segments:
            return []
        jetons = [self.sp.encode(s, out_type=str) for s in segments]
        prefixe = [[self.modele.prefixe]] * len(jetons) if self.modele.prefixe else None
        resultats = self.ct2.translate_batch(jetons, target_prefix=prefixe, replace_unknowns=True,
                                             max_batch_size=1024, batch_type="tokens", beam_size=2,
                                             num_hypotheses=1, length_penalty=0.2)
        sortie = []
        for r in resultats:
            t = r.hypotheses[0]
            if self.modele.prefixe and t and t[0] == self.modele.prefixe:
                t = t[1:]
            sortie.append(self.sp.decode_pieces(t).replace("▁", " ").strip())
        return sortie


@dataclass
class Bilan:
    traduites: int = 0
    deja_remplies: int = 0
    a_verifier: list = field(default_factory=list)      # (ligne, raison)
    ignorees: int = 0


class Traduction:
    """Traduit des textes de la langue source vers la langue cible, hors ligne."""

    def __init__(self, source, cible, modeles=None):
        if not moteur_disponible():
            raise RuntimeError(MESSAGE_MOTEUR)
        etapes = chemin(source, cible, modeles)
        if etapes is None:
            besoin = ", ".join(f"{nom_langue(p.split('_')[0])} → {nom_langue(p.split('_')[1])}"
                               for p in manquants(source, cible, modeles))
            raise RuntimeError(f"Modèle de traduction manquant : {besoin}. Installez le pack de langues.")
        self.source, self.cible = source, cible
        self.etapes = [_Traducteur.charger(m) for m in etapes]

    def _brut(self, textes, etape):
        """Traduction d'une étape (un modèle), texte découpé en lignes puis en phrases."""
        plan, segments = [], []
        for texte in textes:
            morceaux = []
            for ligne in texte.split("\n"):
                parts = phrases(ligne) if ligne.strip() else [ligne]
                morceaux.append([(p, len(segments) + k) for k, p in enumerate(parts)])
                segments += parts
            plan.append(morceaux)
        indices = [i for i, s in enumerate(segments) if s.strip()]
        correspondance = dict(zip(indices, etape.traduire([segments[i] for i in indices])))
        return ["\n".join("".join(correspondance.get(k, p) for p, k in parts) for parts in morceaux)
                for morceaux in plan]

    def _etape(self, etape, textes):
        """Une étape de traduction en gardant les parties protégées : on essaie plusieurs formes de jetons
        (les modèles n'en respectent pas tous), puis, en dernier recours, morceau par morceau."""
        resultats = [None] * len(textes)
        douteux = [False] * len(textes)
        restants = []
        for k, texte in enumerate(textes):
            if PROTEGES.search(texte):
                restants.append(k)
            else:
                resultats[k] = None                      # traduits ensemble ci-dessous
        sans = [k for k in range(len(textes)) if k not in restants]
        for k, trad in zip(sans, self._brut([textes[k] for k in sans], etape)):
            resultats[k] = trad
        for forme in JETONS:
            if not restants:
                break
            essais = []
            for k in restants:
                parties = PROTEGES.findall(textes[k])
                jetons = [forme(n) for n in range(len(parties))]
                if any(j in textes[k] for j in jetons):
                    continue                              # le jeton existe déjà dans le texte : forme suivante
                it = iter(jetons)
                essais.append((k, PROTEGES.sub(lambda _m: next(it), textes[k]), parties, jetons))
            traduits = self._brut([e[1] for e in essais], etape)
            for (k, _, parties, jetons), trad in zip(essais, traduits):
                if all(trad.count(j) == 1 for j in jetons):
                    for j, p in zip(jetons, parties):
                        trad = trad.replace(j, p)
                    resultats[k] = trad
            restants = [k for k in restants if resultats[k] is None]
        for k in restants:                                # morceau par morceau, protections intactes
            morceaux = PROTEGES.split(textes[k])
            gardes = PROTEGES.findall(textes[k])
            a_traduire = [m for m in morceaux if m.strip()]
            it = iter(self._brut(a_traduire, etape))
            texte = ""
            for i, m in enumerate(morceaux):
                texte += next(it) if m.strip() else m
                if i < len(gardes):
                    texte += (" " if texte and not texte.endswith(" ") else "") + gardes[i] + " "
            resultats[k] = re.sub(r"\s+([?!:;.,])", r"\1", texte).strip()
            douteux[k] = True
        return resultats, douteux

    def traduire(self, textes):
        """Liste de textes -> liste de (traduction, à_vérifier). Les parties protégées sont gardées ;
        par l'anglais, elles sont remises en place après chaque étape."""
        courants, douteux = list(textes), [False] * len(textes)
        for etape in self.etapes:
            courants, d = self._etape(etape, courants)
            douteux = [a or b for a, b in zip(douteux, d)]
        return list(zip(courants, douteux))


# formes de jetons, de la plus sûre à la moins sûre (mesuré sur fr→en, en→es, en→fr, en→ar)
JETONS = [lambda n: f"X{n}X", lambda n: f"Q{n}Q{n}", lambda n: f"7000{n}", lambda n: f"9{n}{n}9{n}"]


def remplir(lignes, colonne, source, cible, ecraser=False, progression=None, arret=None, modeles=None):
    """Remplit la colonne d'une langue dans les lignes de la feuille « traductions ».

    lignes : dicts avec « original » ; colonne : nom de la colonne (ex. « English »).
    Ne touche pas aux cellules déjà remplies (sauf ecraser=True). progression(fait, total) ; arret : Event.
    Renvoie un Bilan ; les lignes à relire sont listées avec la raison."""
    traduction = Traduction(source, cible, modeles)
    bilan = Bilan()
    a_faire = []
    for i, r in enumerate(lignes):
        original = str(r.get("original") or "")
        if not original.strip() or re.fullmatch(r"\(.*\)", original.strip()):
            bilan.ignorees += 1                               # vide, ou « (titre du questionnaire) »
            continue
        if str(r.get(colonne) or "").strip() and not ecraser:
            bilan.deja_remplies += 1
            continue
        if not re.search(r"[^\W\d_]", original):              # que des chiffres ou des symboles
            r[colonne] = original
            bilan.traduites += 1
            continue
        a_faire.append(i)
    lot = 24
    for debut in range(0, len(a_faire), lot):
        if arret is not None and arret.is_set():
            break
        indices = a_faire[debut:debut + lot]
        resultats = traduction.traduire([str(lignes[i]["original"]) for i in indices])
        for i, (texte, douteux) in zip(indices, resultats):
            lignes[i][colonne] = texte
            bilan.traduites += 1
            if douteux:
                bilan.a_verifier.append((i, "variables ou balises du texte replacées à la main : vérifier l'ordre"))
        if progression:
            progression(min(debut + lot, len(a_faire)), len(a_faire))
    return bilan
