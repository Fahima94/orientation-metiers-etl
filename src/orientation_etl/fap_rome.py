"""Rapprochement métier ROME -> famille professionnelle (FAP 228) par similarité de libellés.

Pourquoi : les tensions Dares sont par FAP, la base du projet est par code ROME. Le fichier de
nomenclature FAP ne porte pas de code ROME, donc on propose un lien, avec son score. Rien n'est
joint sans score, et les scores faibles sont marqués « à vérifier » : on ne présente jamais à un
lycéen une tension sur la foi d'un lien douteux.
"""

from __future__ import annotations

from rapidfuzz import fuzz

from .normalize import cle_libelle

SEUIL_MINIMAL = 0.62      # en dessous : pas de lien
SEUIL_CONFIANCE = 0.80    # en dessous : lien proposé mais « à vérifier »


def rapprocher(metiers: list[dict], fap: list[dict]) -> list[dict]:
    """Un lien par métier : la FAP 341 la plus proche, ramenée à son code 228."""
    candidats: list[tuple[str, str]] = []
    for ligne in fap:
        for libelle in (ligne["libelle_fap341"], ligne["libelle_fap228"]):
            cle = cle_libelle(libelle, retirer_prefixe=False)
            if cle:
                candidats.append((cle, ligne["code_fap228"]))

    liens = []
    for metier in metiers:
        cle = cle_libelle(metier.get("libelle"), retirer_prefixe=False)
        if not cle:
            continue
        meilleur_score, meilleur_code = 0.0, None
        for cle_fap, code in candidats:
            # Moyenne ensemble + tri : WRatio seul donnait 0,85 a « Direction de projets informatiques »
            # -> « Cadres agents immobiliers ». Cette combinaison separe nettement bons et mauvais liens.
            score = (fuzz.token_set_ratio(cle, cle_fap) + fuzz.token_sort_ratio(cle, cle_fap)) / 200
            if score > meilleur_score:
                meilleur_score, meilleur_code = score, code
        if meilleur_code and meilleur_score >= SEUIL_MINIMAL:
            liens.append(
                {
                    "code_rome": metier["code_rome"],
                    "code_fap228": meilleur_code,
                    "score": round(meilleur_score, 3),
                    "a_verifier": 1 if meilleur_score < SEUIL_CONFIANCE else 0,
                }
            )
    return liens
