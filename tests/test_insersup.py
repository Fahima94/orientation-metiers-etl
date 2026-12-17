import pytest

from orientation_etl import debouches, load
from orientation_etl.sources import insersup

# Lignes réelles de l'API InserSup (niveau national, diffusion 2026_S2), copiées telles quelles :
# « promo » en liste, « nd » quand la valeur n'est pas encore publiée.
REELLES = [
    {"promo": ["2024"], "type_diplome_long": "Master LMD", "diplome": "2500164", "libelle_diplome": "INFORMATIQUE",
     "nb_sortants_12": 3200, "tx_sortants_en_emploi_sal_fr_12": "64.41", "salaire_q2_12": "nd", "nb_sortants_18": 3200,
     "tx_sortants_en_emploi_sal_fr_18": "66.28", "tx_sortants_en_emploi_stable_18": "86.94", "salaire_q2_18": "nd",
     "part_cadres_18": "nd", "naf_top1_18": "nd", "part_top1_18": "nd"},
    {"promo": ["2023"], "type_diplome_long": "Master LMD", "diplome": "2500164", "libelle_diplome": "INFORMATIQUE",
     "nb_sortants_12": 3522, "tx_sortants_en_emploi_sal_fr_12": "70.58", "salaire_q2_12": "2550", "nb_sortants_18": 3522,
     "tx_sortants_en_emploi_sal_fr_18": "72.54", "tx_sortants_en_emploi_stable_18": "92.17", "salaire_q2_18": "2550",
     "part_cadres_18": "85.05", "naf_top1_18": "620 - Programmation, conseil et autres activités informatiques", "part_top1_18": "50.12"},
    {"promo": ["2024"], "type_diplome_long": "Licence générale", "diplome": "2300030", "libelle_diplome": "INFORMATIQUE",
     "nb_sortants_12": 468, "tx_sortants_en_emploi_sal_fr_12": "38.03", "salaire_q2_12": "nd", "nb_sortants_18": 468,
     "tx_sortants_en_emploi_sal_fr_18": "33.76", "tx_sortants_en_emploi_stable_18": "68.99", "salaire_q2_18": "nd",
     "part_cadres_18": "nd", "naf_top1_18": "nd", "part_top1_18": "nd"},
    {"promo": ["2023"], "type_diplome_long": "Licence générale", "diplome": "2300030", "libelle_diplome": "INFORMATIQUE",
     "nb_sortants_12": 387, "tx_sortants_en_emploi_sal_fr_12": "39.28", "salaire_q2_12": "1830", "nb_sortants_18": 387,
     "tx_sortants_en_emploi_sal_fr_18": "39.28", "tx_sortants_en_emploi_stable_18": "71.05", "salaire_q2_18": "1800",
     "part_cadres_18": "17.11", "naf_top1_18": "620 - Programmation, conseil et autres activités informatiques", "part_top1_18": "25.0"},
    {"promo": ["2025"], "type_diplome_long": "Bachelor universitaire de technologie", "diplome": "all",
     "libelle_diplome": "Tout bachelor universitaire de technologie", "nb_sortants_12": 14402,
     "tx_sortants_en_emploi_sal_fr_12": "62.32", "salaire_q2_12": "nd", "nb_sortants_18": None,
     "tx_sortants_en_emploi_sal_fr_18": None, "tx_sortants_en_emploi_stable_18": None, "salaire_q2_18": None},
    {"promo": ["2024"], "type_diplome_long": "Bachelor universitaire de technologie", "diplome": "all",
     "libelle_diplome": "Tout bachelor universitaire de technologie", "nb_sortants_12": 11347,
     "tx_sortants_en_emploi_sal_fr_12": "68.4", "salaire_q2_12": "nd", "nb_sortants_18": 11347,
     "tx_sortants_en_emploi_sal_fr_18": "68.97", "tx_sortants_en_emploi_stable_18": "70.2", "salaire_q2_18": "nd"},
]

