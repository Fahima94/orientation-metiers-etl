"""Qualifier une tension : durable, en recul, qui retombe… à partir de la série 2011-2025.

Echelle Dares : la tension est centrée, la moyenne des métiers 2011-2022 vaut 0.
Les seuils ci-dessous sont des choix du projet (heuristiques), pas ceux de la Dares :
ils sont isolés ici pour être discutés et testés.
"""

from __future__ import annotations

SEUIL_TENDU = 0.5            # au-dessus : nettement plus tendu que la moyenne historique
SEUIL_DETENDU = 0.0
ANNEES_STRUCTURELLE = 8      # >= 8 annees tendues sur 15 : tension de fond
ANNEES_RECURRENTE = 3        # 3 a 7 : revient regulierement
PART_RECUL = 0.40            # baisse depuis le pic >= 40 % du pic : recul

ETIQUETTES = {
    "durable": "🔥 Tension durable",
    "recul": "📉 Tension en recul",
    "retombe": "🌊 Tension qui retombe",
    "recente": "🌱 Tension récente",
    "aucune": "😐 Pas de tension notable",
}


def qualifier(serie: dict[int, float]) -> dict | None:
    """`serie` : {annee: tension}. Renvoie None si la serie est trop courte pour juger."""
    annees = sorted(serie)
    if len(annees) < 8:
        return None
    derniere = annees[-1]
    actuelle = serie[derniere]
    valeurs = [serie[a] for a in annees]
    pic = max(valeurs)
    annee_pic = annees[valeurs.index(pic)]
    tendues = sum(1 for v in valeurs if v >= SEUIL_TENDU)

    if tendues >= ANNEES_STRUCTURELLE:
        historique = "structurelle"
    elif tendues >= ANNEES_RECURRENTE:
        historique = "récurrente"
    else:
        historique = "rare"
    actuel = "tendu" if actuelle >= SEUIL_TENDU else ("modéré" if actuelle >= SEUIL_DETENDU else "détendu")
    recul = pic > SEUIL_TENDU and (pic - actuelle) / pic >= PART_RECUL

    if actuel == "tendu" and recul:
        cle = "recul"
    elif actuel == "tendu" and historique == "structurelle":
        cle = "durable"
    elif actuel == "tendu":
        cle = "recente"
    elif historique in ("structurelle", "récurrente"):
        cle = "retombe"
    else:
        cle = "aucune"

    phrases = {
        "durable": f"Tendu {tendues} années sur {len(annees)} depuis {annees[0]}, et toujours fort en {derniere}.",
        "recul": f"Plus haut en {annee_pic} ({pic:.1f}), en baisse depuis ({actuelle:.1f} en {derniere}) mais encore tendu.",
        "retombe": f"Tendu {tendues} années sur {len(annees)}, plus haut en {annee_pic} ({pic:.1f}) ; en {derniere} il retombe à {actuelle:.1f}.",
        "recente": f"Tension montée récemment : {actuelle:.1f} en {derniere}, tendu seulement {tendues} années sur {len(annees)}.",
        "aucune": f"Jamais vraiment tendu depuis {annees[0]} (plus haut : {pic:.1f} en {annee_pic}).",
    }
    return {
        "etiquette_cle": cle,
        "etiquette": ETIQUETTES[cle],
        "phrase": phrases[cle],
        "tension_actuelle": actuelle,
        "annee_actuelle": derniere,
        "pic": pic,
        "annee_pic": annee_pic,
        "annees_tendues": tendues,
        "annees_total": len(annees),
        "historique": historique,
        "actuel": actuel,
    }
