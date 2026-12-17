"""Orientation : de mes spés au métier.

Application pour les lycéens, construite sur la base produite par la chaîne ETL.
Pensée d'abord pour un téléphone : cartes plutôt que tableaux, mots simples, sigles expliqués.

    pip install -e ".[app]"
    streamlit run app/explorer.py

La base est lue dans DB_PATH (par défaut ./data/orientation.sqlite).
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date
from pathlib import Path

import streamlit as st

from orientation_etl import debouches, requetes
from orientation_etl.libelles import (
    PRECISIONS_DUREE,
    SMIC_DATE,
    annee_bac_par_defaut,
    MENTIONS,
    fois_le_smic,
    mention_estimee,
    niveau_profil,
    salaire_horaire,
    annees_de_sortie,
    niveau_de_chances,
    sigles_du_texte,
    specialite_courte,
    sur_dix,
    type_lisible,
)

DB_PATH = Path(os.environ.get("DB_PATH", "./data/orientation.sqlite"))
NB_CARTES = 6
EXEMPLES_METIERS = ["infirmier", "développeur", "architecte", "avocat", "kinésithérapeute", "ingénieur"]

st.set_page_config(page_title="De mes spés au métier", page_icon="🧭", layout="centered")


@st.cache_resource
def connexion(chemin: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{chemin}?mode=ro", uri=True, check_same_thread=False)


def nombre(n: int | None) -> str:
    return "?" if n is None else f"{n:,}".replace(",", " ")


def chances(taux: float | None) -> str:
    pastille, mots = niveau_de_chances(taux)
    return f"{pastille} {mots}" if taux is None else f"{pastille} {mots} · {taux:.0f} %"


def bouton_sigles(intitule: str) -> None:
    sigles = sigles_du_texte(intitule)
    if sigles:
        with st.popover("C'est quoi ?"):
            for sigle, explication in sigles:
                st.markdown(f"**{sigle}** : {explication}")


def ligne_recrutement(etape: dict) -> None:
    """« Je me fais recruter ? » : ce qui est vraiment arrivé aux diplômés."""
    lignes = [f"💼 **{sur_dix(etape['tx_emploi'])} sur 10** ont un emploi {etape['mois']} mois après"]
    if etape["tx_emploi_stable"] is not None:
        lignes.append(f"🔒 **{sur_dix(etape['tx_emploi_stable'])} sur 10** de ces emplois sont stables (CDI ou fonction publique)")
    if etape["salaire_median"]:
        horaire = salaire_horaire(etape["salaire_median"])
        lignes.append(
            f"💶 **{nombre(etape['salaire_median'])} €** net/mois, soit ≈ **{horaire:.2f} €** de l'heure".replace(".", ",")
            + f" ({fois_le_smic(horaire):.1f} × le SMIC)".replace(".", ",")
        )
    if etape["secteurs"]:
        qui = ", ".join(f"{nom.lower()} ({part:.0f} %)" if part else nom.lower() for nom, part in etape["secteurs"])
        lignes.append(f"🏢 Qui embauche : {qui}")
    st.markdown(f"*{etape['etape']}*  \n" + "  \n".join(lignes))
    source = f"Diplômés {etape['promo_emploi']}"
    if etape["promo_salaire"] and etape["promo_salaire"] != etape["promo_emploi"]:
        source += f" (salaire : diplômés {etape['promo_salaire']})"
    source += f" · {etape['libelle'].capitalize()} · France entière, emploi salarié."
    if etape["salaire_median"]:
        source += f" Salaire médian, primes incluses ; à l'heure sur une base 35 h (les cadres font souvent plus) ; SMIC de {SMIC_DATE}."
    st.caption(source)


def bloc_sortie(type_formation: str, annee_bac: int, avec_insertion: bool) -> None:
    sortie = annees_de_sortie(type_formation, annee_bac)
    if sortie:
        st.markdown(f"🎓 Tu sors vers **{sortie}**")
        if type_formation in PRECISIONS_DUREE:
            st.caption(f"Durée : {PRECISIONS_DUREE[type_formation]}.")
    if not avec_insertion:
        return
    etapes = debouches.debouches_pour_type(base, type_formation)
    for etape in etapes:
        ligne_recrutement(etape)
    if not etapes:
        st.caption("💼 Pas encore de chiffres d'emploi publics pour cette voie.")


def carte_formation(ligne: dict, annee_bac: int, avec_insertion: bool) -> None:
    with st.container(border=True):
        st.markdown(f"#### {type_lisible(ligne['type_formation'])}")
        st.markdown(f"👥 **{sur_dix(ligne['part_doublette_pct'])} élèves sur 10** comme toi l'ont demandée")
        st.markdown(f"**{chances(ligne['taux_proposition_pct'])}** ont eu une proposition")
        ecart = None
        if ligne["taux_proposition_pct"] is not None and ligne["taux_proposition_tous_pct"] is not None:
            ecart = ligne["taux_proposition_pct"] - ligne["taux_proposition_tous_pct"]
        if ecart is not None and ecart >= 5:
            st.caption(f"💪 Tes spés font mieux que la moyenne ({ligne['taux_proposition_tous_pct']:.0f} %)")
        elif ecart is not None and ecart <= -5:
            st.caption(f"📉 Tes spés font moins bien que la moyenne ({ligne['taux_proposition_tous_pct']:.0f} %)")
        if ligne["effectif_faible"]:
            st.caption("⚠️ Peu d'élèves concernés : à prendre avec des pincettes")
        st.divider()
        bloc_sortie(ligne["type_formation"], annee_bac, avec_insertion)
        bouton_sigles(ligne["type_formation"])


# ------------------------------------------------------------------ En-tête
st.title("🧭 De mes spés au métier")
st.markdown("Ce qu'ont fait les élèves avant toi, pour t'aider à choisir. **Des repères, pas un verdict.**")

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

onglet_spes, onglet_dossier, onglet_formations, onglet_metiers, onglet_a_savoir = st.tabs(
    ["🎯 Mes spés", "📝 Mon dossier", "🏫 Formations", "💼 Métiers", "💡 À savoir"]
)

COULEURS_PROFIL = {"🟢": "#16A34A", "🟡": "#EAB308", "🔴": "#DC2626", "⚪": "#9CA3AF"}

# ------------------------------------------------------------------ 1. Mes spés
with onglet_spes:
    if not etat["specialites"]:
        st.info("Pas encore de données sur les spécialités. Lance `python -m orientation_etl specialites`.")
    else:
        liste = requetes.specialites_disponibles(base)
        annees = requetes.annees_specialites(base)

        st.markdown("##### Choisis tes 2 spés de terminale 👇")
        colonne_a, colonne_b = st.columns(2)
        specialite_a = colonne_a.selectbox("Spé 1", liste, format_func=specialite_courte, key="spe_a")
        specialite_b = colonne_b.selectbox("Spé 2", liste, index=min(1, len(liste) - 1), format_func=specialite_courte, key="spe_b")
        aujourd_hui = date.today()
        defaut_bac = annee_bac_par_defaut(aujourd_hui.year, aujourd_hui.month)
        choix_bac = list(range(aujourd_hui.year, aujourd_hui.year + 4))
        colonne_bac, colonne_annee = st.columns(2)
        annee_bac = colonne_bac.selectbox(
            "Ton année de bac",
            choix_bac,
            index=choix_bac.index(defaut_bac) if defaut_bac in choix_bac else 0,
            key="annee_bac",
            help="Pour savoir en quelle année tu sortiras diplômé·e.",
        )
        annee = colonne_annee.selectbox(
            "Chiffres Parcoursup de",
            annees,
            key="annee",
            help="Les dernières données publiées sont les plus proches de ta situation.",
        )

        lignes = requetes.formations_pour_doublette(base, specialite_a, specialite_b, annee)
        if not lignes:
            st.warning("Pas de données pour ce duo de spés cette année-là. Essaie une autre année.")
        else:
            duo = f"{specialite_courte(specialite_a)} + {specialite_courte(specialite_b)}"
            st.markdown(
                f"En **{annee}**, **{nombre(lignes[0]['candidats_doublette'])}** élèves avaient **{duo}**. "
                "Voici ce qu'ils ont demandé sur Parcoursup 👇"
            )
            st.caption("🟢 Ça passe souvent · 🟡 Ça dépend du dossier · 🔴 C'est serré")

            fiables = [l for l in lignes if not l["effectif_faible"]] or lignes
            premieres = fiables[:NB_CARTES]
            colonnes = st.columns(2)
            for rang, ligne in enumerate(premieres):
                with colonnes[rang % 2]:
                    carte_formation(ligne, annee_bac, etat["insertion"])

            autres = [l for l in lignes if l not in premieres]
            if autres:
                with st.expander(f"Voir les {len(autres)} autres formations"):
                    st.dataframe(
                        [
                            {
                                "Formation": type_lisible(l["type_formation"]),
                                "Demandée par": f"{sur_dix(l['part_doublette_pct'])} sur 10",
                                "Chances": chances(l["taux_proposition_pct"]),
                            }
                            for l in autres
                        ],
                        hide_index=True,
                        width="stretch",
                    )

        st.divider()
        with st.expander("🎯 Je sais déjà ce que je veux faire : quelles spés y mènent le mieux ?"):
            cible = st.selectbox("La formation que je vise", requetes.types_de_formation(base), format_func=type_lisible, key="cible")
            inverse = requetes.doublettes_pour_formation(base, cible, annee)[:5]
            if not inverse:
                st.caption("Pas assez d'élèves pour en dire quelque chose.")
            for ligne in inverse:
                st.markdown(
                    f"- **{specialite_courte(ligne['specialite_1'])} + {specialite_courte(ligne['specialite_2'])}** : "
                    f"{chances(ligne['taux_proposition_pct'])}"
                )
            if inverse:
                st.caption("Les 5 duos de spés qui ont le plus souvent reçu une proposition (au moins 30 élèves).")

# ------------------------------------------------------------------ 2. Mon dossier
with onglet_dossier:
    if not etat["formations"]:
        st.info("Pas encore de formations Parcoursup. Lance `python -m orientation_etl all`.")
    else:
        st.markdown("##### Tes moyennes 👇")
        moyenne = st.slider("Moyenne générale", 8.0, 20.0, 13.0, 0.5, key="moyenne")
        avec_spes = st.toggle("J'ajoute mes moyennes de spé", value=True, key="avec_spes")
        spes = []
        if avec_spes:
            colonne_1, colonne_2 = st.columns(2)
            spes = [
                colonne_1.slider("Spé 1", 8.0, 20.0, 13.0, 0.5, key="moy_spe_1"),
                colonne_2.slider("Spé 2", 8.0, 20.0, 13.0, 0.5, key="moy_spe_2"),
            ]
        rang = mention_estimee(moyenne, spes)
        if rang is None:
            st.warning("Sous 10 de moyenne, on ne peut pas estimer de mention. Parles-en avec ton prof principal : il y a des voies pour toi.")
        else:
            st.markdown(f"🎓 Avec ces notes, ta mention estimée : **{MENTIONS[rang][0]}**")
            st.caption(
                "Estimation prudente : on retient la plus basse entre ta moyenne générale et celle de tes spés, "
                "parce que les formations regardent beaucoup tes spés."
            )

            st.markdown("##### Où chercher ?")
            colonne_mot, colonne_dep = st.columns([3, 2])
            mot = colonne_mot.text_input("Une formation, une école ou une ville", placeholder="ex. BUT informatique, licence droit, prépa", key="mot_dossier")
            deps = colonne_dep.multiselect("Départements", requetes.departements(base), key="deps_dossier", placeholder="Toute la France")
            if not mot and not deps:
                st.caption("Tape une formation ou choisis au moins un département pour voir les écoles.")
            else:
                resultats = requetes.formations_pour_profil(base, rang, mot, departements=deps or None)
                if not resultats:
                    st.caption("Rien trouvé. Essaie un mot plus court ou un autre département.")
                else:
                    for ligne in resultats:
                        ligne["pastille"], ligne["verdict"] = niveau_profil(ligne["part_admis_comparables"])
                    sur_carte = [r for r in resultats if r["latitude"] is not None and r["longitude"] is not None]
                    if sur_carte:
                        st.map(
                            [{"lat": r["latitude"], "lon": r["longitude"], "couleur": COULEURS_PROFIL[r["pastille"]]} for r in sur_carte],
                            latitude="lat",
                            longitude="lon",
                            color="couleur",
                            size=60,
                        )
                    st.caption("🟢 Profil proche de la majorité des admis · 🟡 Possible · 🔴 Les admis avaient surtout de meilleures mentions")
                    st.dataframe(
                        [
                            {
                                "": r["pastille"],
                                "Admis avec ton profil ou moins": None if r["part_admis_comparables"] is None else f"{sur_dix(r['part_admis_comparables'])} sur 10",
                                "Taux d'accès": r["taux_acces"],
                                "Formation": r["libelle"],
                                "Où": f"{r['etablissement'] or ''}, {r['commune'] or ''}".strip(", "),
                                "Places": r["nb_places"],
                                "Fiche": r["lien_parcoursup"],
                            }
                            for r in resultats
                        ],
                        hide_index=True,
                        width="stretch",
                        column_config={
                            "": st.column_config.TextColumn(width="small"),
                            "Admis avec ton profil ou moins": st.column_config.TextColumn(width="small", help="Parmi les admis néo-bacheliers de l'an dernier, combien avaient une mention égale ou inférieure à la tienne."),
                            "Taux d'accès": st.column_config.NumberColumn(format="%d %%", width="small", help="Part des candidats qui ont reçu une proposition."),
                            "Formation": st.column_config.TextColumn(width="large"),
                            "Fiche": st.column_config.LinkColumn(display_text="Parcoursup ↗"),
                        },
                    )
                    st.info(
                        "**Ce n'est pas ta probabilité d'être pris·e.** C'est le profil des admis de l'an dernier, "
                        "selon leur mention au bac. Ta lettre, ton projet, tes notes de première et de terminale et "
                        "tes appréciations comptent aussi. Vise un mélange de 🟢, 🟡 et un ou deux 🔴 qui te font rêver."
                    )

# ------------------------------------------------------------------ 3. Formations
with onglet_formations:
    if not etat["formations"]:
        st.info("Pas encore de formations Parcoursup. Lance `python -m orientation_etl all`.")
    else:
        mot = st.text_input("Une formation, une école ou une ville", placeholder="ex. BUT informatique, Créteil, infirmier")
        departement = st.selectbox("Département", ["Partout"] + requetes.departements(base))
        if not mot and departement == "Partout":
            st.caption("Tape un mot ou choisis un département pour commencer.")
        else:
            resultats = requetes.rechercher_formations(base, mot, departement=None if departement == "Partout" else departement)
            st.caption(f"{len(resultats)} résultat(s), 200 au maximum.")
            st.dataframe(
                [
                    {
                        "Formation": r["libelle"],
                        "Où": f"{r['etablissement'] or ''}, {r['commune'] or ''}".strip(", "),
                        "Places": r["nb_places"],
                        "Chances": chances(r["taux_acces"]),
                        "Fiche": r["lien_parcoursup"],
                    }
                    for r in resultats
                ],
                hide_index=True,
                width="stretch",
                column_config={
                    "Chances": st.column_config.TextColumn(help="Part des candidats qui ont reçu une proposition (taux d'accès Parcoursup)."),
                    "Fiche": st.column_config.LinkColumn(display_text="Parcoursup ↗"),
                },
            )
            if resultats and etat["metiers"]:
                choix = st.selectbox(
                    "💼 Ça mène à quels métiers ?",
                    resultats,
                    format_func=lambda r: f"{r['libelle']} · {r['commune'] or ''}",
                )
                metiers = requetes.metiers_de_formation(base, choix["cod_aff_form"])
                if metiers:
                    st.markdown("\n".join(f"- {m['metier']}" for m in metiers))
                else:
                    st.caption("Pas encore de métier rattaché avec assez de certitude pour cette formation.")

# ------------------------------------------------------------------ 4. Métiers
with onglet_metiers:
    if not etat["metiers"]:
        st.info("Pas encore de lien formation → métier. Lance `python -m orientation_etl all`.")
    else:
        exemple = st.pills("Des idées", EXEMPLES_METIERS, key="exemple_metier")
        mot_metier = st.text_input(
            "Un métier qui te fait envie",
            value=exemple or "",
            placeholder="ex. infirmier, développeur, architecte",
            key="mot_metier",
        )
        departement_m = st.selectbox("Département", ["Partout"] + requetes.departements(base), key="dep_metier")
        if mot_metier:
            resultats = requetes.formations_vers_metier(base, mot_metier, departement=None if departement_m == "Partout" else departement_m)
            if not resultats:
                st.caption("Rien trouvé. Essaie un mot plus court, par exemple « info » au lieu de « informaticien ».")
            else:
                st.caption(f"{len(resultats)} formation(s) y mènent, 200 au maximum.")
                st.dataframe(
                    [
                        {
                            "Métier": r["metier"],
                            "Formation": r["libelle"],
                            "Où": f"{r['etablissement'] or ''}, {r['commune'] or ''}".strip(", "),
                            "Chances": chances(r["taux_acces"]),
                            "Fiche": r["lien_parcoursup"],
                        }
                        for r in resultats
                    ],
                    hide_index=True,
                    width="stretch",
                    column_config={"Fiche": st.column_config.LinkColumn(display_text="Parcoursup ↗")},
                )

# ------------------------------------------------------------------ À savoir
with onglet_a_savoir:
    st.markdown(
        """
