"""Ecriture en base SQLite et controle qualite."""

from __future__ import annotations

import csv
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

SCHEMA = Path(__file__).resolve().parents[2] / "schema.sql"

TABLES_REFERENCE = ("certification_rome", "certification", "metier", "onisep_formation_metier", "onisep_formation", "onisep_metier")


# Colonnes ajoutées après la première version : une base existante les reçoit sans être recréée.
COLONNES_AJOUTEES = {
    "formation": [
        ("pct_sansmention", "REAL"), ("pct_ab", "REAL"), ("pct_b", "REAL"), ("pct_tb", "REAL"),
        ("pct_tbf", "REAL"), ("pct_mention_nonrenseignee", "REAL"), ("pct_bg", "REAL"),
    ],
    "insertion": [
        ("secteur_2_18", "TEXT"), ("part_secteur_2_18", "REAL"), ("secteur_3_18", "TEXT"), ("part_secteur_3_18", "REAL"),
    ],
    "fap_metier": [("methode", "TEXT NOT NULL DEFAULT 'libelle'"), ("qualification", "TEXT")],
}


def _migrer(connexion: sqlite3.Connection) -> None:
    for table, colonnes in COLONNES_AJOUTEES.items():
        existantes = {ligne[1] for ligne in connexion.execute(f"PRAGMA table_info({table})")}
        for nom, type_sql in colonnes:
            if nom not in existantes:
                connexion.execute(f"ALTER TABLE {table} ADD COLUMN {nom} {type_sql}")
    connexion.commit()


