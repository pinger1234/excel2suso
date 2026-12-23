"""Ligne de commande : python excel2suso.py <classeur.xlsx> [options]"""

import argparse
import getpass
import json
import os
import re
import sys

from .classeur import Classeur
from .commandes import ConstructeurCommandes
from .compilation import compiler
from .constantes import DESIGNER_URL, RE_VARIABLE
from .designer import ClientDesigner, ErreurDesigner
from .envoi import Envoi
from .validation import ErreursValidation, Validateur


class LigneDeCommande:
    """Analyse les options puis exécute l'action demandée (modèle, vérification ou envoi)."""

    def __init__(self, argv=None):
        self.args = self._analyseur().parse_args(argv)

    @staticmethod
    def _analyseur():
        ap = argparse.ArgumentParser(prog="excel2suso", description="Crée ou met à jour un questionnaire Survey Solutions depuis Excel.")
        ap.add_argument("excel", nargs="?", help="fichier Excel à lire (ou à créer avec --modele)")
        ap.add_argument("--modele", action="store_true", help="écrire un modèle Excel dans le fichier indiqué, puis quitter")
        ap.add_argument("--vierge", action="store_true", help="avec --modele : modèle sans l'exemple")
        ap.add_argument("--depuis-pdf", metavar="PDF",
                        help="convertir l'export PDF d'un questionnaire du Designer dans le fichier Excel indiqué, "
                             "puis quitter")
        ap.add_argument("--depuis-odk", metavar="FORMULAIRE",
                        help="convertir un formulaire ODK / KoboToolbox (XLSForm .xlsx) dans le fichier Excel "
                             "indiqué, puis quitter")
        ap.add_argument("--designer", default=DESIGNER_URL, help=f"URL du Designer (défaut : {DESIGNER_URL})")
        ap.add_argument("--login", help="login ou e-mail du compte Designer")
        ap.add_argument("--titre", help="titre du nouveau questionnaire")
        ap.add_argument("--variable", help="variable du nouveau questionnaire (ex. enquete_2027)")
        ap.add_argument("--public", action="store_true", help="rendre le nouveau questionnaire public")
        ap.add_argument("--questionnaire-id", help="mettre à jour un questionnaire existant (avec --remplacer ou --ajouter)")
        g = ap.add_mutually_exclusive_group()
        g.add_argument("--remplacer", action="store_true", help="remplacer tout le contenu du questionnaire existant")
        g.add_argument("--ajouter", action="store_true", help="ajouter le contenu à la fin du questionnaire existant")
        ap.add_argument("--dry-run", action="store_true", help="vérifier et afficher les commandes sans rien envoyer")
        ap.add_argument("--apercu", nargs="?", const="", metavar="FICHIER.html",
                        help="vérifier puis écrire l'aperçu interactif du questionnaire (page HTML autonome, à ouvrir "
                             "dans un navigateur) ; défaut : <classeur>_apercu.html à côté du classeur")
        ap.add_argument("--depuis-designer", metavar="QUESTIONNAIRE",
                        help="lire tout un questionnaire du Designer (lien ou identifiant) et l'écrire dans le "
                             "fichier Excel indiqué, puis quitter (avec --login)")
        ap.add_argument("--depuis-headquarters", metavar="URL",
                        help="récupérer un questionnaire depuis un serveur Headquarters (adresse du serveur) et "
                             "l'écrire dans le fichier Excel indiqué (avec --login d'un compte API). Sans "
                             "--questionnaire : affiche la liste des questionnaires du serveur")
        ap.add_argument("--espace", default="primary", metavar="NOM",
                        help="avec --depuis-headquarters : espace de travail (défaut : primary)")
        ap.add_argument("--questionnaire", metavar="ID[$VERSION]",
                        help="avec --depuis-headquarters : identifiant du questionnaire, éventuellement suivi de "
                             "$version (défaut : la version la plus récente)")
        ap.add_argument("--compiler", action="store_true",
                        help="avec --questionnaire-id seul : compiler le questionnaire dans le Designer et afficher "
                             "les erreurs rattachées aux lignes du fichier Excel")
        ap.add_argument("--sans-compilation", action="store_true",
                        help="ne pas lancer la compilation du Designer après l'envoi")
        k = ap.add_argument_group("XLSForm et KoboToolbox")
        k.add_argument("--xlsform", metavar="FORMULAIRE.xlsx",
                       help="vérifier le classeur puis l'exporter en XLSForm (KoboToolbox, ODK) ; tables et images "
                            "écrites à côté")
        k.add_argument("--vers-kobo", action="store_true",
                       help="vérifier le classeur, le convertir en XLSForm et l'envoyer à KoboToolbox (création, ou "
                            "remplacement avec --kobo-formulaire), puis le déployer")
        k.add_argument("--depuis-kobo", metavar="FORMULAIRE",
                       help="récupérer un formulaire KoboToolbox (identifiant ou lien) et l'écrire dans le fichier "
                            "Excel indiqué. Sans identifiant (--depuis-kobo liste) : affiche vos formulaires")
        k.add_argument("--kobo", default="https://kf.kobotoolbox.org", metavar="URL",
                       help="serveur KoboToolbox (défaut : https://kf.kobotoolbox.org ; Europe : "
                            "https://eu.kobotoolbox.org)")
        k.add_argument("--kobo-formulaire", metavar="UID", help="avec --vers-kobo : formulaire à remplacer")
        k.add_argument("--sans-deploiement", action="store_true", help="avec --vers-kobo : ne pas déployer")
        ap.add_argument("--sans-statistiques", action="store_true",
                        help="ne pas envoyer de statistiques anonymes d'utilisation pour cette commande "
                             "(toujours : variable EXCEL2SUSO_STATISTIQUES=non)")
        t = ap.add_argument_group("traduction automatique hors ligne")
        t.add_argument("--traduire", metavar="LANGUE[,LANGUE]",
                       help="préremplir la feuille traductions puis remplir chaque ligne dans ces langues "
                            "(ex. English,Español), et enregistrer le classeur")
        t.add_argument("--langue-source", metavar="CODE",
                       help="langue du questionnaire (fr, en…) ; défaut : langue_par_defaut, sinon fr")
        t.add_argument("--ecraser-traductions", action="store_true",
                       help="avec --traduire : remplacer aussi les traductions déjà saisies")
        t.add_argument("--installer-langues", metavar="FICHIER", nargs="+",
                       help="installer des packs de langues (.argosmodel ou .zip), sans connexion")
        t.add_argument("--langues", action="store_true", help="lister les modèles de traduction installés")
        return ap

    # -------------------------------------------------------------- statistiques anonymes
    def _stat(self):
        """Fonction utilisée, comptée de façon anonyme (voir moteur/statistiques.py). Avis affiché une fois."""
        a = self.args
        if a.sans_statistiques:
            return
        from . import statistiques
        if not statistiques.actives():
            return
        try:
            from excel2suso.interface.modeles.reglages import Reglages
            reglages = Reglages.charger()
        except Exception:  # noqa: BLE001
            return
        if reglages.get("statistiques") is False:
            return
        if not reglages.get("statistiques_avis_cli"):
            print("Statistiques anonymes : " + statistiques.AVIS + " Pour refuser : variable "
                  "EXCEL2SUSO_STATISTIQUES=non, ou option --sans-statistiques.\n", file=sys.stderr)
            reglages["statistiques_avis_cli"] = True
            reglages.enregistrer()
        fonction = ("traduction_auto" if a.traduire else "modele" if a.modele else "import_pdf" if a.depuis_pdf
                    else "conversion_xlsform" if a.depuis_odk else "import_designer" if a.depuis_designer
                    else "import_kobo" if a.depuis_kobo else "import_headquarters" if a.depuis_headquarters
                    else "compilation" if a.compiler and not (a.remplacer or a.ajouter) else "export_xlsform"
                    if a.xlsform else "envoi_kobo" if a.vers_kobo else "apercu" if a.apercu is not None
                    else "verification" if a.dry_run else "mise_a_jour_designer" if a.questionnaire_id else "envoi_designer")
        statistiques.signaler(fonction, "cli", reglages)

    def executer(self):
        a = self.args
        if a.excel and not (a.installer_langues or a.langues):
            self._stat()
        if a.installer_langues or a.langues:
            return self._langues()
        if not a.excel:
            self._analyseur().error("indiquez le fichier Excel")
        if a.traduire:
            return self._traduire()
        if a.modele:
            return self._modele()
        if a.depuis_pdf:
            return self._depuis_pdf()
        if a.depuis_odk:
            return self._depuis_odk()
        if a.depuis_designer:
            return self._depuis_designer()
        if a.depuis_kobo:
            return self._depuis_kobo()
        if a.depuis_headquarters:
            return self._depuis_headquarters()
        if a.compiler and a.questionnaire_id and not (a.remplacer or a.ajouter):
            return self._compiler_seul()
        projet = self._lire()
        if a.xlsform:
            return self._xlsform(projet)
        if a.vers_kobo:
            return self._vers_kobo(projet)
        if a.apercu is not None:
            return self._apercu(projet)
        if a.dry_run:
            return self._simulation(projet)
        self._verifier_options()
        return self._envoyer(projet)

    # -------------------------------------------------------------- traduction
    def _langues(self):
        from . import traduction as T
        for f in self.args.installer_langues or []:
            try:
                for p in T.installer(f):
                    print(f"Installé : {T.nom_langue(p.split('_')[0])} → {T.nom_langue(p.split('_')[1])}")
            except (OSError, ValueError, KeyError) as e:
                sys.exit(f"{f} : {e}")
        modeles = T.modeles_installes()
        print("Moteur de traduction : " + ("prêt" if T.moteur_disponible() else T.MESSAGE_MOTEUR))
        print(f"Modèles installés ({len(modeles)}) :" if modeles else "Aucun modèle installé.")
        for (src, dst), m in sorted(modeles.items()):
            print(f"  {src} → {dst}   {T.nom_langue(src)} → {T.nom_langue(dst)}   v{m.version}   {m.dossier}")

    def _traduire(self):
        from excel2suso.interface.modeles.tableaux import ModeleTraductions
        from . import traduction as T
        projet = Classeur.lire(self.args.excel)
        source = self.args.langue_source or T.code_langue((projet.parametres or {}).get("langue_par_defaut", "")) or "fr"
        modele = ModeleTraductions()
        modele.charger(projet.traductions)
        for nom in [n.strip() for n in self.args.traduire.split(",") if n.strip()]:
            if nom not in modele.langues:
                modele.ajouter_langue(nom)
        from .traductions import Traductions
        cles = Traductions.nommer_pour_traduction(projet.questions)
        if cles:
            print(f"{cles} section(s), sous-section(s) ou texte(s) statique(s) ont reçu une variable pour être traduits.")
        try:
            ajoutees = modele.preremplir(projet)
        except (ErreursValidation, ValueError, KeyError) as e:
            sys.exit(f"Corrigez d'abord les erreurs du classeur :\n{e}")
        print(f"{ajoutees} texte(s) ajouté(s) à la feuille traductions.")
        for nom in [n.strip() for n in self.args.traduire.split(",") if n.strip()]:
            code = T.code_langue(nom)
            if not code:
                sys.exit(f"Langue non reconnue : « {nom} » (ex. English, Español, Português, Kiswahili).")
            def avance(fait, total, nom=nom):
                print(f"\r  {nom} : {fait}/{total}", end="", flush=True)
            try:
                bilan = T.remplir(modele.lignes, nom, source, code, ecraser=self.args.ecraser_traductions,
                                  progression=avance)
            except RuntimeError as e:
                sys.exit(f"\n{e}")
            print(f"\r  {nom} : {bilan.traduites} ligne(s) traduite(s), {bilan.deja_remplies} déjà remplie(s)"
                  + (f", {len(bilan.a_verifier)} à vérifier (lignes "
                     + ", ".join(str(i + 2) for i, _ in bilan.a_verifier[:15]) + ")" if bilan.a_verifier else ""))
        projet.traductions = modele.donnees()
        Classeur.ecrire(self.args.excel, projet)
        print(f"Classeur enregistré : {self.args.excel}. Relisez les traductions avant l'envoi.")

    # -------------------------------------------------------------- actions
    def _modele(self):
        Classeur.ecrire_modele(self.args.excel, exemple=not self.args.vierge)
        print(f"Modèle écrit : {self.args.excel}" + ("  (+ dossier images/ de l'exemple)" if not self.args.vierge else ""))

    def _depuis_pdf(self):
        from .pdf import ErreurImport, importer_pdf
        print(f"Lecture de {self.args.depuis_pdf}…")
        try:
            projet, rapport = importer_pdf(self.args.depuis_pdf)
        except ErreurImport as e:
            sys.exit(f"Import impossible : {e}")
        Classeur.ecrire(self.args.excel, projet)
        print(f"Classeur écrit : {self.args.excel}\n")
        print(rapport.texte())

    def _depuis_odk(self):
        from .xlsform import ErreurXlsform, importer_xlsform
        print(f"Conversion de {self.args.depuis_odk}…")
        try:
            projet, rapport = importer_xlsform(self.args.depuis_odk)
        except ErreurXlsform as e:
            sys.exit(f"Conversion impossible : {e}")
        Classeur.ecrire(self.args.excel, projet)
        print(f"Classeur écrit : {self.args.excel}\n")
        print(rapport.texte())

    # -------------------------------------------------------------- XLSForm / KoboToolbox
    def _xlsform(self, projet):
        from .xlsform_export import exporter_xlsform
        a = self.args
        titre = a.titre or os.path.splitext(os.path.basename(a.excel))[0]
        remarques = exporter_xlsform(projet, a.xlsform, titre, a.variable)
        print(f"XLSForm écrit : {a.xlsform}")
        for m in remarques:
            print("  - " + m)

    def _connexion_kobo(self):
        """Jeton : variable KOBO_TOKEN ; sinon --login et mot de passe (KOBO_PASSWORD ou saisi)."""
        a = self.args
        jeton = os.environ.get("KOBO_TOKEN")
        if jeton:
            return {"url": a.kobo, "jeton": jeton}
        if not a.login:
            sys.exit("KoboToolbox : définissez la variable KOBO_TOKEN (clé d'API), ou donnez --login")
        return {"url": a.kobo, "login": a.login,
                "mdp": os.environ.get("KOBO_PASSWORD") or getpass.getpass("Mot de passe KoboToolbox : ")}

    def _vers_kobo(self, projet):
        from excel2suso.interface.modeles.envoi import envoyer_vers_kobo
        from .kobo import ErreurKobo
        a = self.args
        titre = a.titre or os.path.splitext(os.path.basename(a.excel))[0]
        try:
            r = envoyer_vers_kobo(self._connexion_kobo(), projet, a.kobo_formulaire, titre, a.variable,
                                  deployer=not a.sans_deploiement, journal=print)
        except ErreurKobo as e:
            sys.exit(f"Erreur : {e}")
        if r.get("homonymes"):
            h = r["homonymes"][0]
            sys.exit(f"Votre compte KoboToolbox a déjà un formulaire « {h['titre']} » ({h['id']}) : relancez avec "
                     f"--kobo-formulaire {h['id']} pour le remplacer, ou changez --titre.")
        print(f"Formulaire envoyé : {r['lien']}")
        for m in r["remarques"]:
            print("  - " + m)

    def _depuis_kobo(self):
        from excel2suso.interface.modeles.envoi import importer_depuis_kobo, lister_kobo
        from .kobo import ErreurKobo
        a = self.args
        c = self._connexion_kobo()
        try:
            if a.depuis_kobo.strip().lower() in ("liste", "list", "?"):
                for f in lister_kobo(c):
                    print(f"{f['id']}  {f['date']}  {f['titre']}" + ("" if f["deploye"] else "  (non déployé)"))
                return
            m = re.search(r"(?:forms/)?([A-Za-z0-9]{20,})", a.depuis_kobo)
            uid = m.group(1) if m else a.depuis_kobo.strip()
            dossier = os.path.dirname(os.path.abspath(a.excel))
            projet, rapport = importer_depuis_kobo(c, uid, dossier)
        except ErreurKobo as e:
            sys.exit(f"Erreur : {e}")
        Classeur.ecrire(a.excel, projet)
        print(f"Classeur écrit : {a.excel}\n")
        print(rapport.texte())

    def _normaliser_id(self):
        """--questionnaire-id accepte un lien du Designer (…/q/details/…) ou un identifiant."""
        a = self.args
        if a.questionnaire_id:
            m = re.search(r"([0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12})",
                          a.questionnaire_id)
            if not m:
                sys.exit("--questionnaire-id : lien ou identifiant de questionnaire non reconnu.")
            a.questionnaire_id = m.group(1).replace("-", "")

    def _client(self):
        a = self.args
        if not a.login:
            sys.exit("--login est obligatoire")
        mot_de_passe = os.environ.get("SUSO_PASSWORD") or getpass.getpass("Mot de passe Designer : ")
        try:
            return ClientDesigner(a.designer, a.login, mot_de_passe, journal=print)
        except ErreurDesigner as e:
            sys.exit(f"Erreur : {e}")

    def _depuis_headquarters(self):
        from .headquarters import ClientHeadquarters, ErreurHeadquarters, identifiant, importer_headquarters
        a = self.args
        if not a.login:
            sys.exit("--login est obligatoire (compte « utilisateur API » de Headquarters)")
        mot_de_passe = os.environ.get("SUSO_PASSWORD") or getpass.getpass("Mot de passe Headquarters : ")
        client = ClientHeadquarters(a.depuis_headquarters, a.login, mot_de_passe, a.espace, journal=print)
        try:
            if not a.questionnaire:
                liste = client.questionnaires()
                if not liste:
                    print("Aucun questionnaire dans cet espace de travail.")
                for q in liste:
                    print(f"{q['id']}${q['version']:<4} {q['date']}  {q['variable']:<25} {q['titre']}")
                print("\nRelancez avec --questionnaire ID$VERSION pour en récupérer un.")
                return
            qid, version = identifiant(a.questionnaire)
            if not qid:
                sys.exit("--questionnaire : identifiant non reconnu.")
            dossier = os.path.dirname(os.path.abspath(a.excel))
            designer = None                   # complément depuis le Designer, si ses identifiants sont fournis
            if os.environ.get("SUSO_DESIGNER_LOGIN") and os.environ.get("SUSO_DESIGNER_PASSWORD"):
                designer = (os.environ.get("SUSO_DESIGNER_URL", a.designer), os.environ["SUSO_DESIGNER_LOGIN"],
                            os.environ["SUSO_DESIGNER_PASSWORD"])
            projet, rapport = importer_headquarters(
                client, qid, version, dossier, lambda k, n: print(f"\r{k}/{n} éléments lus", end="", flush=True),
                designer=designer)
        except ErreurHeadquarters as e:
            sys.exit(f"\nErreur : {e}")
        print()
        Classeur.ecrire(a.excel, projet)
        print(f"Classeur écrit : {a.excel}\n")
        print(rapport.texte())

    def _depuis_designer(self):
        from .designer_import import importer_designer
        m = re.search(r"([0-9a-fA-F]{32}|[0-9a-fA-F-]{36})", self.args.depuis_designer)
        if not m:
            sys.exit("Lien ou identifiant de questionnaire non reconnu.")
        client = self._client()
        dossier = os.path.dirname(os.path.abspath(self.args.excel))
        try:
            projet, rapport = importer_designer(client, m.group(1), dossier,
                                                lambda k, n: print(f"\r{k}/{n} éléments lus", end="", flush=True))
        except ErreurDesigner as e:
            sys.exit(f"\nErreur : {e}")
        print()
        Classeur.ecrire(self.args.excel, projet)
        print(f"Classeur écrit : {self.args.excel}\n")
        print(rapport.texte())

    @staticmethod
    def _afficher_compilation(resultat):
        print(resultat.texte())
        return 0 if resultat.ok else 2

    def _compiler_seul(self):
        self._normaliser_id()
        projet = None
        if os.path.exists(self.args.excel):
            try:
                projet = Validateur(Classeur.lire(self.args.excel)).valider()
            except ErreursValidation:
                print("(fichier Excel non valide : les erreurs ne seront pas rattachées à ses lignes)")
        client = self._client()
        try:
            resultat = compiler(client, self.args.questionnaire_id.replace("-", ""), projet)
        except ErreurDesigner as e:
            sys.exit(f"Erreur : {e}")
        sys.exit(self._afficher_compilation(resultat))

    def _lire(self):
        try:
            projet = Validateur(Classeur.lire(self.args.excel)).valider()
        except (ErreursValidation, ValueError, KeyError) as e:
            sys.exit(f"Erreurs dans le fichier Excel :\n{e}")
        n = projet.compter()
        print(f"{len(projet.items)} lignes lues, dont {n['questions']} questions ; {n['categories']} liste(s) de "
              f"catégories, {n['macros']} macro(s), {n['tables']} table(s), {n['images']} image(s), "
              f"{n['regles']} règle(s) critique(s), {n['traductions']} traduction(s).")
        return projet

    def _simulation(self, projet):
        etapes = ConstructeurCommandes(projet, "0" * 32, couverture="COUVERTURE", stables=True).construire()
        with open("commandes.json", "w", encoding="utf-8") as f:
            json.dump([e.en_dict() for e in etapes], f, ensure_ascii=False, indent=2)
        print(f"Fichier valide. {len(etapes)} commandes prêtes, écrites dans commandes.json (rien n'a été envoyé).")

    def _apercu(self, projet):
        from .apercu import Apercu
        chemin = self.args.apercu or os.path.splitext(self.args.excel)[0] + "_apercu.html"
        Apercu(projet, titre=os.path.splitext(os.path.basename(self.args.excel))[0],
               langue=os.environ.get("EXCEL2SUSO_LANGUE", "fr")).ecrire(chemin)
        print(f"Aperçu écrit : {chemin}  (ouvrez-le dans un navigateur ; rien n'a été envoyé)")

    def _verifier_options(self):
        a = self.args
        self._normaliser_id()
        if not a.login:
            sys.exit("--login est obligatoire (sauf avec --dry-run)")
        if a.questionnaire_id:
            if not (a.remplacer or a.ajouter):
                sys.exit("Avec --questionnaire-id, précisez --remplacer (tout le contenu est recréé, sans doublons) "
                         "ou --ajouter (le contenu est ajouté à la fin).")
        elif not (a.titre and a.variable):
            sys.exit("Donnez --titre et --variable pour créer un questionnaire, ou --questionnaire-id pour en "
                     "mettre un à jour.")
        if a.variable and not RE_VARIABLE.match(a.variable):
            sys.exit("--variable invalide (lettre puis lettres/chiffres/_)")

    def _envoyer(self, projet):
        import requests
        a = self.args
        mot_de_passe = os.environ.get("SUSO_PASSWORD") or getpass.getpass("Mot de passe Designer : ")
        try:
            client = ClientDesigner(a.designer, a.login, mot_de_passe, journal=lambda m: print("\n" + m))
            print("Connecté au Designer.")
            if a.questionnaire_id:
                qid = a.questionnaire_id.replace("-", "")
                mode = "remplacer" if a.remplacer else "ajouter"
            else:
                qid = client.creer_questionnaire(a.titre, a.variable, a.public)
                mode = "nouveau"
                print(f"Questionnaire créé : {qid}")
            Envoi(client, projet, qid, mode,
                  progression=lambda k, n: print(f"\r{k}/{n} commandes envoyées", end="", flush=True),
                  journal=lambda m: print("\n" + m)).executer()
            print()
        except requests.RequestException as e:
            sys.exit(f"\nDesigner injoignable ({a.designer}) : {e}")
        except ErreurDesigner as e:
            sys.exit(f"\nErreur : {e}")
        print(f"Envoi terminé : {a.designer}/q/details/{qid}")
        if a.sans_compilation:
            print("Lancez la compilation dans le Designer (bouton COMPILE).")
            return
        print("Compilation par le Designer…")
        try:
            resultat = compiler(client, qid, projet)
        except ErreurDesigner as e:
            print(f"Compilation impossible ({e}) : lancez-la dans le Designer (bouton COMPILE).")
            return
        sys.exit(self._afficher_compilation(resultat))


def main(argv=None):
    for flux in (sys.stdout, sys.stderr):            # console Windows redirigée : pas d'erreur sur « → »
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(errors="replace")
    try:
        LigneDeCommande(argv).executer()
    finally:
        from . import statistiques
        statistiques.terminer()
