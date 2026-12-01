"""À propos : ce que fait l’application, l’équipe, l’utilisation hors ligne."""
from __future__ import annotations

import streamlit as st

from ..common import REPO_URL, footer, page_header


def render() -> None:
    page_header("À propos", "Ce que fait l’application, qui l’a réalisée, et comment l’utiliser sur votre ordinateur.",
                with_units=False)
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.markdown(f"""
##### Ce que fait l’application
Elle aide à préparer les commandes d’un entrepôt en **regroupant les commandes en tournées** : chaque tournée
tient dans un chariot, et l’ensemble fait marcher le préparateur le moins possible. Neuf méthodes sont
disponibles, de la règle la plus simple au modèle exact, et chaque solution est contrôlée avant d’être
affichée.

##### Réalisation
**Projet CL02 – Université de Technologie de Troyes (automne 2026)**
Daniel Oliveira Fernandes · Tasnim Leseur · Antonio Pereira Queiroz

**Code source :** [{REPO_URL.replace('https://', '')}]({REPO_URL})
""")
    with c2, st.container(border=True):
        st.markdown("""
##### Utiliser l’application sans Internet
1. Télécharger le projet depuis GitHub.
2. Dans le dossier du projet :
""")
        st.code("python -m venv .venv\n.venv\\Scripts\\python.exe -m pip install -r requirements.txt\n"
                ".venv\\Scripts\\python.exe -m streamlit run streamlit_app.py", language="bash")
        st.markdown("L’application s’ouvre dans le navigateur à l’adresse **http://localhost:8501**.")
        st.markdown("##### Technologies")
        st.caption("Python, Streamlit, NumPy, pandas, SciPy (solveur HiGHS), Altair.")
    footer()
