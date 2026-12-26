"""Transformation d'un ProjetValide en commandes du Designer (mêmes formats que son interface web)."""

import mimetypes
import os
import uuid
from dataclasses import dataclass, field

from .choix import Modalites
from .constantes import (ESPACE_IDS, GUID_VIDE, NON, PORTEE_VERS_SCOPE, TYPES_CHOIX, TYPES_IDENTIFIANTS,
                         TYPES_QUESTION)
from .images import sans_metadonnees
from .outils import est_oui, norm, tsv
from .traductions import Traductions


class ErreurStructure(ValueError):
    """Erreur de structure détectée en construisant les commandes (« fin » en trop, etc.)."""


@dataclass
class Etape:
    """Une commande à envoyer au Designer.

    envoi : None pour une commande simple (POST /api/command), sinon les informations d'envoi
    de fichier {"endpoint", "filename", "content", "mime", …}. Pour une traduction, « translation »
    contient les textes, et « base » l'identifiant d'une traduction existante à compléter."""

    ligne: int
    type: str
    commande: dict
    envoi: dict = field(default=None)

    def en_dict(self):
        """Représentation lisible (pour --dry-run)."""
        d = {"ligne": self.ligne, "type": self.type, "command": self.commande}
        if self.envoi:
            d["fichier"] = self.envoi["filename"]
            if "translation" in self.envoi:
                d["textes"] = [{"cible": k, "texte": t} for _, k, t in self.envoi["translation"]]
            elif self.envoi["filename"].endswith((".tsv", ".tab")):
                d["contenu"] = self.envoi["content"].decode("utf-8").splitlines()[:6]
            else:
                d["taille"] = len(self.envoi["content"])
        return d


class Identifiants:
    """Identifiants des entités : stables (dérivés du questionnaire et d'une clé) ou aléatoires.

    Stables, ils restent les mêmes d'un envoi à l'autre : une mise à jour garde les mêmes questions."""

    def __init__(self, qid, stables):
        self.qid, self.stables, self.utilises = qid, stables, set()

    def __call__(self, cle):
        if not self.stables:
            return str(uuid.uuid4())
        k, n = cle, 1
        while k in self.utilises:
            n += 1
            k = f"{cle}#{n}"
        self.utilises.add(k)
        return str(uuid.uuid5(ESPACE_IDS, f"{self.qid}:{k}"))


def annexes_vides():
    """Annexes déjà présentes dans le questionnaire : {genre: {nom en minuscules: id}}. En mode « ajouter », toutes ;
    en « nouveau » et « remplacer », les listes de catégories, traductions et tables, mises à jour sur place."""
    return {k: {} for k in ("categories", "macros", "tables", "traductions", "images", "regles")}