# Lignes fabriquées (chiffres inventés) pour les cas de rapprochement.
FABRIQUEES = [
    {"promo": "2023", "type_diplome_long": "Licence générale", "diplome": "1", "libelle_diplome": "STAPS : ENTRAINEMENT SPORTIF",
     "nb_sortants_18": 100, "tx_sortants_en_emploi_sal_fr_18": "50"},
    {"promo": "2023", "type_diplome_long": "Licence générale", "diplome": "2", "libelle_diplome": "STAPS : MANAGEMENT DU SPORT",
     "nb_sortants_18": 300, "tx_sortants_en_emploi_sal_fr_18": "60"},
    {"promo": "2023", "type_diplome_long": "Master LMD", "diplome": "3", "libelle_diplome": "DROIT : DROIT PRIVE",
     "nb_sortants_18": 900, "tx_sortants_en_emploi_sal_fr_18": "70"},
    {"promo": "2023", "type_diplome_long": "Master LMD", "diplome": "4", "libelle_diplome": "DROIT",
     "nb_sortants_18": 400, "tx_sortants_en_emploi_sal_fr_18": "65"},
]


def test_lecture_valeurs_absentes_et_promo_en_liste():
    lignes = {(l["promo"], l["type_diplome"]): l for l in insersup.lire_enregistrements(REELLES)}
    master_2024 = lignes[(2024, "Master LMD")]
    assert master_2024["tx_emploi_sal_18"] == 66.28
    assert master_2024["salaire_median_18"] is None  # « nd »
    assert lignes[(2023, "Master LMD")]["salaire_median_18"] == 2550


@pytest.fixture
def base(tmp_path):
    connexion = load.connecter(tmp_path / "insersup.sqlite")
    load.ecrire_insertion(connexion, insersup.lire_enregistrements(REELLES + FABRIQUEES))
    yield connexion
    connexion.close()


def test_licence_affiche_licence_et_master(base):
    etapes = debouches.debouches_pour_type(base, "Licence Informatique")
    assert [e["etape"] for e in etapes] == ["Si tu t'arrêtes après la licence", "Après un master du même domaine"]
    licence, master = etapes
    assert (licence["tx_emploi"], licence["promo_emploi"]) == (33.76, 2024)
    assert (master["tx_emploi"], master["promo_emploi"]) == (66.28, 2024)


def test_salaire_pris_dans_la_derniere_promo_renseignee(base):
    master = debouches.debouches_pour_type(base, "Licence Informatique")[1]
    assert (master["salaire_median"], master["promo_salaire"]) == (2550, 2023)
    assert master["secteur"].startswith("620")


def test_but_se_replie_sur_12_mois_si_18_absent(base):
    but = debouches.debouches_pour_type(base, "BUT Production")[0]
    assert but["mois"] == 18 and but["promo_emploi"] == 2024  # 2025 n'a que 12 mois, 2024 a 18 mois
    assert but["tx_emploi"] == 68.97


def test_parcours_prend_le_plus_suivi(base):
    # « STAPS » -> « STAPS : ... » : même licence, parcours le plus suivi
    assert debouches.trouver_libelle(base, "Licence générale", "STAPS") == "STAPS : MANAGEMENT DU SPORT"


def test_master_avec_domaine_et_libelle_exact(base):
    assert debouches.trouver_libelle(base, "Master LMD", "DROIT") == "DROIT"


def test_rien_plutot_qu_un_chiffre_faux(base):
    assert debouches.debouches_pour_type(base, "PASS") == []
    assert debouches.debouches_pour_type(base, "Licence L.AS") == []
    assert debouches.debouches_pour_type(base, "Licence Histoire") == []  # absent de la base de test
    assert debouches.debouches_pour_type(base, "Ecoles d'ingénieurs") == []  # type absent de la base de test


def test_qui_embauche_et_stabilite(base):
    master = debouches.debouches_pour_type(base, "Licence Informatique")[1]
    assert master["tx_emploi_stable"] == 86.94  # promo 2024
    assert master["secteurs"][0] == ("Programmation, conseil et autres activités informatiques", 50.12)
    assert master["promo_secteurs"] == 2023
