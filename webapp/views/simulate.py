"""Simuler un scénario : réglages à gauche, résultat à droite."""
from __future__ import annotations

import streamlit as st

from ..common import (METHODS, empty_state, footer, loader, log_run, method_key, method_label, page_header, run,
                      scenario_title, t)
from ..nav import link
from ..widgets import method_form, result_view, scenario_form, seed_of


def _save(last: dict) -> None:
    default = t(f"{last['scn']['n']} commandes · chariot {last['scn']['C']} · {method_label(last['spec'])}",
                f"{last['scn']['n']} orders · cart {last['scn']['C']} · {method_label(last['spec'])}")
    with st.popover(t("Garder pour comparer", "Keep to compare"), icon=":material/bookmark_add:"):
        name = st.text_input(t("Nom", "Name"), value=default, key="sim_name")
        if st.button(t("Enregistrer", "Save"), type="primary", key="sim_save"):
            saved = st.session_state.setdefault("saved", [])
            saved.append(dict(name=name or default, **last))
            st.toast(t(f"Enregistré : « {name} ». Retrouvez-le dans « Comparer des scénarios ».",
                       f"Saved: “{name}”. Find it in “Compare”."), icon=":material/check_circle:")
        nsaved = len(st.session_state.get("saved", []))
        st.caption(t(f"{nsaved} scénario(s) déjà enregistré(s).", f"{nsaved} scenario(s) already saved."))


def render() -> None:
    page_header(t("Simuler un scénario", "Simulate a scenario"),
                t("Décrivez une journée d’entrepôt, choisissez une méthode de regroupement, puis lancez le "
                  "calcul : les tournées s’affichent sur le plan.",
                  "Describe a warehouse day, choose a batching method, then run the calculation: the tours are "
                  "drawn on the plan."))
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown(t("#### 1. La journée", "#### 1. The day"))
            scn = scenario_form("sim", default="Petite journée")
        with st.container(border=True):
            st.markdown(t("#### 2. La méthode", "#### 2. The method"))
            if scn is None:
                st.caption(t("Définissez d’abord la journée.", "Define the day first."))
                spec, ok = None, False
            else:
                spec, ok = method_form("sim", scn, default="ts", assistant=True)
        go = st.button(t("Lancer la simulation", "Run the simulation"), type="primary", width="stretch",
                       icon=":material/play_arrow:", disabled=not (scn and spec and ok))
        if scn and scn["n"] > 60:
            st.caption(t("Grand scénario : les méthodes avancées peuvent prendre une minute ou plus en ligne. "
                         "Une limite de temps existe dans les réglages avancés.",
                         "Large scenario: the advanced methods can take a minute or more online. A time limit is "
                         "available in the advanced settings."))
    with right:
        if go:
            ph = loader(t(f"Calcul en cours : {method_label(spec)}", f"Computing: {method_label(spec)}"),
                        t(f"{scn['n']} commandes, chariot de {scn['C']} articles. Durée habituelle pour 60 commandes : "
                          f"{METHODS[method_key(spec)]['speed']}. Le résultat s’affichera ici.",
                          f"{scn['n']} orders, cart of {scn['C']} items. Usual time for 60 orders: "
                          f"{METHODS[method_key(spec)]['speed']}. The result will appear here."))
            try:
                run(scn, spec, seed_of("sim"))
                log_run(scn, spec, seed_of("sim"), "Simulation")
                st.session_state["sim_last"] = dict(scn=scn, spec=spec, seed=seed_of("sim"))
            except Exception as exc:
                st.error(t(f"Le calcul n’a pas abouti ({type(exc).__name__} : {exc}). Essayez un scénario "
                           "plus petit ou une autre méthode.",
                           f"The calculation did not finish ({type(exc).__name__}: {exc}). Try a smaller scenario "
                           "or another method."))
            ph.empty()
        last = st.session_state.get("sim_last")
        if not last:
            empty_state(t("Le résultat s’affichera ici", "The result will appear here"),
                        t("Réglez la journée et la méthode à gauche, puis cliquez sur **Lancer la simulation**. "
                          "Pour un premier essai, gardez « Petite journée » et la recherche tabou : "
                          "le calcul prend moins d’une seconde.",
                          "Set the day and the method on the left, then click **Run the simulation**. For a first "
                          "try, keep “Small day” and tabu search: the calculation takes less than a second."))
            st.write("")
            link("guide", t("Comprendre d’abord le problème et les méthodes",
                            "Understand the problem and the methods first"), ":material/menu_book:")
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
            st.caption(t(":material/history: Calcul repris de « Mes résultats ». Pour le refaire avec d’autres "
                         "réglages, modifiez-les à gauche puis lancez la simulation.",
                         ":material/history: Calculation reopened from “My results”. To redo it with other "
                         "settings, change them on the left and run the simulation."))
        elif changed:
            st.caption(t(":material/info: Les réglages ont changé depuis ce calcul : cliquez sur « Lancer la "
                         "simulation » pour mettre le résultat à jour.",
                         ":material/info: The settings have changed since this calculation: click “Run the "
                         "simulation” to update the result."))
        result_view("simres", last["scn"], last["spec"], res)
    footer()
