"""Envoi complet d'un ProjetValide vers un questionnaire du Designer (création, mise à jour ou ajout)."""

import uuid

from .commandes import ConstructeurCommandes, Etape, annexes_vides
from .constantes import GUID_VIDE
from .designer import ErreurDesigner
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
        if journal:
            client.journal = journal

    def executer(self):
        """Renvoie True si tout est passé, False si l'envoi a été annulé ; lève ErreurDesigner sinon."""
        infos = self.client.infos(self.qid)
        couverture = self._couverture(infos)
        if self.mode in ("nouveau", "remplacer"):
            avant, apres = self._plan_nettoyage(infos, couverture)
            existants = None
        else:
            avant, apres = [], []
            existants = self._annexes_existantes(infos)
            self._annoncer_mises_a_jour(existants)
        etapes = ConstructeurCommandes(self.projet, self.qid_guid, couverture=couverture,
                                       stables=self.mode != "ajouter", existants=existants).construire()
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
            except ErreurDesigner as e:
                ou = f"ligne Excel {etape.ligne}" if etape.ligne else etape.type
                raise ErreurDesigner(f"Arrêt ({ou}) : {e}\n{k}/{total} commandes passées.") from None
            k += 1
            self.progression(k, total)
        for etape in apres:   # suppression de la section temporaire : sans gravité si elle échoue
            try:
                self.client.executer(etape)
            except ErreurDesigner:
                self.journal("La section temporaire « excel2suso (temporaire) » n'a pas pu être supprimée : "
                             "supprimez-la dans le Designer.")
            k += 1
            self.progression(k, total)
        return True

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

    def _plan_nettoyage(self, infos, couverture):
        """Étapes qui vident le questionnaire (sauf la page de couverture elle-même et les scénarios).

        Une section temporaire est créée d'abord : le Designer refuse de supprimer la dernière section."""
        temporaire = str(uuid.uuid4())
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
                avant.append(self._etape(type_, **{champ: lire_cle(x, champ_id)}))
        apres = [self._etape("DeleteGroup", groupId=temporaire)]
        return avant, apres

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
