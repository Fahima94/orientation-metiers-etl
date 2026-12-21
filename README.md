# orientation-metiers-etl

**De mes spécialités au métier.** Une chaîne de données ouvertes qui relie les spécialités du bac, les formations Parcoursup, les certifications RNCP et les métiers ROME, et une petite application pour qu'un lycéen s'en serve.

Le projet est parti d'une question très concrète, celle d'un élève de première : *« avec mes spécialités, je peux aller où, j'ai quelles chances, et ça mène à quels métiers ? »* Les données publiques existent pour y répondre, mais elles sont dispersées et ne se joignent pas entre elles. Ce dépôt fait ce travail de couture, en disant à chaque étape ce qui est sûr et ce qui ne l'est pas.

## Les trois questions auxquelles l'application répond

| Écran | Question du lycéen | Source |
|---|---|---|
| 1 · Mes spécialités | Avec ma doublette, quelles formations demandent les élèves comme moi, et avec quelles chances ? En quelle année j'en sors ? **Je me fais recruter ?** | Parcoursup × spécialités, InserSup (MESR) |
| 2 · Mon dossier | Avec mes moyennes, quelles écoles ont admis des élèves au profil comme le mien ? Sur une carte. | Parcoursup, profil des admis par mention |
| 3 · Les formations | Où est cette formation, combien de places, quel taux d'accès ? | Parcoursup, vœux et réponses |
| 4 · Les métiers | Vers quels métiers mène-t-elle ? Je vise un métier : quelles formations y mènent ? | ONISEP, RNCP, ROME |

L'application est pensée pour un lycéen sur son téléphone : des cartes plutôt que des tableaux, « 7 élèves sur 10 » plutôt que « 73,7 % », des repères en couleur (🟢 ça passe souvent, 🟡 ça dépend du dossier, 🔴 c'est serré), les noms de spés qu'on dit au lycée (Maths, SES, HGGSP) et un bouton « C'est quoi ? » sur chaque sigle (L.AS, CPGE, BUT…).

### Exemple réel : Mathématiques + Physique-Chimie, bac 2024

83 495 élèves avaient cette doublette. Parmi eux :

| Type de formation | Part de la doublette qui l'a demandée | Part ayant reçu au moins une proposition |
|---|---|---|
| Licence L.AS | 74 % | 30 % |
| CPGE scientifique | 56 % | 76 % |
| Licence Mathématiques | 47 % | 63 % |
| Écoles d'ingénieurs | 43 % | 72 % |
| BUT Production | 34 % | 77 % |
| PASS | 25 % | 72 % |

*Source : MESR, jeu « Parcoursup : propositions d'admission selon les enseignements de spécialité », bac 2024, niveau national.* La L.AS est la formation la plus demandée par ces élèves, mais c'est aussi celle où ils ont le moins de chances de recevoir une proposition : c'est le genre de repère qui ouvre une vraie discussion d'orientation.

## La chaîne de données

```
Spécialités du bac (MESR)  --->  type de formation  (niveau national)

Parcoursup (vœux, propositions, admis)
        |
        |  libellé + type de formation
        v
ONISEP (formations, fiches, métiers)  --->  code RNCP
        |
        v
RNCP (France compétences)  --->  codes ROME de chaque fiche
        |
        v
ROME 4.0  --->  métier
```

### Pourquoi ce détour par l'ONISEP

Parcoursup ne publie aucun code RNCP. Le fichier des vœux décrit une formation par son libellé, son établissement et un code interne (`cod_aff_form`, `gta`, `gti`). Pour aller jusqu'au métier, il faut donc une table de correspondance : c'est exactement ce qu'apporte l'ONISEP, dont les formations portent un code RNCP et, dans les fiches, la liste des métiers associés.

Sans cette chaîne, on ne peut rien joindre. Avec elle, la jointure reste probabiliste sur le libellé : le code la traite comme telle (seuils, méthode tracée, file de revue).

## Sources, licences, points de vigilance

| Source | Ce qu'on prend | Accès | Licence |
|---|---|---|---|
| Parcoursup, vœux et réponses des établissements | capacité, vœux, propositions, admis, taux d'accès, part de boursiers, rang du dernier appelé | API Opendatasoft du MESR, sans clé | Licence Ouverte 2.0 |
| Parcoursup, cartographie des formations | codes internes gta/gti, libellé court | idem | Licence Ouverte 2.0 |
| InserSup, insertion des diplômés (MESR-SIES) | taux d'emploi salarié en France, emploi stable (CDI ou fonction publique), salaire net médian primes incluses, part de cadres, 3 premiers secteurs employeurs, à 12 et 18 mois, niveau national | idem, mis à jour chaque semestre | Licence Ouverte 2.0 |
| Parcoursup, propositions selon les spécialités | vœux, propositions, acceptations par doublette et type de formation, bacs 2021 à 2024 | idem | Licence Ouverte 2.0 |
| ONISEP, formations initiales en France | type, libellé, code RNCP, code scolarité, identifiant FOR. | CSV publié sur data.gouv.fr | Licence Ouverte / ODbL selon le jeu |
| ONISEP, métiers | libellé métier, code ROME, identifiant MET. | CSV | idem |
| ONISEP, fiches formations | métiers associés à chaque formation | XML zippé | idem |
| RNCP / RS, France compétences | 25 986 fiches, niveau, état, certificateur, codes ROME | export XML quotidien sur data.gouv.fr | Licence Ouverte 2.0 |
| ROME 4.0, France Travail | définitions de métiers (optionnel) | API OAuth2, application à souscrire | conditions France Travail |

