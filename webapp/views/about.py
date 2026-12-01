"""À propos : ce que fait l’application, l’équipe, l’utilisation hors ligne."""
from __future__ import annotations

import streamlit as st

from ..common import REPO_URL, footer, page_header, t


def render() -> None:
    page_header(t("À propos", "About"),
                t("Ce que fait l’application, qui l’a réalisée, et comment l’utiliser sur votre ordinateur.",
                  "What the app does, who made it, and how to use it on your own computer."), with_units=False)
    c1, c2 = st.columns([3, 2], gap="large")
    repo = f"[{REPO_URL.replace('https://', '')}]({REPO_URL})"
    with c1:
        st.markdown(t(f"""
##### Ce que fait l’application
Elle aide à préparer les commandes d’un entrepôt en **regroupant les commandes en tournées** : chaque tournée
tient dans un chariot, et l’ensemble fait marcher le préparateur le moins possible. Neuf méthodes sont
disponibles, de la règle la plus simple au modèle exact, et chaque solution est contrôlée avant d’être
affichée.

##### Réalisation
**Projet CL02 – Université de Technologie de Troyes (automne 2026)**
Daniel Oliveira Fernandes · Tasnim Leseur · Antonio Pereira Queiroz

**Code source :** {repo}
""", f"""
##### What the app does
It helps pick the orders of a warehouse by **batching orders into tours**: each tour fits in one cart, and
together they make the picker walk as little as possible. Nine methods are available, from the simplest rule
to the exact model, and every solution is checked before it is shown.

##### Credits
**Projet CL02 – Université de Technologie de Troyes (automne 2026)**
Daniel Oliveira Fernandes · Tasnim Leseur · Antonio Pereira Queiroz

**Source code:** {repo}
"""))
    with c2, st.container(border=True):
        st.markdown(t("""
##### Utiliser l’application sans Internet
1. Télécharger le projet depuis GitHub.
2. Dans le dossier du projet :
""", """
##### Use the app without Internet
1. Download the project from GitHub.
2. In the project folder:
"""))
        st.code("python -m venv .venv\n.venv\\Scripts\\python.exe -m pip install -r requirements.txt\n"
                ".venv\\Scripts\\python.exe -m streamlit run streamlit_app.py", language="bash")
        st.markdown(t("L’application s’ouvre dans le navigateur à l’adresse **http://localhost:8501**.",
                      "The app opens in the browser at **http://localhost:8501**."))
        st.markdown(t("##### Technologies", "##### Technologies"))
        st.caption(t("Python, Streamlit, NumPy, pandas, SciPy (solveur HiGHS), Altair.",
                     "Python, Streamlit, NumPy, pandas, SciPy (HiGHS solver), Altair."))
    footer()
