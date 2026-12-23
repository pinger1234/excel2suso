"""Session d'édition de l'application web : le même Document que l'application de bureau (modèles de
excel2suso.interface.modeles), piloté par des opérations JSON. L'application web a donc exactement le comportement
de l'application de bureau : imbrication, propositions des listes, collage depuis Excel, annuler/rétablir,
préremplissage des traductions, vérification.

Une session vit dans le moteur du navigateur (Pyodide, une seule session) ou sur le serveur excel2suso-web
(une par onglet). Ses fichiers (classeur, images) sont dans un dossier temporaire qui lui est propre."""
import base64
import io
import os
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from excel2suso.interface.modeles import Document
from excel2suso.interface.modeles.tableaux import ErreurSaisie

from . import pont

PAGES_TABLEAU = ("categories", "macros", "tables", "images", "regles", "traductions")
SESSIONS = {}


def session(ident):
    s = SESSIONS.get(ident)
    if s is None:
        for vieux in sorted(SESSIONS, key=lambda k: SESSIONS[k].instant)[:-20]:     # au plus 20 sessions
            SESSIONS.pop(vieux).fermer()
        s = SESSIONS[ident] = Session()
    s.instant = time.time()
    return s


def executer(d):
    """Point d'entrée : {"session": id, "op": nom, ...arguments} -> réponse JSON."""
    return session(d.get("session") or "local").executer(d.get("op"), d)


def _b64(octets):
    return base64.b64encode(octets).decode()


