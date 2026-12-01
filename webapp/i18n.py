"""Language of the interface (French by default, English on request).

Every visible text is written in both languages next to each other: ``t("Bonjour", "Hello")``.
Internal names (table columns, option values) stay in French; only what is shown is translated.
"""
from __future__ import annotations

import re
from typing import Any, Dict

import streamlit as st

LANGS = {"fr": "FR", "en": "EN"}


def lang() -> str:
    return st.session_state.get("lang", "fr")


def is_en() -> bool:
    return lang() == "en"


def t(fr: str, en: str) -> str:
    """The text in the current language."""
    return en if is_en() else fr


# column names of the tables (internal French name -> English display name)
COLS: Dict[str, str] = {
    "Méthode": "Method", "Rang": "Rank", "Distance totale": "Total distance",
    "Écart au meilleur (%)": "Gap to best (%)", "Tournées": "Tours", "Temps (s)": "Time (s)",
    "Gain du regroupement (%)": "Batching saving (%)", "Itérations": "Iterations",
    "Solution vérifiée": "Verified", "Scénario": "Scenario", "Commandes": "Orders", "Chariot": "Cart",
    "Demande": "Demand", "Parcours": "Routing", "Distance par commande": "Distance per order", "N°": "No.",
    "Origine": "Source", "Journée": "Day", "Méthodes testées": "Methods tested",
    "Meilleure(s) méthode(s)": "Best method(s)", "Tournée": "Tour", "Articles": "Items",
    "Remplissage": "Cart fill", "Longueur": "Length", "Marche (min)": "Walk (min)", "Arrêt": "Stop",
    "Allée": "Aisle", "Côté": "Side", "Emplacement": "Location", "Adresse": "Address",
    "Commande(s)": "Order(s)", "Distance parcourue": "Distance walked", "Commande": "Order",
    "Allées visitées": "Aisles visited", "Allées": "Aisles", "Tournée seule": "Single tour",
    "Part du chariot": "Share of cart", "Emplacements": "Locations", "Capacité du chariot": "Cart capacity",
    "Nombre de commandes": "Number of orders", "Type de demande": "Demand type",
    "Parcours du préparateur": "Picker routing", "Nombre d’allées": "Number of aisles",
    "Temps": "Time", "Distance": "Distance", "Remplissage du chariot": "Cart fill",
}
_UNIT = re.compile(r"^(.*?) \(([^()]*)\)$")


def tcol(name: str) -> str:
    """Display name of a column, e.g. 'Distance totale (m)' -> 'Total distance (m)' in English."""
    if not is_en():
        return name
    if name in COLS:
        return COLS[name]
    m = _UNIT.match(name)
    if m and m.group(1) in COLS:
        unit = {"UL": "LU"}.get(m.group(2), m.group(2))
        return f"{COLS[m.group(1)]} ({unit})"
    return name


def tcols(df) -> Any:
    """A copy of a table with translated column names (for display and downloads)."""
    return df.rename(columns={c: tcol(c) for c in df.columns}) if is_en() else df


# ------------------------------------------------------------------ numbers
def num(x: float, d: int = 1) -> str:
    """12 345,6 in French, 12,345.6 in English."""
    s = f"{x:,.{d}f}"
    return s if is_en() else s.replace(",", "\u202f").replace(".", ",")


def pct_txt(x: float, d: int = 1) -> str:
    return num(x, d) + ("%" if is_en() else " %")
