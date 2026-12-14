"""RNCP : export officiel France competences, publie chaque nuit sur data.gouv.fr.

Le fichier fait ~70 Mo compresses pour ~485 Mo de XML : on le lit en flux avec
iterparse pour ne jamais charger l'arbre entier en memoire.

Le point cle de cette source : chaque fiche porte ses codes ROME dans
<CODES_ROME><ROME><CODE>H1302</CODE>... c'est ce qui relie une certification a un metier.
"""

from __future__ import annotations

import logging
import re
import zipfile
from pathlib import Path

from lxml import etree

from ..config import Settings
from ..http import HttpClient

log = logging.getLogger(__name__)

DATASET = "https://www.data.gouv.fr/api/1/datasets/repertoire-national-des-certifications-professionnelles-et-repertoire-specifique/"
MOTIF_VERSION = re.compile(r"export-fiches-rncp-v(\d+)-(\d+)-(\d{4})-\d{2}-\d{2}\.zip$")


def choisir_ressource(ressources: list[dict]) -> dict:
    """Prend la version majeure la plus haute, puis la date la plus recente."""
    candidats = []
    for ressource in ressources:
        titre = ressource.get("title") or ""
        match = MOTIF_VERSION.search(titre)
        if match:
            candidats.append(((int(match.group(1)), int(match.group(2)), int(match.group(3))), ressource))
    if not candidats:
        raise RuntimeError("Aucun export RNCP reconnu dans le jeu de donnees")
    candidats.sort(key=lambda item: item[0], reverse=True)
    return candidats[0][1]


def telecharger(settings: Settings, client: HttpClient) -> Path:
    settings.ensure_dirs()
    dataset = client.get_json(DATASET)
    ressource = choisir_ressource(dataset.get("resources", []))
    nom = ressource["title"]
    destination = settings.raw_dir / nom
    log.info("RNCP retenu : %s", nom)
    client.download(ressource["url"], destination)
    (settings.raw_dir / "rncp_version.txt").write_text(nom, encoding="utf-8")
    return destination


def _texte(element, chemin: str) -> str | None:
    if element is None:
        return None
    trouve = element.find(chemin)
    if trouve is None or trouve.text is None:
        return None
    valeur = trouve.text.strip()
    return valeur or None


def _nettoyer_balise(element) -> None:
    element.clear()
    while element.getprevious() is not None:
        del element.getparent()[0]


def lire(archive: Path) -> tuple[list[dict], dict[str, list[str]]]:
    """Renvoie (certifications, codes_rome par numero de fiche)."""
    certifications: list[dict] = []
    codes_rome: dict[str, list[str]] = {}
    with zipfile.ZipFile(archive) as zf:
        noms = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not noms:
            raise RuntimeError("Archive RNCP sans fichier XML")
        with zf.open(noms[0]) as flux:
            context = etree.iterparse(flux, events=("end",), tag="FICHE", recover=True)
            for _, fiche in context:
                numero = _texte(fiche, "NUMERO_FICHE")
                if not numero:
                    _nettoyer_balise(fiche)
                    continue
                abroge = fiche.find("ABREGE")
                nomen = fiche.find("NOMENCLATURE_EUROPE")
                nsf = fiche.find("CODES_NSF/NSF")
                certificateurs = [
                    (c.text or "").strip()
                    for c in fiche.findall("CERTIFICATEURS/CERTIFICATEUR/NOM_CERTIFICATEUR")
                    if (c.text or "").strip()
                ]
                certifications.append(
                    {
                        "numero_fiche": numero,
                        "id_fiche": _texte(fiche, "ID_FICHE"),
                        "intitule": (_texte(fiche, "INTITULE") or "").strip(),
                        "abrege": _texte(abroge, "LIBELLE") if abroge is not None else None,
                        "niveau_europeen": _texte(nomen, "NIVEAU") if nomen is not None else None,
                        "niveau_libelle": _texte(nomen, "LIBELLE") if nomen is not None else None,
                        "etat": _texte(fiche, "ETAT_FICHE"),
                        "certificateur": " ; ".join(certificateurs) or None,
                        "nsf_code": _texte(nsf, "CODE") if nsf is not None else None,
                        "nsf_libelle": _texte(nsf, "LIBELLE") if nsf is not None else None,
                        "date_decision": _texte(fiche, "DATE_DECISION"),
                        "date_fin": _texte(fiche, "DATE_FIN_ENREGISTREMENT"),
                        "url_fiche": f"https://www.francecompetences.fr/recherche/rncp/{numero}/",
                    }
                )
                codes = [
                    (c.text or "").strip().upper()
                    for c in fiche.findall("CODES_ROME/ROME/CODE")
                    if (c.text or "").strip()
                ]
                if codes:
                    codes_rome[numero] = sorted(set(codes))
                _nettoyer_balise(fiche)
    log.info("RNCP : %s fiches, %s avec au moins un code ROME", len(certifications), len(codes_rome))
    return certifications, codes_rome