#### Ce que l'appli te dit
- Ce qu'ont fait les élèves des années d'avant : ce qu'ils ont demandé, ce qu'ils ont obtenu.
- Les métiers auxquels une formation mène officiellement.

#### D'où viennent les chiffres « je me fais recruter ? »
Du ministère de l'Enseignement supérieur (InserSup) : la part des diplômés qui ont un emploi salarié en France 12 ou 18 mois après leur diplôme, la part de ces emplois qui sont stables (CDI ou fonction publique), leur salaire net médian primes incluses (la moitié gagne plus, la moitié moins) et les secteurs qui les embauchent. Le salaire à l'heure est calculé sur 35 h par semaine. Ce sont de vrais diplômés, pas une estimation. Pour une licence, on montre aussi le master du même domaine : la plupart des étudiants continuent après la licence.

#### Ce qu'elle ne te dit pas
- **Tes** chances à toi : elles dépendent de ton dossier, de tes notes, de ta motivation. Pas d'une moyenne.
- Si un métier va te plaire : pour ça, rien ne vaut une discussion avec quelqu'un qui le fait, un stage, une porte ouverte.
- Les formations en apprentissage : Parcoursup les publie à part.
- L'emploi après un BTS ou des études de santé : ces chiffres arrivent dans une prochaine version.
- Public ou privé, grande entreprise ou PME, horaires décalés : pas encore dans les données publiques par formation.

#### À qui en parler
Ton prof principal, le ou la Psy-EN de ton lycée, le CIO près de chez toi, et les journées portes ouvertes (souvent de janvier à mars).
"""
    )
    st.caption(
        "Sources : ministère de l'Enseignement supérieur (Parcoursup), ONISEP, France compétences (RNCP), "
        "France Travail (ROME). Licence Ouverte 2.0."
    )
