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
