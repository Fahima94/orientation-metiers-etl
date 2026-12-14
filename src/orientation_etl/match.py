"""Rapprochement formation Parcoursup -> certification RNCP -> metier ROME.

Regle de conduite : on ne joint jamais silencieusement. Trois etages.
  1. code RNCP explicite (Onisep, ou code scolarite)  -> score 1.0
  2. libelle identique apres normalisation            -> score 0.97
  3. similarite floue (rapidfuzz) au-dessus du seuil  -> score calcule
En dessous du seuil de revue, la ligne part dans revue_rapprochement.
"""

from __future__ import annotations

import logging
from bisect import bisect_left

from rapidfuzz import fuzz

from .config import Settings
from .normalize import cle_libelle, type_formation_normalise

log = logging.getLogger(__name__)


class IndexCertifications:
    """Index en memoire : cle normalisee -> fiches RNCP candidates."""

    def __init__(self, certifications: list[dict]) -> None:
        self.par_numero = {c["numero_fiche"]: c for c in certifications}
        self.par_cle: dict[str, list[str]] = {}
        for cert in certifications:
            for libelle in (cert.get("intitule"), cert.get("abrege")):
                cle = cle_libelle(libelle)
                if cle:
                    self.par_cle.setdefault(cle, []).append(cert["numero_fiche"])
        self.cles_triees = sorted(self.par_cle)

    def exact(self, libelle: str) -> list[str]:
        return self.par_cle.get(cle_libelle(libelle), [])

    def proches(self, libelle: str, limite: int = 5) -> list[tuple[str, float]]:
        cle = cle_libelle(libelle)
        if not cle:
            return []
        # On restreint aux cles qui partagent le premier mot : evite 25 000 comparaisons par ligne.
        prefixe = cle.split(" ")[0]
        debut = bisect_left(self.cles_triees, prefixe)
        candidates = []
        for index in range(debut, min(debut + 400, len(self.cles_triees))):
            autre = self.cles_triees[index]
            if not autre.startswith(prefixe[:3]):
                break
            candidates.append(autre)
        if not candidates:
            candidates = self.cles_triees[:400]
        scores = []
        for autre in candidates:
            score = fuzz.token_set_ratio(cle, autre) / 100
            for numero in self.par_cle[autre]:
                scores.append((numero, score))
        scores.sort(key=lambda item: item[1], reverse=True)
        return scores[:limite]


class IndexOnisep:
    """Index formations Onisep : (famille, cle normalisee) puis flou."""

    def __init__(self, formations: list[dict]) -> None:
        self.lignes = [f for f in formations if f.get("libelle")]
        self.par_cle: dict[str, list[dict]] = {}
        # Index par trois premieres lettres du premier mot utile : on ne compare jamais
        # 14 000 formations a 8 000 fiches, seulement a une poignee de voisines lexicales.
        self.par_tete: dict[str, list[dict]] = {}
        for ligne in self.lignes:
            cle = cle_libelle(ligne["libelle"])
            if not cle:
                continue
            self.par_cle.setdefault(cle, []).append(ligne)
            self.par_tete.setdefault(cle[:3], []).append(ligne)

    def chercher(self, libelle_psup: str, limite: int = 5) -> list[tuple[dict, float]]:
        cle = cle_libelle(libelle_psup)
        if not cle:
            return []
        direct = self.par_cle.get(cle)
        if direct:
            return [(ligne, 1.0) for ligne in direct][:limite]
        famille = type_formation_normalise(libelle_psup)
        candidates = self.par_tete.get(cle[:3], [])
        if len(candidates) < 5:
            # Tete trop rare (sigle, faute de frappe) : on elargit prudemment.
            candidates = self.lignes[:600]
        meilleurs = []
        for ligne in candidates:
            if famille and type_formation_normalise(ligne.get("type_formation")) != famille:
                continue
            score = fuzz.token_set_ratio(cle, cle_libelle(ligne["libelle"])) / 100
            if score >= 0.6:
                meilleurs.append((ligne, score))
        meilleurs.sort(key=lambda item: item[1], reverse=True)
        return meilleurs[:limite]


def joindre(
    formations: list[dict],
    onisep_formations: list[dict],
    certifications: list[dict],
    settings: Settings,
) -> tuple[list[dict], list[dict]]:
    """Renvoie (jointures acceptees, lignes a revoir)."""
    index_cert = IndexCertifications(certifications)
    index_onisep = IndexOnisep(onisep_formations)
    valides: list[dict] = []
    revue: list[dict] = []

    for formation in formations:
        libelle = formation.get("libelle") or ""
        trouvé = False

        # 1. Onisep d'abord : c'est la seule source qui porte un code RNCP explicite.
        for ligne, score_onisep in index_onisep.chercher(libelle):
            numero = (ligne.get("code_certif") or "").strip().upper()
            if numero and numero in index_cert.par_numero:
                valides.append(
                    {
                        "cod_aff_form": formation["cod_aff_form"],
                        "numero_fiche": numero,
                        "methode": "onisep_code_rncp",
                        "score": round(score_onisep, 4),
                        "id_formation_onisep": ligne.get("id_formation"),
                    }
                )
                trouvé = True
                break

        # 2. Libelle identique dans le RNCP.
        if not trouvé:
            exacts = index_cert.exact(libelle)
            if len(exacts) == 1:
                valides.append(
                    {
                        "cod_aff_form": formation["cod_aff_form"],
                        "numero_fiche": exacts[0],
                        "methode": "libelle_exact",
                        "score": 0.97,
                        "id_formation_onisep": None,
                    }
                )
                trouvé = True
            elif len(exacts) > 1:
                revue.append(
                    {
                        "cod_aff_form": formation["cod_aff_form"],
                        "libelle": libelle,
                        "candidat_rncp": ", ".join(exacts[:5]),
                        "candidat_intitule": None,
                        "score": 0.97,
                        "raison": "plusieurs certifications au meme libelle",
                    }
                )
                trouvé = True

        # 3. Flou, avec seuils explicites.
        if not trouvé:
            for numero, score in index_cert.proches(libelle):
                if score >= settings.match_auto:
                    valides.append(
                        {
                            "cod_aff_form": formation["cod_aff_form"],
                            "numero_fiche": numero,
                            "methode": "libelle_normalise",
                            "score": round(score, 4),
                            "id_formation_onisep": None,
                        }
                    )
                    trouvé = True
                    break
                if score >= settings.match_review:
                    revue.append(
                        {
                            "cod_aff_form": formation["cod_aff_form"],
                            "libelle": libelle,
                            "candidat_rncp": numero,
                            "candidat_intitule": index_cert.par_numero[numero].get("intitule"),
                            "score": round(score, 4),
                            "raison": "similarite inferieure au seuil automatique",
                        }
                    )
                    trouvé = True
                    break

        if not trouvé:
            revue.append(
                {
                    "cod_aff_form": formation["cod_aff_form"],
                    "libelle": libelle,
                    "candidat_rncp": None,
                    "candidat_intitule": None,
                    "score": 0.0,
                    "raison": "aucun candidat",
                }
            )

    taux = 100 * len(valides) / max(len(formations), 1)
    log.info("Jointures : %s acceptees (%.1f%%), %s en revue", len(valides), taux, len(revue))
    return valides, revue
