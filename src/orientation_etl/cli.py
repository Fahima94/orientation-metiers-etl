"""Point d'entree en ligne de commande.

    python -m orientation_etl all
    python -m orientation_etl all --session 2026 --rome-api
    python -m orientation_etl quality
"""

from __future__ import annotations

import argparse
import logging
import sys

from .config import Settings, load_dotenv_if_present
from .http import HttpClient
from .pipeline import executer


def _configurer_journal(verbeux: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbeux else logging.INFO,
        format="%(asctime)s  %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="orientation_etl", description="Chaine ETL orientation")
    parser.add_argument("commande", choices=["all", "extract", "quality", "specialites", "insersup", "rapide", "fap", "tensions"], help="all = chaine complete ; specialites / insersup = une seule source ; rapide = specialites + insersup ; fap = familles professionnelles Dares + liens metiers")
    parser.add_argument("--fichier", default=None, help="fap : fichier dares_nomenclature_fap2021.csv deja telecharge")
    parser.add_argument("--resultats", default=None, help="tensions : classeur Dares_Resultats_donnees_Les_tensions_sur_le_marche_du_travail_en_2025.xlsx")
    parser.add_argument("--table", default=None, help="fap : table de passage Dares ROME -> FAP2021 (xlsx)")
    parser.add_argument("--session", type=int, default=None, help="session Parcoursup (defaut : PSUP_SESSION)")
    parser.add_argument("--rome-api", action="store_true", help="utiliser l'API France Travail pour ROME")
    parser.add_argument("--db", default=None, help="chemin de la base SQLite")
    parser.add_argument("-v", "--verbose", action="store_true")
    arguments = parser.parse_args(argv)

    load_dotenv_if_present()
    _configurer_journal(arguments.verbose)

    settings = Settings()
    if arguments.session:
        object.__setattr__(settings, "psup_session", arguments.session)
    if arguments.db:
        from pathlib import Path

        object.__setattr__(settings, "db_path", Path(arguments.db))

    client = HttpClient()

    if arguments.commande == "quality":
        from .load import connecter, rapport_qualite

        connexion = connecter(settings.db_path)
        try:
            for libelle, valeur in rapport_qualite(connexion):
                print(f"{libelle:<48} {valeur}")
        finally:
            connexion.close()
        return 0

    if arguments.commande == "fap":
        from pathlib import Path

        from .fap_rome import relier
        from .load import connecter, ecrire_fap, ecrire_fap_metier
        from .sources import fap as source_fap

        settings.ensure_dirs()
        lignes = source_fap.lire(settings, client, Path(arguments.fichier) if arguments.fichier else None)
        connexion = connecter(settings.db_path)
        try:
            nb_fap = ecrire_fap(connexion, lignes)
            metiers = [{"code_rome": ligne[0], "libelle": ligne[1]} for ligne in connexion.execute("SELECT code_rome, libelle FROM metier")]
            table = source_fap.lire_table_passage(Path(arguments.table)) if arguments.table else None
            liens = relier(metiers, lignes, table)
            nb_liens = ecrire_fap_metier(connexion, liens)
        finally:
            connexion.close()
        par_table = {l["code_rome"] for l in liens if l["methode"] == "table"}
        par_libelle_sur = {l["code_rome"] for l in liens if l["methode"] == "libelle" and not l["a_verifier"]}
        par_libelle_douteux = {l["code_rome"] for l in liens if l["methode"] == "libelle" and l["a_verifier"]}
        relies = par_table | par_libelle_sur | par_libelle_douteux
        print(f"{'Familles professionnelles':<38} {nb_fap}")
        print(f"{'Metiers ROME dans la base':<38} {len(metiers)}")
        print(f"{'Lien exact (table Dares)':<38} {len(par_table)}")
        print(f"{'Lien par libelle, fiable (>= 0,80)':<38} {len(par_libelle_sur)}")
        print(f"{'Lien par libelle, a verifier':<38} {len(par_libelle_douteux)}")
        print(f"{'Metiers sans FAP':<38} {len(metiers) - len(relies)}")
        if not arguments.table:
            print()
            print("Astuce : ajoute  --table chemin\\Dares_Table_passage_ROME_Qualif_to_FAP2021_pour_visualisation.xlsx  pour des liens exacts.")
        return 0 if nb_fap else 1

    if arguments.commande == "tensions":
        from pathlib import Path

        from .load import connecter, ecrire_tensions
        from .sources import fap as source_fap
        from .sources import tensions as source_tensions

        if not arguments.resultats:
            print("Il faut --resultats chemin\\Dares_Resultats_donnees_Les_tensions_sur_le_marche_du_travail_en_2025.xlsx")
            return 2
        settings.ensure_dirs()
        connexion = connecter(settings.db_path)
        try:
            lignes_fap = [
                {"code_fap22": l[0], "libelle_fap22": l[1]}
                for l in connexion.execute("SELECT DISTINCT code_fap22, libelle_fap22 FROM fap")
            ]
            if not lignes_fap:
                print("La table fap est vide : lance d'abord  python -m orientation_etl fap --fichier ...")
                return 2
            resume = source_tensions.lire_resume(Path(arguments.resultats), lignes_fap)
            compteurs = ecrire_tensions(connexion, resume)
        finally:
            connexion.close()
        print(f"{'Annees nationales':<38} {compteurs['national']}")
        print(f"{'Points domaine x annee':<38} {compteurs['domaines']}")
        print(f"{'Familles (FAP 228) renseignees':<38} {compteurs['familles']}")
        print(f"{'  dont avec tension 2025':<38} {sum(1 for f in resume['familles'] if f['tension'] is not None)}")
        return 0

    if arguments.commande in ("specialites", "insersup", "rapide"):
        from .load import connecter
        from .pipeline import charger_insertion, charger_specialites

        settings.ensure_dirs()
        connexion = connecter(settings.db_path)
        resultats = {}
        try:
            if arguments.commande in ("specialites", "rapide"):
                resultats["Lignes specialites x formation"] = charger_specialites(settings, client, connexion)
            if arguments.commande in ("insersup", "rapide"):
                resultats["Lignes insertion (InserSup)"] = charger_insertion(settings, client, connexion)
        finally:
            connexion.close()
        for libelle, nombre in resultats.items():
            print(f"{libelle:<32} {nombre}")
        print(f"{'Base':<32} {settings.db_path}")
        print()
        print("Les liens formation -> metier ne sont pas construits ici : lance  python -m orientation_etl all")
        return 0 if all(resultats.values()) else 1

    resultat = executer(settings, client, avec_rome_api=arguments.rome_api)
    print()
    print(f"Session Parcoursup        {resultat.session}")
    print(f"Formations                {resultat.formations}")
    print(f"Certifications RNCP       {resultat.certifications}")
    print(f"Metiers ROME              {resultat.metiers}")
    print(f"Jointures acceptees       {resultat.jointures}")
    print(f"Liens formation -> metier {resultat.compteurs.get('formation_metier', 0)}")
    print(f"Lignes a revoir           {resultat.revue}")
    print(f"Specialites x formation   {resultat.specialites}")
    print(f"Insertion (InserSup)      {resultat.insertion}")
    print(f"Base                      {settings.db_path}")
    if not resultat.compteurs.get("formation_metier"):
        print()
        print("ATTENTION : aucun lien formation -> metier. Lance  python -m orientation_etl quality  et envoie le resultat.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
