"""Mots simples pour un lycéen : noms courts des spécialités, sigles expliqués, niveaux de chances."""

from __future__ import annotations

# Noms tels qu'on les dit au lycée. Les valeurs de la base ne changent pas : c'est de l'affichage.
SPECIALITES_COURTES = {
    "Mathématiques Spécialité": "Maths",
    "Physique-Chimie Spécialité": "Physique-Chimie",
    "Sciences de la vie et de la Terre Spécialité": "SVT",
    "Sciences Economiques et Sociales Spécialité": "SES",
    "Histoire-Géographie, Géopolitique et Sciences politiques": "HGGSP",
    "Humanités, Littérature et Philosophie": "HLP",
    "Langues, littératures et cultures étrangères et régionales": "LLCER",
    "Numérique et Sciences Informatiques": "NSI",
    "Sciences de l'ingénieur et sciences physiques": "SI",
    "Littérature et langues et cultures de l'Antiquité": "LLCA",
    "Biologie/Ecologie": "Biologie-Écologie",
    "Éducation physique, pratiques et culture sportives": "EPPCS (sport)",
    "Art": "Arts",
}

# Sigles qu'un élève de première croise sans qu'on les lui explique.
SIGLES = {
    "L.AS": "Licence avec option « accès santé » : une licence classique + une porte vers médecine, pharma, sage-femme…",
    "PASS": "Parcours d'accès spécifique santé : la 1re année pour tenter médecine, pharma, dentaire, sage-femme, kiné.",
    "CPGE": "Classe prépa : 2 ans intensifs pour passer les concours des grandes écoles.",
    "CUPGE": "Prépa intégrée à l'université : un cycle renforcé qui prépare aux écoles d'ingénieurs.",
    "BUT": "Bachelor universitaire de technologie : 3 ans en IUT, très concret, avec des stages.",
    "BTS": "Brevet de technicien supérieur : 2 ans au lycée, petites classes, tourné vers un métier.",
    "DCG": "Diplôme de comptabilité et de gestion : 3 ans, la voie vers l'expertise comptable.",
    "DEUST": "Diplôme universitaire en 2 ans, orienté vers un métier précis.",
    "D.E": "Diplôme d'État : obligatoire pour exercer certains métiers (infirmier, éducateur…).",
    "STAPS": "Licence des métiers du sport : entraîneur, prof d'EPS, préparateur physique…",
    "AES": "Administration économique et sociale : droit, éco et gestion à la fois.",
    "LEA": "Langues étrangères appliquées : 2 langues + commerce, droit ou tourisme.",
    "MASS": "Maths et informatique appliquées aux sciences humaines et sociales.",
    "MIASHS": "Maths et informatique appliquées aux sciences humaines et sociales.",
    "ECG": "Prépa économique et commerciale : vers les écoles de commerce.",
}

TYPES_LISIBLES = {
    "CPGE S": "Prépa scientifique (CPGE)",
    "CPGE L": "Prépa littéraire (CPGE)",
    "CPGE ECG": "Prépa éco et commerce (CPGE ECG)",
    "Licence L.AS": "Licence avec accès santé (L.AS)",
    "BUT Production": "BUT industrie et technique",
    "BUT Service": "BUT services et gestion",
    "BTS Production": "BTS industrie et technique",
    "BTS Service": "BTS services et gestion",
    "D.E  social": "Diplôme d'État du social",
    "D.E sanitaire": "Diplôme d'État de santé (infirmier…)",
    "Licence Psychlogie, Sciences cognitives": "Licence Psychologie, sciences cognitives",
}


def specialite_courte(nom: str) -> str:
    return SPECIALITES_COURTES.get(nom, nom.replace(" Spécialité", ""))


def type_lisible(nom: str) -> str:
    return TYPES_LISIBLES.get(nom, nom)


def sigles_du_texte(texte: str) -> list[tuple[str, str]]:
    """Sigles présents dans un intitulé, pour afficher « c'est quoi ? » au bon endroit."""
    mots = texte.replace("(", " ").replace(")", " ").replace(",", " ").split()
    trouves = []
    for sigle, explication in SIGLES.items():
        if sigle in mots and (sigle, explication) not in trouves:
            trouves.append((sigle, explication))
    return trouves


def niveau_de_chances(taux: float | None) -> tuple[str, str]:
    """Pastille + mots simples. Seuils volontairement larges : c'est un repère, pas un score."""
    if taux is None:
        return "⚪", "Pas assez de données"
    if taux >= 70:
        return "🟢", "Ça passe souvent"
    if taux >= 40:
        return "🟡", "Ça dépend du dossier"
    return "🔴", "C'est serré"


def sur_dix(pourcentage: float | None) -> str:
    """« 7 élèves sur 10 » se lit mieux que « 73,7 % »."""
    if pourcentage is None:
        return "?"
    valeur = round(pourcentage / 10)
    if valeur == 0:
        return "moins d'1"
    return str(valeur)