Mesures faites sur les fichiers du 14 décembre 2026 :

- RNCP : 25 986 fiches, dont 24 759 portent au moins un code ROME (95 %).
- ONISEP formations : 5 758 lignes, dont 3 804 avec un code RNCP (66 %). Le reste correspond à des formations non certifiantes ou hors RNCP : elles ne peuvent pas être rattachées, c'est normal.
- ONISEP métiers : 1 570 lignes, dont 1 333 avec un code ROME.
- ONISEP fiches : 2 350 formations documentées avec leurs métiers.
- Spécialités : 17 420 lignes, 13 spécialités, 65 types de formation, bacs 2021 à 2024.
- InserSup (diffusion 2026_S2) : 10 475 lignes au niveau national, promos 2019 à 2025. Les salaires des promos les plus récentes ne sont pas encore publiés (« nd ») : l'application prend, indicateur par indicateur, la dernière promo renseignée et l'affiche.

Limites à assumer :

- L'API ONISEP n'accepte plus de nouveaux comptes (avertissement de décembre 2026). Le code n'en dépend pas : il télécharge les fichiers, qui sont libres. Les variables `ONISEP_EMAIL` / `ONISEP_PASSWORD` existent pour un ancien compte, elles ne sont pas nécessaires.
- Les données de spécialités sont **nationales et par type de formation** (« Licence Informatique », « BUT Service »), pas par établissement. L'application le dit à l'écran.
- Studyrama et les sites privés équivalents n'ont pas d'open data. Ils servent à repérer, jamais à republier. Rien dans cette chaîne n'en dépend.

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app]"
cp .env.example .env
```

## Utilisation

```bash
# rapide (quelques secondes) : spécialités du bac + emploi des diplômés, suffit pour l'écran 1
python -m orientation_etl rapide

# chaîne complète (télécharge ~80 Mo, tourne en quelques minutes)
python -m orientation_etl all

# une autre session Parcoursup
python -m orientation_etl all --session 2026

# avec les définitions de métiers de l'API France Travail
python -m orientation_etl all --rome-api

# contrôle qualité sur la base existante
python -m orientation_etl quality

