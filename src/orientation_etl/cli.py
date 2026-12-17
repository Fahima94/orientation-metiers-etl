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
    parser.add_argument("commande", choices=["all", "extract", "quality", "specialites"], help="all = chaine complete ; specialites = seulement les spécialités du bac")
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

    if arguments.commande == "specialites":
        from .load import connecter
        from .pipeline import charger_specialites

        settings.ensure_dirs()
        connexion = connecter(settings.db_path)
        try:
            nombre = charger_specialites(settings, client, connexion)
        finally:
            connexion.close()
        print(f"Lignes specialites x formation  {nombre}")
        print(f"Base                            {settings.db_path}")
        return 0 if nombre else 1

    resultat = executer(settings, client, avec_rome_api=arguments.rome_api)
    print()
    print(f"Session Parcoursup        {resultat.session}")
    print(f"Formations                {resultat.formations}")
    print(f"Certifications RNCP       {resultat.certifications}")
    print(f"Metiers ROME              {resultat.metiers}")
    print(f"Jointures acceptees       {resultat.jointures}")
    print(f"Lignes a revoir           {resultat.revue}")
    print(f"Specialites x formation   {resultat.specialites}")
    print(f"Base                      {settings.db_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