def connecter(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(db_path)
    connexion.execute("PRAGMA journal_mode = WAL")
    connexion.execute("PRAGMA foreign_keys = ON")
    connexion.executescript(SCHEMA.read_text(encoding="utf-8"))
    _migrer(connexion)
    return connexion


def _inserer(connexion: sqlite3.Connection, table: str, colonnes: list[str], lignes: list[dict], remplacer: bool = True) -> int:
    if not lignes:
        return 0
    verbe = "INSERT OR REPLACE" if remplacer else "INSERT OR IGNORE"
    marques = ", ".join("?" for _ in colonnes)
    requete = f"{verbe} INTO {table} ({', '.join(colonnes)}) VALUES ({marques})"
    valeurs = [tuple(ligne.get(colonne) for colonne in colonnes) for ligne in lignes]
    connexion.executemany(requete, valeurs)
    return len(valeurs)


def vider_references(connexion: sqlite3.Connection) -> None:
    for table in TABLES_REFERENCE:
        connexion.execute(f"DELETE FROM {table}")


def vider_session(connexion: sqlite3.Connection, session: int) -> None:
    connexion.execute("DELETE FROM formation_certification WHERE cod_aff_form IN (SELECT cod_aff_form FROM formation WHERE session = ?)", (session,))
    connexion.execute("DELETE FROM formation_metier WHERE cod_aff_form IN (SELECT cod_aff_form FROM formation WHERE session = ?)", (session,))
    connexion.execute("DELETE FROM revue_rapprochement WHERE cod_aff_form IN (SELECT cod_aff_form FROM formation WHERE session = ?)", (session,))
    connexion.execute("DELETE FROM formation WHERE session = ?", (session,))


def ecrire(
    connexion: sqlite3.Connection,
    *,
    formations: list[dict],
    certifications: list[dict],
    codes_rome: dict[str, list[str]],
    metiers: list[dict],
    onisep_formations: list[dict],
    onisep_metiers: list[dict],
    onisep_metiers_par_formation: dict[str, list[str]],
    jointures: list[dict],
    revue: list[dict],
    version_rncp: str | None = None,
) -> dict[str, int]:
    compteurs: dict[str, int] = {}
    vider_references(connexion)

    compteurs["certification"] = _inserer(
        connexion,
        "certification",
        ["numero_fiche", "id_fiche", "intitule", "abrege", "niveau_europeen", "niveau_libelle", "etat", "certificateur", "nsf_code", "nsf_libelle", "date_decision", "date_fin", "url_fiche"],
        certifications,
    )
    compteurs["certification_rome"] = _inserer(
        connexion,
        "certification_rome",
        ["numero_fiche", "code_rome"],
        [{"numero_fiche": numero, "code_rome": code} for numero, codes in codes_rome.items() for code in codes],
    )
    compteurs["metier"] = _inserer(connexion, "metier", ["code_rome", "libelle", "definition", "domaine", "libelle_domaine"], metiers)
    compteurs["onisep_formation"] = _inserer(
        connexion,
        "onisep_formation",
        ["id_formation", "libelle", "type_formation", "niveau", "code_certif", "numero_fiche", "url_fiche"],
        onisep_formations,
    )
    compteurs["onisep_metier"] = _inserer(connexion, "onisep_metier", ["id_metier", "libelle", "synoymes"], onisep_metiers)
    compteurs["onisep_formation_metier"] = _inserer(
        connexion,
        "onisep_formation_metier",
        ["id_formation", "id_metier"],
        [{"id_formation": identifiant, "id_metier": metier} for identifiant, liste in onisep_metiers_par_formation.items() for metier in liste],
        remplacer=False,
    )

    vider_session(connexion, formations[0]["session"] if formations else 0)
    compteurs["formation"] = _inserer(
        connexion,
        "formation",
        [
            "cod_aff_form", "session", "gta", "gti", "libelle", "libelle_court", "filiere", "filiere_detaillee", "selectivite",
            "contrat_etab", "cod_uai", "etablissement", "commune", "departement", "departement_lib", "region", "academie",
            "latitude", "longitude", "lien_parcoursup", "nb_places", "taux_acces", "pct_boursiers", "nb_voeux",
            "nb_propositions", "nb_admis", "rang_dernier_appele", "tension", "taux_acceptation",
            "pct_sansmention", "pct_ab", "pct_b", "pct_tb", "pct_tbf", "pct_mention_nonrenseignee", "pct_bg",
        ],
        formations,
    )
    compteurs["formation_certification"] = _inserer(
        connexion,
        "formation_certification",
        ["cod_aff_form", "numero_fiche", "methode", "score"],
        jointures,
    )
    compteurs["revue_rapprochement"] = _inserer(
        connexion,
        "revue_rapprochement",
        ["cod_aff_form", "libelle", "candidat_rncp", "candidat_intitule", "score", "raison"],
        revue,
        remplacer=False,
    )

    # Metiers atteignables : par le RNCP (codes ROME de la fiche) et par Onisep (metiers de la fiche).
    correspondance_formation_onisep = {
        jointure["cod_aff_form"]: jointure.get("id_formation_onisep")
        for jointure in jointures
        if jointure.get("id_formation_onisep")
    }
    liens_metier = []
    for jointure in jointures:
        for code in codes_rome.get(jointure["numero_fiche"], []):
            liens_metier.append({"cod_aff_form": jointure["cod_aff_form"], "code_rome": code, "source": "rncp"})
        identifiant_onisep = correspondance_formation_onisep.get(jointure["cod_aff_form"])
        if identifiant_onisep:
            for metier in onisep_metiers_par_formation.get(identifiant_onisep.upper(), []):
                code = METIERS_VERS_ROME.get(metier)
                if code:
                    liens_metier.append({"cod_aff_form": jointure["cod_aff_form"], "code_rome": code, "source": "onisep"})
    compteurs["formation_metier"] = _inserer(connexion, "formation_metier", ["cod_aff_form", "code_rome", "source"], liens_metier, remplacer=False)

    _ecrire_meta(connexion, formations, version_rncp, compteurs)
    connexion.commit()
    return compteurs


def _ecrire_meta(connexion: sqlite3.Connection, formations: list[dict], version_rncp: str | None, compteurs: dict[str, int]) -> None:
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    entrees = [
        ("genere_le", maintenant),
        ("session_parcoursup", str(formations[0]["session"]) if formations else ""),
        ("version_rncp", version_rncp or ""),
    ]
    entrees += [(f"lignes_{table}", str(nombre)) for table, nombre in compteurs.items()]
    connexion.executemany(
        "INSERT OR REPLACE INTO meta (cle, valeur, maj_le) VALUES (?, ?, ?)",
        [(cle, valeur, maintenant) for cle, valeur in entrees],
    )


def ecrire_specialites(connexion: sqlite3.Connection, lignes: list[dict]) -> int:
    """Table de référence nationale : rechargée en bloc."""
    if not lignes:
        return 0
    connexion.execute("DELETE FROM specialite_formation")
    nombre = _inserer(
        connexion,
        "specialite_formation",
        ["annee", "specialite_1", "specialite_2", "type_formation", "voeux", "propositions", "acceptations"],
        lignes,
    )
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connexion.execute(
        "INSERT OR REPLACE INTO meta (cle, valeur, maj_le) VALUES (?, ?, ?)",
        ("lignes_specialite_formation", str(nombre), maintenant),
    )
    connexion.commit()
    return nombre


COLONNES_INSERTION = [
    "promo", "type_diplome", "code_diplome", "libelle_diplome", "nb_sortants_12", "tx_emploi_sal_12",
    "salaire_median_12", "nb_sortants_18", "tx_emploi_sal_18", "tx_emploi_stable_18", "salaire_q1_18",
    "salaire_median_18", "salaire_q3_18", "part_cadres_18", "secteur_1_18", "part_secteur_1_18",
    "secteur_2_18", "part_secteur_2_18", "secteur_3_18", "part_secteur_3_18",
]


def ecrire_insertion(connexion: sqlite3.Connection, lignes: list[dict]) -> int:
    """Référence nationale InserSup : rechargée en bloc."""
    if not lignes:
        return 0
    connexion.execute("DELETE FROM insertion")
    nombre = _inserer(connexion, "insertion", COLONNES_INSERTION, lignes)
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connexion.execute(
        "INSERT OR REPLACE INTO meta (cle, valeur, maj_le) VALUES (?, ?, ?)",
        ("lignes_insertion", str(nombre), maintenant),
    )
    connexion.commit()
    return nombre


def exporter_revue(connexion: sqlite3.Connection, destination: Path) -> int:
    lignes = connexion.execute(
        "SELECT cod_aff_form, libelle, candidat_rncp, candidat_intitule, score, raison FROM revue_rapprochement WHERE traite = 0 ORDER BY score DESC"
    ).fetchall()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["cod_aff_form", "libelle", "candidat_rncp", "candidat_intitule", "score", "raison"])
        writer.writerows(lignes)
    return len(lignes)