# Durée des études après le bac, pour situer l'année de sortie. (étape, années après le bac)
# Valeurs usuelles ; certains parcours varient (redoublement, réorientation, alternance).
_PARCOURS = {
    "BTS": [("BTS", 2)],
    "BUT": [("BUT", 3)],
    "Licence": [("licence", 3), ("master", 5)],
    "CPGE": [("prépa + école", 5)],
    "CUPGE": [("prépa + école d'ingé", 5)],
    "Ecoles d'ingénieurs": [("école d'ingé", 5)],
    "Ecoles de Commerce": [("école de commerce", 5)],
    "DCG": [("DCG", 3)],
    "DEUST": [("DEUST", 2)],
    "D.E": [("diplôme d'État", 3)],
    "Sciences po": [("Sciences Po", 5)],
    "Formations des écoles nationales vétérinaires": [("école vétérinaire", 6)],
    "PASS": [("études de santé", 5)],
    "Formations d'ART": [("école d'art", 3)],
}

PRECISIONS_DUREE = {
    "PASS": "5 ans pour sage-femme, 6 pour pharmacie ou dentaire, 9 à 11 pour médecin",
    "Licence L.AS": "5 ans pour sage-femme, 6 pour pharmacie ou dentaire, 9 à 11 pour médecin, ou 3 ans de licence",
    "Ecoles de Commerce": "de 3 ans (bachelor) à 5 ans (programme grande école)",
    "Formations d'ART": "de 3 à 5 ans selon l'école",
}


def parcours(type_formation: str) -> list[tuple[str, int]]:
    if type_formation == "Licence L.AS":
        return _PARCOURS["PASS"]
    for debut, etapes in _PARCOURS.items():
        if type_formation == debut or type_formation.startswith(debut + " ") or type_formation.startswith(debut + "  "):
            return etapes
    return []


def annee_bac_par_defaut(annee: int, mois: int) -> int:
    """L'appli vise un élève de première : bac l'an prochain si on est avant septembre, sinon dans deux ans."""
    return annee + 2 if mois >= 9 else annee + 1


def annees_de_sortie(type_formation: str, annee_bac: int) -> str | None:
    """« 2031 (licence) · 2033 (master) »."""
    etapes = parcours(type_formation)
    if not etapes:
        return None
    return " · ".join(f"{annee_bac + duree} ({nom})" for nom, duree in etapes)


# SMIC net horaire indicatif au 1er décembre 2026 (décret n° 2026-1082 : 12,51 € brut). À mettre à jour.
SMIC_NET_HORAIRE = 9.90
SMIC_DATE = "décembre 2026"
HEURES_MOIS_35H = 151.67


def salaire_horaire(salaire_mensuel_net: int | None) -> float | None:
    """Salaire net de l'heure sur une base 35 h (151,67 h par mois). Les salaires InserSup sont en équivalent temps plein."""
    if not salaire_mensuel_net:
        return None
    return round(salaire_mensuel_net / HEURES_MOIS_35H, 2)


def fois_le_smic(salaire_horaire_net: float | None) -> float | None:
    if not salaire_horaire_net:
        return None
    return round(salaire_horaire_net / SMIC_NET_HORAIRE, 1)


# Mentions du bac, de la plus basse à la plus haute, avec la colonne Parcoursup correspondante.
MENTIONS = [
    ("sans mention", "pct_sansmention", 10),
    ("assez bien", "pct_ab", 12),
    ("bien", "pct_b", 14),
    ("très bien", "pct_tb", 16),
    ("très bien avec félicitations", "pct_tbf", 18),
]


def mention_estimee(moyenne_generale: float, moyennes_specialites: list[float] | None = None) -> int | None:
    """Rang de mention (0 = sans mention … 4 = félicitations) à partir des moyennes, de façon prudente.

    Parcoursup regarde le dossier (notes de première et de terminale), et les formations
    pèsent souvent davantage les spécialités. On retient donc la plus basse entre la moyenne
    générale et la moyenne des spécialités : mieux vaut se sous-estimer que se surestimer.
    """
    retenue = moyenne_generale
    if moyennes_specialites:
        retenue = min(retenue, sum(moyennes_specialites) / len(moyennes_specialites))
    if retenue < 10:
        return None
    rang = 0
    for indice, (_, _, seuil) in enumerate(MENTIONS):
        if retenue >= seuil:
            rang = indice
    return rang


def part_admis_comparables(formation: dict, rang_mention: int) -> float | None:
    """Part des admis néo-bacheliers dont la mention était égale ou inférieure à la mienne."""
    parts = [formation.get(colonne) for _, colonne, _ in MENTIONS]
    connues = [p for p in parts if p is not None]
    total = sum(connues)
    if not connues or total <= 0:
        return None
    return round(100 * sum(p or 0 for p in parts[: rang_mention + 1]) / total, 1)


def niveau_profil(part: float | None) -> tuple[str, str]:
    """Pastille + mots simples sur la ressemblance avec les admis. Pas une probabilité d'admission."""
    if part is None:
        return "⚪", "Pas assez de données"
    if part >= 50:
        return "🟢", "Profil proche de la majorité des admis"
    if part >= 20:
        return "🟡", "Possible : une partie des admis avait ton profil"
    return "🔴", "Les admis avaient surtout de meilleures mentions"
