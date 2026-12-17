"""Requêtes de lecture pour l'application lycéen.

Fonctions pures sur une connexion SQLite : testables sans Streamlit, réutilisables ailleurs
(notebook, API). Chaque fonction renvoie une liste de dictionnaires.
"""

from __future__ import annotations

import sqlite3

from .normalize import sans_accents


def _lignes(connexion: sqlite3.Connection, requete: str, parametres: tuple = ()) -> list[dict]:
    curseur = connexion.execute(requete, parametres)
    colonnes = [description[0] for description in curseur.description]
    return [dict(zip(colonnes, ligne)) for ligne in curseur.fetchall()]


def _table_remplie(connexion: sqlite3.Connection, table: str) -> bool:
    try:
        return connexion.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() is not None
    except sqlite3.Error:
        return False


def _cle(texte: str) -> str:
    return sans_accents(texte or "").lower().strip()


def etat_base(connexion: sqlite3.Connection) -> dict[str, bool]:
    """Ce que la base sait faire : l'appli n'affiche que les écrans qui ont des données."""
    return {
        "specialites": _table_remplie(connexion, "specialite_formation"),
        "formations": _table_remplie(connexion, "formation"),
        "metiers": _table_remplie(connexion, "formation_metier"),
        "insertion": _table_remplie(connexion, "insertion"),
    }


# ------------------------------------------------------------------ Spécialités
def specialites_disponibles(connexion: sqlite3.Connection) -> list[str]:
    lignes = connexion.execute(
        "SELECT specialite_1 FROM specialite_formation UNION SELECT specialite_2 FROM specialite_formation"
    ).fetchall()
    return sorted({ligne[0] for ligne in lignes}, key=_cle)


def annees_specialites(connexion: sqlite3.Connection) -> list[int]:
    return [ligne[0] for ligne in connexion.execute("SELECT DISTINCT annee FROM specialite_formation ORDER BY annee DESC")]


def formations_pour_doublette(connexion: sqlite3.Connection, specialite_a: str, specialite_b: str, annee: int) -> list[dict]:
    """Types de formation demandés par les élèves qui ont cette doublette, du plus au moins demandé."""
    premier, second = sorted([specialite_a, specialite_b])
    return _lignes(
        connexion,
        """
        SELECT type_formation, voeux, propositions, acceptations, candidats_doublette,
               part_doublette_pct, taux_proposition_pct, taux_proposition_tous_pct, effectif_faible
        FROM v_specialite_formation
        WHERE annee = ? AND specialite_1 = ? AND specialite_2 = ? AND voeux > 0
        ORDER BY voeux DESC
        """,
        (annee, premier, second),
    )


def doublettes_pour_formation(connexion: sqlite3.Connection, type_formation: str, annee: int, minimum_voeux: int = 30) -> list[dict]:
    """Sens inverse : pour viser ce type de formation, quelles doublettes y réussissent le mieux."""
    return _lignes(
        connexion,
        """
        SELECT specialite_1, specialite_2, voeux, propositions, taux_proposition_pct, taux_proposition_tous_pct
        FROM v_specialite_formation
        WHERE annee = ? AND type_formation = ? AND voeux >= ?
        ORDER BY taux_proposition_pct DESC, voeux DESC
        """,
        (annee, type_formation, minimum_voeux),
    )


def types_de_formation(connexion: sqlite3.Connection) -> list[str]:
    lignes = connexion.execute(
        "SELECT DISTINCT type_formation FROM specialite_formation WHERE type_formation <> 'Ensemble des bacheliers'"
    ).fetchall()
    return sorted((ligne[0] for ligne in lignes), key=_cle)


# ------------------------------------------------------------------ Formations Parcoursup
def departements(connexion: sqlite3.Connection) -> list[str]:
    lignes = connexion.execute(
        "SELECT DISTINCT departement_lib FROM formation WHERE departement_lib IS NOT NULL AND departement_lib <> ''"
    ).fetchall()
    return sorted((ligne[0] for ligne in lignes), key=_cle)


