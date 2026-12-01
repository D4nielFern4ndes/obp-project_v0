"""Comparer : méthodes sur un même scénario, scénarios enregistrés, effet d’un paramètre."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from ..charts import convergence_chart, lines_by_method, method_bars, scatter_tradeoff
from ..common import (DEMANDS, EXACT_MAX_C, EXACT_MAX_N, METHODS, ROUTINGS, SPEC_DEFAULT, best_methods, dcol, demand_label, dunit,
                      empty_state, fmt_d, footer, fr, join_fr, keep, to_disp, kpi_row, loader, log_run, method_key, method_label, note, num_cols,
                      page_header, pct, run, runs_frame, scenario_title, secs, t, tcols, is_en)
from ..nav import link
from ..widgets import method_form, scenario_form

QUICK = ["fcfs", "cw", "ls", "ts", "abhc", "math_ts"]


def _spec(key: str) -> str:
    return SPEC_DEFAULT.get(key, key)


def _run_many(jobs: List[tuple], origin: str) -> None:
    """Run (scenario, spec, seed) jobs with a loading card and a progress bar; cached runs are instantaneous."""
    card = st.empty()
    bar = st.progress(0.0, text=t("Préparation…", "Getting ready…"))
    n = len(jobs)
    for i, (scn, spec, seed) in enumerate(jobs):
        with card:
            speed = METHODS[method_key(spec)]["speed"]
            loader(t(f"Calcul {i + 1} sur {n} : {method_label(spec)}", f"Calculation {i + 1} of {n}: {method_label(spec)}"),
                   t(f"{scn['n']} commandes, chariot de {scn['C']} articles. Durée habituelle pour 60 commandes : "
                     f"{speed}.", f"{scn['n']} orders, cart of {scn['C']} items. Usual time for 60 orders: {speed}."))
        p = "s" if i > 1 else ""
        bar.progress(i / n, text=t(f"{i} calcul{p} terminé{p} sur {n}", f"{i} of {n} calculation{p} done"))
        try:
            run(scn, spec, seed)
            log_run(scn, spec, seed, origin)
        except Exception as exc:
            st.error(t(f"{method_label(spec)} n’a pas abouti ({type(exc).__name__} : {exc}).",
                       f"{method_label(spec)} did not finish ({type(exc).__name__}: {exc})."))
    card.empty()
    bar.empty()


# --------------------------------------------------- methods on one scenario
def _methods_tab() -> None:
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown(t("#### La journée", "#### The day"))
            scn = scenario_form("cmpm", default="Petite journée")
        with st.container(border=True):
            st.markdown(t("#### Les méthodes", "#### The methods"))
            too_big = bool(scn and (scn["n"] > EXACT_MAX_N or scn["C"] > EXACT_MAX_C))
            keys = [k for k in METHODS if not (k == "exact" and too_big)]
            sel = st.pills(t("Méthodes à comparer", "Methods to compare"), keys, selection_mode="multi",
                           **keep("cmpm_sel", default=[k for k in QUICK if k in keys]), key="cmpm_sel",
                           format_func=lambda k: METHODS[k]["short"], label_visibility="collapsed")
            total = " · ".join(f"{METHODS[k]['short']} {METHODS[k]['speed']}" for k in sel) if sel else ""
            st.caption(t("Temps indicatifs pour 60 commandes : ", "Indicative times for 60 orders: ") + total if sel
                       else t("Choisissez au moins une méthode.", "Choose at least one method."))
            if too_big:
                st.caption(t(f"Le modèle exact n’est proposé que jusqu’à {EXACT_MAX_N} commandes et un chariot de "
                             f"{EXACT_MAX_C} articles.",
                             f"The exact model is only offered up to {EXACT_MAX_N} orders and a cart of "
                             f"{EXACT_MAX_C} items."))
        go = st.button(t("Comparer les méthodes", "Compare the methods"), type="primary", width="stretch",
                       icon=":material/compare_arrows:", disabled=not (scn and sel))
    with right:
        if go:
            _run_many([(scn, _spec(k), 0) for k in sel], "Comparaison de méthodes")
            st.session_state["cmpm_last"] = dict(scn=scn, specs=[_spec(k) for k in sel])
        last = st.session_state.get("cmpm_last")
        if not last:
            empty_state(t("Toutes les méthodes sur les mêmes commandes", "All the methods on the same orders"),
                        t("Choisissez une journée et les méthodes à mettre en concurrence, puis cliquez sur "
                          "**Comparer les méthodes**. Chaque méthode traite exactement les mêmes commandes : "
                          "la comparaison est équitable.",
                          "Choose a day and the methods to put head to head, then click **Compare the methods**. "
                          "Each method handles exactly the same orders: the comparison is fair."))
            return
        results = [(method_label(s), run(last["scn"], s, 0)) for s in last["specs"]]
        kmap = {method_label(s): method_key(s) for s in last["specs"]}
        df = runs_frame(results)                       # ranked: shortest distance first
        DT = dcol("Distance totale")
        keys = [kmap[m] for m in df["Méthode"]]
        best = df.iloc[0]
        worst = df.iloc[-1]
        tied = best_methods(df)                         # all methods with the shortest distance
        top = df[df["Méthode"].isin(tied)]
        tours = sorted(set(top["Tournées"]))
        near = df[df[DT] <= best[DT] * 1.002].sort_values("Temps (s)").iloc[0]
        if near["Méthode"] in tied:
            near_txt = (t("la meilleure, et la plus rapide", "the best, and the fastest") if len(tied) == 1
                        else t("la plus rapide des meilleures", "the fastest of the best"))
        else:
            near_txt = t(f"à moins de 0,2 % de la meilleure, en {secs(near['Temps (s)'])}",
                         f"within 0.2% of the best, in {secs(near['Temps (s)'])}")
        st.markdown(t("### Résultat de la comparaison", "### Result of the comparison"))
        st.caption(scenario_title(last["scn"]))
        tours_txt = t(f" en {tours[0]} tournées", f" in {tours[0]} tours") if len(tours) == 1 else ""
        kpi_row([
            (t("Meilleure méthode", "Best method") if len(tied) == 1
             else t(f"Meilleures méthodes, ex æquo ({len(tied)})", f"Best methods, tied ({len(tied)})"),
             join_fr(tied), f"{fmt_d(best[DT])}{tours_txt}", True),
            (t("Meilleur compromis", "Best balance"), near["Méthode"], near_txt, False),
            (t("Écart avec la moins bonne", "Gap with the weakest"), pct(worst["Écart au meilleur (%)"]),
             t(f"de marche en plus avec {worst['Méthode']}", f"more walking with {worst['Méthode']}"), False),
        ])
        st.write("")
        t1, t2, t3 = st.tabs([t("Classement", "Ranking"), t("Qualité ou rapidité ?", "Quality or speed?"),
                              t("Progression du calcul", "Search progress")])
        with t1:
            st.altair_chart(method_bars(df, "Écart au meilleur (%)", keys, zero_label=t("meilleure", "best")),
                            width="stretch")
            st.caption(t("Marche en plus par rapport à la meilleure méthode de cette comparaison : 0 % pour la "
                         "meilleure, plus la barre est longue, plus la méthode fait marcher.",
                         "Extra walking compared with the best method of this comparison: 0% for the best; the "
                         "longer the bar, the more the method makes the picker walk."))
        with t2:
            st.altair_chart(scatter_tradeoff(df, keys, "Temps (s)", DT), width="stretch")
            st.caption(t("En bas à gauche : les méthodes qui font peu marcher et calculent vite.",
                         "Bottom left: the methods that walk little and compute fast."))
        with t3:
            ch = convergence_chart([dict(label=lbl, key=kmap[lbl], res=r) for lbl, r in results])
            if ch is None:
                st.caption(t("Aucune des méthodes choisies n’a de progression à montrer.",
                             "None of the chosen methods has any progress to show."))
            else:
                st.altair_chart(ch, width="stretch")
        shown = tcols(df)
        st.dataframe(shown, hide_index=True, width="stretch", column_config=num_cols(shown))
        st.download_button(t("Télécharger le tableau (CSV)", "Download the table (CSV)"),
                           shown.to_csv(index=False).encode(),
                           t("comparaison_methodes.csv", "method_comparison.csv"), "text/csv",
                           icon=":material/download:")


# ------------------------------------------------------- saved scenarios
def _saved_tab() -> None:
    saved: List[Dict[str, Any]] = st.session_state.setdefault("saved", [])
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown(t("#### Ajouter un scénario", "#### Add a scenario"))
            scn = scenario_form("cmps", default="Journée type")
            spec, ok = method_form("cmps", scn, default="ts") if scn else (None, False)
            default = (t(f"{scn['n']} commandes · chariot {scn['C']} · {method_label(spec)}",
                         f"{scn['n']} orders · cart {scn['C']} · {method_label(spec)}") if scn and spec else "")
            name = st.text_input(t("Nom du scénario", "Scenario name"), value=default, key="cmps_name")
            if st.button(t("Calculer et ajouter", "Compute and add"), type="primary", width="stretch",
                         icon=":material/add:", disabled=not (scn and spec and ok)):
                ph = loader(t(f"Calcul en cours : {method_label(spec)}", f"Computing: {method_label(spec)}"),
                            t(f"{scn['n']} commandes.", f"{scn['n']} orders."))
                run(scn, spec, 0)
                ph.empty()
                log_run(scn, spec, 0, "Scénario enregistré")
                saved.append(dict(name=name or default, scn=scn, spec=spec, seed=0))
                st.rerun()
        st.caption(t("Vous pouvez aussi garder un résultat depuis « Simuler un scénario ».",
                     "You can also keep a result from “Simulate”."))
    with right:
        if not saved:
            empty_state(t("Aucun scénario enregistré", "No saved scenario"),
                        t("Ajoutez des scénarios avec le formulaire, par exemple la même journée avec un chariot "
                          "de 45 puis de 75 articles, pour les comparer côte à côte.",
                          "Add scenarios with the form, for example the same day with a cart of 45 then 75 items, "
                          "to compare them side by side."))
            st.write("")
            link("simulate", t("Ou simuler un scénario puis le garder", "Or simulate a scenario and keep it"),
                 ":material/play_circle:")
            return
        rows, keys = [], []
        for s in saved:
            r = run(s["scn"], s["spec"], s["seed"])
            keys.append(method_key(s["spec"]))
            rows.append({"Scénario": s["name"], "Commandes": s["scn"]["n"], "Chariot": s["scn"]["C"],
                         "Demande": demand_label(s["scn"]["demand"]),
                         "Parcours": ROUTINGS[s["scn"]["routing"]].split(" (")[0],
                         "Méthode": method_label(s["spec"]),
                         dcol("Distance totale"): round(to_disp(r["row"]["total"]), 1),
                         dcol("Distance par commande"): round(to_disp(r["row"]["total"]) / s["scn"]["n"], 1),
                         "Gain du regroupement (%)": round(r["saving"], 2), "Tournées": r["row"]["n_batches"],
                         "Temps (s)": round(r["row"]["time"], 2)})
        df = pd.DataFrame(rows)
        st.markdown(t(f"### Vos {len(df)} scénarios", f"### Your {len(df)} scenarios"))
        t1, t2 = st.tabs([t("Distance par commande", "Distance per order"), t("Gain du regroupement", "Batching saving")])
        with t1:
            st.altair_chart(method_bars(df, dcol("Distance par commande"), keys, label="Scénario", fmt=".1f",
                                        unit=f" {dunit()}"), width="stretch")
            st.caption(t("Permet de comparer des scénarios de tailles différentes : moins, c’est mieux.",
                         "Lets you compare scenarios of different sizes: lower is better."))
        with t2:
            st.altair_chart(method_bars(df, "Gain du regroupement (%)", keys, label="Scénario"), width="stretch")
            st.caption(t("Marche évitée en regroupant les commandes, par rapport à une tournée par commande.",
                         "Walking avoided by batching the orders, compared with one tour per order."))
        shown = tcols(df)
        st.dataframe(shown, hide_index=True, width="stretch", column_config=num_cols(shown))
        c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom")
        rm = c1.multiselect(t("Retirer des scénarios", "Remove scenarios"), [s["name"] for s in saved], key="cmps_rm",
                            placeholder=t("Choisir les scénarios à retirer", "Choose the scenarios to remove"))
        if c2.button(t("Retirer", "Remove"), disabled=not rm, width="stretch", icon=":material/delete:"):
            st.session_state["saved"] = [s for s in saved if s["name"] not in rm]
            st.rerun()
        c3.download_button("CSV", shown.to_csv(index=False).encode(), t("mes_scenarios.csv", "my_scenarios.csv"),
                           "text/csv", width="stretch", icon=":material/download:")


# --------------------------------------------------------- sensitivity
PARAMS = {        # internal key -> (scenario field, values, value label)
    "Capacité du chariot": ("C", [30, 45, 60, 75], lambda v: t(f"{v} articles", f"{v} items")),
    "Nombre de commandes": ("n", [20, 40, 60, 80], lambda v: t(f"{v} commandes", f"{v} orders")),
    "Type de demande": ("demand", list(DEMANDS), lambda v: t("Uniforme", "Uniform") if v == "UDD"
                        else t("Par classes", "By classes")),
    "Parcours du préparateur": ("routing", list(ROUTINGS), lambda v: ROUTINGS[v].split(" (")[0]),
    "Nombre d’allées": ("aisles", [6, 10, 14, 20], lambda v: t(f"{v} allées", f"{v} aisles")),
}
PARAMS_EN = {"Capacité du chariot": "Cart capacity", "Nombre de commandes": "Number of orders",
             "Type de demande": "Type of demand", "Parcours du préparateur": "Picker routing",
             "Nombre d’allées": "Number of aisles"}


def _pname(key: str) -> str:
    return t(key, PARAMS_EN[key])


METRICS = {"dist": ("Distance par commande", "Distance per order"), "gain": ("Gain du regroupement", "Batching saving"),
           "tours": ("Nombre de tournées", "Number of tours"), "time": ("Temps de calcul", "Computing time")}


def _metric_col(key: str) -> str:
    return {"dist": dcol("Distance par commande"), "gain": "Gain du regroupement (%)", "tours": "Tournées",
            "time": "Temps (s)"}[key]


def _sensitivity_tab() -> None:
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown(t("#### Journée de base", "#### Base day"))
            base = scenario_form("sens", default="Petite journée")
        with st.container(border=True):
            st.markdown(t("#### Ce que l’on fait varier", "#### What changes"))
            pkey = st.radio(t("Paramètre", "Setting"), list(PARAMS), key="sens_p", format_func=_pname)
            field, values, fmt = PARAMS[pkey]
            vals = st.pills(t("Valeurs", "Values"), values, selection_mode="multi", **keep(f"sens_v_{field}", default=values), format_func=fmt,
                            key=f"sens_v_{field}")
            meths = st.pills(t("Méthodes", "Methods"), ["fcfs", "cw", "ts", "abhc", "math_ts"], selection_mode="multi",
                             **keep("sens_m", default=["cw", "ts"]), format_func=lambda k: METHODS[k]["short"], key="sens_m")
            nj = len(vals) * len(meths)
            st.caption(t(f"{nj} calculs à lancer, les autres réglages restent fixes.",
                         f"{nj} calculations to run; the other settings stay fixed."))
        disabled = not (base and vals and meths) or bool(base and base.get("json"))
        go = st.button(t("Lancer l’analyse", "Run the analysis"), type="primary", width="stretch",
                       icon=":material/insights:", disabled=disabled)
        if base and base.get("json"):
            st.caption(t("L’analyse s’applique aux journées générées, pas aux fichiers importés.",
                         "The analysis applies to generated days, not to imported files."))
    with right:
        if go:
            vals_sorted = [v for v in values if v in vals]
            jobs = [(dict(base, **{field: v}), _spec(m), 0) for v in vals_sorted for m in meths]
            _run_many(jobs, "Effet d’un paramètre")
            st.session_state["sens_last"] = dict(base=base, field=field, pname=pkey, vals=vals_sorted,
                                                 meths=[m for m in ["fcfs", "cw", "ts", "abhc", "math_ts"]
                                                        if m in meths])
        last = st.session_state.get("sens_last")
        if not last:
            empty_state(t("Un seul réglage change, tout le reste est fixe", "One setting changes, everything else is fixed"),
                        t("Par exemple : que se passe-t-il quand le chariot passe de 30 à 75 articles ? Choisissez "
                          "le paramètre et les méthodes, puis cliquez sur **Lancer l’analyse**.",
                          "For example: what happens when the cart goes from 30 to 75 items? Choose the setting and "
                          "the methods, then click **Run the analysis**."))
            return
        field, _, fmt = PARAMS[last["pname"]]
        pcol = _pname(last["pname"])
        rows = []
        for v in last["vals"]:
            scn = dict(last["base"], **{field: v})
            for m in last["meths"]:
                r = run(scn, _spec(m), 0)
                rows.append({pcol: fmt(v), "Méthode": METHODS[m]["short"],
                             dcol("Distance totale"): round(to_disp(r["row"]["total"]), 1),
                             dcol("Distance par commande"): round(to_disp(r["row"]["total"]) / scn["n"], 1),
                             "Gain du regroupement (%)": round(r["saving"], 2), "Tournées": r["row"]["n_batches"],
                             "Temps (s)": round(r["row"]["time"], 2)})
        df = pd.DataFrame(rows)
        order = [fmt(v) for v in last["vals"]]
        st.markdown(t(f"### Effet du paramètre « {pcol.lower()} »", f"### Effect of the setting “{pcol.lower()}”"))
        metric = st.segmented_control(t("Indicateur", "Indicator"), list(METRICS), **keep("sens_metric", default="dist"),
                                      key="sens_metric", format_func=lambda m: t(*METRICS[m]))
        metric = _metric_col(metric or "dist")
        DPC = dcol("Distance par commande")
        st.altair_chart(lines_by_method(df, pcol, metric, order, last["meths"],
                                        [METHODS[m]["short"] for m in last["meths"]]), width="stretch")
        lead = METHODS[last["meths"][-1]]["short"]
        ref = df[df["Méthode"] == lead]
        if len(ref) >= 2:
            a, b = ref.iloc[0], ref.iloc[-1]
            ga, gb = pct(a["Gain du regroupement (%)"]), pct(b["Gain du regroupement (%)"])
            note(t(f"**Lecture ({lead}).** De « {a[pcol]} » à « {b[pcol]} », la distance par commande passe de "
                   f"**{fr(a[DPC], 1)}** à **{fr(b[DPC], 1)} {dunit()}**, le nombre de tournées de "
                   f"**{a['Tournées']}** à **{b['Tournées']}**, et le gain du regroupement de **{ga}** à **{gb}**.",
                   f"**Reading ({lead}).** From “{a[pcol]}” to “{b[pcol]}”, the distance per order goes from "
                   f"**{fr(a[DPC], 1)}** to **{fr(b[DPC], 1)} {dunit()}**, the number of tours from "
                   f"**{a['Tournées']}** to **{b['Tournées']}**, and the batching saving from **{ga}** to **{gb}**."))
            st.write("")
        if len(last["meths"]) > 1:
            parts = [f"{v} : **{join_fr(best_methods(g))}**" + (t(" (ex æquo)", " (tied)") if len(best_methods(g)) > 1
                                                               else "")
                     for v, g in df.groupby(pcol, sort=False)]
            if is_en():
                parts = [p.replace(" : ", ": ", 1) for p in parts]
            note(t("**Meilleure méthode pour chaque valeur.** ", "**Best method for each value.** ")
                 + " · ".join(parts) + ".", "key")
            st.write("")
        shown = tcols(df)
        st.dataframe(shown, hide_index=True, width="stretch", column_config=num_cols(shown))
        st.download_button(t("Télécharger le tableau (CSV)", "Download the table (CSV)"),
                           shown.to_csv(index=False).encode(), t("effet_parametre.csv", "setting_effect.csv"),
                           "text/csv", icon=":material/download:")


MODES = {"methods": (_methods_tab, "Méthodes sur une même journée", "Methods on the same day"),
         "saved": (_saved_tab, "Mes scénarios enregistrés", "My saved scenarios"),
         "sens": (_sensitivity_tab, "Effet d’un paramètre", "Effect of a setting")}


def render() -> None:
    page_header(t("Comparer des scénarios", "Compare scenarios"),
                t("Mettez des méthodes en concurrence sur les mêmes commandes, comparez vos scénarios enregistrés "
                  "ou mesurez l’effet d’un seul réglage.",
                  "Put methods head to head on the same orders, compare your saved scenarios, or measure the "
                  "effect of a single setting."))
    if st.session_state.get("cmp_mode") not in MODES:          # old values were the French labels
        st.session_state.pop("cmp_mode", None)
    mode = st.segmented_control(t("Type de comparaison", "Type of comparison"), list(MODES), **keep("cmp_mode", default="methods"),
                                key="cmp_mode", label_visibility="collapsed", format_func=lambda m: t(*MODES[m][1:]))
    st.write("")
    MODES[mode or "methods"][0]()
    footer()