class Session:
    def __init__(self):
        self.dossier = tempfile.mkdtemp(prefix="excel2suso-session-")
        self.document = Document()
        self.document.nouveau()
        self.instant = time.time()

    def fermer(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    # ------------------------------------------------------------------ outils
    def _chemin_sur(self, rel):
        rel = str(rel).replace("\\", "/").lstrip("/")
        chemin = os.path.normpath(os.path.join(self.dossier, rel))
        if not chemin.startswith(os.path.normpath(self.dossier) + os.sep):
            raise ErreurSaisie("Chemin refusé.")
        return chemin

    def _nouveau_dossier(self):
        """Repart d'un dossier vide (nouveau document) ; l'ancien est effacé."""
        shutil.rmtree(self.dossier, ignore_errors=True)
        self.dossier = tempfile.mkdtemp(prefix="excel2suso-session-")

    def _ecrire_images(self, images):
        for rel, b64 in (images or {}).items():
            chemin = self._chemin_sur(rel)
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
            with open(chemin, "wb") as f:
                f.write(base64.b64decode(b64))

    def _images(self):
        """Fichiers des images du document -> {chemin relatif au dossier de la session: base64}."""
        sortie = {}
        d = self.document
        for i in range(d.images.nb_lignes()):
            chemin = d.images.chemin_absolu(i, d.dossier or self.dossier)
            if chemin and os.path.isfile(chemin) and os.path.abspath(chemin).startswith(os.path.abspath(self.dossier)):
                rel = os.path.relpath(chemin, self.dossier).replace(os.sep, "/")
                sortie[rel] = _b64(Path(chemin).read_bytes())
        return sortie

    def _relatif(self, f):
        """Chemin d'image absolu dans le dossier de la session -> relatif (tel qu'enregistré dans le classeur)."""
        if f and os.path.isabs(f) and os.path.abspath(f).startswith(os.path.abspath(self.dossier)):
            return os.path.relpath(f, self.dossier).replace(os.sep, "/")
        return f

    def _absolutiser_images(self):
        """Document sans fichier : chemins d'images absolus, comme dans l'application de bureau."""
        if self.document.chemin:
            return
        for ligne in self.document.images.lignes:
            f = ligne.get("fichier") or ""
            if f and not os.path.isabs(f) and os.path.isfile(os.path.join(self.dossier, f)):
                ligne["fichier"] = os.path.join(self.dossier, f)

    def _nom_classeur(self, nom):
        nom = os.path.basename((nom or "").replace("\\", "/")) or "questionnaire.xlsx"
        nom = Path(nom).with_suffix(".xlsx").name
        return nom

    # ------------------------------------------------------------------ vue
    def vue(self, leger=None):
        """État affiché. leger="questions" ou une page de tableau : seulement l'en-tête et cette partie
        (saisie au clavier, pour rester rapide)."""
        d = self.document
        prof = d.questions.profondeurs()
        tableaux = {}
        for page in PAGES_TABLEAU:
            if leger and leger != page:
                continue
            t = d.modele(page)
            n = len(t.colonnes())
            tableaux[page] = {"cles": t.colonnes(), "colonnes": [t.libelle_colonne(j) for j in range(n)],
                              "lecture_seule": [t.lecture_seule(j) for j in range(n)],
                              "lignes": [[t.valeur(i, j) for j in range(n)] for i in range(t.nb_lignes())]}
            if page == "images":
                for ligne in tableaux[page]["lignes"]:
                    ligne[1] = self._relatif(ligne[1])
        if "tables" in tableaux:
            tableaux["tables"].update(noms=d.tables.noms(), courante=d.tables.courante)
        if "traductions" in tableaux:
            tableaux["traductions"].update(langues=list(d.traductions.langues),
                                       remplies={l: d.traductions.remplies(l) for l in d.traductions.langues})
        vue = {
            "entete": {"nom": d.nom, "modifie": d.modifie, "enregistre": bool(d.chemin),
                       "peut_annuler": d.peut_annuler(), "peut_retablir": d.peut_retablir(),
                       "titre_propose": Path(d.chemin).stem.replace("_", " ") if d.chemin else ""},
            "questions": [{"type": r.get("type", ""), "texte": d.questions.texte_affiche(i),
                           "variable": r.get("variable", ""), "profondeur": prof[i]}
                          for i, r in enumerate(d.questions.lignes)],
            "tableaux": tableaux,
            "parametres": dict(d.parametres or {}),
        }
        if leger and leger != "questions":
            del vue["questions"]
        return vue

    # ------------------------------------------------------------------ opérations
    def executer(self, op, a):
        fonction = getattr(self, "op_" + str(op), None)
        if fonction is None:
            raise ValueError(f"Opération inconnue : {op}")
        try:
            resultat = fonction(a)
        except ErreurSaisie as e:
            return {"erreur_saisie": str(e)}
        if isinstance(resultat, dict) and resultat.get("_sans_vue"):
            resultat.pop("_sans_vue")
            return resultat
        sortie = {"vue": self.vue(a.get("leger"))}
        if resultat is not None:
            sortie["resultat"] = resultat
        return sortie

    def op_vue(self, a):
        return None

    # --- fichiers
    def op_nouveau(self, a):
        self._nouveau_dossier()
        self.document.nouveau()

    def op_exemple(self, a):
        self._nouveau_dossier()
        self.document.exemple(self.dossier)

    def op_ouvrir(self, a):
        """Classeur .xlsx, ou projet .zip (classeur et images)."""
        self._nouveau_dossier()
        nom = os.path.basename(a.get("nom") or "questionnaire.xlsx")
        donnees = base64.b64decode(a["fichier"])
        if nom.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(donnees)) as z:
                classeurs = [n for n in z.namelist() if n.lower().endswith(".xlsx") and not n.startswith("__MACOSX")]
                if not classeurs:
                    raise ErreurSaisie("Ce fichier .zip ne contient pas de classeur .xlsx.")
                racine = os.path.dirname(classeurs[0])
                for n in z.namelist():
                    if n.endswith("/") or n.startswith("__MACOSX"):
                        continue
                    rel = os.path.relpath(n, racine) if racine else n
                    if rel.startswith(".."):
                        continue
                    chemin = self._chemin_sur(rel)
                    os.makedirs(os.path.dirname(chemin), exist_ok=True)
                    with open(chemin, "wb") as f:
                        f.write(z.read(n))
                chemin = os.path.join(self.dossier, os.path.basename(classeurs[0]))
        else:
            chemin = os.path.join(self.dossier, self._nom_classeur(nom))
            Path(chemin).write_bytes(donnees)
            from excel2suso.moteur.xlsform import est_xlsform
            if est_xlsform(chemin):              # formulaire ODK / KoboToolbox : conversion
                return self._convertir_xlsform(chemin)
        self.document.ouvrir(chemin)

    def op_convertir_xlsform(self, a):
        """Formulaire ODK / KoboToolbox (XLSForm .xlsx) -> questionnaire excel2suso."""
        self._nouveau_dossier()
        chemin = os.path.join(self.dossier, "formulaire_" + self._nom_classeur(a.get("nom")))
        Path(chemin).write_bytes(base64.b64decode(a["fichier"]))
        return self._convertir_xlsform(chemin, a.get("nom"))

    def _convertir_xlsform(self, chemin, nom=None):
        from excel2suso.moteur.xlsform import ErreurXlsform, importer_xlsform
        from .operations import rapport_import_json
        try:
            rapport = self.document.importer_xlsform(chemin)
        except ErreurXlsform as e:
            raise ErreurSaisie(str(e)) from e
        base = Path(nom or chemin).stem
        if base.startswith("formulaire_") and not nom:
            base = base[len("formulaire_"):]
        self.document.chemin_suggere = base + "_suso.xlsx"
        return {"converti": True, "rapport": rapport_import_json(rapport)}

    def op_charger(self, a):
        """État JSON (brouillon du navigateur, import du Designer ou de Headquarters) et ses images."""
        self._nouveau_dossier()
        self._ecrire_images(a.get("images"))
        doc = pont.document_depuis_etat(a["etat"], self.dossier)
        doc.chemin = os.path.join(self.dossier, self._nom_classeur(a["nom"])) if a.get("enregistre") else None
        doc.chemin_suggere = None if a.get("enregistre") else self._nom_classeur(a.get("nom"))
        doc.modifie = bool(a.get("modifie"))
        doc.rapport_import = None
        self.document = doc
        self._absolutiser_images()

    def op_instantane(self, a):
        """État JSON complet et images, pour le brouillon du navigateur et les envois."""
        d = self.document
        etat = pont.etat_depuis_projet(d.projet())
        for ligne in etat["images"]:
            ligne["fichier"] = self._relatif(ligne.get("fichier"))
        return {"_sans_vue": True, "etat": etat, "images": self._images(), "nom": d.nom,
                "enregistre": bool(d.chemin), "modifie": d.modifie}

    def op_enregistrer(self, a):
        """Écrit le classeur (sous le nom choisi) et le renvoie."""
        chemin = os.path.join(self.dossier, self._nom_classeur(a.get("nom") or self.document.nom))
        self.document.enregistrer(chemin)
        return {"nom": os.path.basename(chemin), "fichier": _b64(Path(chemin).read_bytes())}

    def op_archive(self, a):
        """Projet complet (.zip) : classeur et images, à rouvrir tel quel."""
        nom = self._nom_classeur(a.get("nom") or self.document.nom)
        chemin = os.path.join(self.dossier, nom)
        self.document.enregistrer(chemin)
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(chemin, nom)
            for rel in self._images():
                z.write(os.path.join(self.dossier, rel), rel)
        return {"nom": Path(nom).with_suffix(".zip").name, "fichier": _b64(tampon.getvalue())}

    def op_modele(self, a):
        from excel2suso.moteur.classeur import Classeur
        chemin = os.path.join(tempfile.mkdtemp(prefix="excel2suso-modele-"), "modele.xlsx")
        try:
            Classeur.ecrire_modele(chemin, exemple=bool(a.get("exemple")))
            return {"_sans_vue": True, "fichier": _b64(Path(chemin).read_bytes())}
        finally:
            shutil.rmtree(os.path.dirname(chemin), ignore_errors=True)

    # --- vérification
    def op_verifier(self, a):
        r = self.document.verifier()
        j = pont.rapport_json(r)
        j.update(resume=r.resume(), par_page=r.nombre_par_page(), _sans_vue=True)
        return j

    def op_apercu(self, a):
        """Aperçu interactif (comme le Testeur du Designer) : page HTML autonome, ouverte dans un nouvel onglet."""
        from excel2suso.moteur.apercu import Apercu
        r = self.document.verifier()
        if r.vide:
            return {"erreur": "Le questionnaire est vide : rien à prévisualiser.", "_sans_vue": True}
        if not r.ok:
            return {"erreur": f"Corrigez d'abord les {len(r.problemes)} problème(s) : l'aperçu part d'un questionnaire "
                              "valide.", "problemes": True, "_sans_vue": True}
        titre = os.path.splitext(self.document.nom or "questionnaire")[0]
        return {"html": Apercu(r.projet_valide, titre=titre, langue=a.get("langue") or "fr").html(), "_sans_vue": True}

    def op_exporter_xlsform(self, a):
        """XLSForm (KoboToolbox, ODK) : un .xlsx, ou un .zip avec les tables et images à joindre au formulaire."""
        from excel2suso.moteur.xlsform_export import ExportXlsform
        r = self.document.verifier()
        if not r.ok:
            return {"erreur": "Corrigez d'abord les problèmes signalés : l'export part d'un questionnaire valide.",
                    "_sans_vue": True}
        base = re.sub(r"[^\w.-]+", "_", os.path.splitext(self.document.nom or "questionnaire")[0]) or "questionnaire"
        dossier = tempfile.mkdtemp(prefix="excel2suso-xlsform-")
        try:
            chemin = os.path.join(dossier, base + "_xlsform.xlsx")
            e = ExportXlsform(r.projet_valide, a.get("titre") or None, a.get("variable") or None).executer()
            remarques = e.ecrire(chemin)
            if not e.fichiers_joints:
                return {"fichier": _b64(Path(chemin).read_bytes()), "nom": os.path.basename(chemin),
                        "remarques": remarques, "_sans_vue": True}
            tampon = io.BytesIO()
            with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
                z.write(chemin, os.path.basename(chemin))
                for f in e.fichiers_joints:
                    z.write(f, os.path.basename(f))
            return {"fichier": _b64(tampon.getvalue()), "nom": base + "_xlsform.zip", "remarques": remarques,
                    "_sans_vue": True}
        finally:
            shutil.rmtree(dossier, ignore_errors=True)

    # --- historique
    def op_annuler(self, a):
        return self.document.annuler()

    def op_retablir(self, a):
        return self.document.retablir()

    # --- questions
    def op_ligne(self, a):
        d, i = self.document, a["i"]
        if not 0 <= i < len(d.questions):
            return {"_sans_vue": True, "ligne": None}
        return {"_sans_vue": True, "ligne": dict(d.questions.lignes[i]),
                "propositions": d.questions.propositions(i, d.noms_annexes())}

    def op_q_modifier(self, a):
        d, i, champ = self.document, a["i"], a["champ"]
        return d.appliquer(lambda: d.questions.modifier(i, champ, a["valeur"]), ("questions", i, champ))

    def op_q_ajouter(self, a):
        d = self.document
        return d.appliquer(lambda: d.questions.ajouter(a["type"], a.get("apres")))

    def op_q_dupliquer(self, a):
        d = self.document
        return d.appliquer(lambda: d.questions.dupliquer(a["i"]))

    def op_q_deplacer(self, a):
        d = self.document
        return d.appliquer(lambda: d.questions.deplacer(a["i"], a["delta"]))

    def op_q_deplacer_vers(self, a):
        d = self.document
        return d.appliquer(lambda: d.questions.deplacer_vers(a["source"], a["destination"]))

    def op_q_supprimer(self, a):
        d = self.document
        t = d.questions.lignes[a["i"]].get("type")
        return {"suivante": d.appliquer(lambda: d.questions.supprimer(a["i"])), "type": t}

    # --- tableaux
    def _t(self, a):
        page = a["page"]
        if page not in PAGES_TABLEAU:
            raise ValueError("page inconnue")
        return self.document.modele(page)

    def op_t_modifier(self, a):
        d, t = self.document, self._t(a)
        valeur = str(a["valeur"])
        if a["page"] == "images" and a["j"] == 1 and valeur and not os.path.isabs(valeur) and not d.chemin \
                and os.path.isfile(os.path.join(self.dossier, valeur)):
            valeur = os.path.join(self.dossier, valeur)          # comme affiché : relatif au dossier du projet
        return d.appliquer(lambda: t.modifier(a["i"], a["j"], valeur), (a["page"], a["i"], a["j"]))

    def op_t_ajouter_ligne(self, a):
        d, t = self.document, self._t(a)
        return d.appliquer(lambda: t.ajouter_ligne(a.get("apres")))

    def op_t_supprimer_lignes(self, a):
        d, t = self.document, self._t(a)
        d.appliquer(lambda: t.supprimer_lignes(a["lignes"]))
        return len(a["lignes"])

    def op_t_deplacer(self, a):
        d, t = self.document, self._t(a)
        return d.appliquer(lambda: t.deplacer(a["i"], a["delta"]))

    def op_t_effacer(self, a):
        d, t = self.document, self._t(a)
        cellules = [(i, j) for i, j in a["cellules"] if not t.lecture_seule(j)]
        if cellules:
            d.appliquer(lambda: [t.modifier(i, j, "") for i, j in cellules])

    def op_t_coller(self, a):
        """Collage depuis Excel, avec les mêmes règles que l'application de bureau.
        Peut demander un nom (catégories sans nom de liste, nouvelle table) : {"demande": ...}."""
        d, t, page, lignes = self.document, self._t(a), a["page"], a["lignes"]
        i, j = a.get("i"), a.get("j") or 0
        if page == "categories" and j == 0 and t.besoin_d_un_nom(lignes):
            if not a.get("nom"):
                return {"demande": "nom_liste"}
            return d.appliquer(lambda: t.coller_categories(lignes, a["nom"]))
        if page == "tables":
            if lignes and lignes[0] and lignes[0][0].strip().lower() == "rowcode":
                if not t.courante and not a.get("nom"):
                    return {"demande": "nom_table"}
                if t.courante and not a.get("confirme"):
                    return {"demande": "remplacer_table", "table": t.courante}
                return d.appliquer(lambda: t.coller_table(lignes, a.get("nom")))
            if not t.courante:
                raise ErreurSaisie("Créez d'abord une table, ou copiez aussi la ligne d'en-têtes (rowcode…).")
        return d.appliquer(lambda: t.coller(lignes, i, j))

    # --- tables de correspondance
    def op_table_choisir(self, a):
        if a["nom"] in self.document.tables.tables:
            self.document.tables.courante = a["nom"]

    def op_table(self, a):
        d, t, action = self.document, self.document.tables, a["action"]
        fonctions = {"nouvelle": lambda: t.nouvelle(a["nom"]), "renommer": lambda: t.renommer(a["nom"]),
                     "supprimer": t.supprimer, "ajouter_colonne": lambda: t.ajouter_colonne(a["nom"]),
                     "supprimer_colonne": lambda: t.supprimer_colonne(a["nom"])}
        return d.appliquer(fonctions[action])

    # --- images
    def op_images_ajouter(self, a):
        d = self.document
        os.makedirs(os.path.join(self.dossier, "images"), exist_ok=True)
        chemins = []
        for f in a["fichiers"]:
            nom = os.path.basename(f["nom"].replace("\\", "/"))
            chemin = os.path.join(self.dossier, "images", nom)
            Path(chemin).write_bytes(base64.b64decode(f["fichier"]))
            chemins.append(chemin)
        classeur = d.chemin or os.path.join(self.dossier, "questionnaire.xlsx")
        if a.get("ligne") is not None:
            return d.appliquer(lambda: d.images.ajouter_fichier(chemins[0], classeur, ligne=a["ligne"]))
        return d.appliquer(lambda: [d.images.ajouter_fichier(c, classeur) for c in chemins][-1])

    def op_image_apercu(self, a):
        d, i = self.document, a["i"]
        chemin = d.images.chemin_absolu(i, d.dossier or self.dossier) if 0 <= i < d.images.nb_lignes() else ""
        if not chemin:
            return {"_sans_vue": True, "etat": "vide"}
        if not os.path.isfile(chemin):
            return {"_sans_vue": True, "etat": "introuvable"}
        return {"_sans_vue": True, "etat": "ok", "extension": Path(chemin).suffix.lower().lstrip("."),
                "fichier": _b64(Path(chemin).read_bytes())}

    # --- traductions
    def op_langue(self, a):
        d, t, action = self.document, self.document.traductions, a["action"]
        fonctions = {"ajouter": lambda: t.ajouter_langue(a["nom"]),
                     "renommer": lambda: t.renommer_langue(a["nom"], a["nouveau"]),
                     "supprimer": lambda: t.supprimer_langue(a["nom"])}
        return d.appliquer(fonctions[action])

    def op_langue_origine(self, a):
        d = self.document

        def fixer():
            if d.parametres is None:
                d.parametres = {}
            d.parametres["langue_par_defaut"] = a["nom"]
        d.appliquer(fixer)

    def op_preremplir(self, a):
        from excel2suso.moteur.traductions import Traductions
        d = self.document
        resultat = {}

        def preremplir():
            resultat["cles"] = Traductions.nommer_pour_traduction(d.questions.lignes)
            return d.traductions.preremplir(d.projet())
        try:
            resultat["ajoutees"] = d.appliquer(preremplir)
        except ErreurSaisie:
            raise
        except Exception as e:  # noqa: BLE001 - le questionnaire doit d'abord être valide
            raise ErreurSaisie("Corrigez d'abord les erreurs du questionnaire : " + str(e).split("\n")[0])
        return resultat

    def op_traductions_remplacer(self, a):
        d = self.document

        def appliquer():
            d.traductions.lignes = [dict(r) for r in a["lignes"]]
        d.appliquer(appliquer)                               # une seule étape : Ctrl+Z annule tout
