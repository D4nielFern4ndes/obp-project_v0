"""Comparer : méthodes sur un même scénario, scénarios enregistrés, effet d’un paramètre."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from ..charts import convergence_chart, lines_by_method, method_bars, scatter_tradeoff
from ..common import (DEMANDS, EXACT_MAX_C, EXACT_MAX_N, METHODS, ROUTINGS, SPEC_DEFAULT, best_methods, dcol, demand_label, dunit,
                      empty_state, fmt_d, footer, fr, join_fr, to_disp, kpi_row, loader, log_run, method_key, method_label, note, num_cols,
                      page_header, pct, run, runs_frame, scenario_title, secs)
from ..nav import link
from ..widgets import method_form, scenario_form

QUICK = ["fcfs", "cw", "ls", "ts", "abhc", "math_ts"]


def _spec(key: str) -> str:
    return SPEC_DEFAULT.get(key, key)


def _run_many(jobs: List[tuple], origin: str) -> None:
    """Run (scenario, spec, seed) jobs with a loading card and a progress bar; cached runs are instantaneous."""
    card = st.empty()
    bar = st.progress(0.0, text="Préparation…")
    for i, (scn, spec, seed) in enumerate(jobs):
        with card:
            loader(f"Calcul {i + 1} sur {len(jobs)} : {method_label(spec)}",
                   f"{scn['n']} commandes, chariot de {scn['C']} articles. Durée habituelle pour 60 commandes : "
                   f"{METHODS[method_key(spec)]['speed']}.")
        bar.progress(i / len(jobs), text=f"{i} calcul{'s' if i > 1 else ''} terminé{'s' if i > 1 else ''} sur {len(jobs)}")
        try:
            run(scn, spec, seed)
            log_run(scn, spec, seed, origin)
        except Exception as exc:
            st.error(f"{method_label(spec)} n’a pas abouti ({type(exc).__name__} : {exc}).")
    card.empty()
    bar.empty()


# --------------------------------------------------- methods on one scenario
def _methods_tab() -> None:
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("#### La journée")
            scn = scenario_form("cmpm", default="Petite journée")
        with st.container(border=True):
            st.markdown("#### Les méthodes")
            too_big = bool(scn and (scn["n"] > EXACT_MAX_N or scn["C"] > EXACT_MAX_C))
            keys = [k for k in METHODS if not (k == "exact" and too_big)]
            sel = st.pills("Méthodes à comparer", keys, selection_mode="multi",
                           default=[k for k in QUICK if k in keys], key="cmpm_sel",
                           format_func=lambda k: METHODS[k]["short"], label_visibility="collapsed")
            total = " · ".join(f"{METHODS[k]['short']} {METHODS[k]['speed']}" for k in sel) if sel else ""
            st.caption(("Temps indicatifs pour 60 commandes : " + total) if sel else "Choisissez au moins une méthode.")
            if too_big:
                st.caption(f"Le modèle exact n’est proposé que jusqu’à {EXACT_MAX_N} commandes et un chariot de "
                           f"{EXACT_MAX_C} articles.")
        go = st.button("Comparer les méthodes", type="primary", width="stretch", icon=":material/compare_arrows:",
                       disabled=not (scn and sel))
    with right:
        if go:
            _run_many([(scn, _spec(k), 0) for k in sel], "Comparaison de méthodes")
            st.session_state["cmpm_last"] = dict(scn=scn, specs=[_spec(k) for k in sel])
        last = st.session_state.get("cmpm_last")
        if not last:
            empty_state("Toutes les méthodes sur les mêmes commandes",
                        "Choisissez une journée et les méthodes à mettre en concurrence, puis cliquez sur "
                        "**Comparer les méthodes**. Chaque méthode traite exactement les mêmes commandes : "
                        "la comparaison est équitable.")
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
            near_txt = "la meilleure, et la plus rapide" if len(tied) == 1 else "la plus rapide des meilleures"
        else:
            near_txt = f"à moins de 0,2 % de la meilleure, en {secs(near['Temps (s)'])}"
        st.markdown("### Résultat de la comparaison")
        st.caption(scenario_title(last["scn"]))
        kpi_row([
            ("Meilleure méthode" if len(tied) == 1 else f"Meilleures méthodes, ex æquo ({len(tied)})",
             join_fr(tied), f"{fmt_d(best[DT])}"
             + (f" en {tours[0]} tournées" if len(tours) == 1 else ""), True),
            ("Meilleur compromis", near["Méthode"], near_txt, False),
            ("Écart avec la moins bonne", pct(worst["Écart au meilleur (%)"]),
             f"de marche en plus avec {worst['Méthode']}", False),
        ])
        st.write("")
        t1, t2, t3 = st.tabs(["Classement", "Qualité ou rapidité ?", "Progression du calcul"])
        with t1:
            st.altair_chart(method_bars(df, "Écart au meilleur (%)", keys, zero_label="meilleure"), width="stretch")
            st.caption("Marche en plus par rapport à la meilleure méthode de cette comparaison : 0 % pour la "
                       "meilleure, plus la barre est longue, plus la méthode fait marcher.")
        with t2:
            st.altair_chart(scatter_tradeoff(df, keys, "Temps (s)", DT), width="stretch")
            st.caption("En bas à gauche : les méthodes qui font peu marcher et calculent vite.")
        with t3:
            ch = convergence_chart([dict(label=lbl, key=kmap[lbl], res=r) for lbl, r in results])
            if ch is None:
                st.caption("Aucune des méthodes choisies n’a de progression à montrer.")
            else:
                st.altair_chart(ch, width="stretch")
        st.dataframe(df, hide_index=True, width="stretch", column_config=num_cols(df))
        st.download_button("Télécharger le tableau (CSV)", df.to_csv(index=False).encode(),
                           "comparaison_methodes.csv", "text/csv", icon=":material/download:")


# ------------------------------------------------------- saved scenarios
def _saved_tab() -> None:
    saved: List[Dict[str, Any]] = st.session_state.setdefault("saved", [])
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("#### Ajouter un scénario")
            scn = scenario_form("cmps", default="Journée type")
            spec, ok = method_form("cmps", scn, default="ts") if scn else (None, False)
            default = f"{scn['n']} commandes · chariot {scn['C']} · {method_label(spec)}" if scn and spec else ""
            name = st.text_input("Nom du scénario", value=default, key="cmps_name")
            if st.button("Calculer et ajouter", type="primary", width="stretch", icon=":material/add:",
                         disabled=not (scn and spec and ok)):
                ph = loader(f"Calcul en cours : {method_label(spec)}", f"{scn['n']} commandes.")
                run(scn, spec, 0)
                ph.empty()
                log_run(scn, spec, 0, "Scénario enregistré")
                saved.append(dict(name=name or default, scn=scn, spec=spec, seed=0))
                st.rerun()
        st.caption("Vous pouvez aussi garder un résultat depuis « Simuler un scénario ».")
    with right:
        if not saved:
            empty_state("Aucun scénario enregistré",
                        "Ajoutez des scénarios avec le formulaire, par exemple la même journée avec un chariot "
                        "de 45 puis de 75 articles, pour les comparer côte à côte.")
            st.write("")
            link("simulate", "Ou simuler un scénario puis le garder", ":material/play_circle:")
            return
        rows, keys = [], []
        for s in saved:
            r = run(s["scn"], s["spec"], s["seed"])
            keys.append(method_key(s["spec"]))
            rows.append({"Scénario": s["name"], "Commandes": s["scn"]["n"], "Chariot": s["scn"]["C"],
                         "Demande": demand_label(s["scn"]["demand"]), "Parcours": ROUTINGS[s["scn"]["routing"]].split(" (")[0],
                         "Méthode": method_label(s["spec"]),
                         dcol("Distance totale"): round(to_disp(r["row"]["total"]), 1),
                         dcol("Distance par commande"): round(to_disp(r["row"]["total"]) / s["scn"]["n"], 1),
                         "Gain du regroupement (%)": round(r["saving"], 2), "Tournées": r["row"]["n_batches"],
                         "Temps (s)": round(r["row"]["time"], 2)})
        df = pd.DataFrame(rows)
        st.markdown(f"### Vos {len(df)} scénarios")
        t1, t2 = st.tabs(["Distance par commande", "Gain du regroupement"])
        with t1:
            st.altair_chart(method_bars(df, dcol("Distance par commande"), keys, label="Scénario", fmt=".1f",
                                        unit=f" {dunit()}"), width="stretch")
            st.caption("Permet de comparer des scénarios de tailles différentes : moins, c’est mieux.")
        with t2:
            st.altair_chart(method_bars(df, "Gain du regroupement (%)", keys, label="Scénario"), width="stretch")
            st.caption("Marche évitée en regroupant les commandes, par rapport à une tournée par commande.")
        st.dataframe(df, hide_index=True, width="stretch", column_config=num_cols(df))
        c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom")
        rm = c1.multiselect("Retirer des scénarios", [s["name"] for s in saved], key="cmps_rm",
                            placeholder="Choisir les scénarios à retirer")
        if c2.button("Retirer", disabled=not rm, width="stretch", icon=":material/delete:"):
            st.session_state["saved"] = [s for s in saved if s["name"] not in rm]
            st.rerun()
        c3.download_button("CSV", df.to_csv(index=False).encode(), "mes_scenarios.csv", "text/csv",
                           width="stretch", icon=":material/download:")


# --------------------------------------------------------- sensitivity
PARAMS = {
    "Capacité du chariot": ("C", [30, 45, 60, 75], lambda v: f"{v} articles"),
    "Nombre de commandes": ("n", [20, 40, 60, 80], lambda v: f"{v} commandes"),
    "Type de demande": ("demand", list(DEMANDS), lambda v: "Uniforme" if v == "UDD" else "Par classes"),
    "Parcours du préparateur": ("routing", list(ROUTINGS), lambda v: ROUTINGS[v].split(" (")[0]),
    "Nombre d’allées": ("aisles", [6, 10, 14, 20], lambda v: f"{v} allées"),
}
METRICS = {"dist": "Distance par commande", "gain": "Gain du regroupement", "tours": "Nombre de tournées",
           "time": "Temps de calcul"}


def _metric_col(key: str) -> str:
    return {"dist": dcol("Distance par commande"), "gain": "Gain du regroupement (%)", "tours": "Tournées",
            "time": "Temps (s)"}[key]


def _sensitivity_tab() -> None:
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("#### Journée de base")
            base = scenario_form("sens", default="Petite journée")
        with st.container(border=True):
            st.markdown("#### Ce que l’on fait varier")
            pname = st.radio("Paramètre", list(PARAMS), key="sens_p")
            field, values, fmt = PARAMS[pname]
            vals = st.pills("Valeurs", values, selection_mode="multi", default=values, format_func=fmt,
                            key=f"sens_v_{field}")
            meths = st.pills("Méthodes", ["fcfs", "cw", "ts", "abhc", "math_ts"], selection_mode="multi",
                             default=["cw", "ts"], format_func=lambda k: METHODS[k]["short"], key="sens_m")
            st.caption(f"{len(vals) * len(meths)} calculs à lancer, les autres réglages restent fixes.")
        disabled = not (base and vals and meths) or bool(base and base.get("json"))
        go = st.button("Lancer l’analyse", type="primary", width="stretch", icon=":material/insights:",
                       disabled=disabled)
        if base and base.get("json"):
            st.caption("L’analyse s’applique aux journées générées, pas aux fichiers importés.")
    with right:
        if go:
            vals_sorted = [v for v in values if v in vals]
            jobs = [(dict(base, **{field: v}), _spec(m), 0) for v in vals_sorted for m in meths]
            _run_many(jobs, "Effet d’un paramètre")
            st.session_state["sens_last"] = dict(base=base, field=field, pname=pname, vals=vals_sorted,
                                                 meths=[m for m in ["fcfs", "cw", "ts", "abhc", "math_ts"]
                                                        if m in meths])
        last = st.session_state.get("sens_last")
        if not last:
            empty_state("Un seul réglage change, tout le reste est fixe",
                        "Par exemple : que se passe-t-il quand le chariot passe de 30 à 75 articles ? Choisissez "
                        "le paramètre et les méthodes, puis cliquez sur **Lancer l’analyse**.")
            return
        field, _, fmt = PARAMS[last["pname"]]
        rows = []
        for v in last["vals"]:
            scn = dict(last["base"], **{field: v})
            for m in last["meths"]:
                r = run(scn, _spec(m), 0)
                rows.append({last["pname"]: fmt(v), "Méthode": METHODS[m]["short"],
                             dcol("Distance totale"): round(to_disp(r["row"]["total"]), 1),
                             dcol("Distance par commande"): round(to_disp(r["row"]["total"]) / scn["n"], 1),
                             "Gain du regroupement (%)": round(r["saving"], 2), "Tournées": r["row"]["n_batches"],
                             "Temps (s)": round(r["row"]["time"], 2)})
        df = pd.DataFrame(rows)
        order = [fmt(v) for v in last["vals"]]
        st.markdown(f"### Effet du paramètre « {last['pname'].lower()} »")
        metric = st.segmented_control("Indicateur", list(METRICS), default="dist",
                                      key="sens_metric", format_func=lambda m: METRICS[m])
        metric = _metric_col(metric or "dist")
        DPC = dcol("Distance par commande")
        st.altair_chart(lines_by_method(df, last["pname"], metric, order, last["meths"],
                                        [METHODS[m]["short"] for m in last["meths"]]), width="stretch")
        ref = df[df["Méthode"] == METHODS[last["meths"][-1]]["short"]]
        if len(ref) >= 2:
            a, b = ref.iloc[0], ref.iloc[-1]
            note(f"**Lecture ({METHODS[last['meths'][-1]]['short']}).** De « {a[last['pname']]} » à "
                 f"« {b[last['pname']]} », la distance par commande passe de "
                 f"**{fr(a[DPC], 1)}** à **{fr(b[DPC], 1)} {dunit()}**, "
                 f"le nombre de tournées de **{a['Tournées']}** à **{b['Tournées']}**, et le gain du regroupement de "
                 f"**{pct(a['Gain du regroupement (%)'])}** à **{pct(b['Gain du regroupement (%)'])}**.")
            st.write("")
        if len(last["meths"]) > 1:
            parts = [f"{v} : **{join_fr(best_methods(g))}**" + (" (ex æquo)" if len(best_methods(g)) > 1 else "")
                     for v, g in df.groupby(last["pname"], sort=False)]
            note("**Meilleure méthode pour chaque valeur.** " + " · ".join(parts) + ".", "key")
            st.write("")
        st.dataframe(df, hide_index=True, width="stretch", column_config=num_cols(df))
        st.download_button("Télécharger le tableau (CSV)", df.to_csv(index=False).encode(), "effet_parametre.csv",
                           "text/csv", icon=":material/download:")


MODES = {"Méthodes sur une même journée": _methods_tab, "Mes scénarios enregistrés": _saved_tab,
         "Effet d’un paramètre": _sensitivity_tab}


def render() -> None:
    page_header("Comparer des scénarios",
                "Mettez des méthodes en concurrence sur les mêmes commandes, comparez vos scénarios enregistrés "
                "ou mesurez l’effet d’un seul réglage.")
    mode = st.segmented_control("Type de comparaison", list(MODES), default=list(MODES)[0], key="cmp_mode",
                                label_visibility="collapsed")
    st.write("")
    MODES[mode or list(MODES)[0]]()
    footer()