def rechercher_formations(
    connexion: sqlite3.Connection,
    mot: str = "",
    *,
    departement: str | None = None,
    limite: int = 200,
) -> list[dict]:
    """Recherche par mot (libellé, établissement ou ville), insensible aux accents et à la casse."""
    lignes = _lignes(
        connexion,
        """
        SELECT cod_aff_form, session, libelle, etablissement, commune, departement_lib AS departement,
               nb_places, taux_acces, tension, pct_boursiers, lien_parcoursup
        FROM formation
        WHERE (? IS NULL OR departement_lib = ?)
        ORDER BY libelle
        """,
        (departement, departement),
    )
    cle = _cle(mot)
    if cle:
        mots = cle.split()
        lignes = [
            ligne
            for ligne in lignes
            if all(m in _cle(f"{ligne['libelle']} {ligne['etablissement'] or ''} {ligne['commune'] or ''}") for m in mots)
        ]
    return lignes[:limite]


# ------------------------------------------------------------------ Métiers
def metiers_de_formation(connexion: sqlite3.Connection, cod_aff_form: str) -> list[dict]:
    return _lignes(
        connexion,
        """
        SELECT DISTINCT code_rome, metier
        FROM v_formation_metier
        WHERE cod_aff_form = ?
        ORDER BY metier
        """,
        (cod_aff_form,),
    )


def formations_vers_metier(connexion: sqlite3.Connection, mot_metier: str, *, departement: str | None = None, limite: int = 200) -> list[dict]:
    """Sens inverse : je vise un métier, quelles formations Parcoursup y mènent."""
    lignes = _lignes(
        connexion,
        """
        SELECT v.metier, v.code_rome, v.cod_aff_form, v.libelle, v.etablissement, v.commune,
               v.departement, v.taux_acces, f.nb_places, f.lien_parcoursup
        FROM v_formation_metier v
        JOIN formation f ON f.cod_aff_form = v.cod_aff_form
        WHERE (? IS NULL OR v.departement = ?)
        ORDER BY v.metier, v.libelle
        """,
        (departement, departement),
    )
    cle = _cle(mot_metier)
    if cle:
        lignes = [ligne for ligne in lignes if cle in _cle(ligne["metier"])]
    return lignes[:limite]


# ------------------------------------------------------------------ Mon dossier
def formations_pour_profil(
    connexion: sqlite3.Connection,
    rang_mention: int,
    mot: str = "",
    *,
    departements: list[str] | None = None,
    limite: int = 300,
) -> list[dict]:
    """Formations qui correspondent à la recherche, avec la part d'admis au profil comparable.

    Triées de la plus accessible à la moins accessible pour ce profil. Les formations sans
    information sur la mention des admis sont gardées en fin de liste, sans pastille.
    """
    from .libelles import part_admis_comparables

    marques = ",".join("?" for _ in departements or [])
    filtre_dep = f"AND departement_lib IN ({marques})" if departements else ""
    lignes = _lignes(
        connexion,
        f"""
        SELECT cod_aff_form, libelle, etablissement, commune, departement_lib AS departement,
               latitude, longitude, nb_places, taux_acces, lien_parcoursup,
               pct_sansmention, pct_ab, pct_b, pct_tb, pct_tbf, pct_bg
        FROM formation
        WHERE 1 = 1 {filtre_dep}
        """,
        tuple(departements or []),
    )
    cle = _cle(mot)
    if cle:
        mots = cle.split()
        lignes = [l for l in lignes if all(m in _cle(f"{l['libelle']} {l['etablissement'] or ''} {l['commune'] or ''}") for m in mots)]
    for ligne in lignes:
        ligne["part_admis_comparables"] = part_admis_comparables(ligne, rang_mention)
    lignes.sort(key=lambda l: (l["part_admis_comparables"] is None, -(l["part_admis_comparables"] or 0), -(l["taux_acces"] or 0)))
    return lignes[:limite]
