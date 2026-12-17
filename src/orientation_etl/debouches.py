"""« Je me fais recruter ? » : du type de formation Parcoursup aux débouchés réels (InserSup).

Les deux sources ne parlent pas la même langue : Parcoursup dit « Licence Informatique » ou
« CPGE S », InserSup dit « Licence générale / INFORMATIQUE » ou « Diplôme d'ingénieurs ».
Ce module fait la traduction, de façon explicite et testable :

- les correspondances sûres sont écrites à la main (CPGE S -> diplôme d'ingénieur) ;
- pour les licences, le libellé est rapproché du libellé InserSup, avec un seuil, et le
  master de la même discipline est ajouté, parce que la plupart des étudiants de licence
  continuent : ceux qui « sortent » après la licence ne sont pas représentatifs ;
- si rien ne correspond avec assez de certitude, on ne montre rien plutôt qu'un chiffre faux.
"""

from __future__ import annotations

import sqlite3

from rapidfuzz import fuzz

from .normalize import cle_libelle

SEUIL_LIBELLE = 90

# Libellé Parcoursup -> libellé InserSup, quand les mots ne se ressemblent pas.
# Une chaîne vaut pour la licence et le master ; un couple donne (licence, master) quand
# le master le plus suivi ne porte pas le même nom (vérifié sur les effectifs réels, diffusion 2026_S2).
LICENCES: dict[str, str | tuple[str, str]] = {
    "Licence Mathématiques": ("MATHEMATIQUES", "MATHEMATIQUES ET APPLICATIONS"),
    "Licence Sciences de gestion": ("GESTION", "MANAGEMENT"),
    "Licence Sciences de la vie, biologie, santé": ("SCIENCES DE LA VIE", "BIOLOGIE-SANTE"),
    "Licence Sciences de l univers, de la terre, de l espace": ("SCIENCES DE LA TERRE", "SCIENCES DE LA TERRE ET DES PLANETES, ENVIRONNEMENT"),
    "Licence Sciences et technologies industrielles": "SCIENCES POUR L'INGENIEUR",
    "Licence STAPS": ("SCIENCES ET TECHNIQUES DES ACTIVITES PHYSIQUES ET SPORTIVES", "STAPS"),
    "Licence Archéologie, Ethno, Préhistoire, Anthropologie": ("SCIENCES DE L'HOMME, ANTHROPOLOGIE, ETHNOLOGIE", "ANTHROPOLOGIE"),
    "Licence Sciences juridiques": "DROIT",
    "Licence Psychlogie, Sciences cognitives": "PSYCHOLOGIE",
    "Licence Sciences économiques": "ECONOMIE",
    "Licence LEA": "LANGUES ETRANGERES APPLIQUEES",
    "Licence AES": "ADMINISTRATION ECONOMIQUE ET SOCIALE",
    "Licence MASS": "MATHEMATIQUES ET INFORMATIQUE APPLIQUEES AUX SCIENCES HUMAINES ET SOCIALES",
    "Licence Langues et littératures étrangères": "LANGUES, LITTERATURES ET CIVILISATIONS ETRANGERES ET REGIONALES",
    "Licence Langues et littératures françaises": "LETTRES",
    "Licence Sciences de l information et de la communication": "INFORMATION-COMMUNICATION",
    "Licence Géographie": "GEOGRAPHIE ET AMENAGEMENT",
    "Licence Sciences politiques": "SCIENCE POLITIQUE",
    "Licence Philosophie, Epistémologie": "PHILOSOPHIE",
    "Licence Sociologie, Démographie": "SOCIOLOGIE",
    "Licence Sciences de l éducation": "SCIENCES DE L'EDUCATION",
    "Licence Sciences du langage - Linguistique": "SCIENCES DU LANGAGE",
    "Licence Electronique, Génie électrique, EEA": "ELECTRONIQUE, ENERGIE ELECTRIQUE, AUTOMATIQUE",
    "Licence Mécanique, Génie mécanique, Ingénierie mécanique": "MECANIQUE",
    "Licence Physique et chimie": "PHYSIQUE, CHIMIE",
}

# Types sans licence : une seule étape, tout le type de diplôme.
VOIES = {
    "Ecoles d'ingénieurs": ("À la sortie de l'école d'ingénieurs", "Diplôme d'ingénieurs"),
    "CPGE S": ("Après la prépa puis l'école d'ingénieurs", "Diplôme d'ingénieurs"),
    "CUPGE": ("Après la prépa puis l'école d'ingénieurs", "Diplôme d'ingénieurs"),
    "Licence Formation générale aux métiers de l ingénieur": ("Après l'école d'ingénieurs", "Diplôme d'ingénieurs"),
    "Ecoles de Commerce": ("À la sortie d'une grande école (bac+5, diplôme visé)", "Diplôme visé niveau bac + 5 grade master"),
    "CPGE ECG": ("Après la prépa puis une grande école (bac+5)", "Diplôme visé niveau bac + 5 grade master"),
    "BUT Production": ("À la sortie du BUT", "Bachelor universitaire de technologie"),
    "BUT Service": ("À la sortie du BUT", "Bachelor universitaire de technologie"),
}


def libelle_secteur(naf: str) -> str:
    """« 620 - Programmation, conseil et autres activités informatiques » -> « Programmation, conseil… »."""
    return naf.split(" - ", 1)[1].strip() if " - " in naf else naf.strip()


