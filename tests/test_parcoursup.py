"""Lecture de l'export Parcoursup, sur une vraie ligne de la session 2025."""

from orientation_etl.sources import parcoursup

# Ligne réelle (API MESR, session 2025), réduite aux colonnes lues par la chaîne.
EN_TETE = [
    "session", "cod_aff_form", "form_lib_voe_acc", "lib_for_voe_ins", "fil_lib_voe_acc", "lib_comp_voe_ins",
    "fili", "g_ea_lib_vx", "ville_etab", "dep_lib", "capa_fin", "taux_acces_ens", "voe_tot", "prop_tot", "acc_tot",
    "pct_sansmention", "pct_ab", "pct_b", "pct_tb", "pct_tbf", "pct_bg", "g_olocalisation_des_formations", "lien_form_psup",
]
LIGNE = [
    "2025", "25184", "Formations des écoles d'ingénieurs",
    "Formation d'ingénieur Bac + 5 - Cycle Préparatoire Intégré - Spécialité Généraliste, BTP, Informatique, Systèmes embarqués",
    "Formation d'ingénieur Bac + 5", "CESI Ecole d'Ingénieurs - Formation d'ingénieur Bac + 5", "Ecole d'Ingénieur",
    "CESI Campus de Reims", "Reims", "Marne", "42", "53", "722", "105", "26",
    "33.0", "54.0", "12.0", "0.0", "0.0", "92.0", "49.2316, 4.01244",
    "https://dossierappel.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod=25184&typeBac=0&originePc=0",
]


def _ecrire(tmp_path, en_tete, ligne):
    chemin = tmp_path / "voeux.csv"
    chemin.write_text(";".join(en_tete) + "\n" + ";".join(ligne) + "\n", encoding="utf-8")
    return chemin


def test_le_libelle_est_le_nom_precis_pas_la_categorie(tmp_path):
    formation = parcoursup.lire_voeux(_ecrire(tmp_path, EN_TETE, LIGNE), 2025)[0]
    assert formation["libelle"].startswith("Formation d'ingénieur Bac + 5 - Cycle Préparatoire Intégré")
    assert "informatique" in formation["cle_libelle"]


def test_categorie_en_repli_si_le_nom_precis_manque(tmp_path):
    en_tete = [c for c in EN_TETE if c != "lib_for_voe_ins"]
    ligne = [v for c, v in zip(EN_TETE, LIGNE) if c != "lib_for_voe_ins"]
    formation = parcoursup.lire_voeux(_ecrire(tmp_path, en_tete, ligne), 2025)[0]
    assert formation["libelle"] == "Formations des écoles d'ingénieurs"


def test_chiffres_profil_coordonnees_et_lien(tmp_path):
    formation = parcoursup.lire_voeux(_ecrire(tmp_path, EN_TETE, LIGNE), 2025)[0]
    assert (formation["nb_places"], formation["taux_acces"], formation["nb_admis"]) == (42, 53, 26)
    assert (formation["pct_sansmention"], formation["pct_ab"]) == (33.0, 54.0)
    assert (formation["latitude"], formation["longitude"]) == (49.2316, 4.01244)
    assert formation["lien_parcoursup"].startswith("https://dossierappel.parcoursup.fr/")
