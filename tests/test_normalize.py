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
