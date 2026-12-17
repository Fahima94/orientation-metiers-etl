from orientation_etl.libelles import niveau_de_chances, sigles_du_texte, specialite_courte, sur_dix, type_lisible


def test_noms_courts_des_specialites():
    assert specialite_courte("Mathématiques Spécialité") == "Maths"
    assert specialite_courte("Humanités, Littérature et Philosophie") == "HLP"
    assert specialite_courte("Nouvelle Spécialité") == "Nouvelle"


def test_types_lisibles():
    assert type_lisible("CPGE S") == "Prépa scientifique (CPGE)"
    assert type_lisible("Licence Histoire") == "Licence Histoire"


def test_sigles_expliques():
    assert [s for s, _ in sigles_du_texte("Licence L.AS")] == ["L.AS"]
    assert [s for s, _ in sigles_du_texte("Licence avec accès santé (L.AS)")] == ["L.AS"]
    assert sigles_du_texte("Licence Histoire") == []


def test_niveaux_de_chances():
    assert niveau_de_chances(80)[0] == "🟢"
    assert niveau_de_chances(50)[0] == "🟡"
    assert niveau_de_chances(20)[0] == "🔴"
    assert niveau_de_chances(None)[0] == "⚪"


def test_sur_dix():
    assert sur_dix(73.7) == "7"
    assert sur_dix(3) == "moins d'1"
    assert sur_dix(None) == "?"
