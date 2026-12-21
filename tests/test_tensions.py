from pathlib import Path

import pytest
from openpyxl import Workbook

from orientation_etl.load import connecter, ecrire_tensions
from orientation_etl.sources.tensions import lire_resume
from orientation_etl.tendances import qualifier

REEL = Path("/mnt/user-data/uploads/431bbf9d-Dares_R_sultats_donn_es_Les_tensions_sur_le_march__du_travail_en_2025.xlsx")
FAP = [{"code_fap22": "M", "libelle_fap22": "Informatique et télécommunications"}, {"code_fap22": "U", "libelle_fap22": "Communication, information, art et spectacle"}]


def serie(valeurs, debut=2011):
    return {debut + i: v for i, v in enumerate(valeurs)}


# ------------------------------------------------------------------ qualification
def test_tension_durable():
    # tendu presque tout le temps et toujours haut
    resultat = qualifier(serie([0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.5, 1.6, 1.6, 1.5, 1.5]))
    assert resultat["etiquette_cle"] == "durable"


def test_tension_qui_retombe_cas_informatique():
    # tendu 14 ans sur 15, pic 1,82 en 2018, 0,47 en 2025 (donnees Dares reelles, domaine M)
    valeurs = [0.87, 0.9, 0.95, 1.0, 1.2, 1.5, 1.7, 1.82, 1.7, 1.4, 1.5, 1.56, 1.6, 1.2, 0.47]
    resultat = qualifier(serie(valeurs))
    assert resultat["etiquette_cle"] == "retombe"
    assert resultat["annee_pic"] == 2018


def test_tension_en_recul_mais_encore_tendue():
    valeurs = [0.0, 0.1, 0.1, 0.2, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 2.0, 2.0, 2.0, 1.5, 1.0]
    assert qualifier(serie(valeurs))["etiquette_cle"] == "recul"


def test_tension_recente_et_jamais_tendu():
    assert qualifier(serie([-0.3] * 12 + [0.2, 0.6, 0.9]))["etiquette_cle"] == "recente"
    assert qualifier(serie([-1.0] * 15))["etiquette_cle"] == "aucune"


def test_serie_trop_courte():
    assert qualifier({2024: 0.5, 2025: 0.6}) is None


# ------------------------------------------------------------------ classeur Dares
def test_classeur_minimal(tmp_path):
    classeur = Workbook()
    classeur.active.title = "Lisez-moi"
    g1 = classeur.create_sheet("Graphique 1")
    g1.append(["Graphique 1 : ..."])
    g1.append([None, "Tensions", "Intensité des embauches", "Manque de main-d'œuvre disponible", "Non-durabilité de l'emploi", "Lien formation-emploi", "Conditions de travail contraignantes", "Inadéquation géographique", "Non-attractivité salariale"])
    g1.append([2024, 0.469, 0.427, 0.194, -0.275, -0.002, -0.163, -0.312, 0.05])
    g2 = classeur.create_sheet("Graphique 2")
    g2.append(["Grands domaines professionnels", 2024, 2025])
    g2.append(["Informatique et télécommunications", 0.82, 0.47])
    g2.append(["Industrie", 1.37, 0.97])          # agregat : ignore
    t1 = classeur.create_sheet("Tableau 1")
    t1.append(["Tableau 1 : top"])
    t1.append(["Rang selon le niveau de tension", "FAP228", "Libellé FAP228", "Effectif en emploi", "Tension", "Intensité d'embauche", "Manque de main-d’œuvre disponible", "Non-durabilité de l'emploi", "Lien formation-emploi", "Conditions de travail contraignantes", "Inadéquation géographique", "Non-attractivité salariale"])
    t1.append([1, "G1X72", "Techniciens maintenance", 107500, 3.964, 5, 5, 1, 4, 3, 2, "n.d"])
    ta = classeur.create_sheet("Tableau A")
    ta.append(["Tableau A"])
    ta.append(["Rang selon le niveau de tension", "Code FAP", "Métiers", "Effectif en emploi", "Tension (valeur)", "Tension (discret)", "Intensité d'embauche ", "Manque de main-d’œuvre disponible ", "Non-durabilité de l'emploi ", "Lien formation-emploi ", "Conditions de travail contraignantes ", "Inadéquation géographique"])
    ta.append([190, "L0X60", "Secrétaires", 769700, -0.783, 1, 1, 3, 3, 3, 1, 1])
    tb = classeur.create_sheet("Tableau B")
    tb.append(["Tableau B"])
    tb.append([None])
    tb.append(["FAP 228", "Libellé", "Effectif", "Lien formation-emploi - discret", "Diplôme", "Spécialité", "Part", "Salaire médian"])
    tb.append(["QAX01", "Cadres", 1000, "3", "n.d.", "n.d.", "n.d.", "2500"])     # code FAP commencant par Q
    chemin = tmp_path / "t.xlsx"
    classeur.save(chemin)

    resume = lire_resume(chemin, FAP)
    assert resume["national"][0]["non_durabilite"] == -0.275
    assert [(d["code_fap22"], d["annee"]) for d in resume["domaines"]] == [("M", 2024), ("M", 2025)]
    par_code = {f["code_fap228"]: f for f in resume["familles"]}
    assert par_code["G1X72"]["tension"] == 3.964 and par_code["G1X72"]["non_attractivite_salariale"] is None
    assert par_code["L0X60"]["rang_tension"] == 190 and par_code["L0X60"]["tension"] == -0.783
    assert par_code["QAX01"]["salaire_median"] == 2500 and par_code["QAX01"]["diplome_frequent"] is None


