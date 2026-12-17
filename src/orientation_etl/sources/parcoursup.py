"""Parcoursup : jeu de donnees 'voeux et reponses des etablissements' du MESR.

Deux fichiers sont utilises :
  - fr-esr-parcoursup                     : voeux, propositions, admis, taux d'acces
  - fr-esr-cartographie_formations_parcoursup : codes internes gta/gti et libelles de reference

Export via l'API Opendatasoft v2.1 (pas de cle, licence ouverte 2.0).
"""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from ..config import Settings
from ..http import HttpClient
from ..normalize import cle_libelle, type_formation_normalise

log = logging.getLogger(__name__)

ODS = "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets"
DATASET_VOEUX = "fr-esr-parcoursup"
DATASET_CARTO = "fr-esr-cartographie_formations_parcoursup"

# Colonnes utiles, avec repli sur les variantes de nommage rencontrees d'une session a l'autre.
# L'ORDRE COMPTE : pour une meme cible, la premiere colonne presente gagne.
# « lib_for_voe_ins » est le nom precis de la formation (« BTS - Production - Cybersecurite... ») ;
# « form_lib_voe_acc » n'est que la categorie (« Formations des ecoles d'ingenieurs ») et ne sert
# qu'en repli : la prendre en premier donnait le meme libelle a des milliers de formations,
# ce qui cassait la recherche et tout rapprochement avec l'ONISEP.
RENOMMAGE = {
    "cod_aff_form": "cod_aff_form",
    "lib_for_voe_ins": "libelle",
    "form_lib_voe_acc": "libelle",
    "fil_lib_voe_acc": "libelle_detaillee",
    "lib_comp_voe_ins": "filiere_detaillee",
    "fili": "filiere",
    "select_form": "selectivite",
    "contrat_etab": "contrat_etab",
    "cod_uai": "cod_uai",
    "g_ea_lib_vx": "etablissement",
    "ville_etab": "commune",
    "dep": "departement",
    "dep_lib": "departement_lib",
    "region_etab_aff": "region",
    "acad_mies": "academie",
    "capa_fin": "nb_places",
    "taux_acces_ens": "taux_acces",
    "pct_bours": "pct_boursiers",
    "voe_tot": "nb_voeux",
    "prop_tot": "nb_propositions",
    "acc_tot": "nb_admis",
    "ran_grp1": "rang_dernier_appele",
    "lien_form_psup": "lien_parcoursup",
    # Profil des admis néo-bacheliers selon la mention au bac (en %)
    "pct_sansmention": "pct_sansmention",
    "pct_ab": "pct_ab",
    "pct_b": "pct_b",
    "pct_tb": "pct_tb",
    "pct_tbf": "pct_tbf",
    "pct_mention_nonrenseignee": "pct_mention_nonrenseignee",
    "pct_bg": "pct_bg",
    "g_olocalisation_des_formations": "geolocalisation",
}

CHAMPS_POURCENTAGE = ("pct_boursiers", "pct_sansmention", "pct_ab", "pct_b", "pct_tb", "pct_tbf", "pct_mention_nonrenseignee", "pct_bg")


def _coordonnees(valeur) -> tuple[float | None, float | None]:
    """« 48.8466, 2.49145 » (export CSV) ou {"lat": .., "lon": ..} (export JSON)."""
    if isinstance(valeur, dict):
        return _reel(valeur.get("lat")), _reel(valeur.get("lon"))
    if isinstance(valeur, str) and "," in valeur:
        latitude, _, longitude = valeur.partition(",")
        try:
            return float(latitude.strip()), float(longitude.strip())
        except ValueError:
            return None, None
    return None, None


def _entier(value) -> int | None:
    try:
        if value in (None, "", "None"):
            return None
        return int(float(str(value).replace(",", ".")))
    except (TypeError, ValueError):
        return None


