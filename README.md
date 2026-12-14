# orientation-metiers-etl

Chaine ETL qui relie une formation Parcoursup a un metier ROME, en passant par la certification RNCP.
Sortie : une base SQLite interrogeable, plus un fichier de revue pour les cas incertains.

```
Parcoursup (voeux, propositions, admis)
        |
        |  libelle + type de formation
        v
ONISEP (formations, fiches, metiers)  --->  code RNCP
        |
        v
RNCP (France competences)  --->  codes ROME de chaque fiche
        |
        v
ROME 4.0  --->  metier
```

## Pourquoi ce detour par ONISEP

Parcoursup ne publie **aucun code RNCP**. Le fichier des voeux decrit une formation par son
libelle, son etablissement et un code interne (`cod_aff_form`, `gta`, `gti`). Pour aller au
metier, il faut donc une table de correspondance : c'est exactement ce qu'apporte ONISEP, dont
les formations portent un `code RNCP` et, dans les fiches, la liste des metiers associes.

Sans cette chaine, on ne peut rien joindre. Avec elle, la jointure reste **probabiliste** sur
le libelle : le code la traite comme telle (seuils, methode tracee, file de revue).

## Sources, licences, points de vigilance

| Source | Ce qu'on prend | Acces | Licence |
|---|---|---|---|
| Parcoursup - voeux et reponses des etablissements | capacite, voeux, propositions, admis, taux d'acces, part de boursiers, rang du dernier appele | API Opendatasoft du MESR, sans cle | Licence Ouverte 2.0 |
| Parcoursup - cartographie des formations | codes internes `gta`/`gti`, libelle court | idem | Licence Ouverte 2.0 |
| ONISEP - Formations initiales en France | type, libelle, **code RNCP**, code scolarite, identifiant `FOR.` | fichier CSV publie sur data.gouv.fr | Licence Ouverte / ODbL selon jeu |
| ONISEP - Metiers | libelle metier, **code ROME**, identifiant `MET.` | fichier CSV | idem |
| ONISEP - Fiches formations | metiers associes a chaque formation | fichier XML zippe | idem |
| RNCP / RS - France competences | 25 986 fiches, niveau, etat, certificateur, **codes ROME** | export XML quotidien sur data.gouv.fr | Licence Ouverte 2.0 |
| ROME 4.0 - France Travail | definitions de metiers (optionnel) | API OAuth2, application a souscrire | conditions France Travail |

Mesures faites sur les fichiers du 14 decembre 2026 :

- RNCP : 25 986 fiches, 24 759 portent au moins un code ROME (95 %).
- ONISEP formations : 5 758 lignes, 3 804 avec un code RNCP (66 %). Le reste correspond a des
  formations non certifiantes ou hors RNCP : elles ne peuvent pas etre rattachees, c'est normal.
- ONISEP metiers : 1 570 lignes, 1 333 avec un code ROME.
- ONISEP fiches : 2 350 formations documentees avec leurs metiers.

Deux limites a assumer :

1. **L'API ONISEP n'accepte plus de nouveaux comptes** (avertissement de decembre 2026). Le code
   n'en depend pas : il telecharge les fichiers, qui sont libres. Les variables `ONISEP_EMAIL` /
   `ONISEP_PASSWORD` existent pour un ancien compte, elles ne sont pas necessaires.
2. **Studyrama et les sites prives equivalents n'ont pas d'open data.** Ils servent a reperer,
   jamais a republier. Rien dans cette chaine n'en depend.

## Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

## Utilisation

```bash
# chaine complete (telecharge ~80 Mo, tourne en quelques minutes)
python -m orientation_etl all

# une autre session
python -m orientation_etl all --session 2026

# avec les definitions de metiers de l'API France Travail
python -m orientation_etl all --rome-api

# controle qualite sur la base existante
python -m orientation_etl quality
```

Le resultat : `data/orientation.sqlite`, plus `data/revue_rapprochement.csv` pour les cas a
trancher a la main.

## Tables

- `formation` : une ligne par formation Parcoursup et par session, avec tension
  (`voeux / places`) et taux d'acceptation (`admis / propositions`) calculees.
- `certification` et `certification_rome` : le RNCP et ses codes ROME.
- `metier` : referentiel ROME consolide (API si disponible, sinon RNCP + ONISEP).
- `onisep_formation`, `onisep_metier`, `onisep_formation_metier`.
- `formation_certification` : la jointure, avec `methode` et `score`.
- `formation_metier` : metiers atteignables, par `rncp` ou par `onisep`.
- `revue_rapprochement` : tout ce qui n'a pas ete joint automatiquement.
- `v_formation_metier` : vue prete a lire, formation x metier.

## Comment la jointure decide

Ordre strict, du plus sur au plus fragile :

1. `onisep_code_rncp` : la formation Onisep homologue porte un code RNCP. Score 1.0.
2. `libelle_exact` : libelle identique apres normalisation (minuscules, sans accents, sans
   ponctuation, prefixes de filiere retires, sigles developpes). Score 0.97.
3. `libelle_normalise` : similarite `token_set_ratio` au-dessus de `MATCH_AUTO` (0.92 par defaut).

Entre `MATCH_REVIEW` (0.75) et `MATCH_AUTO`, la ligne va en revue avec son meilleur candidat.
En dessous, elle va en revue sans candidat. Rien n'est joint en silence.

Regler les seuils dans `.env` :

```
MATCH_AUTO=0.92
MATCH_REVIEW=0.75
```

## Tests

```bash
python -m pytest -q
```

Les tests couvrent la normalisation des libelles et les trois etages du rapprochement,
y compris le cas d'un code RNCP valant `0` chez Onisep, qui ne doit jamais produire de jointure.

## Ce que la chaine ne fait pas

- Elle ne predit pas un metier : elle documente un rattachement et son niveau de confiance.
- Elle ne recupere pas le devenir des anciens eleves, qui n'est pas publie a la maille formation.
- Elle ne couvre pas l'apprentissage dans le fichier des voeux : Parcoursup le publie a part.
- Les indicateurs de tension a 2030 et d'exposition a l'IA viennent d'autres sources
  (France Strategie, DARES, OCDE) et se greffent ensuite sur `metier.code_rome`.

## Structure

```
schema.sql                     schema SQLite complet, avec la vue de lecture
src/orientation_etl/
  config.py                    reglages et seuils, lus dans l'environnement
  http.py                      client HTTP avec reprise et fichiers .part
  normalize.py                 normalisation des libelles (le coeur du sujet)
  match.py                     les trois etages de rapprochement
  load.py                      ecriture SQLite, meta, export de la revue
  pipeline.py                  orchestration extract -> transform -> load
  cli.py                       point d'entree
  sources/parcoursup.py
  sources/onisep.py
  sources/rncp.py
  sources/rome.py
tests/
```
