"""Envoi complet d'un ProjetValide vers un questionnaire du Designer (création, mise à jour ou ajout)."""

import uuid

from .commandes import ConstructeurCommandes, Etape, annexes_vides
from .constantes import GUID_VIDE
from .designer import ErreurDesigner, ErreurPareFeu
from .outils import lire_cle


class Envoi:
    """Envoie un projet vers un questionnaire.

    mode : « nouveau » ou « remplacer » (le contenu existant est supprimé puis recréé, sans doublons ;
    identifiants stables) ou « ajouter » (le contenu est ajouté à la fin ; les annexes de même nom sont
    mises à jour).

    progression(k, total), annule() -> bool et journal(message) sont des fonctions facultatives."""

    def __init__(self, client, projet, qid, mode, progression=None, annule=None, journal=None):
        self.client = client
        self.projet = projet
        self.qid = qid
        self.qid_guid = str(uuid.UUID(qid))
        self.mode = mode
        self.progression = progression or (lambda k, n: None)
        self.annule = annule or (lambda: False)
        self.journal = journal or getattr(client, "journal", None) or (lambda message: None)
        self.restes_supprimes = 0
        self.images_bloquees = []      # [(nom, fichier, référence)] : refusées par le pare-feu, le reste est envoyé
        self._temporaire = None
        if journal:
            client.journal = journal

    def executer(self):
        """Renvoie True si tout est passé, False si l'envoi a été annulé ; lève ErreurDesigner sinon."""
        infos = self.client.infos(self.qid)
        couverture = self._couverture(infos)
        existants = self._annexes_existantes(infos)
        if self.mode in ("nouveau", "remplacer"):
            # Listes de catégories, traductions et tables déjà présentes sous le même nom : mises à jour sur place
            # (nouvel identifiant et ancien identifiant, comme l'éditeur du Designer), jamais supprimées puis
            # recréées : le Designer ajoute les lignes envoyées à celles que garde un identifiant, sans les effacer.
            a_jour = annexes_vides()
            a_jour.update({k: existants[k] for k in ("categories", "traductions", "tables")})
            existants = a_jour
        else:
            self._annoncer_mises_a_jour(existants)
        etapes = ConstructeurCommandes(self.projet, self.qid_guid, couverture=couverture,
                                       stables=self.mode != "ajouter", existants=existants).construire()
        if self.mode in ("nouveau", "remplacer"):
            gardes = {self._n(e.commande.get(c)) for e in etapes
                      for c in ("oldCategoriesId", "oldTranslationId", "oldLookupTableId") if e.commande.get(c)}
            avant, apres = self._plan_nettoyage(infos, couverture, gardes)
        else:
            avant, apres = [], []
        reglages = self._reglages_questionnaire(infos)
        if reglages:
            etapes.append(reglages)
        metadonnees = self._metadonnees(infos)
        if metadonnees:
            etapes.append(metadonnees)
        total = len(avant) + len(etapes) + len(apres)
        if avant and self.mode == "remplacer":
            self.journal(f"Suppression de l'ancien contenu ({len(avant) - 1} élément(s))…")
        k = 0
        for etape in avant + etapes:
            if self.annule():
                self.journal(f"Annulé après {k}/{total} commandes : le questionnaire est incomplet.")
                return False
            try:
                self.client.executer(etape)
            except ErreurPareFeu as e:
                if etape.type != "AddOrUpdateAttachment":
                    ou = f"ligne Excel {etape.ligne}" if etape.ligne else etape.type
                    raise ErreurDesigner(f"Arrêt ({ou}) : {e}\n{k}/{total} commandes passées.") from None
                self._image_bloquee(etape, e)
            except ErreurDesigner as e:
                ou = f"ligne Excel {etape.ligne}" if etape.ligne else etape.type
                raise ErreurDesigner(f"Arrêt ({ou}) : {e}\n{k}/{total} commandes passées.") from None
            k += 1
            self.progression(k, total)
        if self.images_bloquees:
            self._resumer_images_bloquees()
        if self.mode in ("nouveau", "remplacer"):
            self._balayer_restes(etapes, couverture)
        for etape in apres:   # suppression de la section temporaire : sans gravité si elle échoue
            try:
                self.client.executer(etape)
            except ErreurDesigner:
                self.journal("La section temporaire « excel2suso (temporaire) » n'a pas pu être supprimée : "
                             "supprimez-la dans le Designer.")
            k += 1
            self.progression(k, total)
        return True

    def _image_bloquee(self, etape, erreur):
        """Image arrêtée par le pare-feu du serveur : notée, et l'envoi continue sans elle."""
        nom = etape.commande.get("attachmentName", "")
        fichier = (etape.envoi or {}).get("filename", "")
        self.images_bloquees.append((nom, fichier, erreur.reference))
        if erreur.reference:
            self.journal(f"Image « {nom} » ({fichier}) non envoyée : le pare-feu du serveur du Designer l'a bloquée "
                         f"(référence {erreur.reference}). L'envoi continue sans elle.")
        else:
            self.journal(f"Image « {nom} » ({fichier}) non envoyée : le pare-feu du serveur du Designer l'a bloquée. "
                         f"L'envoi continue sans elle.")
        if fichier.lower().endswith(".svg"):
            self.journal(f"Image « {nom} » : les images SVG sont souvent prises pour un script par les pare-feu ; "
                         f"enregistrez-la en PNG, puis envoyez de nouveau.")

    def _resumer_images_bloquees(self):
        noms = ", ".join(f"« {nom} »" for nom, _, _ in self.images_bloquees)
        references = sorted({r for _, _, r in self.images_bloquees if r})
        support = (f"signalez-le au support de Survey Solutions avec la référence {', '.join(references)}"
                   if references else "signalez-le au support de Survey Solutions")
        self.journal(f"{len(self.images_bloquees)} image(s) non envoyée(s), bloquée(s) par le pare-feu du serveur du "
                     f"Designer : {noms}. Le reste du questionnaire est envoyé. Essayez d'ajouter ces images à la main "
                     f"dans le Designer (panneau Images) : si le Designer les refuse aussi, le blocage vient de son "
                     f"serveur ; {support}.")

    def _metadonnees(self, infos):
        """Métadonnées de la feuille « parametres » -> UpdateMetadata (les champs non donnés sont conservés)."""
        nouvelles = (getattr(self.projet, "parametres", None) or {}).get("metadata")
        if not nouvelles:
            return None
        actuelles = dict(lire_cle(infos, "metadata", defaut={}) or {})
        actuelles.update(nouvelles)
        titre = lire_cle(infos, "title")
        return self._etape("UpdateMetadata", title=titre, metadata=actuelles) if titre else None

    def _reglages_questionnaire(self, infos):
        """Feuille « parametres » -> commande UpdateQuestionnaire (titre, variable et visibilité inchangés)."""
        parametres = {k: v for k, v in (getattr(self.projet, "parametres", None) or {}).items() if k != "metadata"}
        if not parametres:
            return None
        titre, variable = lire_cle(infos, "title"), lire_cle(infos, "variable", "variableName")
        if not titre or not variable:
            self.journal("Réglages du questionnaire (feuille parametres) non envoyés : titre ou variable inconnus.")
            return None
        return self._etape("UpdateQuestionnaire", title=titre, variable=variable,
                           isPublic=bool(lire_cle(infos, "isPublic", defaut=False)),
                           hideIfDisabled=bool(parametres.get("hideIfDisabled", lire_cle(infos, "hideIfDisabled",
                                                                                           defaut=False))),
                           defaultLanguageName=parametres.get("defaultLanguageName",
                                                              lire_cle(infos, "defaultLanguageName", defaut=None)))

    @staticmethod
    def _couverture(infos):
        return next((lire_cle(c, "itemId") for c in lire_cle(infos, "chapters", defaut=[]) or []
                     if lire_cle(c, "isCover")), None)

    def _etape(self, type_, **champs):
        return Etape(0, type_, {"questionnaireId": self.qid_guid, "responsibleId": GUID_VIDE, **champs})

    def _plan_nettoyage(self, infos, couverture, gardes=frozenset()):
        """Étapes qui vident le questionnaire (sauf la page de couverture elle-même et les scénarios).
        gardes : identifiants d'annexes mises à jour sur place par l'envoi (listes de catégories, traductions,
        tables du même nom), donc pas supprimées.

        Une section temporaire est créée d'abord : le Designer refuse de supprimer la dernière section."""
        temporaire = self._temporaire = str(uuid.uuid4())
        avant = [self._etape("AddGroup", groupId=temporaire, title="excel2suso (temporaire)", variableName=None,
                             condition="", hideIfDisabled=False, isRoster=False, rosterSizeQuestionId=None,
                             rosterSizeSource="Question", fixedRosterTitles=None, rosterTitleQuestionId=None,
                             parentGroupId=None)]
        for c in lire_cle(infos, "chapters", defaut=[]) or []:
            if not lire_cle(c, "isCover"):
                avant.append(self._etape("DeleteGroup", groupId=lire_cle(c, "itemId")))
        if couverture:
            suppression = {"group": ("DeleteGroup", "groupId"), "question": ("DeleteQuestion", "questionId"),
                           "variable": ("DeleteVariable", "entityId"), "static": ("DeleteStaticText", "entityId")}
            for genre, eid in self.client.elements_de_section(self.qid_guid, couverture):
                type_, champ = suppression[genre]
                avant.append(self._etape(type_, **{champ: eid}))
        annexes = [("macros", "DeleteMacro", "macroId", "itemId"),
                   ("lookupTables", "DeleteLookupTable", "lookupTableId", "itemId"),
                   ("translations", "DeleteTranslation", "translationId", "translationId"),
                   ("categories", "DeleteCategories", "categoriesId", "categoriesId"),
                   ("attachments", "DeleteAttachment", "attachmentId", "attachmentId"),
                   ("criticalityConditions", "DeleteCriticalRule", "id", "id")]
        for cle, type_, champ, champ_id in annexes:
            for x in lire_cle(infos, cle, defaut=[]) or []:
                if self._n(lire_cle(x, champ_id)) not in gardes:
                    avant.append(self._etape(type_, **{champ: lire_cle(x, champ_id)}))
        apres = [self._etape("DeleteGroup", groupId=temporaire)]
        return avant, apres

    # ------------------------------------------------------------ restes de l'ancienne version
    ANNEXES = {   # clé de la description du Designer -> (champ de l'identifiant, commande, champ de la commande)
        "macros": ("itemId", "DeleteMacro", "macroId"),
        "lookupTables": ("itemId", "DeleteLookupTable", "lookupTableId"),
        "translations": ("translationId", "DeleteTranslation", "translationId"),
        "categories": ("categoriesId", "DeleteCategories", "categoriesId"),
        "attachments": ("attachmentId", "DeleteAttachment", "attachmentId"),
        "criticalityConditions": ("id", "DeleteCriticalRule", "id"),
    }
    ENVOIS = {"AddMacro": ("macros", "macroId"), "AddLookupTable": ("lookupTables", "lookupTableId"),
              "AddCriticalRule": ("criticalityConditions", "id"), "categories": ("categories", "categoriesId"),
              "translation": ("translations", "translationId"), "attachment": ("attachments", "attachmentId"),
              "updateLookupTable": ("lookupTables", "lookupTableId")}

    @staticmethod
    def _n(identifiant):
        return str(identifiant or "").replace("-", "").lower()

    def _envoyes(self, etapes, couverture):
        """Identifiants créés par cet envoi : sections, éléments de la couverture, annexes."""
        sections, couv = set(), set()
        annexes = {cle: set() for cle in self.ANNEXES}
        cle_couv = self._n(couverture)
        for e in etapes:
            c = e.commande
            parent = c.get("parentGroupId", c.get("parentId"))
            ident = c.get("groupId") or c.get("questionId") or c.get("entityId")
            if e.type == "AddGroup" and not parent:
                sections.add(self._n(c["groupId"]))
            elif cle_couv and ident and self._n(parent) == cle_couv and e.type.startswith("Add"):
                couv.add(self._n(ident))
            genre = self.ENVOIS.get(e.envoi["endpoint"] if e.envoi else e.type)
            if genre and c.get(genre[1]):
                annexes[genre[0]].add(self._n(c[genre[1]]))
        return sections, couv, annexes

    def _balayer_restes(self, etapes, couverture):
        """Après l'envoi, relit le questionnaire et supprime ce qui n'a pas été envoyé cette fois : sections,
        éléments de la couverture et annexes d'une version précédente qui auraient échappé au nettoyage
        (le questionnaire ne garde ainsi ni doublon ni reste, sans qu'il faille le supprimer à la main)."""
        try:
            infos = self.client.infos(self.qid)
        except ErreurDesigner as e:
            self.journal(f"Contrôle des restes impossible ({e}).")
            return
        sections, couv, annexes = self._envoyes(etapes, couverture)
        temporaire = self._n(self._temporaire)
        restes = []
        for c in lire_cle(infos, "chapters", defaut=[]) or []:
            cid = self._n(lire_cle(c, "itemId"))
            if not lire_cle(c, "isCover") and cid not in sections and cid != temporaire:
                restes.append((self._etape("DeleteGroup", groupId=lire_cle(c, "itemId")),
                               f"section « {lire_cle(c, 'title') or cid} »"))
        if couverture:
            suppression = {"group": ("DeleteGroup", "groupId"), "question": ("DeleteQuestion", "questionId"),
                           "variable": ("DeleteVariable", "entityId"), "static": ("DeleteStaticText", "entityId")}
            for genre, eid in self.client.elements_de_section(self.qid_guid, couverture):
                if self._n(eid) not in couv:
                    type_, champ = suppression[genre]
                    restes.append((self._etape(type_, **{champ: eid}), "élément de la couverture"))
        for cle, (champ_id, type_, champ) in self.ANNEXES.items():
            for x in lire_cle(infos, cle, defaut=[]) or []:
                xid = lire_cle(x, champ_id)
                if xid and self._n(xid) not in annexes[cle]:
                    nom = lire_cle(x, "name") or lire_cle(x, "message") or xid
                    restes.append((self._etape(type_, **{champ: xid}), f"« {nom} »"))
        if not restes:
            return
        supprimes = []
        for etape, quoi in restes:
            try:
                self.client.executer(etape)
                supprimes.append(quoi)
            except ErreurDesigner as e:
                self.journal(f"Reste de l'ancienne version non supprimé ({quoi}) : {e}")
        self.restes_supprimes = len(supprimes)
        if supprimes:
            self.journal(f"{len(supprimes)} reste(s) de l'ancienne version supprimé(s) : " + ", ".join(supprimes[:8])
                         + (" …" if len(supprimes) > 8 else ""))

    @staticmethod
    def _annexes_existantes(infos):
        def noms(cle, champ_id):
            return {(lire_cle(x, "name") or "").lower(): lire_cle(x, champ_id)
                    for x in lire_cle(infos, cle, defaut=[]) or [] if lire_cle(x, "name")}
        existants = annexes_vides()
        existants.update({
            "categories": noms("categories", "categoriesId"), "macros": noms("macros", "itemId"),
            "tables": noms("lookupTables", "itemId"), "traductions": noms("translations", "translationId"),
            "images": noms("attachments", "attachmentId"),
            "regles": {(lire_cle(x, "message") or "").strip().lower(): lire_cle(x, "id")
                       for x in lire_cle(infos, "criticalityConditions", defaut=[]) or [] if lire_cle(x, "message")},
        })
        return existants

    def _annoncer_mises_a_jour(self, existants):
        p = self.projet
        a_jour = []
        for cle, noms in (("categories", set(p.categories)), ("macros", {m["nom"] for m in p.macros}),
                          ("tables", set(p.tables)), ("images", set(p.images)),
                          ("traductions", {l for l, e in p.traductions.items() if e}),
                          ("regles", {r["message"].strip().lower() for r in p.regles})):
            a_jour += sorted(n for n in noms if n.lower() in existants[cle])
        if a_jour:
            self.journal("Déjà présents dans le questionnaire, mis à jour : " + ", ".join(a_jour))