def rapport_qualite(connexion: sqlite3.Connection) -> list[tuple[str, str]]:
    requetes = {
        "Formations en base": "SELECT COUNT(*) FROM formation",
        "Formations rattachees a une certification": "SELECT COUNT(DISTINCT cod_aff_form) FROM formation_certification",
        "Taux de rattachement (%)": "SELECT ROUND(100.0 * COUNT(DISTINCT fc.cod_aff_form) / NULLIF((SELECT COUNT(*) FROM formation), 0), 1) FROM formation_certification fc",
        "Formations avec au moins un metier": "SELECT COUNT(DISTINCT cod_aff_form) FROM formation_metier",
        "Certifications RNCP": "SELECT COUNT(*) FROM certification",
        "Certifications actives": "SELECT COUNT(*) FROM certification WHERE etat = 'Publiée'",
        "Certifications avec code ROME": "SELECT COUNT(DISTINCT numero_fiche) FROM certification_rome",
        "Metiers ROME distincts": "SELECT COUNT(*) FROM metier",
        "Lignes en revue": "SELECT COUNT(*) FROM revue_rapprochement WHERE traite = 0",
        "Lignes specialites x formation": "SELECT COUNT(*) FROM specialite_formation",
        "Lignes insertion (InserSup)": "SELECT COUNT(*) FROM insertion",
        "Couverture metier par formation (%)": "SELECT ROUND(100.0 * COUNT(DISTINCT cod_aff_form) / NULLIF((SELECT COUNT(*) FROM formation), 0), 1) FROM formation_metier",
    }
    resultat = []
    for libelle, requete in requetes.items():
        try:
            valeur = connexion.execute(requete).fetchone()[0]
        except sqlite3.Error as exc:  # noqa: BLE001
            valeur = f"erreur: {exc}"
        resultat.append((libelle, str(valeur)))
    return resultat


# Rempli par le pipeline avant l'ecriture : metier Onisep -> code ROME.
METIERS_VERS_ROME: dict[str, str] = {}


def ecrire_fap(connexion: sqlite3.Connection, lignes: list[dict]) -> int:
    """Nomenclature FAP 2021 : rechargée en bloc."""
    if not lignes:
        return 0
    connexion.execute("DELETE FROM fap")
    nombre = _inserer(
        connexion,
        "fap",
        ["code_fap341", "libelle_fap341", "code_fap228", "libelle_fap228", "code_fap86", "libelle_fap86", "code_fap22", "libelle_fap22"],
        lignes,
    )
    connexion.commit()
    return nombre


def ecrire_fap_metier(connexion: sqlite3.Connection, liens: list[dict]) -> int:
    """Liens ROME -> FAP 228 (proposés par similarité de libellés) : recalculés à chaque fois."""
    connexion.execute("DELETE FROM fap_metier")
    nombre = _inserer(connexion, "fap_metier", ["code_rome", "code_fap228", "score", "a_verifier", "methode", "qualification"], liens) if liens else 0
    connexion.commit()
    return nombre


FACTEURS_TENSION = [
    "intensite_embauche", "manque_main_oeuvre", "non_durabilite", "lien_formation_emploi",
    "conditions_contraignantes", "inadequation_geographique", "non_attractivite_salariale",
]


def ecrire_tensions(connexion: sqlite3.Connection, resume: dict) -> dict[str, int]:
    """Tensions (classeur national Dares) : rechargees en bloc, jamais cumulees."""
    for table in ("tension_national", "tension_domaine", "tension_fap"):
        connexion.execute(f"DELETE FROM {table}")
    compteurs = {
        "national": _inserer(connexion, "tension_national", ["annee", "tension", *FACTEURS_TENSION], resume["national"]) if resume["national"] else 0,
        "domaines": _inserer(connexion, "tension_domaine", ["code_fap22", "annee", "tension"], resume["domaines"]) if resume["domaines"] else 0,
        "familles": _inserer(
            connexion,
            "tension_fap",
            ["code_fap228", "annee", "rang_tension", "tension", *FACTEURS_TENSION, "effectif", "lien_formation_emploi_discret",
             "diplome_frequent", "specialite_frequente", "part_diplome_pct", "salaire_median"],
            resume["familles"],
        ) if resume["familles"] else 0,
    }
    connexion.commit()
    return compteurs
