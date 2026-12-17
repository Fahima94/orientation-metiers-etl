"""Orientation : de mes spécialités au métier.

Application pour un lycéen, construite sur la base produite par la chaîne ETL.

    pip install -e ".[app]"
    streamlit run app/explorer.py

La base est lue dans DB_PATH (par défaut ./data/orientation.sqlite).
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import streamlit as st

from orientation_etl import requetes

DB_PATH = Path(os.environ.get("DB_PATH", "./data/orientation.sqlite"))

st.set_page_config(page_title="Orientation : de mes spécialités au métier", page_icon="🧭", layout="wide")


@st.cache_resource
def connexion(chemin: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{chemin}?mode=ro", uri=True, check_same_thread=False)


st.title("🧭 De mes spécialités au métier")
st.caption(
    "Données publiques Parcoursup, ONISEP, RNCP et ROME. Des repères pour en parler, pas un verdict : "
    "les chiffres décrivent les années passées, pas ton avenir."
)

if not DB_PATH.exists():
    st.error(f"Base introuvable : {DB_PATH}")
    st.markdown(
        "Lance d'abord la chaîne :\n\n"
        "```bash\npython -m orientation_etl specialites   # rapide : seulement les spécialités\n"
        "python -m orientation_etl all           # complet : formations et métiers\n```"
    )
    st.stop()

base = connexion(str(DB_PATH))
etat = requetes.etat_base(base)

onglet_specialites, onglet_formations, onglet_metiers, onglet_a_savoir = st.tabs(
    ["1 · Mes spécialités", "2 · Les formations", "3 · Les métiers", "À savoir"]
)

# ------------------------------------------------------------------ 1. Spécialités
with onglet_specialites:
    if not etat["specialites"]:
        st.info("Pas encore de données sur les spécialités. Lance `python -m orientation_etl specialites`.")
    else:
        liste = requetes.specialites_disponibles(base)
        annees = requetes.annees_specialites(base)
        colonne_a, colonne_b, colonne_annee = st.columns([3, 3, 1])
        specialite_a = colonne_a.selectbox("Ma première spécialité de terminale", liste, key="spe_a")
        specialite_b = colonne_b.selectbox("Ma deuxième spécialité", liste, index=min(1, len(liste) - 1), key="spe_b")
        annee = colonne_annee.selectbox("Bac", annees, key="annee")

        lignes = requetes.formations_pour_doublette(base, specialite_a, specialite_b, annee)
        if not lignes:
            st.warning("Aucune donnée pour cette doublette cette année-là.")
        else:
            total = lignes[0]["candidats_doublette"]
            total_lisible = f"{total:,}".replace(",", " ") if total else "?"
            st.markdown(
                f"En **{annee}**, **{total_lisible}** élèves avaient cette doublette. "
                "Voici les formations qu'ils ont demandées, de la plus à la moins demandée."
            )
            tableau = [
                {
                    "Type de formation": ligne["type_formation"],
                    "Élèves de ma doublette qui l'ont demandée": ligne["part_doublette_pct"],
                    "Mes chances d'avoir une proposition": ligne["taux_proposition_pct"],
                    "Chances, tous profils confondus": ligne["taux_proposition_tous_pct"],
                    "Écart": None
                    if ligne["taux_proposition_pct"] is None or ligne["taux_proposition_tous_pct"] is None
                    else round(ligne["taux_proposition_pct"] - ligne["taux_proposition_tous_pct"], 1),
                    "Fiable ?": "⚠️ peu d'élèves" if ligne["effectif_faible"] else "✓",
                }
                for ligne in lignes
            ]
            st.dataframe(
                tableau,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Élèves de ma doublette qui l'ont demandée": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100),
                    "Mes chances d'avoir une proposition": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100),
                    "Chances, tous profils confondus": st.column_config.NumberColumn(format="%.0f %%"),
                    "Écart": st.column_config.NumberColumn(format="%+.0f pts", help="Positif : ma doublette réussit mieux que la moyenne sur ce type de formation."),
                },
            )
            st.caption(
                "« Mes chances » = part des élèves de ma doublette qui ont demandé ce type de formation "
                "et ont reçu au moins une proposition. Niveau national, pas par établissement."
            )

        with st.expander("Je vise un type de formation : quelles spécialités y réussissent ?"):
            cible = st.selectbox("Type de formation", requetes.types_de_formation(base), key="cible")
            inverse = requetes.doublettes_pour_formation(base, cible, annee)
            st.dataframe(
                [
                    {
                        "Doublette": f"{l['specialite_1']} + {l['specialite_2']}",
                        "Élèves qui l'ont demandée": l["voeux"],
                        "Chances d'avoir une proposition": l["taux_proposition_pct"],
                        "Moyenne tous profils": l["taux_proposition_tous_pct"],
                    }
                    for l in inverse
                ],
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Chances d'avoir une proposition": st.column_config.ProgressColumn(format="%.0f %%", min_value=0, max_value=100),
                    "Moyenne tous profils": st.column_config.NumberColumn(format="%.0f %%"),
                },
            )
            st.caption("Seules les doublettes avec au moins 30 élèves sont affichées.")

# ------------------------------------------------------------------ 2. Formations
with onglet_formations:
    if not etat["formations"]:
        st.info("Pas encore de formations Parcoursup. Lance `python -m orientation_etl all`.")
    else:
        colonne_mot, colonne_dep = st.columns([3, 2])
        mot = colonne_mot.text_input("Une formation, une école ou une ville", placeholder="ex. BUT informatique, Créteil, infirmier")
        departement = colonne_dep.selectbox("Département", ["Tous"] + requetes.departements(base))
        resultats = requetes.rechercher_formations(base, mot, departement=None if departement == "Tous" else departement)
        st.caption(f"{len(resultats)} formation(s) affichée(s), 200 au maximum.")
        st.dataframe(
            [
                {
                    "Formation": r["libelle"],
                    "Établissement": r["etablissement"],
                    "Ville": r["commune"],
                    "Places": r["nb_places"],
                    "Taux d'accès": r["taux_acces"],
                    "Vœux par place": r["tension"],
                    "Parcoursup": r["lien_parcoursup"],
                }
                for r in resultats
            ],
            hide_index=True,
            use_container_width=True,
            column_config={
                "Taux d'accès": st.column_config.NumberColumn(format="%d %%", help="Part des candidats qui ont reçu une proposition (Parcoursup)."),
                "Vœux par place": st.column_config.NumberColumn(format="%.1f"),
                "Parcoursup": st.column_config.LinkColumn(display_text="Voir la fiche"),
            },
        )
        if resultats and etat["metiers"]:
            choix = st.selectbox(
                "Vers quels métiers mène cette formation ?",
                resultats,
                format_func=lambda r: f"{r['libelle']} · {r['etablissement'] or ''}",
            )
            metiers = requetes.metiers_de_formation(base, choix["cod_aff_form"])
            if metiers:
                st.markdown("\n".join(f"- {m['metier']} (`{m['code_rome']}`)" for m in metiers))
            else:
                st.caption("Aucun métier rattaché avec assez de certitude : la formation est peut-être dans la file de revue.")

# ------------------------------------------------------------------ 3. Métiers
with onglet_metiers:
    if not etat["metiers"]:
        st.info("Pas encore de lien formation → métier. Lance `python -m orientation_etl all`.")
    else:
        colonne_metier, colonne_dep_m = st.columns([3, 2])
        mot_metier = colonne_metier.text_input("Un métier qui m'attire", placeholder="ex. infirmier, développeur, architecte")
        departement_m = colonne_dep_m.selectbox("Département", ["Tous"] + requetes.departements(base), key="dep_metier")
        if mot_metier:
            resultats = requetes.formations_vers_metier(base, mot_metier, departement=None if departement_m == "Tous" else departement_m)
            st.caption(f"{len(resultats)} formation(s) y mènent, 200 au maximum.")
            st.dataframe(
                [
                    {
                        "Métier": r["metier"],
                        "Formation": r["libelle"],
                        "Établissement": r["etablissement"],
                        "Ville": r["commune"],
                        "Taux d'accès": r["taux_acces"],
                        "Parcoursup": r["lien_parcoursup"],
                    }
                    for r in resultats
                ],
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Taux d'accès": st.column_config.NumberColumn(format="%d %%"),
                    "Parcoursup": st.column_config.LinkColumn(display_text="Voir la fiche"),
                },
            )

# ------------------------------------------------------------------ À savoir
with onglet_a_savoir:
    st.markdown(
        """
**Ce que cet outil dit**
- Ce qu'ont fait les élèves des années passées : leurs demandes, les propositions reçues.
- Les métiers auxquels une formation est officiellement rattachée (RNCP, ONISEP).

**Ce qu'il ne dit pas**
- Tes chances personnelles : elles dépendent de ton dossier, pas d'une moyenne nationale.
- Si un métier te plaira : pour ça, il faut en parler avec des gens qui l'exercent.
- Les formations en apprentissage, publiées à part par Parcoursup.

**À qui en parler** : ton professeur principal, la ou le Psy-EN de ton lycée, le CIO, les journées portes ouvertes.

Sources : MESR (Parcoursup), ONISEP, France compétences (RNCP), France Travail (ROME). Licence Ouverte 2.0.
"""
    )