def _sans_domaine(libelle: str) -> str:
    """« SCIENCES, TECHNOLOGIES, SANTE : INFORMATIQUE » -> « INFORMATIQUE »."""
    return libelle.split(" : ", 1)[1] if " : " in libelle else libelle


def _plus_recent(lignes: list[dict], champ: str) -> dict | None:
    candidates = [l for l in lignes if l.get(champ) is not None]
    return max(candidates, key=lambda l: l["promo"]) if candidates else None


def _lignes(connexion: sqlite3.Connection, type_diplome: str, code: str | None = None, libelle: str | None = None) -> list[dict]:
    requete = "SELECT * FROM insertion WHERE type_diplome = ?"
    parametres: list = [type_diplome]
    if code:
        requete += " AND code_diplome = ?"
        parametres.append(code)
    if libelle:
        requete += " AND libelle_diplome = ?"
        parametres.append(libelle)
    curseur = connexion.execute(requete, parametres)
    colonnes = [d[0] for d in curseur.description]
    return [dict(zip(colonnes, ligne)) for ligne in curseur.fetchall()]


def trouver_libelle(connexion: sqlite3.Connection, type_diplome: str, cible: str) -> str | None:
    """Libellé InserSup le plus proche de la cible, au-dessus du seuil ; le plus gros effectif départage."""
    cle_cible = cle_libelle(cible, retirer_prefixe=False, developper=False)
    meilleur: tuple[float, int, str] | None = None
    for libelle, sortants in connexion.execute(
        "SELECT libelle_diplome, MAX(COALESCE(nb_sortants_18, nb_sortants_12, 0)) FROM insertion "
        "WHERE type_diplome = ? AND code_diplome <> 'all' GROUP BY libelle_diplome",
        (type_diplome,),
    ):
        cles = {
            cle_libelle(libelle, retirer_prefixe=False, developper=False),
            cle_libelle(_sans_domaine(libelle), retirer_prefixe=False, developper=False),
        }
        if cle_cible in cles:
            score = 100.0
        elif any(cle.startswith(cle_cible + " ") for cle in cles):
            score = 95.0  # « STAPS » -> « STAPS : ENTRAINEMENT SPORTIF » : un parcours de la même licence
        else:
            score = max(fuzz.ratio(cle, cle_cible) for cle in cles)
        if score >= SEUIL_LIBELLE:
            candidat = (score, sortants or 0, libelle)
            if meilleur is None or candidat[:2] > meilleur[:2]:
                meilleur = candidat
    return meilleur[2] if meilleur else None


def resume(lignes: list[dict], etape: str) -> dict | None:
    """Une étape lisible : emploi et salaire, chacun pris dans la promo la plus récente renseignée."""
    emploi = _plus_recent(lignes, "tx_emploi_sal_18") or _plus_recent(lignes, "tx_emploi_sal_12")
    if not emploi:
        return None
    a_18_mois = emploi.get("tx_emploi_sal_18") is not None
    salaire = _plus_recent(lignes, "salaire_median_18")
    secteurs_ligne = _plus_recent(lignes, "secteur_1_18")
    secteurs = []
    if secteurs_ligne:
        for rang in (1, 2, 3):
            libelle, part = secteurs_ligne.get(f"secteur_{rang}_18"), secteurs_ligne.get(f"part_secteur_{rang}_18")
            if libelle:
                secteurs.append((libelle_secteur(libelle), part))
    return {
        "etape": etape,
        "libelle": emploi["libelle_diplome"],
        "type_diplome": emploi["type_diplome"],
        "mois": 18 if a_18_mois else 12,
        "tx_emploi": emploi["tx_emploi_sal_18"] if a_18_mois else emploi["tx_emploi_sal_12"],
        "tx_emploi_stable": emploi.get("tx_emploi_stable_18") if a_18_mois else None,
        "nb_sortants": emploi["nb_sortants_18"] if a_18_mois else emploi["nb_sortants_12"],
        "promo_emploi": emploi["promo"],
        "salaire_median": salaire["salaire_median_18"] if salaire else None,
        "promo_salaire": salaire["promo"] if salaire else None,
        "part_cadres": salaire.get("part_cadres_18") if salaire else None,
        "secteur": salaire.get("secteur_1_18") if salaire else None,
        "secteurs": secteurs,
        "promo_secteurs": secteurs_ligne["promo"] if secteurs_ligne else None,
    }


def debouches_pour_type(connexion: sqlite3.Connection, type_formation: str) -> list[dict]:
    """Étapes de sortie pour un type de formation Parcoursup, dans l'ordre du parcours."""
    if type_formation in VOIES:
        etape, type_diplome = VOIES[type_formation]
        etape_resumee = resume(_lignes(connexion, type_diplome, code="all"), etape)
        return [etape_resumee] if etape_resumee else []

    if not type_formation.startswith("Licence ") or "L.AS" in type_formation:
        return []

    cible = LICENCES.get(type_formation, type_formation.removeprefix("Licence ").strip())
    cible_licence, cible_master = cible if isinstance(cible, tuple) else (cible, cible)
    etapes = []
    for type_diplome, etape, cible_etape in (
        ("Licence générale", "Si tu t'arrêtes après la licence", cible_licence),
        ("Master LMD", "Après un master du même domaine", cible_master),
    ):
        libelle = trouver_libelle(connexion, type_diplome, cible_etape)
        if libelle:
            etape_resumee = resume(_lignes(connexion, type_diplome, libelle=libelle), etape)
            if etape_resumee:
                etapes.append(etape_resumee)
    return etapes
