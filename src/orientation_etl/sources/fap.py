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


def lire_table_passage(chemin: Path) -> list[dict]:
    """Table Dares « ROME (V3) x qualification -> FAP 341 » (xlsx, feuille ROME_Qualif_to_FAP341).

    Une ligne = un code ROME relie a une famille ; la colonne qualification (ex. Q_246) restreint
    la famille a certaines qualifications, vide = toutes. Retourne des lignes
    {code_rome, qualification, code_fap341}.
    """
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("openpyxl est requis pour lire la table de passage : pip install openpyxl") from exc

    classeur = load_workbook(chemin, read_only=True, data_only=True)
    try:
        feuille = classeur["ROME_Qualif_to_FAP341"]
    except KeyError as exc:
        raise ValueError("Feuille ROME_Qualif_to_FAP341 introuvable dans la table de passage") from exc
    lignes = []
    for index, brut in enumerate(feuille.iter_rows(values_only=True)):
        if index == 0:
            if [str(c).strip() if c else "" for c in brut[:5]][0] != "Rome" or brut[3] != "FAP_2021":
                raise ValueError(f"En-tetes inattendus dans la table de passage : {brut[:5]}")
            continue
        if not brut or not brut[0] or not brut[3]:
            continue
        lignes.append(
            {
                "code_rome": str(brut[0]).strip(),
                "qualification": (str(brut[1]).strip() if brut[1] else ""),
                "code_fap341": str(brut[3]).strip(),
            }
        )
    log.info("Table de passage : %s lignes, %s codes ROME", len(lignes), len({l["code_rome"] for l in lignes}))
    return lignes
