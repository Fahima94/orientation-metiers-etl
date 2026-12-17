"""InserSup : ce que deviennent vraiment les diplômés du supérieur (MESR-SIES).

Jeu de données : fr-esr-insersup, Licence Ouverte 2.0, mis à jour deux fois par an.
Taux d'emploi salarié en France, emploi stable, salaire net médian, part de cadres et premier
secteur d'embauche, 12 et 18 mois après le diplôme.

On télécharge seulement le niveau national (tout établissement confondu), pour l'ensemble des
diplômés (tous genres, nationalités et régimes d'inscription) : quelques milliers de lignes au
lieu de 1,2 million. Toutes les promos sont gardées, parce que les salaires des promos les plus
récentes ne sont pas encore publiés (« nd ») : l'application prend, indicateur par indicateur,
la promo la plus récente qui a une valeur.

Champ : licence générale, licence pro, BUT, master, diplôme d'ingénieur, diplômes visés.
Pas de BTS (InserJeunes), pas de santé (médecine, pharmacie), pas de CPGE (pas un diplôme).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from ..config import Settings
from ..http import HttpClient
from .parcoursup import ODS

log = logging.getLogger(__name__)

DATASET = "fr-esr-insersup"

FILTRE_NATIONAL = (
    'genre="ensemble" and nationalite="ensemble" and regime_inscription="ensemble" '
    'and obtention_diplome="diplômé" and etablissement="all"'
)

# Colonne source -> (colonne cible, type)
CHAMPS = {
    "promo": ("promo", int),
    "type_diplome_long": ("type_diplome", str),
    "diplome": ("code_diplome", str),
    "libelle_diplome": ("libelle_diplome", str),
    "nb_sortants_12": ("nb_sortants_12", int),
    "tx_sortants_en_emploi_sal_fr_12": ("tx_emploi_sal_12", float),
    "salaire_q2_12": ("salaire_median_12", int),
    "nb_sortants_18": ("nb_sortants_18", int),
    "tx_sortants_en_emploi_sal_fr_18": ("tx_emploi_sal_18", float),
    "tx_sortants_en_emploi_stable_18": ("tx_emploi_stable_18", float),
    "salaire_q1_18": ("salaire_q1_18", int),
    "salaire_q2_18": ("salaire_median_18", int),
    "salaire_q3_18": ("salaire_q3_18", int),
    "part_cadres_18": ("part_cadres_18", float),
    "naf_top1_18": ("secteur_1_18", str),
    "part_top1_18": ("part_secteur_1_18", float),
    "naf_top2_18": ("secteur_2_18", str),
    "part_top2_18": ("part_secteur_2_18", float),
    "naf_top3_18": ("secteur_3_18", str),
    "part_top3_18": ("part_secteur_3_18", float),
}

# Valeurs qui veulent dire « pas de donnée » dans ce jeu.
ABSENTS = {"", "nd", "ns", "na", "fe", "nc", "none", "null"}


def telecharger(settings: Settings, client: HttpClient) -> Path:
    settings.ensure_dirs()
    destination = settings.raw_dir / "insersup_national.json"
    return client.download(
        f"{ODS}/{DATASET}/exports/json",
        destination,
        params={"where": FILTRE_NATIONAL, "select": ",".join(CHAMPS)},
    )


def _valeur(brut, type_cible):
    if isinstance(brut, list):  # « promo » arrive parfois en liste : ["2023"]
        brut = brut[0] if brut else None
    if brut is None:
        return None
    texte = str(brut).strip()
    if texte.lower() in ABSENTS:
        return None
    if type_cible is str:
        return texte
    try:
        nombre = float(texte.replace(",", "."))
    except ValueError:
        return None
    return int(round(nombre)) if type_cible is int else round(nombre, 2)


def lire_enregistrements(enregistrements: list[dict]) -> list[dict]:
    lignes: dict[tuple, dict] = {}
    for brut in enregistrements:
        ligne = {cible: _valeur(brut.get(source), type_cible) for source, (cible, type_cible) in CHAMPS.items()}
        if not ligne["promo"] or not ligne["type_diplome"] or not ligne["libelle_diplome"]:
            continue
        ligne["code_diplome"] = ligne["code_diplome"] or "all"
        lignes[(ligne["promo"], ligne["type_diplome"], ligne["code_diplome"])] = ligne
    return list(lignes.values())


def lire(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        donnees = json.load(handle)
    if isinstance(donnees, dict):
        donnees = donnees.get("results") or donnees.get("records") or []
    lignes = lire_enregistrements(donnees)
    log.info("InserSup : %s lignes nationales, promos %s", len(lignes), sorted({l["promo"] for l in lignes}))
    return lignes
