import pytest

from orientation_etl import load, requetes

# Base de test fabriquée : deux formations, un métier. Chiffres inventés.
FORMATIONS = [
    ("1", 2025, "BUT - Informatique", "IUT de Paris", "Paris", "Paris", 120, 18, 25.0, "https://exemple/1"),
    ("2", 2025, "BTS - Services - Services informatiques aux organisations", "Lycée Jean Macé", "Vitry-sur-Seine", "Val-de-Marne", 30, 45, 8.0, "https://exemple/2"),
]


@pytest.fixture
def base(tmp_path):
    connexion = load.connecter(tmp_path / "test.sqlite")
    connexion.executemany(
        """INSERT INTO formation (cod_aff_form, session, libelle, etablissement, commune, departement_lib,
                                  nb_places, taux_acces, tension, lien_parcoursup)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        FORMATIONS,
    )
    connexion.execute("INSERT INTO metier (code_rome, libelle) VALUES ('M1805', 'Études et développement informatique')")
    connexion.executemany(
        "INSERT INTO formation_metier (cod_aff_form, code_rome, source) VALUES (?, 'M1805', 'rncp')",
        [("1",), ("2",)],
    )
    connexion.commit()
    yield connexion
    connexion.close()


def test_recherche_insensible_aux_accents_et_a_la_casse(base):
    resultats = requetes.rechercher_formations(base, "lycee jean mace")
    assert [r["cod_aff_form"] for r in resultats] == ["2"]


def test_recherche_tous_les_mots_doivent_etre_presents(base):
    assert requetes.rechercher_formations(base, "informatique paris")[0]["cod_aff_form"] == "1"
    assert requetes.rechercher_formations(base, "informatique lyon") == []


def test_filtre_departement(base):
    resultats = requetes.rechercher_formations(base, "", departement="Val-de-Marne")
    assert [r["commune"] for r in resultats] == ["Vitry-sur-Seine"]
    assert requetes.departements(base) == ["Paris", "Val-de-Marne"]


def test_metiers_d_une_formation(base):
    assert requetes.metiers_de_formation(base, "1") == [{"code_rome": "M1805", "metier": "Études et développement informatique"}]


def test_formations_vers_un_metier(base):
    resultats = requetes.formations_vers_metier(base, "developpement")
    assert {r["cod_aff_form"] for r in resultats} == {"1", "2"}
    assert requetes.formations_vers_metier(base, "developpement", departement="Paris")[0]["cod_aff_form"] == "1"


def test_etat_base(base):
    assert requetes.etat_base(base) == {"specialites": False, "formations": True, "metiers": True, "insertion": False}
