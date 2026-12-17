"""Test de fumée de l'application : elle démarre et affiche les trois écrans sans erreur."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from orientation_etl import load  # noqa: E402
from orientation_etl.sources import specialites  # noqa: E402

from test_requetes import FORMATIONS  # noqa: E402
from test_specialites import FABRIQUEES, MATHS, PC  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app" / "explorer.py")


@pytest.fixture
def base(tmp_path, monkeypatch):
    chemin = tmp_path / "app.sqlite"
    connexion = load.connecter(chemin)
    load.ecrire_specialites(connexion, specialites.lire_enregistrements(FABRIQUEES))
    connexion.executemany(
        """INSERT INTO formation (cod_aff_form, session, libelle, etablissement, commune, departement_lib,
                                  nb_places, taux_acces, tension, lien_parcoursup)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        FORMATIONS,
    )
    connexion.execute("INSERT INTO metier (code_rome, libelle) VALUES ('M1805', 'Études et développement informatique')")
    connexion.execute("INSERT INTO formation_metier (cod_aff_form, code_rome, source) VALUES ('1', 'M1805', 'rncp')")
    connexion.commit()
    connexion.close()
    monkeypatch.setenv("DB_PATH", str(chemin))
    return chemin


def test_application_demarre_et_affiche_la_doublette(base):
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    app.selectbox(key="spe_a").select(MATHS).run()
    app.selectbox(key="spe_b").select(PC).run()
    assert not app.exception
    assert any("1 000" in m.value for m in app.markdown)
    assert len(app.dataframe) >= 1


def test_recherche_de_metier(base):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.text_input(key="mot_metier").input("developpement").run()
    assert not app.exception


def test_message_clair_si_base_absente(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "absente.sqlite"))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert app.error and "introuvable" in app.error[0].value
