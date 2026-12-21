-- Schema cible. Volontairement simple : SQLite, pas de dependance serveur.
-- Les tables de reference (RNCP, ROME, ONISEP) sont rechargees en bloc a chaque run.
-- Les tables de faits Parcoursup sont rechargees par session.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (
    cle         TEXT PRIMARY KEY,
    valeur      TEXT NOT NULL,
    maj_le      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ---------------------------------------------------------------- Parcoursup
CREATE TABLE IF NOT EXISTS formation (
    cod_aff_form        TEXT PRIMARY KEY,
    session             INTEGER NOT NULL,
    gta                 TEXT,
    gti                 TEXT,
    libelle             TEXT NOT NULL,
    libelle_court       TEXT,
    filiere             TEXT,
    filiere_detaillee   TEXT,
    selectivite         TEXT,
    contrat_etab        TEXT,
    cod_uai             TEXT,
    etablissement       TEXT,
    commune             TEXT,
    departement         TEXT,
    departement_lib     TEXT,
    region              TEXT,
    academie            TEXT,
    latitude            REAL,
    longitude           REAL,
    lien_parcoursup     TEXT,
    nb_places           INTEGER,
    taux_acces          INTEGER,
    pct_boursiers       REAL,
    nb_voeux            INTEGER,
    nb_propositions     INTEGER,
    nb_admis            INTEGER,
    rang_dernier_appele INTEGER,
    tension             REAL,          -- nb_voeux / nb_places
    taux_acceptation    REAL,          -- nb_admis / nb_propositions
    -- Profil des admis néo-bacheliers selon la mention au bac (en %)
    pct_sansmention     REAL,
    pct_ab              REAL,
    pct_b               REAL,
    pct_tb              REAL,
    pct_tbf             REAL,
    pct_mention_nonrenseignee REAL,
    pct_bg              REAL           -- part de bacheliers généraux parmi les admis néo-bacheliers
);

CREATE INDEX IF NOT EXISTS idx_formation_libelle ON formation(session, libelle);
CREATE INDEX IF NOT EXISTS idx_formation_gta ON formation(gta);

-- ---------------------------------------------------------------- RNCP
CREATE TABLE IF NOT EXISTS certification (
    numero_fiche        TEXT PRIMARY KEY,     -- RNCPxxxxx
    id_fiche            TEXT,
    intitule            TEXT NOT NULL,
    abrege              TEXT,
    niveau_europeen     TEXT,                -- NIV3..NIV8
    niveau_libelle      TEXT,
    etat                TEXT,                -- Publiee / En cours / Echu
    certificateur       TEXT,
    nsf_code            TEXT,
    nsf_libelle         TEXT,
    date_decision       TEXT,
    date_fin            TEXT,
    url_fiche           TEXT
);

CREATE TABLE IF NOT EXISTS certification_rome (
    numero_fiche TEXT NOT NULL REFERENCES certification(numero_fiche) ON DELETE CASCADE,
    code_rome    TEXT NOT NULL,
    PRIMARY KEY (numero_fiche, code_rome)
);

-- ---------------------------------------------------------------- ROME
CREATE TABLE IF NOT EXISTS metier (
    code_rome   TEXT PRIMARY KEY,
    libelle     TEXT NOT NULL,
    definition  TEXT,
    domaine     TEXT,
    libelle_domaine TEXT
);

-- ---------------------------------------------------------------- ONISEP
CREATE TABLE IF NOT EXISTS onisep_formation (
    id_formation     TEXT PRIMARY KEY,        -- identifiant Onisep (FOR.xxxx)
    libelle          TEXT,
    type_formation   TEXT,
    niveau           TEXT,
    code_certif      TEXT,                    -- code certification si present dans la source
    numero_fiche     TEXT,                    -- rattachement RNCP quand on a pu le deduire
    url_fiche        TEXT
);

CREATE TABLE IF NOT EXISTS onisep_metier (
    id_metier  TEXT PRIMARY KEY,              -- MET.xxxx
    libelle    TEXT NOT NULL,
    synoymes   TEXT
);

CREATE TABLE IF NOT EXISTS onisep_formation_metier (
    id_formation TEXT NOT NULL REFERENCES onisep_formation(id_formation) ON DELETE CASCADE,
    id_metier    TEXT NOT NULL,
    PRIMARY KEY (id_formation, id_metier)
);

-- ------------------------------------------------- Le pont : formation -> metier
CREATE TABLE IF NOT EXISTS formation_certification (
    cod_aff_form  TEXT NOT NULL REFERENCES formation(cod_aff_form) ON DELETE CASCADE,
    numero_fiche  TEXT NOT NULL REFERENCES certification(numero_fiche) ON DELETE CASCADE,
    methode       TEXT NOT NULL,   -- libelle_exact | libelle_normalise | onisep | manuel
    score         REAL NOT NULL,
    PRIMARY KEY (cod_aff_form, numero_fiche)
);

CREATE TABLE IF NOT EXISTS formation_metier (
    cod_aff_form TEXT NOT NULL REFERENCES formation(cod_aff_form) ON DELETE CASCADE,
    code_rome    TEXT NOT NULL,
    source       TEXT NOT NULL,   -- rncp | onisep
    PRIMARY KEY (cod_aff_form, code_rome, source)
);

-- File de revue : tout ce qui n'a pas ete joint automatiquement.
CREATE TABLE IF NOT EXISTS revue_rapprochement (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    cod_aff_form  TEXT NOT NULL,
    libelle       TEXT,
    candidat_rncp TEXT,
    candidat_intitule TEXT,
    score         REAL,
    raison        TEXT,
    traite        INTEGER NOT NULL DEFAULT 0
);

CREATE VIEW IF NOT EXISTS v_formation_metier AS
SELECT f.cod_aff_form,
       f.session,
       f.libelle,
       f.etablissement,
       f.commune,
       f.departement_lib AS departement,
       f.tension,
       f.taux_acces,
       m.code_rome,
       m.libelle AS metier
FROM formation f
JOIN formation_metier fm ON fm.cod_aff_form = f.cod_aff_form
JOIN metier m ON m.code_rome = fm.code_rome;

-- ---------------------------------------------------------------- Spécialités du bac
-- Niveau national : année de bac x doublette de spécialités x type de formation.
-- specialite_1 <= specialite_2 (ordre alphabétique), pour qu'une doublette n'ait qu'une écriture.
CREATE TABLE IF NOT EXISTS specialite_formation (
    annee           INTEGER NOT NULL,
    specialite_1    TEXT NOT NULL,
    specialite_2    TEXT NOT NULL,
    type_formation  TEXT NOT NULL,      -- « Ensemble des bacheliers » = total de la doublette
    voeux           INTEGER NOT NULL,   -- candidats ayant confirmé au moins un vœu
    propositions    INTEGER NOT NULL,   -- candidats ayant reçu au moins une proposition
    acceptations    INTEGER NOT NULL,   -- candidats ayant accepté une proposition
    PRIMARY KEY (annee, specialite_1, specialite_2, type_formation)
);

-- Vue prête à lire : pour ma doublette, quels types de formation, avec quelles chances,
-- comparées à l'ensemble des bacheliers généraux.
CREATE VIEW IF NOT EXISTS v_specialite_formation AS
WITH ensemble AS (
    SELECT annee, specialite_1, specialite_2, voeux AS candidats_doublette
    FROM specialite_formation
    WHERE type_formation = 'Ensemble des bacheliers'
),
toutes_doublettes AS (
    SELECT annee, type_formation, SUM(voeux) AS voeux_tous, SUM(propositions) AS propositions_tous
    FROM specialite_formation
    WHERE type_formation <> 'Ensemble des bacheliers'
    GROUP BY annee, type_formation
)
SELECT s.annee,
       s.specialite_1,
       s.specialite_2,
       s.type_formation,
       s.voeux,
       s.propositions,
       s.acceptations,
       e.candidats_doublette,
       ROUND(100.0 * s.voeux / NULLIF(e.candidats_doublette, 0), 1)        AS part_doublette_pct,
       ROUND(100.0 * s.propositions / NULLIF(s.voeux, 0), 1)               AS taux_proposition_pct,
       ROUND(100.0 * t.propositions_tous / NULLIF(t.voeux_tous, 0), 1)     AS taux_proposition_tous_pct,
       CASE WHEN s.voeux < 30 THEN 1 ELSE 0 END                            AS effectif_faible
FROM specialite_formation s
LEFT JOIN ensemble e
       ON e.annee = s.annee AND e.specialite_1 = s.specialite_1 AND e.specialite_2 = s.specialite_2
LEFT JOIN toutes_doublettes t
       ON t.annee = s.annee AND t.type_formation = s.type_formation
WHERE s.type_formation <> 'Ensemble des bacheliers';

-- ---------------------------------------------------------------- Insertion des diplômés (InserSup)
-- Niveau national, ensemble des diplômés, toutes promos : la plus récente renseignée est choisie à la lecture.
CREATE TABLE IF NOT EXISTS insertion (
    promo               INTEGER NOT NULL,
    type_diplome        TEXT NOT NULL,      -- Licence générale, Master LMD, BUT, Diplôme d'ingénieurs...
    code_diplome        TEXT NOT NULL,      -- code SISE, ou « all » pour tout le type
    libelle_diplome     TEXT NOT NULL,
    nb_sortants_12      INTEGER,
    tx_emploi_sal_12    REAL,
    salaire_median_12   INTEGER,
    nb_sortants_18      INTEGER,
    tx_emploi_sal_18    REAL,               -- % de sortants en emploi salarié en France à 18 mois
    tx_emploi_stable_18 REAL,               -- % d'emplois stables (CDI ou fonction publique) parmi les salariés
    salaire_q1_18       INTEGER,            -- salaire net mensuel, primes incluses, équivalent temps plein
    salaire_median_18   INTEGER,
    salaire_q3_18       INTEGER,
    part_cadres_18      REAL,
    secteur_1_18        TEXT,               -- secteur d'activité de l'employeur (code NAF et libellé)
    part_secteur_1_18   REAL,
    secteur_2_18        TEXT,
    part_secteur_2_18   REAL,
    secteur_3_18        TEXT,
    part_secteur_3_18   REAL,
    PRIMARY KEY (promo, type_diplome, code_diplome)
);

-- ---------------------------------------------------------------- FAP (Dares)
-- Nomenclature des familles professionnelles 2021. Les indicateurs de tension Dares /
-- France Travail sont publies au niveau FAP 228 : c'est la cle qui relie les tensions aux metiers.
CREATE TABLE IF NOT EXISTS fap (
    code_fap341    TEXT PRIMARY KEY,
    libelle_fap341 TEXT NOT NULL,
    code_fap228    TEXT NOT NULL,
    libelle_fap228 TEXT NOT NULL,
    code_fap86     TEXT,
    libelle_fap86  TEXT,
    code_fap22     TEXT,
    libelle_fap22  TEXT
);

-- Lien ROME -> FAP 228. Deux methodes :
--   'table'   : table de passage officielle Dares (ROME V3 -> FAP 341), score 1, sans doute ;
--   'libelle' : repli par similarite de libelles, avec son score ; a_verifier = 1 sous 0,80.
-- qualification : codes de qualification Dares pour lesquels cette famille s'applique
-- (vide = toutes). Un meme metier peut relever de plusieurs familles selon la qualification.
CREATE TABLE IF NOT EXISTS fap_metier (
    code_rome     TEXT NOT NULL,
    code_fap228   TEXT NOT NULL,
    score         REAL NOT NULL,
    a_verifier    INTEGER NOT NULL,
    methode       TEXT NOT NULL DEFAULT 'libelle',
    qualification TEXT,
    PRIMARY KEY (code_rome, code_fap228)
);

-- ------------------------------------------------------------ Tensions (Dares / France Travail)
-- Indicateur centre : la moyenne des metiers 2011-2022 vaut 0 ; positif = plus tendu.
-- Le classeur « resultats » est NATIONAL ; pas d'Ile-de-France ici (fichier detaille a part).
CREATE TABLE IF NOT EXISTS tension_national (
    annee INTEGER PRIMARY KEY,
    tension REAL,
    intensite_embauche REAL, manque_main_oeuvre REAL, non_durabilite REAL, lien_formation_emploi REAL,
    conditions_contraignantes REAL, inadequation_geographique REAL, non_attractivite_salariale REAL
);

CREATE TABLE IF NOT EXISTS tension_domaine (
    code_fap22 TEXT NOT NULL,
    annee      INTEGER NOT NULL,
    tension    REAL NOT NULL,
    PRIMARY KEY (code_fap22, annee)
);

-- Instantane 2025 par famille (FAP 228). tension / rang / facteurs : seulement ~60 familles
-- (30 plus tendues + 30 plus nombreuses) ; salaire, diplome, lien formation-emploi : ~210 familles.
-- Facteurs : niveaux discrets 1 (faible) a 5 (tres fort).
CREATE TABLE IF NOT EXISTS tension_fap (
    code_fap228 TEXT PRIMARY KEY,
    annee INTEGER NOT NULL,
    rang_tension INTEGER, tension REAL,
    intensite_embauche REAL, manque_main_oeuvre REAL, non_durabilite REAL, lien_formation_emploi REAL,
    conditions_contraignantes REAL, inadequation_geographique REAL, non_attractivite_salariale REAL,
    effectif REAL, lien_formation_emploi_discret REAL,
    diplome_frequent TEXT, specialite_frequente TEXT, part_diplome_pct REAL, salaire_median REAL
);
