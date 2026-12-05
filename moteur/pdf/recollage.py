"""Recollage des lignes coupées par le PDF.

Le Designer coupe les lignes à largeur fixe, parfois au milieu d'un mot (« POURSUIVR / E »), parfois sur une
espace qui disparaît. Pour chaque coupure, on décide s'il faut une espace :
- expressions (code C#) : selon les identifiants connus et les opérateurs ;
- texte : selon le vocabulaire du document lui-même (mots vus entiers ailleurs), la ponctuation et
  quelques mots courants."""

import re
from collections import Counter

from .lecture import COLONNE, MARGE, lignes_de, texte

MOT = r"[A-Za-zÀ-ÿœŒ'’]+"
MOTS_OUTILS = {"ou", "de", "la", "le", "les", "et", "à", "en", "du", "des", "un", "une", "au", "aux", "par", "pour",
               "sur", "ne", "pas", "se", "sa", "son", "ses", "ce", "qui", "que", "est", "il", "ils", "elle", "on",
               "dans", "avec", "sans", "leur", "leurs", "a", "y", "si", "plus", "tout", "tous", "être",
               "the", "and", "with"}
OUTILS_APRES = {"de", "du", "des", "et", "ou", "par", "pour", "les", "sur", "dans", "avec", "en", "au", "aux",
                "un", "une", "que", "qui", "la", "le", "the", "and", "with"}
# mots complets fréquents dans les questionnaires, rarement vus entiers dans un même document
LEXIQUE = ("auprès", "minimale", "minimum", "ainsi", "veillera", "régulière", "régulier", "entourés", "telles",
           "prévaudra", "sauvegarder", "porte", "notamment", "également", "afin", "lorsque", "chaque", "selon",
           "depuis", "pendant", "après", "avant", "contre", "entre", "vers", "chez", "sous", "parmi")
MOTS_CS = {"self", "null", "true", "false", "new", "string", "int", "double", "bool", "return", "var", "is", "not",
           "and", "or", "DateTime", "Regex", "IsMatch", "Contains", "Count", "Where", "Select", "Sum", "Any", "All",
           "Length", "Value", "HasValue", "ConsistsOf", "IsAnswered", "GetValueOrDefault", "FullYearsSince", "Parse",
           "System", "Text", "RegularExpressions", "Accuracy", "First", "FirstOrDefault", "ToString", "Max", "Min",
           "Round", "Math", "InRange", "Floor"}
OPERATEURS = ("==", "!=", "<=", ">=", "&&", "||", "=>", "??", "++", "--", "+=", "-=")
TERMINAISONS = re.compile(r"^(nn|ss|ll|rr|mm|tt|pp|ff|cc|s|es|ent|ement|ment|tion|ait|aient)")


