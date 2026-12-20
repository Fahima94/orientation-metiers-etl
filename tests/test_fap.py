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
        assert ecrire_fap_metier(connexion, [{"code_rome": "G1602", "code_fap228": "S1X40", "score": 0.9, "a_verifier": 0, "methode": "libelle", "qualification": None}]) == 1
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


# ------------------------------------------------------------ table de passage officielle
from openpyxl import Workbook  # noqa: E402

from orientation_etl.fap_rome import relier, relier_par_table  # noqa: E402
from orientation_etl.sources.fap import lire_table_passage  # noqa: E402


@pytest.fixture()
def table_xlsx(tmp_path: Path) -> Path:
    classeur = Workbook()
    classeur.active.title = "Lisez-moi"
    feuille = classeur.create_sheet("ROME_Qualif_to_FAP341")
    feuille.append(["Rome", "Qualification", "Intitulé.Rome", "FAP_2021", "Intitulé.FAP"])
    feuille.append(["J1506", None, "Soins infirmiers généralistes", "V1X80a", "Infirmiers généralistes et de prévention"])
    feuille.append(["J1506", None, "Soins infirmiers généralistes", "V1X80d", "Sages-femmes"])
    feuille.append(["M1805", "Q_9", "Études et développement informatique", "M2X91", "Chefs de projet"])
    feuille.append(["M1805", "Q_78", "Études et développement informatique", "M2X91", "Chefs de projet"])
    chemin = tmp_path / "table.xlsx"
    classeur.save(chemin)
    return chemin


def test_lecture_table_passage(table_xlsx):
    lignes = lire_table_passage(table_xlsx)
    assert len(lignes) == 4
    assert lignes[0] == {"code_rome": "J1506", "qualification": "", "code_fap341": "V1X80a"}


def test_table_passage_en_tetes_inattendus(tmp_path):
    classeur = Workbook()
    classeur.active.title = "ROME_Qualif_to_FAP341"
    classeur.active.append(["x", "y", "z", "t", "u"])
    chemin = tmp_path / "mauvaise.xlsx"
    classeur.save(chemin)
    with pytest.raises(ValueError):
        lire_table_passage(chemin)


def test_liens_exacts_regroupes_au_niveau_228(fichier, table_xlsx):
    fap = lire_csv(fichier)
    metiers = [{"code_rome": "J1506", "libelle": "x"}, {"code_rome": "M1805", "libelle": "y"}, {"code_rome": "Z9999", "libelle": "z"}]
    liens = relier_par_table(metiers, lire_table_passage(table_xlsx), fap)
    par = {(l["code_rome"], l["code_fap228"]): l for l in liens}
    # V1X80a et V1X80d appartiennent a la meme famille 228 : un seul lien
    assert set(par) == {("J1506", "V1X80"), ("M1805", "M2X91")}
    assert par[("J1506", "V1X80")]["methode"] == "table" and par[("J1506", "V1X80")]["a_verifier"] == 0
    assert par[("J1506", "V1X80")]["qualification"] is None          # toutes qualifications
    assert par[("M1805", "M2X91")]["qualification"] == "Q_78,Q_9"    # qualifications cumulees


def test_la_table_prime_sur_les_libelles(fichier, table_xlsx):
    fap = lire_csv(fichier)
    metiers = [{"code_rome": "J1506", "libelle": "Cuisinier"}, {"code_rome": "G1602", "libelle": "Cuisinier"}]
    liens = relier(metiers, fap, lire_table_passage(table_xlsx))
    par_code = {l["code_rome"]: l for l in liens}
    assert par_code["J1506"]["methode"] == "table"       # le libelle aurait donne « Cuisiniers »
    assert par_code["J1506"]["code_fap228"] == "V1X80"
    assert par_code["G1602"]["methode"] == "libelle"     # absent de la table : repli


def test_ecriture_avec_methode(fichier, tmp_path):
    connexion = connecter(tmp_path / "t.sqlite")
    try:
        lien = {"code_rome": "J1506", "code_fap228": "V1X80", "score": 1.0, "a_verifier": 0, "methode": "table", "qualification": None}
        assert ecrire_fap_metier(connexion, [lien]) == 1
        assert connexion.execute("SELECT methode FROM fap_metier").fetchone()[0] == "table"
    finally:
        connexion.close()


def test_table_reelle_dares_si_presente():
    reel = Path("/mnt/user-data/uploads/9ea01757-Dares_Table_passage_ROME_Qualif_to_FAP2021_pour_visualisation.xlsx")
    nomenclature = Path("/tmp/fap2021.csv")
    if not (reel.exists() and nomenclature.exists()):
        pytest.skip("fichiers reels absents")
    table = lire_table_passage(reel)
    fap = lire_csv(nomenclature)
    assert len({l["code_rome"] for l in table}) == 532
    connus = {l["code_fap341"] for l in fap}
    assert all(l["code_fap341"] in connus for l in table)