def _reel(value) -> float | None:
    try:
        if value in (None, "", "None"):
            return None
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def telecharger(settings: Settings, client: HttpClient) -> dict[str, Path]:
    settings.ensure_dirs()
    voeux = settings.raw_dir / f"parcoursup_voeux_{settings.psup_session}.csv"
    carto = settings.raw_dir / f"parcoursup_carto_{settings.psup_session}.csv"

    # Le filtre `where` d'Opendatasoft attend des guillemets pour un champ texte.
    # S'il n'est pas accepte, on reprend l'export complet : le filtrage final est de toute
    # facon refait en local dans lire_voeux(), donc aucune session ne peut se melanger.
    try:
        client.download(
            f"{ODS}/{DATASET_VOEUX}/exports/csv",
            voeux,
            params={"delimiter": ";", "where": f'session="{settings.psup_session}"'},
        )
        if voeux.stat().st_size < 50_000:
            raise RuntimeError("export filtre trop petit")
    except Exception as exc:  # noqa: BLE001
        log.warning("Export filtre indisponible (%s), export complet", exc)
        if voeux.exists():
            voeux.unlink()
        client.download(f"{ODS}/{DATASET_VOEUX}/exports/csv", voeux, params={"delimiter": ";"})

    try:
        client.download(
            f"{ODS}/{DATASET_CARTO}/exports/csv",
            carto,
            params={"delimiter": ";", "where": f'annee="{settings.psup_session}"'},
        )
    except Exception as exc:  # noqa: BLE001 - la carto est un bonus, pas un bloquant
        log.warning("Cartographie indisponible (%s), on continue sans gta/gti", exc)
    return {"voeux": voeux, "carto": carto}


def lire_voeux(path: Path, session: int) -> list[dict]:
    """Lit l'export et renvoie des lignes deja alignees sur le schema cible."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        champs = reader.fieldnames or []
        log.info("Parcoursup : %s colonnes", len(champs))
        lignes: list[dict] = []
        for brut in reader:
            if brut.get("session") and _entier(brut["session"]) != session:
                continue
            ligne: dict = {"session": session}
            for source, cible in RENOMMAGE.items():
                if source in brut and cible not in ligne:
                    valeur = brut[source]
                    ligne[cible] = valeur.strip() if isinstance(valeur, str) else valeur
            if not ligne.get("cod_aff_form") or not ligne.get("libelle"):
                continue
            for champ in ("nb_places", "taux_acces", "nb_voeux", "nb_propositions", "nb_admis", "rang_dernier_appele"):
                ligne[champ] = _entier(ligne.get(champ))
            for champ in CHAMPS_POURCENTAGE:
                ligne[champ] = _reel(ligne.get(champ))
            ligne["latitude"], ligne["longitude"] = _coordonnees(ligne.pop("geolocalisation", None))

            places, voeux, props, admis = (ligne.get("nb_places"), ligne.get("nb_voeux"), ligne.get("nb_propositions"), ligne.get("nb_admis"))
            ligne["tension"] = round(voeux / places, 3) if places and voeux else None
            ligne["taux_acceptation"] = round(admis / props, 3) if props and admis is not None else None
            ligne["cle_libelle"] = cle_libelle(ligne["libelle"])
            ligne["famille"] = type_formation_normalise(ligne["libelle"])
            lignes.append(ligne)
    return lignes


def lire_carto(path: Path, session: int | None = None) -> dict[str, dict]:
    """Index gta/gti/libelle court par code de formation, quand la carto est disponible."""
    if not path or not path.exists() or path.stat().st_size < 1000:
        return {}
    index: dict[str, dict] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for brut in csv.DictReader(handle, delimiter=";"):
            if session and brut.get("annee") and _entier(brut["annee"]) != session:
                continue
            cod = (brut.get("code_formation") or brut.get("gta") or "").strip()
            if not cod:
                continue
            index[cod] = {
                "gta": (brut.get("gta") or "").strip() or None,
                "gti": (brut.get("gti") or "").strip() or None,
                "libelle_court": (brut.get("nmc") or "").strip() or None,
            }
    log.info("Cartographie : %s formations indexees", len(index))
    return index
