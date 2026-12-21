"""Tensions sur le marché du travail (Dares / France Travail) — classeur « résultats » 2025.

Le classeur de résultats (≈ 90 Ko) est NATIONAL. Il apporte :
  - Graphique 1 : tension et facteurs, France entière, 2011-2025 ;
  - Graphique 2 : tension par grand domaine (FAP 22), 2011-2025 ;
  - Tableaux 1 et A : instantané 2025 de ~60 familles (FAP 228) avec la tension et ses facteurs ;
  - Tableau B : 213 familles avec effectif, salaire médian, diplôme le plus fréquent,
    lien formation-emploi.
Il ne contient NI l'Île-de-France NI l'historique par famille (fichier détaillé de 22 Mo, à part).

Échelle : la tension est un indicateur centré — la moyenne des métiers sur 2011-2022 vaut 0.
Positif = plus tendu que la moyenne historique ; négatif = moins tendu. Les facteurs des tableaux
1 et A sont des niveaux discrets de 1 (faible) à 5 (très fort).
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path

log = logging.getLogger(__name__)

FACTEURS = {
    "intensite_embauche": "intensite",
    "manque_main_oeuvre": "manque de main",
    "non_durabilite": "non durabilite",
    "lien_formation_emploi": "lien formation",
    "conditions_contraignantes": "conditions de travail",
    "inadequation_geographique": "inadequation",
    "non_attractivite_salariale": "non attractivite",
}


def _cle(texte) -> str:
    texte = unicodedata.normalize("NFKD", str(texte or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", texte.replace("’", " ").replace("-", " ")).strip()


def _nombre(valeur):
    """Nombre, ou None pour « n.d », vide ou texte."""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    texte = str(valeur).strip().replace(",", ".").replace("\xa0", "")
    try:
        return float(texte)
    except ValueError:
        return None


def _classeur(chemin: Path):
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("openpyxl est requis : pip install openpyxl") from exc
    return load_workbook(chemin, read_only=True, data_only=True)


def _lignes(feuille):
    return [list(ligne) for ligne in feuille.iter_rows(values_only=True)]


def _ligne_entete(lignes, debut: str) -> int:
    for index, ligne in enumerate(lignes):
        if ligne and _cle(ligne[0]).startswith(debut) or (len(ligne) > 1 and _cle(ligne[1]).startswith(debut)):
            return index
    raise ValueError(f"En-tete « {debut} » introuvable")


def _national(feuille) -> list[dict]:
    lignes = _lignes(feuille)
    entete = next(i for i, l in enumerate(lignes) if len(l) > 1 and _cle(l[1]) == "tensions")
    noms = [_cle(c) for c in lignes[entete]]
    resultat = []
    for ligne in lignes[entete + 1 :]:
        annee = ligne[0]
        if not isinstance(annee, (int, float)):
            continue
        entree = {"annee": int(annee), "tension": _nombre(ligne[1])}
        for cle, motif in FACTEURS.items():
            colonne = next((i for i, n in enumerate(noms) if n.startswith(motif)), None)
            entree[cle] = _nombre(ligne[colonne]) if colonne is not None else None
        resultat.append(entree)
    return resultat


def _domaines(feuille, domaines_fap22: dict[str, str]) -> list[dict]:
    """Séries par grand domaine. `domaines_fap22` : cle de libelle -> code FAP 22 (A..X)."""
    lignes = _lignes(feuille)
    entete = next(i for i, l in enumerate(lignes) if _cle(l[0]) == "grands domaines professionnels")
    annees = [int(a) for a in lignes[entete][1:] if isinstance(a, (int, float))]
    resultat = []
    for ligne in lignes[entete + 1 :]:
        if not ligne[0]:
            continue
        code = domaines_fap22.get(_cle(ligne[0]))
        if code is None:   # « Industrie » est un agregat C a H, pas un domaine
            continue
        for annee, valeur in zip(annees, ligne[1:]):
            if _nombre(valeur) is not None:
                resultat.append({"code_fap22": code, "annee": annee, "tension": _nombre(valeur)})
    return resultat


def _instantane(feuille, entete_code: str) -> dict[str, dict]:
    lignes = _lignes(feuille)
    entete = next(i for i, l in enumerate(lignes) if len(l) > 2 and _cle(l[0]).startswith("rang"))
    noms = [_cle(c) for c in lignes[entete]]
    colonne_code = next(i for i, n in enumerate(noms) if n in (entete_code, "fap228"))
    colonne_tension = next(i for i, n in enumerate(noms) if n.startswith("tension") and "discret" not in n)
    colonne_effectif = next(i for i, n in enumerate(noms) if n.startswith("effectif"))
    resultat = {}
    for ligne in lignes[entete + 1 :]:
        code = ligne[colonne_code]
        if not code or not isinstance(ligne[0], (int, float)):
            continue
        entree = {
            "rang_tension": int(ligne[0]),
            "effectif": _nombre(ligne[colonne_effectif]),
            "tension": _nombre(ligne[colonne_tension]),
        }
        for cle, motif in FACTEURS.items():
            colonne = next((i for i, n in enumerate(noms) if n.startswith(motif)), None)
            entree[cle] = _nombre(ligne[colonne]) if colonne is not None else None
        resultat[str(code).strip()] = entree
    return resultat


def _tableau_b(feuille) -> dict[str, dict]:
    lignes = _lignes(feuille)
    entete = next(i for i, l in enumerate(lignes) if _cle(l[0]) == "fap 228")
    resultat = {}
    for ligne in lignes[entete + 1 :]:
        code = ligne[0]
        if not code or not re.fullmatch(r"[A-Z][A-Z0-9]{2}\d{2}", str(code).strip()):
            continue

        def texte(valeur):
            valeur = None if valeur is None else str(valeur).strip()
            return None if valeur in (None, "", "n.d", "n.d.") else valeur

        resultat[str(code).strip()] = {
            "libelle": texte(ligne[1]),
            "effectif": _nombre(ligne[2]),
            "lien_formation_emploi_discret": _nombre(ligne[3]),
            "diplome_frequent": texte(ligne[4]),
            "specialite_frequente": texte(ligne[5]),
            "part_diplome_pct": _nombre(ligne[6]),
            "salaire_median": _nombre(ligne[7]),
        }
    return resultat


def lire_resume(chemin: Path, fap: list[dict]) -> dict:
    """Lit le classeur de résultats. `fap` : lignes de la nomenclature (pour relier domaines et codes)."""
    domaines_fap22 = {_cle(l["libelle_fap22"]): l["code_fap22"] for l in fap}
    classeur = _classeur(Path(chemin))
    manquantes = [n for n in ("Graphique 1", "Graphique 2", "Tableau 1", "Tableau A", "Tableau B") if n not in classeur.sheetnames]
    if manquantes:
        raise ValueError(f"Feuilles absentes du classeur de tensions : {manquantes}")

    instantane = _instantane(classeur["Tableau A"], "code fap")
    instantane.update(_instantane(classeur["Tableau 1"], "fap228"))   # le tableau 1 (30 plus tendus) prime
    fiches = _tableau_b(classeur["Tableau B"])

    familles = []
    for code in sorted(set(instantane) | set(fiches)):
        ligne = {"code_fap228": code, "annee": 2025}
        ligne.update({cle: None for cle in ("rang_tension", "tension", *FACTEURS)})
        ligne.update(instantane.get(code, {}))
        fiche = fiches.get(code, {})
        ligne["effectif"] = ligne.get("effectif") or fiche.get("effectif")
        for cle in ("lien_formation_emploi_discret", "diplome_frequent", "specialite_frequente", "part_diplome_pct", "salaire_median"):
            ligne[cle] = fiche.get(cle)
        familles.append(ligne)

    resume = {
        "national": _national(classeur["Graphique 1"]),
        "domaines": _domaines(classeur["Graphique 2"], domaines_fap22),
        "familles": familles,
    }
    log.info(
        "Tensions : %s annees nationales, %s points domaine, %s familles (dont %s avec tension 2025)",
        len(resume["national"]), len(resume["domaines"]), len(familles), sum(1 for f in familles if f["tension"] is not None),
    )
    return resume