class Charges:
    """Fabrique des charges JSON des commandes."""

    @staticmethod
    def validations(rec):
        return [{"expression": e, "message": m, "severity": s} for e, m, s in rec.get("_validations", [])]

    @staticmethod
    def commun(rec):
        return {
            "title": rec.get("texte", ""),
            "variableName": rec["variable"],
            "variableLabel": rec.get("etiquette") or None,
            "enablementCondition": rec.get("condition") or None,
            "hideIfDisabled": est_oui(rec.get("masquer_si_desactive")),
            "instructions": rec.get("instruction") or None,
            "hideInstructions": est_oui(rec.get("masquer_instructions")),
            # filtre d'une question non liée (@optioncode) ; celui d'une question liée passe par linkedFilterExpression
            "optionsFilterExpression": (rec.get("filtre") or None) if not rec.get("_liee") else None,
            "geometryType": rec.get("_geometrie"),
            "geometryInputMode": rec.get("_mode_saisie"),
            "geometryOverlapDetection": est_oui(rec.get("chevauchement")) if rec["type"] == "geographie" else None,
            "isCritical": est_oui(rec.get("critique")),
        }

    @staticmethod
    def options(options):
        return [{"value": v, "title": t, "parentValue": p} for v, t, p in options]

    @staticmethod
    def groupe(qid, gid, rec, taille_qid=None, titre_qid=None):
        cmd = {
            "questionnaireId": qid, "groupId": gid, "responsibleId": GUID_VIDE,
            "title": rec.get("texte") or rec.get("variable"),
            "variableName": rec.get("variable") or None,
            "condition": rec.get("condition") or "",
            "hideIfDisabled": est_oui(rec.get("masquer_si_desactive")),
            "isRoster": rec["type"] == "roster",
            "rosterSizeQuestionId": taille_qid,
            "rosterSizeSource": "Question",
            "fixedRosterTitles": None,
            "rosterTitleQuestionId": titre_qid,
        }
        if rec["type"] == "roster":
            cmd["displayMode"] = rec.get("_affichage", "SubSection")
            if rec.get("_fixes"):
                cmd["rosterSizeSource"] = "FixedTitles"
                cmd["rosterSizeQuestionId"] = None
                cmd["fixedRosterTitles"] = [{"value": v, "title": t} for v, t, _ in rec["_fixes"]]
        return cmd

    @staticmethod
    def fichier_categories(nom, options, images=None):
        images = images or {}
        avec_parent = any(p is not None for _, _, p in options)
        entete = ["value", "title"] + (["parentvalue"] if avec_parent else []) + (["attachmentname"] if images else [])
        lignes = [entete]
        for v, t, p in options:
            ligne = [v, t] + ([p] if avec_parent else [])
            if images:
                ligne.append(images.get((v, p), ""))
            lignes.append(ligne)
        return {"endpoint": "categories", "filename": f"{nom}.tsv", "content": tsv(lignes).encode("utf-8"),
                "mime": "text/tab-separated-values"}


