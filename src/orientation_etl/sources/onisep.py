"""ONISEP : trois fichiers, tous en telechargement libre.

  - Ideo-Formations initiales en France (csv) : type de formation, libelle, code RNCP,
    code scolarite, identifiant Onisep. C'est la piece qui relie Parcoursup au RNCP.
  - Ideo-Metiers Onisep (csv) : libelle du metier, code ROME, identifiant MET.
  - Ideo-Fiches formations (zip, un XML) : pour chaque formation, les metiers associes
    (<metiers_formation><metier><id>MET.295</id></metier></metiers_formation>) et,
    dans <url>, le code RNCP quand la formation y mene.

Les URL sont resolues via l'API data.gouv.fr plutot que codees en dur : elles changent
a chaque publication. Aucune cle n'est necessaire.
"""

from __future__ import annotations

import csv
import logging
import re
import zipfile
from pathlib import Path

from lxml import etree

from ..config import Settings
from ..http import HttpClient
from ..normalize import sans_accents

log = logging.getLogger(__name__)

ORG_DATASETS = "https://www.data.gouv.fr/api/1/organizations/office-national-d-information-sur-les-enseignements-et-les-professions/datasets/?page_size=100"

TITRES = {
    "formations": "ideo-formations initiales en france",
    "metiers": "ideo-metiers onisep",
    "fiches": "ideo-fiches formations",
}

MOTIF_MET = re.compile(r"MET\.\d+", re.IGNORECASE)
MOTIF_FOR = re.compile(r"FOR\.\d+", re.IGNORECASE)
MOTIF_RNCP = re.compile(r"RNCP\d{3,6}", re.IGNORECASE)


def _accent_moitie(value: str) -> str:
    return sans_accents(value or "").lower().strip()


def _url_ressource(dataset: dict, format_voulu: str) -> str | None:
    for ressource in dataset.get("resources", []):
        if (ressource.get("format") or "").lower() == format_voulu and ressource.get("url"):
            return ressource["url"]
    return None


def _jeu(datasets: list[dict], titre: str) -> dict | None:
    for dataset in datasets:
        if _accent_moitie(dataset.get("title")) == titre:
            return dataset
    for dataset in datasets:
        if titre in _accent_moitie(dataset.get("title")):
            return dataset
    return None


def telecharger(settings: Settings, client: HttpClient) -> dict[str, Path]:
    settings.ensure_dirs()
    catalogues = client.get_json(ORG_DATASETS)
    datasets = catalogues.get("data", catalogues if isinstance(catalogues, list) else [])

    chemins: dict[str, Path] = {}
    for cle, titre in TITRES.items():
        dataset = _jeu(datasets, titre)
        if dataset is None:
            log.warning("Jeu ONISEP introuvable : %s", titre)
            continue
        format_voulu = "zip" if cle == "fiches" else "csv"
        url = _url_ressource(dataset, format_voulu)
        if not url:
            log.warning("Ressource %s absente pour %s", format_voulu, titre)
            continue
        nom = {"formations": "onisep_formations.csv", "metiers": "onisep_metiers.csv", "fiches": "onisep_fiches_formations.zip"}[cle]
        chemins[cle] = client.download(url, settings.raw_dir / nom)
    return chemins


def _valeur(brut: dict, *noms: str) -> str:
    """Recherche une colonne sans se soucier des accents ni de la casse."""
    for nom in noms:
        cible = _accent_moitie(nom)
        for cle, valeur in brut.items():
            if cle and _accent_moitie(cle) == cible:
                return (valeur or "").strip()
    return ""


def _code_rncp(valeur: str) -> str | None:
    """'0', 'non inscrit au RNCP' et vides signifient : pas de certification RNCP."""
    if not valeur:
        return None
    match = MOTIF_RNCP.search(valeur)
    if match:
        return match.group(0).upper()
    if valeur.isdigit() and valeur != "0":
        return f"RNCP{int(valeur):05d}"
    return None


