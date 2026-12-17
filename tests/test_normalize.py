from orientation_etl.normalize import cle_libelle, type_formation_normalise


def test_cle_retire_prefixe_et_accents():
    assert cle_libelle("BTS - Services - Support à l'action managériale") == cle_libelle(
        "support a l action manageriale"
    )


def test_cle_developpe_les_sigles():
    assert "informatique" in cle_libelle("BTS SIO")


def test_famille_de_formation():
    assert type_formation_normalise("BTS - BTSA - BTSM") == "bts"
    assert type_formation_normalise("BTS - Services - Commerce") == "bts"
    assert type_formation_normalise("BUT - Informatique") == "but"
    assert type_formation_normalise("CPGE - ECG") == "cpge"


def test_prefixe_retire_meme_avec_ponctuation():
    assert cle_libelle("Licence - Droit") == cle_libelle("Droit")
    assert cle_libelle("DUT - Génie civil") == "genie civil"


def test_prefixe_le_plus_long_gagne():
    # "bts - services - " doit etre retire en entier, pas seulement "bts - "
    assert cle_libelle("BTS - Services - Tourisme") == "tourisme"


def test_pas_de_coupe_au_milieu_d_un_mot():
    # "but" ne doit pas etre retire de "butineur"
    assert cle_libelle("Butineur").startswith("butineur")
