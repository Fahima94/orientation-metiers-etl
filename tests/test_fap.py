from pathlib import Path

import pytest

from orientation_etl.fap_rome import SEUIL_CONFIANCE, rapprocher
from orientation_etl.load import connecter, ecrire_fap, ecrire_fap_metier
from orientation_etl.sources.fap import lire_csv

ENTETE = "Code FAP 22;Intitulé FAP 22;Code FAP 86;Intitulé FAP 86;Code FAP 228;Intitulé FAP 228;Code FAP 341;Intitulé FAP 341\n"
LIGNES = [
    "V;Santé;V1X;Infirmiers, sages-femmes;V1X80;Infirmiers et sages-femmes;V1X80a;Infirmiers généralistes et de prévention",
    "V;Santé;V1X;Infirmiers, sages-femmes;V1X80;Infirmiers et sages-femmes;V1X80d;Sages-femmes",
    "M;Informatique;M2X;Ingénieurs de l'informatique;M2X91;Chefs de projet et directeurs de service informatique;M2X91;Chefs de projet et directeurs de service informatique",
    "S;Hôtellerie;S1X;Cuisiniers;S1X40;Cuisiniers;S1X40;Cuisiniers",
]


@pytest.fixture()
def fichier(tmp_path: Path) -> Path:
    chemin = tmp_path / "fap.csv"
    chemin.write_text(ENTETE + "\n".join(LIGNES) + "\n", encoding="utf-8-sig")
    return chemin


def test_lecture_csv_avec_bom(fichier):
    lignes = lire_csv(fichier)
    assert len(lignes) == 4
    assert lignes[0]["code_fap228"] == "V1X80"
    assert lignes[0]["libelle_fap341"].startswith("Infirmiers généralistes")


def test_colonnes_manquantes(tmp_path):
    mauvais = tmp_path / "x.csv"
    mauvais.write_text("a;b\n1;2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        lire_csv(mauvais)


def test_rapprochement_et_score(fichier):
    fap = lire_csv(fichier)
    metiers = [
        {"code_rome": "J1506", "libelle": "Soins infirmiers généralistes"},
        {"code_rome": "M1805", "libelle": "Chef de projet informatique"},
        {"code_rome": "G1602", "libelle": "Cuisinier"},
        {"code_rome": "X9999", "libelle": "Dresseur de licornes"},
    ]
    liens = {lien["code_rome"]: lien for lien in rapprocher(metiers, fap)}
    assert liens["J1506"]["code_fap228"] == "V1X80"
    assert liens["G1602"]["code_fap228"] == "S1X40"
    assert "X9999" not in liens  # pas de lien plutot qu'un lien douteux
    for lien in liens.values():
        assert lien["a_verifier"] == (1 if lien["score"] < SEUIL_CONFIANCE else 0)


def test_pas_de_faux_ami_connu():
    """Regression : « Direction de projets informatiques » ne doit pas aller chez les agents immobiliers."""
    fap = [
        {"libelle_fap341": "Cadres agents immobiliers", "libelle_fap228": "Cadres agents immobiliers et syndics", "code_fap228": "R4X93"},
        {"libelle_fap341": "Chefs de projet et directeurs de service informatique", "libelle_fap228": "Chefs de projet et directeurs de service informatique", "code_fap228": "M2X91"},
    ]
    liens = rapprocher([{"code_rome": "M1803", "libelle": "Direction des systèmes d'information"}, {"code_rome": "M1805", "libelle": "Direction de projets informatiques"}], fap)
    par_code = {lien["code_rome"]: lien["code_fap228"] for lien in liens}
    assert par_code.get("M1805") == "M2X91"


def test_ecriture_en_base(fichier, tmp_path):
    connexion = connecter(tmp_path / "t.sqlite")
    try:
        assert ecrire_fap(connexion, lire_csv(fichier)) == 4
        assert ecrire_fap_metier(connexion, [{"code_rome": "G1602", "code_fap228": "S1X40", "score": 0.9, "a_verifier": 0}]) == 1
        assert connexion.execute("SELECT COUNT(DISTINCT code_fap228) FROM fap").fetchone()[0] == 3
    finally:
        connexion.close()


def test_fichier_reel_dares_si_present():
    reel = Path("/tmp/fap2021.csv")
    if not reel.exists():
        pytest.skip("fichier reel absent")
    lignes = lire_csv(reel)
    assert len(lignes) == 341
    assert len({l["code_fap228"] for l in lignes}) == 228
