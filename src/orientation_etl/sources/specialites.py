"""Spécialités du bac général x type de formation (Parcoursup, MESR).

Jeu de données : « Parcoursup : propositions d'admission dans l'enseignement supérieur des
élèves de terminale diplômés du baccalauréat général selon leurs enseignements de spécialité ».
Identifiant Opendatasoft : fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-2.
Licence Ouverte 2.0.

Une ligne = une année de bac x une doublette (les 2 spécialités de terminale) x un type de
formation (« Licence Informatique », « BUT Service »...). Niveau national uniquement : le jeu
ne descend pas à la formation ou à l'établissement, et le code ne prétend pas le faire.

La ligne « Ensemble des bacheliers » donne, pour chaque doublette, le total des candidats :
elle sert de dénominateur pour dire « parmi les élèves qui ont mes spécialités, combien ont
demandé ce type de formation ».
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from ..config import Settings
from ..http import HttpClient
from .parcoursup import ODS

log = logging.getLogger(__name__)

DATASET = "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-2"
ENSEMBLE = "Ensemble des bacheliers"

# L'ancien jeu (archivé en 2023) écrivait la doublette « Arts&Arts » ; le nouveau renvoie une liste.
SEPARATEURS = ("&", ";", "|")


def telecharger(settings: Settings, client: HttpClient) -> Path:
    settings.ensure_dirs()
    destination = settings.raw_dir / "specialites_bac.json"
    return client.download(f"{ODS}/{DATASET}/exports/json", destination)


def _doublette(valeur) -> tuple[str, str] | None:
    """Ramène la doublette à un couple trié, pour que (Maths, PC) == (PC, Maths)."""
    if isinstance(valeur, (list, tuple)):
        morceaux = [str(v).strip() for v in valeur if str(v).strip()]
    elif isinstance(valeur, str):
        morceaux = [valeur]
        for separateur in SEPARATEURS:
            if separateur in valeur:
                morceaux = [m.strip() for m in valeur.split(separateur) if m.strip()]
                break
    else:
        return None
    if len(morceaux) == 1:
        morceaux = morceaux * 2
    if len(morceaux) != 2:
        return None
    premier, second = sorted(morceaux)
    return premier, second


def _entier(valeur) -> int | None:
    try:
        if valeur in (None, ""):
            return None
        return int(round(float(valeur)))
    except (TypeError, ValueError):
        return None


def lire_enregistrements(enregistrements: list[dict]) -> list[dict]:
    """Normalise les lignes brutes. Les lignes illisibles sont ignorées et comptées dans le journal."""
    lignes: dict[tuple, dict] = {}
    ignorees = 0
    for brut in enregistrements:
        doublette = _doublette(brut.get("doublette"))
        annee = _entier(brut.get("annee_du_bac"))
        type_formation = (brut.get("formation") or "").strip()
        if not doublette or not annee or not type_formation:
            ignorees += 1
            continue
        cle = (annee, doublette[0], doublette[1], type_formation)
        ligne = lignes.setdefault(
            cle,
            {
                "annee": annee,
                "specialite_1": doublette[0],
                "specialite_2": doublette[1],
                "type_formation": type_formation,
                "voeux": 0,
                "propositions": 0,
                "acceptations": 0,
            },
        )
        # Si la même doublette apparaît deux fois dans un ordre différent, on additionne.
        for source, cible in (("voeux", "voeux"), ("propositions_d_admissions", "propositions"), ("acceptations", "acceptations")):
            ligne[cible] += _entier(brut.get(source)) or 0
    if ignorees:
        log.warning("Spécialités : %s lignes ignorées (doublette, année ou formation manquante)", ignorees)
    return list(lignes.values())


def lire(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        donnees = json.load(handle)
    if isinstance(donnees, dict):  # export « records » au lieu de la liste simple
        donnees = donnees.get("results") or donnees.get("records") or []
    lignes = lire_enregistrements(donnees)
    log.info("Spécialités : %s lignes (%s années)", len(lignes), len({l["annee"] for l in lignes}))
    return lignes
