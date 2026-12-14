"""Normalisation des libelles : c'est ici que se joue la qualite de la jointure."""

from __future__ import annotations

import re
import unicodedata

# Prefixes de filiere que Parcoursup accole au libelle et qu'Onisep met dans une colonne a part.
PREFIXES = [
    "bts - services - ", "bts - production - ", "bts - ",
    "btsa - ", "btsm - ", "dut - ", "but - ",
    "cpge - ", "classe preparatoire - ",
    "licence - ", "licence professionnelle - ", "master - ",
    "de - ", "diplome d etat - ", "diplome - ",
    "dn made - ", "dma - ", "dts - ", "dsaa - ",
    "ecole - ", "certificat - ", "titre - ",
]

ABREVIATIONS = {
    "staps": "sciences et techniques des activites physiques et sportives",
    "iut": "institut universitaire de technologie",
    "iae": "institut d administration des entreprises",
    "insa": "institut national des sciences appliquees",
    "ens": "ecole normale superieure",
    "bts": "brevet de technicien superieur",
    "but": "bachelor universitaire de technologie",
    "cpge": "classe preparatoire aux grandes ecoles",
    "qse": "qualite securite environnement",
    "hse": "hygiene securite environnement",
    "rh": "ressources humaines",
    "si": "systemes d information",
    "sn": "systemes numeriques",
    "ee": "electricite electronique",
    "gc": "genie civil",
    "ge": "genie electrique",
    "gm": "genie mecanique",
    "info": "informatique",
    "sio": "services informatiques aux organisations",
    "com": "communication",
}

STOPWORDS = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "en", "aux", "au", "un", "une", "pour", "par", "sur", "a", "option", "specialite", "parcours"}

WORD_RE = re.compile(r"[a-z0-9]+")


def sans_accents(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c))


def cle_libelle(value: str | None, *, retirer_prefixe: bool = True, developper: bool = True) -> str:
    """Retourne une cle comparable : minuscules, sans accents, sans ponctuation, mots tries."""
    if not value:
        return ""
    text = sans_accents(str(value)).lower()
    text = text.replace("'", " ").replace("\u2019", " ")
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    if retirer_prefixe:
        for prefix in PREFIXES:
            if text.startswith(prefix):
                text = text[len(prefix):]
                break
    words = [w for w in text.split() if w not in STOPWORDS]
    if developper:
        words = [ABREVIATIONS.get(w, w) for w in words]
    return " ".join(words)


def mots_cles(value: str | None) -> set[str]:
    return set(cle_libelle(value).split())


def type_formation_normalise(value: str | None) -> str:
    """Ramene 'BTS - BTSA - BTSM' ou 'BTS' a la meme famille."""
    cle = cle_libelle(value, retirer_prefixe=False, developper=False)
    for famille, motifs in {
        "bts": ("bts", "btsa", "btsm"),
        "but": ("but", "dut"),
        "cpge": ("cpge", "prepa", "classe preparatoire"),
        "licence": ("licence",),
        "master": ("master",),
        "doctorat": ("doctorat",),
        "cap": ("cap",),
        "bac pro": ("bac professionnel", "bac pro"),
    }.items():
        if any(cle.startswith(m) or f" {m}" in f" {cle}" for m in motifs):
            return famille
    return cle.split(" ")[0] if cle else ""
