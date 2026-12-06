"""Vérification complète d'un Projet avant envoi."""

import os
import re

from .choix import Modalites
from .constantes import (AFFICHAGES, EXTENSIONS_IMAGES, GEOMETRIES, MODES_SAISIE, PORTEES, PREFIXE_AVERTISSEMENT, PREFIXE_TABLE, RE_NOM,
                         RE_VARIABLE, TYPES, TYPES_CHOIX, TYPES_IDENTIFIANTS, TYPES_LIABLES, TYPES_QUESTION,
                         TYPES_SANS_VALIDATION, TYPES_TAILLE_ROSTER, TYPES_VARIABLE)
from .images import verifier_image
from .outils import est_oui, lignes_de, lire_modalites, norm
from .projet import ProjetValide
from .traductions import Traductions


class ErreursValidation(ValueError):
    """Liste d'erreurs, une par ligne (« ligne 12 : … », « feuille categories, ligne 3 : … »)."""

    def __init__(self, messages):
        self.messages = list(messages)
        super().__init__("\n".join(self.messages))


class Validateur:
    """Vérifie un Projet feuille par feuille et construit le ProjetValide.

    Les méthodes valider_<feuille>() sont utilisables séparément (l'éditeur s'en sert pour
    préremplir les traductions) ; les erreurs s'accumulent dans self.erreurs."""

    def __init__(self, projet, verifier_expressions=True):
        self.projet = projet.copie().numeroter()
        self.erreurs = []
        self.verifier_expressions = verifier_expressions

    # ------------------------------------------------------------- ensemble
    def valider(self):
        """-> ProjetValide, ou lève ErreursValidation."""
        images = self.valider_images()
        categories, cat_images = self.valider_categories(images)
        macros = self.valider_macros()
        regles = self.valider_regles()
        tables = self.valider_tables()
        items = self.valider_questions(categories, images)
        self._verifier_noms(items, categories, macros, tables)
        if self.verifier_expressions:
            from .expressions import VerificateurExpressions
            VerificateurExpressions(items, macros, tables, self.erreurs).verifier(macros, regles)
        traductions = Traductions.verifier(self.projet.traductions or {}, items, categories, regles, self.erreurs)
        valide = ProjetValide(items=items, categories=categories, cat_images=cat_images, macros=macros,
                              regles=regles, images=images, tables=tables, traductions=traductions,
                              parametres=self.valider_parametres())
        if not self.erreurs:
            from .commandes import ConstructeurCommandes, ErreurStructure
            try:
                ConstructeurCommandes(valide, "0" * 32, couverture="0" * 32).construire()
            except ErreurStructure as e:
                self.erreurs.append(str(e))
        if self.erreurs:
            raise ErreursValidation(self.erreurs)
        return valide

    def _verifier_noms(self, items, categories, macros, tables):
        auto = {Modalites.liste_de_categories(r) for r in items
                if Modalites.liste_de_categories(r) and not r.get("_categorie")}
        conflits = auto & set(categories)
        if conflits:
            self.erreurs.append("les listes créées automatiquement (" + ", ".join(sorted(conflits)) + ") portent "
                                "le nom d'une liste de la feuille categories : renommez celle-ci")
        noms = [m["nom"].lower() for m in macros] + [t.lower() for t in tables] + [c.lower() for c in categories]
        if len(set(noms)) != len(noms):
            self.erreurs.append("un même nom est utilisé pour plusieurs macros/tables/listes de catégories")

    # --------------------------------------------------------------- images
    def valider_images(self):
        """-> {nom: chemin}"""
        sortie, dossier = {}, self.projet.dossier
        for r in self.projet.images:
            ou = f"feuille images, ligne {r['_ligne']}"
            nom, fichier = r.get("nom", ""), r.get("fichier", "")
            if not RE_NOM.match(nom):
                self.erreurs.append(f"{ou} : nom d'image invalide « {nom} » (lettre puis lettres/chiffres/_, 25 car. max)")
                continue
            if nom.lower() in {k.lower() for k in sortie}:
                self.erreurs.append(f"{ou} : image « {nom} » définie deux fois")
            if not fichier:
                self.erreurs.append(f"{ou} : chemin du fichier vide")
                continue
            if not dossier and not os.path.isabs(fichier):
                self.erreurs.append(f"{ou} : enregistrez d'abord le classeur (le chemin « {fichier} » est relatif "
                                    "à son dossier)")
                continue
            chemin = fichier if os.path.isabs(fichier) else os.path.join(dossier or "", fichier)
            if not os.path.isfile(chemin):
                self.erreurs.append(f"{ou} : fichier introuvable « {chemin} »")
                continue
            if os.path.splitext(chemin)[1].lower() not in EXTENSIONS_IMAGES:
                self.erreurs.append(f"{ou} : format non pris en charge ({', '.join(sorted(EXTENSIONS_IMAGES))})")
            else:
                probleme = verifier_image(chemin)
                if probleme:
                    self.erreurs.append(f"{ou} : « {os.path.basename(chemin)} » n'est pas une image valide : "
                                        f"{probleme}. Ouvrez-la et réenregistrez-la avec un logiciel d'images.")
            sortie[nom] = chemin
        return sortie

    # ----------------------------------------------------------- catégories
    def valider_categories(self, images=None):
        """-> ({liste: [(valeur, libellé, parent)]}, {liste: {(valeur, parent): image}})"""
        listes, imgs = {}, {}
        for r in self.projet.categories:
            ou = f"feuille categories, ligne {r['_ligne']}"
            nom = r.get("categorie", "")
            if not RE_NOM.match(nom):
                self.erreurs.append(f"{ou} : nom de liste invalide « {nom} » (lettre puis lettres/chiffres/_, 25 car. max)")
                continue
            try:
                valeur = int(str(r.get("valeur", "")).strip())
            except ValueError:
                self.erreurs.append(f"{ou} : la valeur doit être un nombre entier")
                continue
            parent = str(r.get("parent", "")).strip()
            try:
                parent = int(parent) if parent else None
            except ValueError:
                self.erreurs.append(f"{ou} : le parent doit être un nombre entier")
                continue
            if not r.get("libelle"):
                self.erreurs.append(f"{ou} : libellé vide")
                continue
            image = (r.get("image") or "").strip()
            if image:
                if images is not None and image not in images:
                    self.erreurs.append(f"{ou} : image « {image} » absente de la feuille images")
                imgs.setdefault(nom, {})[(valeur, parent)] = image
            libelle = r["libelle"].replace("\t", " ").replace("\n", " ")
            listes.setdefault(nom, []).append((valeur, libelle, parent, r["_ligne"]))
        for nom, elements in listes.items():
            if len(elements) < 2:
                self.erreurs.append(f"feuille categories : la liste « {nom} » doit avoir au moins 2 catégories")
            if len({p is None for _, _, p, _ in elements}) > 1:
                self.erreurs.append(f"feuille categories : la liste « {nom} » mélange des lignes avec et sans parent")
            vus = set()
            for v, _, p, ligne in elements:
                if (v, p) in vus:
                    self.erreurs.append(f"feuille categories, ligne {ligne} : valeur {v} en double dans « {nom} »")
                vus.add((v, p))
            self._libelles_en_double(elements, f"feuille categories, ligne {{}}", f"la liste « {nom} »")
        return {n: [(v, t, p) for v, t, p, _ in el] for n, el in listes.items()}, imgs

    def _libelles_en_double(self, elements, ou_modele, quoi, unite="lignes"):
        """Le Designer refuse deux catégories de même libellé et de même parent (« Duplicated categories »)."""
        groupes = {}
        for v, libelle, p, ligne in elements:
            groupes.setdefault((libelle.strip(), p), []).append(ligne)
        for (libelle, p), lignes in groupes.items():
            if len(lignes) > 1:
                ou = ou_modele.format(lignes[1])
                detail = ", ".join(str(x) for x in lignes[:6]) + (" …" if len(lignes) > 6 else "")
                self.erreurs.append(f"{ou} : libellé « {libelle} » répété {len(lignes)} fois dans {quoi}"
                                    + (f" avec le même parent {p}" if p is not None else "")
                                    + f" ({unite} {detail}) ; le Designer refuse les doublons : "
                                      "rendez chaque libellé unique (ex. ajoutez le code)")

    # ---------------------------------------------------- macros et règles
    def valider_macros(self):
        sortie, vus = [], set()
        for r in self.projet.macros:
            ou = f"feuille macros, ligne {r['_ligne']}"
            nom = (r.get("nom") or "").lstrip("$")
            if not RE_NOM.match(nom):
                self.erreurs.append(f"{ou} : nom de macro invalide « {r.get('nom', '')} »")
                continue
            if nom.lower() in vus:
                self.erreurs.append(f"{ou} : macro « {nom} » définie deux fois")
            vus.add(nom.lower())
            if not r.get("contenu"):
                self.erreurs.append(f"{ou} : contenu vide")
            sortie.append({"nom": nom, "contenu": r.get("contenu", ""), "description": r.get("description", "")})
        return sortie

    def valider_regles(self):
        sortie, vus = [], set()
        for k, r in enumerate(self.projet.regles):
            ou = f"feuille regles_critiques, ligne {r['_ligne']}"
            nom = r.get("nom", "")
            if nom and not RE_VARIABLE.match(nom):
                self.erreurs.append(f"{ou} : nom invalide « {nom} »")
                continue
            if nom and nom.lower() in vus:
                self.erreurs.append(f"{ou} : règle « {nom} » définie deux fois")
            vus.add(nom.lower())
            if not r.get("message"):
                self.erreurs.append(f"{ou} : message vide")
            if not r.get("expression"):
                self.erreurs.append(f"{ou} : expression vide")
            sortie.append({"nom": nom or f"regle{k + 1}", "message": r.get("message", ""),
                           "expression": r.get("expression", ""), "description": r.get("description", "")})
        return sortie

    # --------------------------------------------------------------- tables
    def valider_tables(self):
        sortie = {}
        for nom, table in self.projet.tables.items():
            ou = f"feuille {PREFIXE_TABLE}{nom}"
            if not RE_NOM.match(nom):
                self.erreurs.append(f"{ou} : nom de table invalide « {nom} »")
                continue
            colonnes = [c.strip() for c in table.get("colonnes", [])]
            if not colonnes or norm(colonnes[0]) != "rowcode":
                self.erreurs.append(f"{ou} : la première colonne doit s'appeler « rowcode »")
                continue
            if len(colonnes) < 2:
                self.erreurs.append(f"{ou} : il faut au moins une colonne de valeurs après rowcode")
            mauvaises = [c for c in colonnes[1:] if not RE_VARIABLE.match(c)]
            if mauvaises:
                self.erreurs.append(f"{ou} : noms de colonnes invalides : {', '.join(mauvaises)}")
            if len({c.lower() for c in colonnes}) != len(colonnes):
                self.erreurs.append(f"{ou} : noms de colonnes en double")
            lignes = self._lignes_table(ou, colonnes, table.get("lignes", []))
            if not lignes:
                self.erreurs.append(f"{ou} : la table est vide")
            sortie[nom] = {"colonnes": colonnes, "lignes": lignes}
        return sortie

    def _lignes_table(self, ou, colonnes, lignes):
        sortie, codes = [], set()
        for k, r in enumerate(lignes, start=2):
            r = (list(r) + [""] * len(colonnes))[:len(colonnes)]
            if not any(str(v).strip() for v in r):
                continue
            try:
                code = int(str(r[0]).strip())
            except ValueError:
                self.erreurs.append(f"{ou}, ligne {k} : rowcode doit être un entier")
                continue
            if code in codes:
                self.erreurs.append(f"{ou}, ligne {k} : rowcode {code} en double")
            codes.add(code)
            valeurs = [str(code)]
            for v in r[1:]:
                v = str(v).strip().replace(",", ".")
                if v:
                    try:
                        float(v)
                    except ValueError:
                        self.erreurs.append(f"{ou}, ligne {k} : « {v} » n'est pas un nombre")
                valeurs.append(v)
            sortie.append(valeurs)
        return sortie

    # ------------------------------------------------------------ questions
    def valider_questions(self, categories, images=None):
        """-> lignes normalisées. Chaque ligne reçoit des clés « _… » (type canonique, portée, options…)."""
        items = []
        for source in self.projet.questions:
            rec = {k: (v.strip() if isinstance(v, str) else v) for k, v in source.items()}
            if self._ligne(rec, categories, images):
                items.append(rec)
        self._variables_uniques(items)
        self._references(items)
        return items

    def _ligne(self, rec, categories, images):
        """Vérifie une ligne ; renvoie False si son type est inconnu (ligne ignorée)."""
        ou = f"ligne {rec['_ligne']}"
        t = TYPES.get(norm(rec.get("type", "")))
        if not t:
            self.erreurs.append(f"{ou} : type inconnu « {rec.get('type', '')} »")
            return False
        rec["type"] = t
        var = rec.get("variable", "")
        if (t in TYPES_QUESTION or t in ("roster", "variable")) and not var:
            self.erreurs.append(f"{ou} : la variable est obligatoire pour « {t} »")
        if var and not RE_VARIABLE.match(var):
            self.erreurs.append(f"{ou} : nom de variable invalide « {var} » "
                                "(lettre puis lettres/chiffres/_, 32 caractères max)")
        if t not in ("fin", "roster", "variable", "couverture") and not rec.get("texte"):
            self.erreurs.append(f"{ou} : la colonne « texte » est vide")
        self._portee(rec, t, ou)
        self._validations(rec, t, ou)
        self._image(rec, t, ou, images)
        self._valeurs_speciales(rec, t, ou)
        liee = rec.get("liee_a", "")
        if liee and t not in TYPES_LIABLES:
            self.erreurs.append(f"{ou} : seule une question choix_unique ou choix_multiple peut être liée")
        self._options_du_type(rec, t, ou)
        if t in TYPES_CHOIX:
            self._choix(rec, t, ou, categories, liee)
        if t == "variable":
            self._variable_calculee(rec, ou)
        max_rep = str(rec.get("max_reponses", "") or "")
        if max_rep and not max_rep.isdigit():
            self.erreurs.append(f"{ou} : max_reponses doit être un nombre entier")
        if t == "roster":
            self._roster(rec, ou)
        elif rec.get("titre_roster"):
            self.erreurs.append(f"{ou} : « titre_roster » ne s'applique qu'à un roster")
        return True

    # colonnes propres à certains types : {colonne: (types admis, description des types)}
    OPTIONS_PAR_TYPE = {
        "filtre": (TYPES_CHOIX, "choix_unique, choix_multiple ou oui_non"),
        "ordonne": ({"choix_multiple", "oui_non"}, "choix_multiple ou oui_non"),
        "decimales": ({"decimal"}, "decimal"),
        "separateur_milliers": ({"entier", "decimal"}, "entier ou decimal"),
        "non_negatif": ({"entier", "decimal"}, "entier ou decimal"),
        "heure_actuelle": ({"date"}, "date"),
        "date_defaut": ({"date"}, "date"),
        "signature": ({"photo"}, "photo"),
        "geometrie": ({"geographie"}, "geographie"),
        "mode_saisie": ({"geographie"}, "geographie"),
        "chevauchement": ({"geographie"}, "geographie"),
        "masquer_instructions": (TYPES_QUESTION, "(pas aux sections, rosters, textes statiques ni variables)"),
        "afficher_en_liste": ({"choix_unique"}, "choix_unique"),
        "masquer_si_desactive": (TYPES_QUESTION | {"section", "sous_section", "roster", "texte_statique"},
                                 "ainsi qu'aux sections, sous-sections, rosters et textes statiques"),
    }
    BOOLEENS = ("ordonne", "separateur_milliers", "non_negatif", "heure_actuelle", "signature", "chevauchement",
                "masquer_instructions", "masquer_si_desactive")
    RE_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T]00:00(?::00)?)?$")

    def valider_parametres(self):
        """Feuille « parametres » -> {"hideIfDisabled": bool, "defaultLanguageName": str} (seulement ce qui est donné)."""
        from .constantes import PARAMETRES
        sortie = {}
        for cle, valeur in (self.projet.parametres or {}).items():
            valeur = str(valeur or "").strip()
            if not valeur:
                continue
            if cle not in PARAMETRES:
                self.erreurs.append(f"feuille parametres : paramètre inconnu « {cle} » ({', '.join(PARAMETRES)})")
            elif cle == "masquer_si_desactive":
                if norm(valeur) not in ("oui", "non"):
                    self.erreurs.append("feuille parametres : masquer_si_desactive vaut « oui » ou « non »")
                sortie["hideIfDisabled"] = est_oui(valeur)
            elif cle == "langue_par_defaut":
                sortie["defaultLanguageName"] = valeur[:32]
            else:
                from .constantes import METADONNEES, MODES_COLLECTE, TYPES_ETUDE
                champ = METADONNEES[cle]
                if cle == "annee":
                    if not valeur.isdigit() or not 1900 <= int(valeur) <= 2100:
                        self.erreurs.append("feuille parametres : annee doit être une année (ex. 2027)")
                        continue
                    valeur = int(valeur)
                elif cle in ("type_etude", "mode_collecte"):
                    choix = TYPES_ETUDE if cle == "type_etude" else MODES_COLLECTE
                    trouve = next((c for c in choix if c.lower() == valeur.lower().replace(" ", "")), None)
                    if not trouve:
                        self.erreurs.append(f"feuille parametres : {cle} « {valeur} » inconnu ({', '.join(choix)})")
                        continue
                    valeur = trouve
                sortie.setdefault("metadata", {})[champ] = valeur
        return sortie

    def _options_du_type(self, rec, t, ou):
        """Colonnes réservées à un type (décimales, heure actuelle, géométrie…) ; valeurs normalisées en « _… »."""
        for colonne, (types, description) in self.OPTIONS_PAR_TYPE.items():
            valeur = str(rec.get(colonne, "") or "").strip()
            if valeur and t not in types and not (colonne in self.BOOLEENS and not est_oui(valeur)):
                self.erreurs.append(f"{ou} : « {colonne} » ne s'applique qu'aux questions {description}")
        decimales = str(rec.get("decimales", "") or "").strip()
        if decimales and t == "decimal":
            if not decimales.isdigit() or not 1 <= int(decimales) <= 15:
                self.erreurs.append(f"{ou} : « decimales » doit être un nombre entier entre 1 et 15")
            else:
                rec["_decimales"] = int(decimales)
        date_defaut = str(rec.get("date_defaut", "") or "").strip()
        if date_defaut and t == "date":
            m = self.RE_DATE.match(date_defaut)
            if not m:
                self.erreurs.append(f"{ou} : « date_defaut » doit être au format AAAA-MM-JJ (ex. 2027-01-31)")
            else:
                rec["_date_defaut"] = f"{m.group(1)}-{m.group(2)}-{m.group(3)}T00:00:00"
        liste = str(rec.get("afficher_en_liste", "") or "").strip()
        if liste and t == "choix_unique" and norm(liste) not in ("non", "0"):
            if not est_oui(rec.get("combobox")):
                self.erreurs.append(f"{ou} : « afficher_en_liste » ne s'applique qu'à une combobox (combobox = oui)")
            elif est_oui(liste):
                rec["_liste"] = (True, None)
            elif liste.isdigit() and int(liste) > 0:
                rec["_liste"] = (True, int(liste))
            else:
                self.erreurs.append(f"{ou} : « afficher_en_liste » vaut « oui » ou un nombre de réponses (seuil)")
        if t == "geographie":
            geometrie = GEOMETRIES.get(norm(rec.get("geometrie", "")))
            mode = MODES_SAISIE.get(norm(rec.get("mode_saisie", "")))
            if geometrie is None:
                self.erreurs.append(f"{ou} : géométrie inconnue « {rec.get('geometrie')} » "
                                    "(polygone, ligne, point ou multipoint)")
            if mode is None:
                self.erreurs.append(f"{ou} : mode de saisie inconnu « {rec.get('mode_saisie')} » "
                                    "(manuel, automatique ou semi_automatique)")
            rec["_geometrie"], rec["_mode_saisie"] = geometrie or "Polygon", mode or "Manual"
            if len(rec.get("variable", "")) > 26:
                self.erreurs.append(f"{ou} : le nom de variable d'une question géographie est limité à 26 caractères")

    def _portee(self, rec, t, ou):
        portee = PORTEES.get(norm(rec.get("portee", "")))
        if portee is None:
            self.erreurs.append(f"{ou} : portée inconnue « {rec.get('portee')} » "
                                "(enqueteur, superviseur, cachee ou identification)")
            portee = "enqueteur"
        if portee != "enqueteur" and t not in TYPES_QUESTION:
            self.erreurs.append(f"{ou} : la portée ne s'applique qu'aux questions")
        if portee == "identification" and t not in TYPES_IDENTIFIANTS:
            self.erreurs.append(f"{ou} : une question « {t} » ne peut pas être d'identification")
        rec["_portee"] = portee
        if est_oui(rec.get("critique")) and t not in TYPES_QUESTION:
            self.erreurs.append(f"{ou} : seule une question peut être critique")

    def _validations(self, rec, t, ou):
        """Une condition par ligne, un message par ligne ; « avertissement: » -> sévérité Warning."""
        rec["_validations"] = []
        if t not in TYPES_QUESTION | {"texte_statique"} or t in TYPES_SANS_VALIDATION:
            if rec.get("validation"):
                self.erreurs.append(f"{ou} : une validation ne s'applique pas à une ligne « {t} »" if t in
                                    TYPES_SANS_VALIDATION else
                                    f"{ou} : une validation ne s'applique qu'aux questions et textes statiques")
            return
        expressions, messages = lignes_de(rec.get("validation")), lignes_de(rec.get("message_validation"))
        if len(messages) > len(expressions):
            self.erreurs.append(f"{ou} : plus de messages de validation ({len(messages)}) que de conditions "
                                f"({len(expressions)})")
        for k, expression in enumerate(expressions):
            message = messages[k] if k < len(messages) else "Valeur invalide"
            severite = "Warning" if PREFIXE_AVERTISSEMENT.match(message) else "Error"
            rec["_validations"].append((expression, PREFIXE_AVERTISSEMENT.sub("", message) or "Valeur invalide",
                                        severite))

    def _image(self, rec, t, ou, images):
        if not rec.get("image"):
            return
        if t != "texte_statique":
            self.erreurs.append(f"{ou} : une image ne s'ajoute qu'à un texte statique "
                                "(ou à une catégorie, dans la feuille categories)")
        elif images is not None and rec["image"] not in images:
            self.erreurs.append(f"{ou} : image « {rec['image']} » absente de la feuille images")

    def _valeurs_speciales(self, rec, t, ou):
        if not rec.get("valeurs_speciales"):
            return
        if t not in ("entier", "decimal"):
            self.erreurs.append(f"{ou} : les valeurs spéciales ne s'appliquent qu'aux questions entier ou decimal")
        try:
            rec["_speciales"] = lire_modalites(rec["valeurs_speciales"], f"{ou} (valeurs_speciales)")
        except ValueError as e:
            self.erreurs.append(str(e))

    def _choix(self, rec, t, ou, categories, liee):
        cascade, liste, combo = rec.get("cascade_de", ""), rec.get("categories", ""), est_oui(rec.get("combobox"))
        if liee and (rec.get("modalites") or liste or cascade or combo):
            self.erreurs.append(f"{ou} : une question liée n'a ni modalités, ni catégories, ni cascade, ni combobox")
        if cascade and t != "choix_unique":
            self.erreurs.append(f"{ou} : seule une question choix_unique peut être en cascade")
        if combo and t == "oui_non":
            self.erreurs.append(f"{ou} : une question oui_non ne peut pas être une combobox")
        if liste and rec.get("modalites"):
            self.erreurs.append(f"{ou} : donnez soit des modalités, soit une liste « categories », pas les deux")
        try:
            rec["_options"] = lire_modalites(rec.get("modalites", ""), ou, avec_parent=bool(cascade))
            self._libelles_en_double([(v, t_, p, k + 1) for k, (v, t_, p) in enumerate(rec["_options"])],
                                     ou + " (modalites, modalité {})", "les modalités", "modalités n°")
        except ValueError as e:
            self.erreurs.append(str(e))
            rec["_options"] = []
        if liste:
            if liste not in categories:
                self.erreurs.append(f"{ou} : la liste « {liste} » n'existe pas dans la feuille categories")
            else:
                rec["_options"] = list(categories[liste])
        n = len(rec["_options"])
        if not liee:
            if not liste and n < 2 and t != "oui_non":
                self.erreurs.append(f"{ou} : il faut au moins 2 modalités")
            if not liste and n < 1 and t == "oui_non":
                self.erreurs.append(f"{ou} : il faut au moins 1 item")
        avec_parent = [p is not None for _, _, p in rec["_options"]]
        if cascade and rec["_options"] and not all(avec_parent):
            self.erreurs.append(f"{ou} : en cascade, chaque modalité doit indiquer sa valeur parente (11=Paris|1)")
        if not cascade and any(avec_parent) and liste:
            self.erreurs.append(f"{ou} : la liste « {liste} » a des parents : indiquez « cascade_de »")
        rec["_combobox"], rec["_cascade"], rec["_categorie"], rec["_liee"] = combo, cascade, liste, liee

    def _variable_calculee(self, rec, ou):
        if not rec.get("expression"):
            self.erreurs.append(f"{ou} : une variable calculée a besoin d'une « expression »")
        type_variable = TYPES_VARIABLE.get(norm(rec.get("type_variable", "")))
        if not type_variable:
            self.erreurs.append(f"{ou} : type_variable inconnu « {rec.get('type_variable')} » "
                                "(entier, decimal, booleen, date ou texte)")
        rec["_vtype"] = type_variable

    def _roster(self, rec, ou):
        fixe, taille = rec.get("liste_fixe", ""), rec.get("taille_roster", "")
        if fixe and taille:
            self.erreurs.append(f"{ou} : un roster a soit « taille_roster », soit « liste_fixe », pas les deux")
        elif not fixe and not taille:
            self.erreurs.append(f"{ou} : un roster a besoin de « taille_roster » ou de « liste_fixe »")
        if fixe:
            try:
                rec["_fixes"] = lire_modalites(fixe, f"{ou} (liste_fixe)")
                if len(rec["_fixes"]) < 1:
                    self.erreurs.append(f"{ou} : liste_fixe vide")
            except ValueError as e:
                self.erreurs.append(str(e))
                rec["_fixes"] = []
        affichage = AFFICHAGES.get(norm(rec.get("affichage", "")))
        if affichage is None:
            self.erreurs.append(f"{ou} : affichage inconnu « {rec.get('affichage')} » "
                                "(sous_section, plat, tableau ou matrice)")
        rec["_affichage"] = affichage or "SubSection"

    def _variables_uniques(self, items):
        vues = {}
        for rec in items:
            v = rec.get("variable")
            if v:
                if v.lower() in vues:
                    self.erreurs.append(f"ligne {rec['_ligne']} : variable « {v} » déjà utilisée ligne {vues[v.lower()]}")
                vues[v.lower()] = rec["_ligne"]

    def _references(self, items):
        """Références vers d'autres questions : taille de roster, cascade (plus haut), liaison (n'importe où)."""
        toutes = {r["variable"]: r for r in items if r.get("variable")}
        vues = {}
        for rec in items:
            ou = f"ligne {rec['_ligne']}"
            if rec["type"] == "roster" and rec.get("taille_roster"):
                ref = vues.get(rec["taille_roster"])
                if not ref:
                    self.erreurs.append(f"{ou} : taille_roster « {rec['taille_roster']} » ne correspond à aucune "
                                        "question définie plus haut")
                elif ref["type"] not in TYPES_TAILLE_ROSTER:
                    self.erreurs.append(f"{ou} : « {rec['taille_roster']} » doit être une question entier, choix "
                                        "multiple, oui/non ou liste")
                elif rec.get("titre_roster") and ref["type"] != "entier":
                    self.erreurs.append(f"{ou} : « titre_roster » n'est possible que pour un roster dimensionné "
                                        "par une question entier")
            if rec["type"] == "roster" and rec.get("titre_roster") and rec.get("liste_fixe"):
                self.erreurs.append(f"{ou} : « titre_roster » n'est pas possible pour un roster à liste fixe")
            if rec.get("_cascade"):
                self._reference_cascade(rec, vues, ou)
            if rec.get("_liee"):
                ref = toutes.get(rec["_liee"])
                if not ref:
                    self.erreurs.append(f"{ou} : liee_a « {rec['_liee']} » ne correspond à aucune variable")
                elif ref["type"] not in {"roster", "texte", "entier", "decimal", "date", "choix_unique", "liste"}:
                    self.erreurs.append(f"{ou} : on ne peut pas lier une question à « {rec['_liee']} » "
                                        f"(type {ref['type']})")
            if rec.get("variable"):
                vues[rec["variable"]] = rec
        self._substitutions(items)

    def _substitutions(self, items):
        """%variable% dans les textes : la question ou variable doit exister, avec la même casse
        (sinon le Designer refuse de compiler : WB0017). %rostertitle% est toujours en minuscules."""
        noms = {r["variable"] for r in items if r.get("variable") and r["type"] in TYPES_QUESTION | {"variable"}}
        par_minuscule = {n.lower(): n for n in noms}
        par_minuscule["rostertitle"] = "rostertitle"
        for rec in items:
            for champ in ("texte", "instruction", "message_validation"):
                for nom in sorted(set(re.findall(r"%(\w+)%", rec.get(champ) or ""))):
                    if nom in noms or nom == "rostertitle":
                        continue
                    ou = f"ligne {rec['_ligne']}"
                    bon = par_minuscule.get(nom.lower())
                    if bon:
                        self.erreurs.append(f"{ou} : « %{nom}% » dans « {champ} » : la substitution respecte la casse, "
                                            f"écrivez « %{bon}% »")
                    else:
                        self.erreurs.append(f"{ou} : « %{nom}% » dans « {champ} » ne correspond à aucune question "
                                            "ni variable calculée")

    def _reference_cascade(self, rec, vues, ou):
        ref = vues.get(rec["_cascade"])
        if not ref:
            self.erreurs.append(f"{ou} : cascade_de « {rec['_cascade']} » ne correspond à aucune question "
                                "définie plus haut")
        elif ref["type"] != "choix_unique":
            self.erreurs.append(f"{ou} : « {rec['_cascade']} » doit être une question choix_unique")
        else:
            parents = {v for v, _, _ in ref.get("_options", [])}
            inconnues = sorted({p for _, _, p in rec.get("_options", []) if p is not None and p not in parents})
            if inconnues and parents:
                self.erreurs.append(f"{ou} : valeurs parentes inconnues dans « {rec['_cascade']} » : "
                                    + ", ".join(map(str, inconnues)))
