"""Pages of the application (top navigation bar)."""
from __future__ import annotations

from typing import Dict, List

import streamlit as st

PAGES: Dict[str, "st.Page"] = {}


def build_pages() -> List["st.Page"]:
    from .views import about, compare, data, guide, history, home, simulate
    PAGES.clear()
    PAGES.update({
        "home": st.Page(home.render, title="Accueil", icon=":material/home:", url_path="accueil", default=True),
        "guide": st.Page(guide.render, title="Guide méthodologique", icon=":material/menu_book:", url_path="guide"),
        "simulate": st.Page(simulate.render, title="Simuler un scénario", icon=":material/play_circle:",
                            url_path="simuler"),
        "compare": st.Page(compare.render, title="Comparer des scénarios", icon=":material/compare_arrows:",
                           url_path="comparer"),
        "history": st.Page(history.render, title="Mes résultats", icon=":material/history:",
                           url_path="mes-resultats"),
        "data": st.Page(data.render, title="Données des instances", icon=":material/table_view:",
                        url_path="donnees"),
        "about": st.Page(about.render, title="À propos", icon=":material/info:", url_path="a-propos"),
    })
    return list(PAGES.values())


def link(key: str, label: str, icon: str = "") -> None:
    st.page_link(PAGES[key], label=label, icon=icon or None)


def go(key: str) -> None:
    st.switch_page(PAGES[key])
