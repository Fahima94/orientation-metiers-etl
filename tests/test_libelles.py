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


def test_annees_de_sortie():
    from orientation_etl.libelles import annee_bac_par_defaut, annees_de_sortie

    assert annee_bac_par_defaut(2026, 12) == 2028  # élève de première en décembre 2026
    assert annee_bac_par_defaut(2027, 3) == 2028
    assert annees_de_sortie("Licence Informatique", 2028) == "2031 (licence) · 2033 (master)"
    assert annees_de_sortie("BUT Production", 2028) == "2031 (BUT)"
    assert annees_de_sortie("CPGE S", 2028) == "2033 (prépa + école)"
    assert annees_de_sortie("D.E  social", 2028) == "2031 (diplôme d'État)"
    assert annees_de_sortie("Licence L.AS", 2028) == "2033 (études de santé)"
    assert annees_de_sortie("Autres formations", 2028) is None


def test_salaire_horaire():
    from orientation_etl.libelles import fois_le_smic, salaire_horaire

    assert salaire_horaire(2650) == 17.47  # 2 650 € net / 151,67 h
    assert fois_le_smic(17.47) == 1.8
    assert salaire_horaire(None) is None


def test_mention_estimee_prudente():
    from orientation_etl.libelles import mention_estimee

    assert mention_estimee(15.2) == 2  # bien
    assert mention_estimee(15.2, [12.5, 13.5]) == 1  # spés à 13 : on retient la plus prudente, assez bien
    assert mention_estimee(16.0) == 3
    assert mention_estimee(11.0) == 0
    assert mention_estimee(9.5) is None


def test_part_admis_comparables():
    from orientation_etl.libelles import niveau_profil, part_admis_comparables

    # vraie ligne : BUT GEII, IUT de Cachan, 2025 (35 / 45 / 17 / 3 / 0)
    but = {"pct_sansmention": 35, "pct_ab": 45, "pct_b": 17, "pct_tb": 3, "pct_tbf": 0}
    assert part_admis_comparables(but, 0) == 35.0
    assert part_admis_comparables(but, 1) == 80.0
    assert niveau_profil(80.0)[0] == "🟢"
    assert niveau_profil(35.0)[0] == "🟡"
    assert niveau_profil(3.0)[0] == "🔴"
    assert part_admis_comparables({}, 2) is None
