"""Pages of the application (top navigation bar)."""
from __future__ import annotations

from typing import Dict, List

import streamlit as st

from .i18n import t

PAGES: Dict[str, "st.Page"] = {}


def build_pages() -> List["st.Page"]:
    from . import (page_about as about, page_compare as compare, page_data as data, page_guide as guide,
                   page_history as history, page_home as home, page_simulate as simulate)
    PAGES.clear()
    PAGES.update({
        "home": st.Page(home.render, title=t("Accueil", "Home"), icon=":material/home:", url_path="accueil", default=True),
        "guide": st.Page(guide.render, title=t("Guide", "Guide"), icon=":material/menu_book:", url_path="guide"),
        "simulate": st.Page(simulate.render, title=t("Simuler", "Simulate"), icon=":material/play_circle:",
                            url_path="simuler"),
        "compare": st.Page(compare.render, title=t("Comparer", "Compare"), icon=":material/compare_arrows:",
                           url_path="comparer"),
        "history": st.Page(history.render, title=t("Mes résultats", "My results"), icon=":material/history:",
                           url_path="mes-resultats"),
        "data": st.Page(data.render, title=t("Données", "Data"), icon=":material/table_view:",
                        url_path="donnees"),
        "about": st.Page(about.render, title=t("À propos", "About"), icon=":material/info:", url_path="a-propos"),
    })
    return list(PAGES.values())


def link(key: str, label: str, icon: str = "") -> None:
    st.page_link(PAGES[key], label=label, icon=icon or None)


def go(key: str) -> None:
    st.switch_page(PAGES[key])
