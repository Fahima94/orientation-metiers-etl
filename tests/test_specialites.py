import json

import pytest

from orientation_etl import load, requetes
from orientation_etl.sources import specialites

# Lignes réelles de l'API (bac 2021), copiées telles quelles : doublette en liste.
REELLES = [
    {"annee_du_bac": "2021", "doublette": ["Art", "Art"], "formation": "Licence Sciences politiques", "voeux": 0, "propositions_d_admissions": 0.0, "acceptations": 0},
    {"annee_du_bac": "2021", "doublette": ["Art", "Histoire-Géographie, Géopolitique et Sciences politiques"], "formation": "Licence Sciences de gestion", "voeux": 15, "propositions_d_admissions": 6.0, "acceptations": 2},
    {"annee_du_bac": "2021", "doublette": ["Art", "Humanités, Littérature et Philosophie"], "formation": "Licence Archéologie, Ethno, Préhistoire, Anthropologie", "voeux": 79, "propositions_d_admissions": 35.0, "acceptations": 11},
]

MATHS = "Mathématiques Spécialité"
PC = "Physique-Chimie Spécialité"
SES = "Sciences Economiques et Sociales Spécialité"

# Jeu de test fabriqué (chiffres inventés) pour vérifier les calculs de la vue.
FABRIQUEES = [
    {"annee_du_bac": "2024", "doublette": [PC, MATHS], "formation": "Ensemble des bacheliers", "voeux": 1000, "propositions_d_admissions": 990, "acceptations": 900},
    {"annee_du_bac": "2024", "doublette": [MATHS, PC], "formation": "BUT Production", "voeux": 200, "propositions_d_admissions": 150, "acceptations": 60},
    {"annee_du_bac": "2024", "doublette": [MATHS, PC], "formation": "Licence Physique", "voeux": 20, "propositions_d_admissions": 19, "acceptations": 5},
    {"annee_du_bac": "2024", "doublette": [MATHS, SES], "formation": "Ensemble des bacheliers", "voeux": 500, "propositions_d_admissions": 490, "acceptations": 450},
    {"annee_du_bac": "2024", "doublette": [MATHS, SES], "formation": "BUT Production", "voeux": 100, "propositions_d_admissions": 50, "acceptations": 20},
]


def test_lit_les_lignes_reelles():
    lignes = specialites.lire_enregistrements(REELLES)
    assert len(lignes) == 3
    gestion = next(l for l in lignes if l["type_formation"] == "Licence Sciences de gestion")
    assert gestion["annee"] == 2021
    assert (gestion["specialite_1"], gestion["specialite_2"]) == ("Art", "Histoire-Géographie, Géopolitique et Sciences politiques")
    assert (gestion["voeux"], gestion["propositions"], gestion["acceptations"]) == (15, 6, 2)


@pytest.mark.parametrize(
    "valeur, attendu",
    [
        (["Physique", "Maths"], ("Maths", "Physique")),
        ("Arts&Arts", ("Arts", "Arts")),
        ("Maths;Physique", ("Maths", "Physique")),
        ("Arts", ("Arts", "Arts")),
        (["A", "B", "C"], None),
        (None, None),
    ],
)
def test_doublette_normalisee(valeur, attendu):
    assert specialites._doublette(valeur) == attendu


def test_meme_doublette_dans_les_deux_ordres_est_additionnee():
    lignes = specialites.lire_enregistrements(
        [
            {"annee_du_bac": "2024", "doublette": ["B", "A"], "formation": "X", "voeux": 3, "propositions_d_admissions": 1, "acceptations": 1},
            {"annee_du_bac": "2024", "doublette": ["A", "B"], "formation": "X", "voeux": 2, "propositions_d_admissions": 1, "acceptations": 0},
        ]
    )
    assert len(lignes) == 1 and lignes[0]["voeux"] == 5


def test_lignes_incompletes_ignorees():
    assert specialites.lire_enregistrements([{"doublette": ["A", "B"], "formation": "X"}]) == []


def test_lire_fichier_export(tmp_path):
    chemin = tmp_path / "specialites.json"
    chemin.write_text(json.dumps(REELLES), encoding="utf-8")
    assert len(specialites.lire(chemin)) == 3


@pytest.fixture
def base(tmp_path):
    connexion = load.connecter(tmp_path / "test.sqlite")
    load.ecrire_specialites(connexion, specialites.lire_enregistrements(FABRIQUEES))
    yield connexion
    connexion.close()


def test_vue_calcule_parts_et_taux(base):
    lignes = requetes.formations_pour_doublette(base, PC, MATHS, 2024)
    assert [l["type_formation"] for l in lignes] == ["BUT Production", "Licence Physique"]
    but = lignes[0]
    assert but["candidats_doublette"] == 1000
    assert but["part_doublette_pct"] == 20.0          # 200 / 1000
    assert but["taux_proposition_pct"] == 75.0        # 150 / 200
    assert but["taux_proposition_tous_pct"] == 66.7   # (150 + 50) / (200 + 100)
    assert but["effectif_faible"] == 0
    assert lignes[1]["effectif_faible"] == 1          # 20 vœux : trop peu pour conclure


def test_ensemble_des_bacheliers_exclu_de_la_vue(base):
    lignes = requetes.formations_pour_doublette(base, MATHS, SES, 2024)
    assert all(l["type_formation"] != "Ensemble des bacheliers" for l in lignes)


def test_sens_inverse_formation_vers_doublettes(base):
    lignes = requetes.doublettes_pour_formation(base, "BUT Production", 2024)
    assert [(l["specialite_1"], l["specialite_2"]) for l in lignes] == [(MATHS, PC), (MATHS, SES)]


def test_listes_pour_les_menus(base):
    assert requetes.specialites_disponibles(base) == [MATHS, PC, SES]
    assert requetes.annees_specialites(base) == [2024]
    assert "Ensemble des bacheliers" not in requetes.types_de_formation(base)
    assert requetes.etat_base(base) == {"specialites": True, "formations": False, "metiers": False, "insertion": False}


def test_rechargement_remplace_sans_doublon(base):
    load.ecrire_specialites(base, specialites.lire_enregistrements(FABRIQUEES))
    assert base.execute("SELECT COUNT(*) FROM specialite_formation").fetchone()[0] == 5