class ConstructeurCommandes:
    """Construit la liste ordonnée des Etape d'un ProjetValide.

    Ordre : images, catégories, macros, tables, règles critiques, structure et questions,
    titres des lignes de rosters, traductions."""

    def __init__(self, projet, qid, couverture=None, stables=False, existants=None):
        self.p = projet
        self.qid = qid
        self.qid_hex = qid.replace("-", "").lower()
        self.couverture = couverture          # id de la page de couverture du questionnaire
        self.existants = existants or annexes_vides()
        self.ids = Identifiants(qid, stables)
        self.etapes = []
        self.ids_variables = {}               # variable -> id de l'entité
        self.ids_lignes = {}                  # id(ligne) -> id de l'entité
        self.ids_categories = {}              # nom de liste -> id
        self.ids_regles = {}                  # nom de règle -> id

    def construire(self):
        self._attribuer_identifiants()
        self._images()
        self._categories()
        self._macros()
        self._tables()
        self._regles()
        self._structure()
        self._traductions()
        return self.etapes

    def _ajouter(self, ligne, type_, commande, envoi=None):
        self.etapes.append(Etape(ligne, type_, commande, envoi))

    def _q(self, **autres):
        return {"questionnaireId": self.qid, "responsibleId": GUID_VIDE, **autres}

    # ---------------------------------------------------------- identifiants
    def _attribuer_identifiants(self):
        """Tous les identifiants d'abord : une question liée peut viser une entité placée plus bas."""
        prefixes = {"section": "g:", "sous_section": "g:", "roster": "g:", "texte_statique": "s:", "variable": "v:"}
        for rec in self.p.items:
            t = rec["type"]
            prefixe = prefixes.get(t, "q:" if t in TYPES_QUESTION else None)
            if not prefixe:
                continue
            cle = (rec.get("variable") or f"l{rec['_ligne']}").lower()
            self.ids_lignes[id(rec)] = self.ids(prefixe + cle)
            if rec.get("variable"):
                self.ids_variables[rec["variable"]] = self.ids_lignes[id(rec)]

    # --------------------------------------------------------------- annexes
    def _images(self):
        for nom, chemin in self.p.images.items():
            ancien = self.existants["images"].get(nom.lower())
            aid = str(uuid.uuid4()) if ancien else self.ids("a:" + nom.lower())
            with open(chemin, "rb") as f:
                contenu = sans_metadonnees(f.read())       # textes XMP, commentaires : pixels inchangés
            nom_fichier = os.path.basename(chemin)
            commande = self._q(attachmentId=aid, attachmentName=nom)
            if ancien:                                     # comme l'éditeur du Designer : absent pour une image neuve
                commande["oldAttachmentId"] = ancien
            self._ajouter(0, "AddOrUpdateAttachment", commande,
                          {"endpoint": "attachment", "filename": nom_fichier, "content": contenu,
                           "mime": mimetypes.guess_type(chemin)[0] or "application/octet-stream",
                           "fileName": nom_fichier})

    def _categories(self):
        """Listes déclarées + listes créées pour les cascades et combobox multiples."""
        listes = dict(self.p.categories)
        for rec in self.p.items:
            nom = Modalites.liste_de_categories(rec)
            if nom and not rec.get("_categorie"):
                listes[nom] = rec["_options"]
        for nom, options in listes.items():
            # Toujours un identifiant neuf, comme l'éditeur du Designer : le Designer ajoute les lignes envoyées à
            # celles qu'un identifiant garde déjà, même après suppression de la liste (doublons dans chaque liste).
            # Une liste du même nom déjà présente est remplacée sur place (oldCategoriesId).
            ancien = self.existants["categories"].get(nom.lower())
            cid = str(uuid.uuid4())
            self.ids_categories[nom] = cid
            cmd = self._q(categoriesId=cid, name=nom)
            if ancien:
                cmd["oldCategoriesId"] = ancien
            ligne = next((r["_ligne"] for r in self.p.items
                          if Modalites.liste_de_categories(r) == nom and not r.get("_categorie")), 0)
            self._ajouter(ligne, "AddOrUpdateCategories", cmd,
                          Charges.fichier_categories(nom, options, self.p.cat_images.get(nom)))

    def _macros(self):
        for m in self.p.macros:
            ancien = self.existants["macros"].get(m["nom"].lower())
            mid = ancien or self.ids("m:" + m["nom"].lower())
            if not ancien:
                self._ajouter(0, "AddMacro", {"questionnaireId": self.qid, "macroId": mid, "responsibleId": GUID_VIDE})
            self._ajouter(0, "UpdateMacro", {"questionnaireId": self.qid, "macroId": mid, "name": m["nom"],
                                             "content": m["contenu"], "description": m["description"] or None,
                                             "responsibleId": GUID_VIDE})

    def _tables(self):
        for nom, table in self.p.tables.items():
            ancien = self.existants["tables"].get(nom.lower())
            nom_fichier = f"{nom}.tab"
            if ancien:
                tid1, tid2 = ancien, str(uuid.uuid4())
            else:
                tid1, tid2 = self.ids("t1:" + nom.lower()), str(uuid.uuid4())
                self._ajouter(0, "AddLookupTable", {"questionnaireId": self.qid, "lookupTableId": tid1,
                                                     "lookupTableName": None, "lookupTableFileName": None,
                                                     "responsibleId": GUID_VIDE})
            self._ajouter(0, "UpdateLookupTable",
                          {"questionnaireId": self.qid, "lookupTableId": tid2, "responsibleId": GUID_VIDE,
                           "lookupTableName": nom, "lookupTableFileName": nom_fichier, "oldLookupTableId": tid1},
                          {"endpoint": "updateLookupTable", "filename": nom_fichier,
                           "content": tsv([table["colonnes"]] + table["lignes"]).encode("utf-8"),
                           "mime": "text/plain"})

    def _regles(self):
        for r in self.p.regles:
            ancien = self.existants.get("regles", {}).get(r["message"].strip().lower())
            rid = ancien or self.ids("r:" + r["nom"].lower())
            self.ids_regles[r["nom"]] = rid
            if not ancien:
                self._ajouter(0, "AddCriticalRule", {"questionnaireId": self.qid, "id": rid,
                                                      "responsibleId": GUID_VIDE})
            self._ajouter(0, "UpdateCriticalRule", {"questionnaireId": self.qid, "id": rid, "message": r["message"],
                                                    "expression": r["expression"],
                                                    "description": r["description"] or None,
                                                    "responsibleId": GUID_VIDE})

    # ------------------------------------------------------------- structure
    def _structure(self):
        StructureQuestionnaire(self).parcourir()

    # ------------------------------------------------------------ traductions
    def _traductions(self):
        """Une étape par langue ; le fichier est rempli au moment de l'envoi (modèle du Designer)."""
        for langue, entrees in (self.p.traductions or {}).items():
            if not entrees:
                continue
            ancien = self.existants["traductions"].get(langue.lower())
            tid = str(uuid.uuid4())             # identifiant neuf, comme pour les listes de catégories
            cmd = self._q(translationId=tid, name=langue)
            if ancien:
                cmd["oldTranslationId"] = ancien
            self._ajouter(0, "AddOrUpdateTranslation", cmd,
                          {"endpoint": "translation", "filename": f"{norm(langue) or 'traduction'}.xlsx",
                           "translation": Traductions.cles(self.p, self.qid_hex, self.ids_variables,
                                                           self.ids_regles, entrees),
                           "base": ancien,
                           "mime": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"})


class StructureQuestionnaire:
    """Parcourt les lignes de la feuille questions et émet groupes, questions, textes et variables.

    Garde la pile des groupes ouverts et les rosters en cours (pour leur titre de lignes)."""

    def __init__(self, constructeur):
        self.c = constructeur
        self.pile = []              # ids des groupes ouverts
        self.dans_couverture = False
        self.rosters = []           # [(ligne du roster, id, variables des questions contenues)]
        self.titres_en_attente = []

    def parcourir(self):
        for rec in self.c.p.items:
            getattr(self, "_" + rec["type"], self._question)(rec)
        while self.rosters:
            self._fermer_roster()
        self._titres_des_rosters()

    def _exiger_groupe(self, rec, quoi):
        if not self.pile:
            raise ErreurStructure(f"ligne {rec['_ligne']} : {quoi} avant toute section")

    # --- groupes ---
    def _couverture(self, rec):
        if not self.c.couverture:
            raise ErreurStructure(f"ligne {rec['_ligne']} : ce questionnaire n'a pas de page de couverture")
        while self.rosters:
            self._fermer_roster()
        self.pile, self.dans_couverture = [self.c.couverture], True

    def _section(self, rec):
        while self.rosters:
            self._fermer_roster()
        gid = self.c.ids_lignes[id(rec)]
        self.c._ajouter(rec["_ligne"], "AddGroup", dict(Charges.groupe(self.c.qid, gid, rec), parentGroupId=None))
        self.pile, self.dans_couverture = [gid], False

    def _sous_section(self, rec):
        self._exiger_groupe(rec, f"« {rec['type']} »")
        taille = None
        if rec["type"] == "roster" and rec.get("taille_roster"):
            taille = self.c.ids_variables.get(rec["taille_roster"])
        gid = self.c.ids_lignes[id(rec)]
        self.c._ajouter(rec["_ligne"], "AddGroup",
                        dict(Charges.groupe(self.c.qid, gid, rec, taille), parentGroupId=self.pile[-1]))
        self.pile.append(gid)
        if rec["type"] == "roster":
            self.rosters.append((rec, gid, set()))

    _roster = _sous_section

    def _fin(self, rec):
        if len(self.pile) <= 1:
            raise ErreurStructure(f"ligne {rec['_ligne']} : « fin » sans sous-section ni roster ouvert")
        ferme = self.pile.pop()
        if self.rosters and self.rosters[-1][1] == ferme:
            self._fermer_roster()

    def _fermer_roster(self):
        rec, gid, contenu = self.rosters.pop()
        if rec.get("titre_roster"):
            if rec["titre_roster"] not in contenu:
                raise ErreurStructure(f"ligne {rec['_ligne']} : titre_roster « {rec['titre_roster']} » doit être "
                                      "une question placée dans ce roster")
            self.titres_en_attente.append((rec, gid))

    def _titres_des_rosters(self):
        """Le titre des lignes vise une question du roster : on l'indique une fois les questions créées."""
        for rec, gid in self.titres_en_attente:
            taille = self.c.ids_variables.get(rec["taille_roster"])
            self.c._ajouter(rec["_ligne"], "UpdateGroup",
                            Charges.groupe(self.c.qid, gid, rec, taille, self.c.ids_variables[rec["titre_roster"]]))

    # --- éléments ---
    def _texte_statique(self, rec):
        self._exiger_groupe(rec, "texte statique")
        eid, qid = self.c.ids_lignes[id(rec)], self.c.qid
        self.c._ajouter(rec["_ligne"], "AddStaticText", {"questionnaireId": qid, "entityId": eid,
                                                         "text": rec["texte"], "responsibleId": GUID_VIDE,
                                                         "parentId": self.pile[-1]})
        if rec.get("condition") or rec.get("validation") or rec.get("image") or est_oui(rec.get("masquer_si_desactive")):
            self.c._ajouter(rec["_ligne"], "UpdateStaticText", {
                "questionnaireId": qid, "entityId": eid, "text": rec["texte"],
                "attachmentName": rec.get("image") or None, "responsibleId": GUID_VIDE,
                "enablementCondition": rec.get("condition") or None,
                "hideIfDisabled": est_oui(rec.get("masquer_si_desactive")),
                "validationConditions": Charges.validations(rec)})

    def _variable(self, rec):
        self._exiger_groupe(rec, "variable")
        eid, qid = self.c.ids_lignes[id(rec)], self.c.qid
        self.c._ajouter(rec["_ligne"], "AddVariable", {"questionnaireId": qid, "entityId": eid,
                                                       "responsibleId": GUID_VIDE, "parentId": self.pile[-1],
                                                       "variableData": {}})
        self.c._ajouter(rec["_ligne"], "UpdateVariable", {
            "questionnaireId": qid, "entityId": eid, "responsibleId": GUID_VIDE,
            "variableData": {"expression": rec["expression"], "name": rec["variable"], "type": rec["_vtype"],
                             "label": rec.get("etiquette") or rec.get("texte") or None,
                             "doNotExport": norm(rec.get("exporter", "")) in NON}})

    def _question(self, rec):
        self._exiger_groupe(rec, "question")
        for roster in self.rosters:
            roster[2].add(rec["variable"])
        for type_, charge, envoi in CommandesQuestion(self.c, rec, self.pile[-1], self.dans_couverture).produire():
            self.c._ajouter(rec["_ligne"], type_, charge, envoi)


class CommandesQuestion:
    """AddDefaultTypeQuestion (question texte vide) puis Update<Type>Question (+ options de combobox)."""

    def __init__(self, constructeur, rec, parent, dans_couverture):
        self.c, self.rec, self.parent = constructeur, rec, parent
        self.q = constructeur.ids_lignes[id(rec)]
        t = rec["type"]
        portee = rec.get("_portee", "enqueteur")
        self.scope = PORTEE_VERS_SCOPE[portee]
        self.prerempli = portee == "identification" or (dans_couverture and t in TYPES_IDENTIFIANTS
                                                        and portee == "enqueteur")
        self.base = {"questionnaireId": constructeur.qid, "questionId": self.q, "responsibleId": GUID_VIDE,
                     "commonQuestionParameters": Charges.commun(rec), "validationConditions": Charges.validations(rec)}
        self.apres = []

    def produire(self):
        creation = ("AddDefaultTypeQuestion", {"questionnaireId": self.c.qid, "questionId": self.q,
                                                "parentGroupId": self.parent, "title": self.rec.get("texte", ""),
                                                "responsibleId": GUID_VIDE}, None)
        t = self.rec["type"]
        if t == "texte":
            maj = self._texte()
        elif t in ("entier", "decimal"):
            maj = self._numerique()
        elif t == "liste":
            maj = self._liste()
        elif t == "choix_unique":
            maj = self._choix_unique()
        elif t in TYPES_CHOIX:
            maj = self._choix_multiple()
        elif t == "date":
            maj = ("UpdateDateTimeQuestion", {**self.base, "scope": self.scope, "isPreFilled": self.prerempli,
                                              "isTimestamp": est_oui(self.rec.get("heure_actuelle")),
                                              "defaultDate": self.rec.get("_date_defaut")})
        elif t == "code_barres":
            maj = ("UpdateQRBarcodeQuestion", {**self.base, "validationExpression": None, "validationMessage": None,
                                               "scope": self.scope})
        elif t == "photo":
            base = {k: v for k, v in self.base.items() if k != "validationConditions"}
            maj = ("UpdateMultimediaQuestion", {**base, "scope": self.scope,
                                                "isSignature": est_oui(self.rec.get("signature"))})
        elif t == "audio":
            base = {k: v for k, v in self.base.items() if k != "validationConditions"}
            maj = ("UpdateAudioQuestion", {**base, "scope": self.scope})
        elif t == "geographie":
            maj = ("UpdateAreaQuestion", {**self.base, "scope": self.scope})
        elif t == "gps":
            maj = ("UpdateGpsCoordinatesQuestion", {**self.base, "isPreFilled": self.prerempli,
                                                    "validationExpression": None, "validationMessage": None,
                                                    "scope": self.scope})
        else:
            raise ValueError(t)
        return [creation, maj + (None,)] + self.apres

    def _texte(self):
        return ("UpdateTextQuestion", {**self.base, "mask": self.rec.get("masque") or None,
                                       "scope": self.scope, "isPreFilled": self.prerempli})

    def _numerique(self):
        speciales = self.rec.get("_speciales")
        return ("UpdateNumericQuestion", {**self.base, "isPreFilled": self.prerempli, "scope": self.scope,
                                          "isInteger": self.rec["type"] == "entier",
                                          "useFormatting": est_oui(self.rec.get("separateur_milliers")),
                                          "countOfDecimalPlaces": self.rec.get("_decimales"),
                                          "options": Charges.options(speciales) if speciales else None,
                                          "isNonNegative": est_oui(self.rec.get("non_negatif"))})

    def _liste(self):
        mx = self.rec.get("max_reponses")
        return ("UpdateTextListQuestion", {**self.base, "maxAnswerCount": int(mx) if mx else None,
                                           "scope": self.scope})

    def _sources_choix(self):
        """-> (id de la cible liée, id de la liste de catégories, id de la question parente, options)."""
        rec = self.rec
        liee = self.c.ids_variables.get(rec["_liee"]) if rec.get("_liee") else None
        liste = Modalites.liste_de_categories(rec)
        cat_id = self.c.ids_categories.get(liste) if liste else None
        cascade = self.c.ids_variables.get(rec["_cascade"]) if rec.get("_cascade") else None
        options = None if (cat_id or liee) else Charges.options(rec["_options"])
        return liee, cat_id, cascade, options

    def _choix_unique(self):
        liee, cat_id, cascade, options = self._sources_choix()
        filtree = self.rec.get("_combobox") and not cascade
        if filtree and not cat_id:
            # les options d'une combobox s'envoient à part : la commande de la question les ignore
            self.apres.append(("UpdateFilteredComboboxOptions",
                               {"questionnaireId": self.c.qid, "questionId": self.q, "responsibleId": GUID_VIDE,
                                "options": [{"value": v, "title": t, "parentValue": None, "attachmentName": None}
                                            for v, t, _ in self.rec["_options"]]}, None))
        return ("UpdateSingleOptionQuestion", {**self.base, "validationExpression": None,
                                               "validationMessage": None, "scope": self.scope,
                                               "isPreFilled": self.prerempli,
                                               "options": None if filtree else options,
                                               "linkedToEntityId": liee, "isFilteredCombobox": bool(filtree),
                                               "cascadeFromQuestionId": cascade,
                                               "linkedFilterExpression": (self.rec.get("filtre") or None) if liee else None,
                                               "showAsList": self.rec.get("_liste", (None, None))[0],
                                               "showAsListThreshold": self.rec.get("_liste", (None, None))[1],
                                               "categoriesId": cat_id})

    def _choix_multiple(self):
        liee, cat_id, _, options = self._sources_choix()
        mx = self.rec.get("max_reponses")
        return ("UpdateMultiOptionQuestion", {**self.base, "validationExpression": None,
                                              "validationMessage": None, "scope": self.scope,
                                              "options": options,
                                              "linkedToEntityId": liee,
                                              "areAnswersOrdered": est_oui(self.rec.get("ordonne")),
                                              "maxAllowedAnswers": int(mx) if mx else None,
                                              "yesNoView": self.rec["type"] == "oui_non",
                                              "linkedFilterExpression": (self.rec.get("filtre") or None) if liee else None,
                                              "isFilteredCombobox": bool(self.rec.get("_combobox")),
                                              "categoriesId": cat_id})
