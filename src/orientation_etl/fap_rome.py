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
                    "methode": "libelle",
                    "qualification": None,
                }
            )
    return liens


def relier_par_table(metiers: list[dict], table: list[dict], fap: list[dict]) -> list[dict]:
    """Liens exacts via la table de passage officielle Dares (ROME V3 -> FAP 341 -> FAP 228).

    Plusieurs familles par metier sont possibles (selon la qualification) : on les garde toutes,
    avec les qualifications concernees. Les metiers absents de la table restent sans lien ici.
    """
    vers_228 = {ligne["code_fap341"]: ligne["code_fap228"] for ligne in fap}
    regroupe: dict[tuple[str, str], set[str]] = {}
    for ligne in table:
        code_228 = vers_228.get(ligne["code_fap341"])
        if not code_228:
            continue
        regroupe.setdefault((ligne["code_rome"], code_228), set()).add(ligne["qualification"])
    codes_base = {m["code_rome"] for m in metiers}
    liens = []
    for (code_rome, code_228), qualifications in sorted(regroupe.items()):
        if code_rome not in codes_base:
            continue
        # Une cellule vide veut dire « toutes les qualifications » : elle l'emporte sur le reste.
        qualification = "" if "" in qualifications else ",".join(sorted(qualifications))
        liens.append(
            {
                "code_rome": code_rome,
                "code_fap228": code_228,
                "score": 1.0,
                "a_verifier": 0,
                "methode": "table",
                "qualification": qualification or None,
            }
        )
    return liens


def relier(metiers: list[dict], fap: list[dict], table: list[dict] | None = None) -> list[dict]:
    """Table officielle d'abord ; repli par libelles seulement pour les metiers qu'elle ne couvre pas."""
    liens = relier_par_table(metiers, table, fap) if table else []
    deja = {lien["code_rome"] for lien in liens}
    restants = [m for m in metiers if m["code_rome"] not in deja]
    return liens + rapprocher(restants, fap)
