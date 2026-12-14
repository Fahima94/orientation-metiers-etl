"""ROME 4.0 : deux voies, pour ne jamais bloquer la chaine sur un identifiant.

1. API France Travail (si FT_CLIENT_ID / FT_CLIENT_SECRET) : fiches metiers completes.
2. Sinon, repli : les libelles ROME presents dans l'export RNCP et dans le referentiel
   metiers Onisep suffisent a alimenter la table metier (code + libelle).

L'API demande une application souscrite a "ROME 4.0 - Metiers" sur francetravail.io.
"""

from __future__ import annotations

import logging

from ..config import Settings
from ..http import HttpClient

log = logging.getLogger(__name__)

API = "https://api.francetravail.io/partenaire/rome-metiers/v1/metiers"


def _token(settings: Settings, client: HttpClient) -> str:
    reponse = client.post(
        settings.ft_token_url,
        {
            "grant_type": "client_credentials",
            "client_id": settings.ft_client_id,
            "client_secret": settings.ft_client_secret,
            "scope": settings.ft_rome_scope,
        },
    )
    return reponse.json()["access_token"]


def depuis_api(settings: Settings, client: HttpClient) -> list[dict]:
    token = _token(settings, client)
    entetes = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    metiers: list[dict] = []
    # L'API pagine par domaine ; on parcourt les domaines puis les metiers.
    domaines = client.get(f"{API}/domaine", headers=entetes).json()
    for domaine in domaines if isinstance(domaines, list) else domaines.get("domaines", []):
        code_domaine = domaine.get("code") or domaine.get("codeDomaine")
        if not code_domaine:
            continue
        try:
            reponse = client.get(f"{API}/metier", params={"domaine": code_domaine}, headers=entetes).json()
        except Exception as exc:  # noqa: BLE001
            log.warning("Domaine ROME %s ignore : %s", code_domaine, exc)
            continue
        for metier in reponse.get("metiers", reponse if isinstance(reponse, list) else []):
            metiers.append(
                {
                    "code_rome": metier.get("code") or metier.get("codeMetier"),
                    "libelle": metier.get("libelle") or metier.get("libelleMetier"),
                    "definition": metier.get("definition"),
                    "domaine": code_domaine,
                    "libelle_domaine": domaine.get("libelle"),
                }
            )
    log.info("ROME via API : %s metiers", len(metiers))
    return metiers


def depuis_referentiels(certifications_rome: dict[str, list[str]], libelles_rncp: dict[str, str], onisep_metiers: list[dict]) -> list[dict]:
    """Repli sans identifiant : on consolide ce que RNCP et Onisep nous donnent deja."""
    index: dict[str, dict] = {}
    for code, libelle in libelles_rncp.items():
        if code and libelle:
            index.setdefault(code, {"code_rome": code, "libelle": libelle, "definition": None, "domaine": code[0], "libelle_domaine": None})
    for ligne in onisep_metiers:
        code = (ligne.get("code_rome") or "").strip().upper()
        libelle = (ligne.get("libelle") or "").strip()
        if not code:
            continue
        index.setdefault(code, {"code_rome": code, "libelle": libelle, "definition": None, "domaine": code[0], "libelle_domaine": None})
        if not index[code].get("libelle"):
            index[code]["libelle"] = libelle
    log.info("ROME via referentiels : %s metiers", len(index))
    return list(index.values())
