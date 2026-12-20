"""Nomenclature des familles professionnelles 2021 (Dares).

Fichier : dares_nomenclature_fap2021.csv (data.gouv.fr, 341 lignes, séparateur « ; », UTF-8 avec BOM).
Quatre niveaux emboîtés : 22, 86, 228 et 341 familles. Les tensions Dares / France Travail
sont publiées au niveau 228. Le fichier ne contient aucun code ROME.

Le téléchargement automatique peut être bloqué (réseau d'entreprise, captcha) : la commande
accepte aussi un fichier déjà téléchargé (--fichier).
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from ..config import Settings
from ..http import HttpClient

log = logging.getLogger(__name__)

URL = "https://www.data.gouv.fr/fr/datasets/r/f1be98eb-0414-4648-a683-7dbed3ebaca7"

ENTETES = {
    "Code FAP 22": "code_fap22",
    "Intitulé FAP 22": "libelle_fap22",
    "Code FAP 86": "code_fap86",
    "Intitulé FAP 86": "libelle_fap86",
    "Code FAP 228": "code_fap228",
    "Intitulé FAP 228": "libelle_fap228",
    "Code FAP 341": "code_fap341",
    "Intitulé FAP 341": "libelle_fap341",
}


def lire_csv(chemin: Path) -> list[dict]:
    with open(chemin, encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier, delimiter=";")
        manquantes = set(ENTETES) - set(lecteur.fieldnames or [])
        if manquantes:
            raise ValueError(f"Colonnes FAP absentes : {sorted(manquantes)}")
        lignes = []
        for brut in lecteur:
            ligne = {cible: (brut.get(source) or "").strip() for source, cible in ENTETES.items()}
            if ligne["code_fap341"] and ligne["code_fap228"]:
                lignes.append(ligne)
    codes = [ligne["code_fap341"] for ligne in lignes]
    if len(codes) != len(set(codes)):
        raise ValueError("Codes FAP 341 en double dans le fichier")
    return lignes


def lire(settings: Settings, client: HttpClient, fichier: Path | None = None) -> list[dict]:
    if fichier is None:
        fichier = client.download(URL, settings.raw_dir / "dares_nomenclature_fap2021.csv")
    lignes = lire_csv(Path(fichier))
    log.info("FAP 2021 : %s familles (niveau 341), %s au niveau 228", len(lignes), len({l["code_fap228"] for l in lignes}))
    return lignes
