from orientation_etl.config import Settings
from orientation_etl.match import joindre

CERTIFICATIONS = [
    {"numero_fiche": "RNCP11106", "intitule": "Management des organisations spécialité Qualité-Sécurité-Environnement", "abrege": "Licence professionnelle"},
    {"numero_fiche": "RNCP37537", "intitule": "Support à l'action managériale", "abrege": "BTS"},
]

ONISEP = [
    {"id_formation": "FOR.1", "libelle": "support a l action manageriale", "type_formation": "BTS", "code_certif": "RNCP37537"},
    {"id_formation": "FOR.2", "libelle": "management des organisations qualite securite environnement", "type_formation": "Licence professionnelle", "code_certif": "0"},
]


def _formations():
    return [
        {"cod_aff_form": "1", "libelle": "BTS - Services - Support à l'action managériale"},
        {"cod_aff_form": "2", "libelle": "Licence pro - Management des organisations - QSE"},
        {"cod_aff_form": "3", "libelle": "Diplôme d'ingénieur - Génie des procédés"},
    ]


def test_jointure_par_code_rncp_onisep():
    valides, revue = joindre(_formations(), ONISEP, CERTIFICATIONS, Settings(match_auto=0.92, match_review=0.75))
    par_formation = {ligne["cod_aff_form"]: ligne for ligne in valides}
    assert par_formation["1"]["numero_fiche"] == "RNCP37537"
    assert par_formation["1"]["methode"] == "onisep_code_rncp"


def test_code_rncp_zero_naffecte_pas_le_rattachement():
    valides, _ = joindre(_formations()[:2], ONISEP, CERTIFICATIONS, Settings(match_auto=0.92, match_review=0.75))
    assert all(ligne["numero_fiche"] != "0" for ligne in valides)


def test_ligne_sans_candidat_part_en_revue():
    _, revue = joindre([_formations()[2]], ONISEP, CERTIFICATIONS, Settings(match_auto=0.99, match_review=0.99))
    assert revue and revue[0]["cod_aff_form"] == "3"