# l'application
streamlit run app/explorer.py
```

Résultat : `data/orientation.sqlite`, plus `data/revue_rapprochement.csv` pour les cas à trancher à la main. Les mêmes commandes existent dans le `Makefile` (`make specialites`, `make all`, `make app`, `make test`).

## Tables

- `formation` : une ligne par formation Parcoursup et par session, avec la tension (vœux / places) et le taux d'acceptation (admis / propositions) calculés.
- `certification` et `certification_rome` : le RNCP et ses codes ROME.
- `metier` : référentiel ROME consolidé (API si disponible, sinon RNCP + ONISEP).
- `onisep_formation`, `onisep_metier`, `onisep_formation_metier`.
- `formation_certification` : la jointure, avec sa méthode et son score.
- `formation_metier` : métiers atteignables, par le RNCP ou par l'ONISEP.
- `revue_rapprochement` : tout ce qui n'a pas été joint automatiquement.
- `specialite_formation` : année × doublette × type de formation (vœux, propositions, acceptations).
- `insertion` : diplôme × promo, emploi et salaire 12 et 18 mois après (InserSup, national).
- `v_formation_metier` : vue prête à lire, formation × métier.
- `v_specialite_formation` : vue prête à lire, avec la part de la doublette, le taux de proposition, la moyenne tous profils et un drapeau `effectif_faible` sous 30 élèves.

## Comment la jointure décide

Ordre strict, du plus sûr au plus fragile :

1. `onisep_code_rncp` : la formation ONISEP homologue porte un code RNCP. Score 1,0.
2. `libelle_exact` : libellé identique après normalisation (minuscules, sans accents, sans ponctuation, préfixes de filière retirés, sigles développés). Score 0,97.
3. `libelle_normalise` : similarité `token_set_ratio` au-dessus de `MATCH_AUTO` (0,92 par défaut).

Entre `MATCH_REVIEW` (0,75) et `MATCH_AUTO`, la ligne part en revue avec son meilleur candidat. En dessous, elle part en revue sans candidat. **Rien n'est joint en silence.**

Régler les seuils dans `.env` :

```
MATCH_AUTO=0.92
MATCH_REVIEW=0.75
```

## Tests

```bash
python -m pytest -q
```

Les tests couvrent la normalisation des libellés (dont le retrait des préfixes de filière comme « BTS - Services - »), les trois étages du rapprochement (y compris un code RNCP valant 0 chez l'ONISEP, qui ne doit jamais produire de jointure), la lecture des spécialités sur de vraies lignes de l'API, les calculs de la vue, les requêtes de l'application et un test de démarrage de l'application elle-même.

## « Mon dossier » : comment c'est calculé, et ce que ce n'est pas

1. Les moyennes saisies donnent une **mention estimée**, de façon prudente : on retient la plus basse entre la moyenne générale et la moyenne des spécialités (10, 12, 14, 16, 18 : seuils des mentions du bac).
2. Pour chaque formation, Parcoursup publie la répartition des admis néo-bacheliers par mention. L'app calcule la **part des admis dont la mention était égale ou inférieure** : 🟢 50 % et plus, 🟡 de 20 à 50 %, 🔴 moins de 20 %.
3. **Ce n'est pas une probabilité d'admission**, et l'écran le dit : Parcoursup examine le dossier complet (notes de première et de terminale, appréciations, projet), et la mention au bac n'est connue qu'après les résultats.

## « Je me fais recruter ? » : comment c'est relié

Parcoursup et InserSup ne nomment pas les formations de la même façon. `debouches.py` fait la traduction, de façon explicite :

- correspondances écrites à la main quand elles sont sûres (CPGE scientifique → diplôme d'ingénieur, BUT → tout BUT) ;
- pour une licence, rapprochement du libellé avec un seuil, et ajout du master du même domaine : la plupart des étudiants continuent, et ceux qui s'arrêtent après la licence ne sont pas représentatifs (licence informatique : 34 % d'emploi salarié à 18 mois ; master informatique : 66 %, diplômés 2024) ;
- sinon, rien : mieux vaut « pas encore de chiffres » qu'un chiffre faux. Pas encore couverts : BTS (InserJeunes), études de santé.

## Ce que la chaîne ne fait pas

- Elle ne prédit pas un métier ni une admission : elle documente un rattachement, des taux passés et leur niveau de confiance.
- Elle ne récupère pas le devenir des anciens élèves, qui n'est pas publié à la maille formation.
- Elle ne couvre pas l'apprentissage dans le fichier des vœux : Parcoursup le publie à part.
- Les indicateurs de tension à 2030 et d'exposition à l'IA viennent d'autres sources (France Stratégie, DARES, OCDE) et se grefferont ensuite sur `metier.code_rome`.

## Structure

```
schema.sql                     schéma SQLite complet, avec les vues de lecture
app/explorer.py                application Streamlit pour le lycéen
src/orientation_etl/
  config.py                    réglages et seuils, lus dans l'environnement
  http.py                      client HTTP avec reprise et fichiers .part
  normalize.py                 normalisation des libellés (le cœur du sujet)
  match.py                     les trois étages de rapprochement
  load.py                      écriture SQLite, méta, export de la revue
  requetes.py                  requêtes de lecture de l'application, testables sans Streamlit
  debouches.py                 type de formation Parcoursup -> débouchés réels InserSup (licence + master)
  libelles.py                  mots simples : noms courts des spés, sigles expliqués, niveaux de chances
  pipeline.py                  orchestration extract -> transform -> load
  cli.py                       point d'entrée
  sources/parcoursup.py
  sources/specialites.py
  sources/insersup.py
  sources/onisep.py
  sources/rncp.py
  sources/rome.py
tests/
```

## Familles professionnelles et tensions (en cours)

Les tensions de recrutement Dares / France Travail sont publiées par famille professionnelle (FAP 2021, niveau 228), pas par code ROME. La commande suivante charge la nomenclature et propose un lien ROME → FAP par similarité de libellés :

```
python -m orientation_etl all      # une fois, pour avoir la table metier
python -m orientation_etl fap --table chemin\Dares_Table_passage_ROME_Qualif_to_FAP2021_pour_visualisation.xlsx
```

- Avec `--table` (table de passage officielle Dares, ROME V3 → FAP 341) : liens exacts, `methode = table`. Un métier peut relever de plusieurs familles selon la qualification.
- Pour les métiers que la table ne couvre pas : repli par similarité de libellés, avec un score ; sous 0,80 le lien est marqué « à vérifier » et ne doit pas être montré aux élèves tel quel.
- Option `--fichier` : nomenclature FAP 2021 déjà téléchargée (sinon téléchargement automatique, qui peut échouer derrière un captcha).

### Tensions (classeur national Dares 2025)

```
python -m orientation_etl tensions --resultats chemin\Dares_Resultats_donnees_Les_tensions_sur_le_marche_du_travail_en_2025.xlsx
```

Charge la tension nationale 2011-2025, les 21 grands domaines (FAP 22) sur 15 ans, et ~210 familles (FAP 228) avec salaire médian, diplôme le plus fréquent et lien formation-emploi. `tendances.qualifier` en tire une étiquette (durable, en recul, qui retombe…) avec des seuils documentés dans le module. **Limite connue** : ce classeur est national et n'a pas l'historique par famille ; l'Île-de-France demande le fichier détaillé de la Dares.