def test_feuilles_absentes(tmp_path):
    classeur = Workbook()
    classeur.active.title = "Lisez-moi"
    chemin = tmp_path / "x.xlsx"
    classeur.save(chemin)
    with pytest.raises(ValueError):
        lire_resume(chemin, FAP)


def test_classeur_reel_si_present(tmp_path):
    if not REEL.exists() or not Path("/tmp/fap2021.csv").exists():
        pytest.skip("fichiers reels absents")
    from orientation_etl.sources.fap import lire_csv

    resume = lire_resume(REEL, lire_csv("/tmp/fap2021.csv"))
    assert len(resume["national"]) == 15
    assert len({d["code_fap22"] for d in resume["domaines"]}) == 21
    avec_tension = [f for f in resume["familles"] if f["tension"] is not None]
    assert len(avec_tension) == 59
    maintenance = {d["annee"]: d["tension"] for d in resume["domaines"] if d["code_fap22"] == "G"}
    assert qualifier(maintenance)["etiquette_cle"] == "durable"
    informatique = {d["annee"]: d["tension"] for d in resume["domaines"] if d["code_fap22"] == "M"}
    assert qualifier(informatique)["etiquette_cle"] == "retombe"
    assert qualifier({d["annee"]: d["tension"] for d in resume["domaines"] if d["code_fap22"] == "U"})["etiquette_cle"] == "aucune"


def test_ecriture_en_base(tmp_path):
    connexion = connecter(tmp_path / "t.sqlite")
    try:
        resume = {
            "national": [{"annee": 2025, "tension": 0.15, **{k: None for k in ("intensite_embauche", "manque_main_oeuvre", "non_durabilite", "lien_formation_emploi", "conditions_contraignantes", "inadequation_geographique", "non_attractivite_salariale")}}],
            "domaines": [{"code_fap22": "M", "annee": 2025, "tension": 0.47}],
            "familles": [],
        }
        assert ecrire_tensions(connexion, resume) == {"national": 1, "domaines": 1, "familles": 0}
        assert ecrire_tensions(connexion, resume)["domaines"] == 1      # relance : pas de doublons
        assert connexion.execute("SELECT COUNT(*) FROM tension_domaine").fetchone()[0] == 1
    finally:
        connexion.close()
