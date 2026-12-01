"""Simuler un scénario : réglages à gauche, résultat à droite."""
from __future__ import annotations

import streamlit as st

from ..common import (METHODS, empty_state, footer, loader, log_run, method_key, method_label, page_header, run,
                      scenario_title)
from ..nav import link
from ..widgets import method_form, result_view, scenario_form, seed_of


def _save(last: dict) -> None:
    default = f"{last['scn']['n']} commandes · chariot {last['scn']['C']} · {method_label(last['spec'])}"
    with st.popover("Garder pour comparer", icon=":material/bookmark_add:"):
        name = st.text_input("Nom", value=default, key="sim_name")
        if st.button("Enregistrer", type="primary", key="sim_save"):
            saved = st.session_state.setdefault("saved", [])
            saved.append(dict(name=name or default, **last))
            st.toast(f"Enregistré : « {name} ». Retrouvez-le dans « Comparer des scénarios ».",
                     icon=":material/check_circle:")
        st.caption(f"{len(st.session_state.get('saved', []))} scénario(s) déjà enregistré(s).")


def render() -> None:
    page_header("Simuler un scénario",
                "Décrivez une journée d’entrepôt, choisissez une méthode de regroupement, puis lancez le "
                "calcul : les tournées s’affichent sur le plan.")
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("#### 1. La journée")
            scn = scenario_form("sim", default="Petite journée")
        with st.container(border=True):
            st.markdown("#### 2. La méthode")
            if scn is None:
                st.caption("Définissez d’abord la journée.")
                spec, ok = None, False
            else:
                spec, ok = method_form("sim", scn, default="ts", assistant=True)
        go = st.button("Lancer la simulation", type="primary", width="stretch", icon=":material/play_arrow:",
                       disabled=not (scn and spec and ok))
        if scn and scn["n"] > 60:
            st.caption("Grand scénario : les méthodes avancées peuvent prendre une minute ou plus en ligne. "
                       "Une limite de temps existe dans les réglages avancés.")
    with right:
        if go:
            ph = loader(f"Calcul en cours : {method_label(spec)}",
                        f"{scn['n']} commandes, chariot de {scn['C']} articles. Durée habituelle pour 60 commandes : "
                        f"{METHODS[method_key(spec)]['speed']}. Le résultat s’affichera ici.")
            try:
                run(scn, spec, seed_of("sim"))
                log_run(scn, spec, seed_of("sim"), "Simulation")
                st.session_state["sim_last"] = dict(scn=scn, spec=spec, seed=seed_of("sim"))
            except Exception as exc:
                st.error(f"Le calcul n’a pas abouti ({type(exc).__name__} : {exc}). Essayez un scénario "
                         "plus petit ou une autre méthode.")
            ph.empty()
        last = st.session_state.get("sim_last")
        if not last:
            empty_state("Le résultat s’affichera ici",
                        "Réglez la journée et la méthode à gauche, puis cliquez sur **Lancer la simulation**. "
                        "Pour un premier essai, gardez « Petite journée » et la recherche tabou : "
                        "le calcul prend moins d’une seconde.")
            st.write("")
            link("guide", "Comprendre d’abord le problème et les méthodes", ":material/menu_book:")
            footer()
            return
        res = run(last["scn"], last["spec"], last["seed"])
        changed = scn is not None and spec is not None and (scn != last["scn"] or spec != last["spec"])
        h1, h2 = st.columns([2, 1.25], vertical_alignment="bottom")
        h1.markdown(f"### {method_label(last['spec'])}")
        h1.caption(scenario_title(last["scn"]))
        with h2:
            _save(last)
        if last.get("from_history"):
            st.caption(":material/history: Calcul repris de « Mes résultats ». Pour le refaire avec d’autres "
                       "réglages, modifiez-les à gauche puis lancez la simulation.")
        elif changed:
            st.caption(":material/info: Les réglages ont changé depuis ce calcul : cliquez sur « Lancer la "
                       "simulation » pour mettre le résultat à jour.")
        result_view("simres", last["scn"], last["spec"], res)
    footer()
