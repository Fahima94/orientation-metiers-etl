"""Test de fumée de l'application : elle démarre et affiche les trois écrans sans erreur."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from orientation_etl import load  # noqa: E402
from orientation_etl.sources import insersup, specialites  # noqa: E402

from test_insersup import REELLES as INSERSUP  # noqa: E402
from test_requetes import FORMATIONS  # noqa: E402
from test_specialites import FABRIQUEES, MATHS, PC  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app" / "explorer.py")


@pytest.fixture
def base(tmp_path, monkeypatch):
    chemin = tmp_path / "app.sqlite"
    connexion = load.connecter(chemin)
    load.ecrire_specialites(connexion, specialites.lire_enregistrements(FABRIQUEES))
    load.ecrire_insertion(connexion, insersup.lire_enregistrements(INSERSUP))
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


def test_cartes_annee_de_sortie_et_recrutement(base):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.selectbox(key="spe_a").select(MATHS).run()
    app.selectbox(key="spe_b").select(PC).run()
    app.selectbox(key="annee_bac").select(2028).run()
    textes = " ".join(m.value for m in app.markdown)
    assert not app.exception
    assert "2031 (BUT)" in textes
    assert "**7 sur 10** ont un emploi 18 mois après" in textes  # BUT : 68,97 % à 18 mois, promo 2024


def test_mon_dossier(base):
    import sqlite3

    connexion = sqlite3.connect(base)
    connexion.execute("UPDATE formation SET pct_sansmention=35, pct_ab=45, pct_b=17, pct_tb=3, pct_tbf=0, latitude=48.79, longitude=2.33 WHERE cod_aff_form='1'")
    connexion.commit()
    connexion.close()
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.slider(key="moyenne").set_value(13.0).run()
    app.text_input(key="mot_dossier").input("informatique").run()
    assert not app.exception
    assert any("assez bien" in m.value for m in app.markdown)
    assert len(app.dataframe) >= 1
