"""Orchestration : extract -> transform -> load, en une seule passe memoire."""

from __future__ import annotations

import logging
import zipfile
from dataclasses import dataclass, field

from lxml import etree

from . import load
from .config import Settings
from .http import HttpClient
from .match import joindre
from .sources import insersup, onisep, parcoursup, rncp, rome, specialites

log = logging.getLogger(__name__)


@dataclass
class Resultat:
    session: int
    formations: int = 0
    certifications: int = 0
    metiers: int = 0
    jointures: int = 0
    revue: int = 0
    specialites: int = 0
    insertion: int = 0
    compteurs: dict[str, int] = field(default_factory=dict)


def executer(settings: Settings, client: HttpClient, *, avec_rome_api: bool = False) -> Resultat:
    settings.ensure_dirs()

    log.info("1/5 Parcoursup (session %s)", settings.psup_session)
    chemins_psup = parcoursup.telecharger(settings, client)
    formations = parcoursup.lire_voeux(chemins_psup["voeux"], settings.psup_session)
    carto = parcoursup.lire_carto(chemins_psup["carto"], settings.psup_session)
    for formation in formations:
        complement = carto.get(formation["cod_aff_form"], {})
        formation.update({cle: valeur for cle, valeur in complement.items() if valeur and not formation.get(cle)})

    log.info("2/5 RNCP")
    archive = rncp.telecharger(settings, client)
    certifications, codes_rome = rncp.lire(archive)
    fichier_version = settings.raw_dir / "rncp_version.txt"
    version = fichier_version.read_text(encoding="utf-8").strip() if fichier_version.exists() else None

    log.info("3/5 ONISEP")
    chemins_onisep = onisep.telecharger(settings, client)
    onisep_formations = onisep.lire_formations(chemins_onisep.get("formations"))
    onisep_metiers = onisep.lire_metiers(chemins_onisep.get("metiers"))
    fiches = onisep.lire_fiches(chemins_onisep.get("fiches"))

    # Les fiches apportent les metiers par formation, et parfois des formations absentes du csv.
    metiers_par_formation: dict[str, list[str]] = {}
    connues = {ligne["id_formation"] for ligne in onisep_formations if ligne.get("id_formation")}
    for fiche in fiches:
        metiers_par_formation[fiche["id_formation"]] = fiche.get("metiers", [])
        if fiche["id_formation"] not in connues and fiche.get("libelle"):
            onisep_formations.append(
                {
                    "id_formation": fiche["id_formation"],
                    "libelle": fiche["libelle"],
                    "type_formation": fiche.get("type_formation"),
                    "niveau": fiche.get("niveau"),
                    "code_certif": fiche.get("code_certif"),
                    "numero_fiche": fiche.get("code_certif"),
                    "url_fiche": fiche.get("url_fiche"),
                    "code_scolarite": fiche.get("code_scolarite"),
                }
            )

    log.info("4/5 ROME")
    libelles_rome = _libelles_rome_depuis_rncp(archive)
    metiers: list[dict] = []
    if avec_rome_api and settings.ft_client_id and settings.ft_client_secret:
        try:
            metiers = rome.depuis_api(settings, client)
        except Exception as exc:  # noqa: BLE001 - l'API est un bonus, jamais un bloquant
            log.warning("API ROME indisponible (%s), repli sur les referentiels", exc)
    if not metiers:
        metiers = rome.depuis_referentiels(codes_rome, libelles_rome, onisep_metiers)

    log.info("5/5 Rapprochement et ecriture")
    jointures, revue = joindre(formations, onisep_formations, certifications, settings)

    load.METIERS_VERS_ROME.clear()
    load.METIERS_VERS_ROME.update({m["id_metier"]: m["code_rome"] for m in onisep_metiers if m.get("code_rome")})

    connexion = load.connecter(settings.db_path)
    try:
        compteurs = load.ecrire(
            connexion,
            formations=formations,
            certifications=certifications,
            codes_rome=codes_rome,
            metiers=metiers,
            onisep_formations=onisep_formations,
            onisep_metiers=onisep_metiers,
            onisep_metiers_par_formation=metiers_par_formation,
            jointures=jointures,
            revue=revue,
            version_rncp=version,
        )
        exportees = load.exporter_revue(connexion, settings.data_dir / "revue_rapprochement.csv")
        nb_specialites = charger_specialites(settings, client, connexion)
        nb_insertion = charger_insertion(settings, client, connexion)
    finally:
        connexion.close()

    return Resultat(
        session=settings.psup_session,
        formations=len(formations),
        certifications=len(certifications),
        metiers=len(metiers),
        jointures=len(jointures),
        revue=exportees,
        specialites=nb_specialites,
        insertion=nb_insertion,
        compteurs=compteurs,
    )


def charger_specialites(settings: Settings, client: HttpClient, connexion) -> int:
    """Spécialités du bac x type de formation. Un bonus : son absence ne bloque jamais la chaîne."""
    try:
        chemin = specialites.telecharger(settings, client)
        return load.ecrire_specialites(connexion, specialites.lire(chemin))
    except Exception as exc:  # noqa: BLE001
        log.warning("Spécialités indisponibles (%s), on continue sans", exc)
        return 0


def charger_insertion(settings: Settings, client: HttpClient, connexion) -> int:
    """InserSup : emploi et salaire des diplômés. Un bonus : son absence ne bloque jamais la chaîne."""
    try:
        chemin = insersup.telecharger(settings, client)
        return load.ecrire_insertion(connexion, insersup.lire(chemin))
    except Exception as exc:  # noqa: BLE001
        log.warning("InserSup indisponible (%s), on continue sans", exc)
        return 0


def _libelles_rome_depuis_rncp(archive) -> dict[str, str]:
    """Deuxieme passe legere sur le XML : code ROME -> libelle."""
    libelles: dict[str, str] = {}
    with zipfile.ZipFile(archive) as zf:
        noms = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not noms:
            return libelles
        with zf.open(noms[0]) as flux:
            for _, noeud in etree.iterparse(flux, events=("end",), tag="ROME", recover=True):
                code = libelle = None
                for enfant in noeud.iter():
                    nom = enfant.tag.rsplit("}", 1)[-1].upper()
                    if nom == "CODE":
                        code = (enfant.text or "").strip().upper()
                    elif nom == "LIBELLE":
                        libelle = (enfant.text or "").strip()
                if code and libelle:
                    libelles.setdefault(code, libelle)
                noeud.clear()
                while noeud.getprevious() is not None:
                    del noeud.getparent()[0]
    return libelles