def lire_formations(path: Path) -> list[dict]:
    """Une ligne par formation Onisep, avec son code RNCP quand il est renseigne."""
    if not path or not path.exists():
        return []
    sorties = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for brut in csv.DictReader(handle, delimiter=";"):
            libelle = _valeur(brut, "libelle formation principal", "libelle formation principale", "libelle formation")
            if not libelle:
                continue
            url = _valeur(brut, "url et id onisep", "identifiant onisep", "url")
            match = MOTIF_FOR.search(url)
            code = _code_rncp(_valeur(brut, "code rncp", "code certification"))
            sorties.append(
                {
                    "id_formation": match.group(0).upper() if match else libelle[:80],
                    "libelle": libelle,
                    "type_formation": _valeur(brut, "libelle type formation", "sigle type formation"),
                    "niveau": _valeur(brut, "libelle niveau de certification", "niveau de certification", "niveau de sortie indicatif"),
                    "code_certif": code,
                    "numero_fiche": code,
                    "url_fiche": url,
                    "code_scolarite": _valeur(brut, "code scolarite"),
                }
            )
    log.info("Onisep formations (csv) : %s lignes, %s avec un code RNCP", len(sorties), sum(1 for l in sorties if l["code_certif"]))
    return sorties


def lire_metiers(path: Path) -> list[dict]:
    if not path or not path.exists():
        return []
    sorties = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for brut in csv.DictReader(handle, delimiter=";"):
            libelle = _valeur(brut, "libelle metier", "intitule")
            if not libelle:
                continue
            lien = _valeur(brut, "lien site onisep.fr", "url")
            match = MOTIF_MET.search(lien)
            code_rome = _valeur(brut, "code rome").upper()
            sorties.append(
                {
                    "id_metier": match.group(0).upper() if match else libelle[:80].upper(),
                    "libelle": libelle,
                    "code_rome": code_rome or None,
                    "synoymes": _valeur(brut, "synonymes") or None,
                }
            )
    log.info("Onisep metiers : %s lignes, %s avec un code ROME", len(sorties), sum(1 for l in sorties if l["code_rome"]))
    return sorties


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def lire_fiches(path: Path) -> list[dict]:
    """Une entree par fiche formation : libelle, code RNCP lu dans l'URL, metiers associes."""
    if not path or not path.exists():
        return []
    sorties: list[dict] = []
    with zipfile.ZipFile(path) as zf:
        for nom in [n for n in zf.namelist() if n.lower().endswith(".xml")]:
            with zf.open(nom) as flux:
                for _, formation in etree.iterparse(flux, events=("end",), tag="formation", recover=True):
                    valeurs: dict[str, str] = {}
                    for noeud in formation.iter():
                        balise = _local(noeud.tag)
                        if balise in {"identifiant", "libelle_complet", "url", "niveau_certification", "code_scolarite"}:
                            texte = (noeud.text or "").strip()
                            if texte and balise not in valeurs:
                                valeurs[balise] = texte
                    identifiant = valeurs.get("identifiant", "")
                    if identifiant:
                        metiers = []
                        for noeud in formation.iter():
                            if _local(noeud.tag) == "metier":
                                for sous in noeud.iter():
                                    if _local(sous.tag) == "id" and (sous.text or "").strip():
                                        metiers.append(sous.text.strip().upper())
                                        break
                        url = valeurs.get("url", "")
                        match = MOTIF_RNCP.search(url)
                        if not match:
                            match = MOTIF_RNCP.search(url.replace("/rncp/", "RNCP"))
                        sorties.append(
                            {
                                "id_formation": identifiant.upper(),
                                "libelle": valeurs.get("libelle_complet"),
                                "type_formation": _type_depuis_fiche(formation),
                                "niveau": valeurs.get("niveau_certification"),
                                "code_certif": match.group(0).upper() if match else None,
                                "url_fiche": url or None,
                                "code_scolarite": valeurs.get("code_scolarite"),
                                "metiers": sorted(set(metiers)),
                            }
                        )
                    formation.clear()
                    while formation.getprevious() is not None:
                        del formation.getparent()[0]
    log.info("Onisep fiches : %s formations, %s avec metiers", len(sorties), sum(1 for f in sorties if f["metiers"]))
    return sorties


def _type_depuis_fiche(formation) -> str | None:
    for noeud in formation.iter():
        if _local(noeud.tag) == "type_formation_libelle" and (noeud.text or "").strip():
            return noeud.text.strip()
    return None
