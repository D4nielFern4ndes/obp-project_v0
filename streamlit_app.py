"""Application web du projet CL02 – regroupement de commandes (order batching).

Lancer en local :   python -m streamlit run streamlit_app.py
Déploiement :       Streamlit Community Cloud, fichier principal = streamlit_app.py

Les pages sont dans ``webapp/views`` ; les algorithmes dans ``src/obp``.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for p in (ROOT / "src", ROOT):                # package obp + package webapp, sans installation
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Order batching – CL02", page_icon="📦",
                   layout="wide", initial_sidebar_state="collapsed")

from webapp.common import inject_css, top_bar  # noqa: E402
from webapp.nav import build_pages  # noqa: E402

inject_css()
page = st.navigation(build_pages(), position="top")
top_bar()                                     # units and language, on every page
page.run()