class Recolleur:
    def __init__(self, blocs):
        self.vocab = Counter()
        self.idents = set()
        self.incertains = []          # décisions prises faute de mieux (pour le rapport)
        self._apprendre(blocs)

    # ------------------------------------------------------------ vocabulaire
    def _ajouter(self, t):
        for m in re.findall(MOT, t):
            m = m.lower()
            self.vocab[m] += 1
            nu = re.sub(r"^[a-z][’']", "", m)
            if nu != m:
                self.vocab[nu] += 1

    def _apprendre(self, blocs):
        """Mots entiers : ceux qui ne touchent pas une coupure, et ceux dont la coupure est sûre."""
        for b in blocs:
            mots = b.get("mots", [])
            for w in mots:
                if w["mono"]:
                    self.idents.update(re.findall(r"\w+", w["t"]))
            for colonne in ([w for w in mots if MARGE <= w["x"] < COLONNE], [w for w in mots if w["x"] >= COLONNE]):
                ls = lignes_de(colonne)
                for k, l in enumerate(ls):
                    for w in l[1:-1]:
                        self._ajouter(w["t"])
                    prec = ls[k - 1][-1]["t"] if k else ""
                    if len(l) > 1 and (k == 0 or prec[-1:] in ".?!:;,)»" or l[0]["s"] != ls[k - 1][-1]["s"]):
                        self._ajouter(l[0]["t"])
                    suiv = ls[k + 1][0]["t"] if k + 1 < len(ls) else ""
                    if len(l) > 1 and (not suiv or suiv[:1].isupper() or suiv[:1] in "?!:;«(<"):
                        self._ajouter(l[-1]["t"])
        for m in LEXIQUE:
            self.vocab[m] += 1

    def connu(self, mot):
        return self.vocab.get(mot.lower(), 0) > 0

    # ------------------------------------------------------------ recollage
    def recoller(self, lignes, largeur, code=False, taille=12.0):
        """lignes : [(texte, x1)] -> texte ; largeur : bord droit de la colonne."""
        if not lignes:
            return ""
        if len(lignes) >= 3 or (code and len(lignes) >= 2 and largeur > 400):
            largeur = max(x for _, x in lignes)          # bord droit réel du paragraphe
        resultat = lignes[0][0]
        for k in range(1, len(lignes)):
            prec_x1 = lignes[k - 1][1]
            suiv = lignes[k][0]
            if not suiv:
                continue
            pleine = prec_x1 >= largeur - (6 if code else taille * 1.1)
            dans_chaine = code and len(re.findall(r'(?<!\\)"', resultat)) % 2 == 1
            if dans_chaine and resultat[-1:].isalpha() and suiv[:1].isalpha():
                espace = self.espace_texte(resultat, suiv)
            elif not pleine:
                espace = True
            else:
                espace = self.espace_code(resultat, suiv) if code else self.espace_texte(resultat, suiv)
            resultat += (" " if espace else "") + suiv
        return resultat

    def recoller_statique(self, lignes, bord=556.0):
        """Texte statique (HTML) : un vrai saut de ligne devient <br>, un retour automatique une espace."""
        if not lignes:
            return ""
        resultat = texte(lignes[0])
        for k in range(1, len(lignes)):
            prec, suiv = lignes[k - 1], lignes[k]
            t = texte(suiv)
            ecart = suiv[0]["y"] - prec[0]["y"]
            hauteur = prec[0]["s"] * 1.15
            premier = suiv[0]["x1"] - suiv[0]["x"]
            if len(texte(prec)) <= 2 and not texte(prec).isalnum():      # pictogramme seul (⚠)
                resultat += " " + t
            elif ecart > hauteur * 1.6:
                resultat += "<br><br>" + t
            elif prec[-1]["x1"] + 4 + premier <= bord:                     # le mot suivant aurait tenu
                resultat += "<br>" + t
            else:
                pleine = prec[-1]["x1"] >= bord - prec[-1]["s"] * 1.1
                resultat += ((" " if self.espace_texte(resultat, t) else "") if pleine else " ") + t
        return resultat

    # ------------------------------------------------------------ règles
    def espace_code(self, avant, apres):
        a, b = avant[-1], apres[0]
        if len(re.findall(r'(?<!\\)"', avant)) % 2 == 1:      # dans une chaîne littérale
            return bool(re.search(r'ConsistsOf\("[^"]*$', avant)) and b in "'-"
        if (a + b) in OPERATEURS:
            return False
        if re.match(r"\w", a) and re.match(r"\w", b):
            gauche = re.search(r"\w+$", avant).group(0)
            droite = re.match(r"\w+", apres).group(0)
            if (gauche + droite) in self.idents or (gauche + droite) in MOTS_CS:
                return False
            connus = self.idents | MOTS_CS
            return gauche in connus and droite in connus
        if a in "|&=<>!?:+*/%" or b in "|&=<>!?:+*/%":
            return a not in "(.[" and b not in ").],"
        return False

    def espace_texte(self, avant, apres):
        a, b = avant[-1], apres[0]
        if b in "?!:;»" or a in "«":
            return True
        if a in ".,;:!?)»" and not (a in ".," and b.isdigit()):
            return True
        if a.islower() and b.isupper():
            return True
        if not (a.isalpha() and b.isalpha()):
            if a.isdigit() and b.isdigit():
                return False
            return a in ",.)" or b in "(<«" or (a.isalpha() and b.isdigit()) or (a.isdigit() and b.isalpha())
        gauche = re.search(MOT + "$", avant).group(0).lower()
        droite = re.match(MOT, apres).group(0).lower()
        g_nu = re.sub(r"^[a-z][’']", "", gauche)
        if re.match(r"^(d|l|n|s|j|c|qu|jusqu)[’']", droite):
            return True
        if self.vocab.get(gauche + droite) or self.vocab.get(g_nu + droite):
            return False
        if self.connu(gauche) and self.connu(droite) and len(droite) > 1:
            return True
        if gauche in MOTS_OUTILS and len(droite) >= 4:
            return True
        if droite in MOTS_OUTILS and (self.connu(gauche) or self.connu(g_nu)) and len(g_nu) >= 3:
            return True
        if droite in OUTILS_APRES and len(g_nu) >= 5:
            return True
        if len(g_nu) >= 4 and len(droite) >= 4 and self.connu(droite):
            return True
        if (self.connu(gauche) or self.connu(g_nu)) and len(g_nu) >= 3 and len(droite) >= 4 \
                and not re.search(r"(sp|mp|rp|bl|pl|cr|tr|pr|gr|dr|br|fr)$", g_nu) \
                and not (len(droite) <= 6 and TERMINAISONS.match(droite)):
            self.incertains.append(f"{avant[-20:]}|{apres[:20]}")
            return True
        self.incertains.append(f"{avant[-20:]}|{apres[:20]}")
        return False
