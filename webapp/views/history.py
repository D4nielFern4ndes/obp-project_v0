"""Mes résultats : tous les calculs lancés par le visiteur, regroupés par journée."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from ..charts import method_bars, scatter_tradeoff
from ..common import (best_methods, empty_state, fr, footer, join_fr, kpi_row, method_key, method_label, note,
                      num_cols, page_header, pct, run, scenario_key, scenario_title)
from ..nav import go, link


def _rows(hist: List[Dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for h in hist:
        r = run(h["scn"], h["spec"], h["seed"])
        rows.append({"N°": h["n"], "Origine": h["origin"], "Journée": scenario_title(h["scn"]),
                     "_day": scenario_key(h["scn"]), "_key": method_key(h["spec"]),
                     "Méthode": method_label(h["spec"]),
                     "Distance totale (UL)": round(r["row"]["total"], 1),
                     "Tournées": r["row"]["n_batches"], "Temps (s)": round(r["row"]["time"], 2),
                     "Gain du regroupement (%)": round(r["saving"], 2),
                     "_avoided": r["alone"] - r["row"]["total"]})
    return pd.DataFrame(rows)


def _open_in_simulator(h: Dict[str, Any]) -> None:
    st.session_state["sim_last"] = dict(scn=h["scn"], spec=h["spec"], seed=h["seed"])
    go("simulate")


def render() -> None:
    page_header("Mes résultats",
                "Tous vos calculs au même endroit : la meilleure méthode pour chaque journée testée, et le détail "
                "de chaque simulation.")
    hist: List[Dict[str, Any]] = st.session_state.get("history", [])
    if not hist:
        empty_state("Aucun calcul pour l’instant",
                    "Chaque simulation ou comparaison que vous lancez s’ajoute ici automatiquement. Commencez par "
                    "**Simuler un scénario** : le premier calcul prend moins d’une seconde.")
        st.write("")
        c1, c2, _ = st.columns([1, 1, 2])
        with c1:
            link("simulate", "Simuler un scénario", ":material/play_circle:")
        with c2:
            link("compare", "Comparer des méthodes", ":material/compare_arrows:")
        footer()
        return

    df = _rows(hist)
    days = list(dict.fromkeys(df["_day"]))
    best = df.loc[df.groupby("_day")["Distance totale (UL)"].idxmin()].set_index("_day").loc[days]
    winners = {d: best_methods(df[df["_day"] == d]) for d in days}     # ties included
    best["Méthode"] = [join_fr(winners[d]) for d in days]
    counts = df.groupby("_day")["Méthode"].nunique()
    contested = [d for d in days if counts[d] >= 2]                   # days where at least two methods competed
    if contested:
        wins: Dict[str, int] = {}
        for d in contested:
            for m in winners[d]:                                     # a tie counts for every tied method
                wins[m] = wins.get(m, 0) + 1
        top = max(wins.values())
        champs = [m for m, w in wins.items() if w == top]
        champ_kpi = ("Méthode la plus souvent meilleure" if len(champs) == 1 else
                     "Méthodes les plus souvent meilleures", join_fr(champs),
                     f"meilleure{'s' if len(champs) > 1 else ''} sur {top} journée{'s' if top > 1 else ''} parmi "
                     f"{len(contested)} où plusieurs méthodes ont été testées (ex æquo compris)", True)
    else:
        champ_kpi = ("Méthode la plus souvent meilleure", "–", "comparez au moins deux méthodes sur une journée",
                     True)
    kpi_row([("Calculs lancés", str(len(df)), f"sur {len(days)} journée{'s' if len(days) > 1 else ''}", False),
             champ_kpi,
             ("Marche évitée grâce au regroupement", fr(best["_avoided"].sum(), 0) + " UL",
              "meilleure méthode de chaque journée, vs une tournée par commande", False),
             ("Temps de calcul total", fr(df["Temps (s)"].sum(), 1) + " s", "tous calculs confondus", False)])
    st.write("")
    st.caption("L’historique est conservé tant que cet onglet reste ouvert. Téléchargez-le pour le garder.")

    st.markdown("### La meilleure méthode pour chaque journée")
    tab = best.reset_index(drop=True)[["Journée", "Méthode", "Distance totale (UL)", "Tournées", "Temps (s)",
                                       "Gain du regroupement (%)"]]
    tab.insert(1, "Méthodes testées", [int((df["_day"] == d).sum()) for d in days])
    tab = tab.rename(columns={"Méthode": "Meilleure(s) méthode(s)"})
    st.dataframe(tab, hide_index=True, width="stretch", column_config=num_cols(tab))

    st.markdown("### Le détail d’une journée")
    labels = {d: f"{df.loc[df['_day'] == d, 'Journée'].iloc[0]}" for d in days}
    day = st.selectbox("Journée", days[::-1], format_func=lambda d: labels[d], key="hist_day",
                       label_visibility="collapsed")
    sub = df[df["_day"] == day].sort_values("Distance totale (UL)")
    if len(sub) == 1:
        r = sub.iloc[0]
        note(f"Une seule méthode testée sur cette journée : **{r['Méthode']}**, {fr(r['Distance totale (UL)'], 0)} UL "
             f"en {r['Tournées']} tournées ({pct(r['Gain du regroupement (%)'])} de marche en moins qu’avec une tournée "
             "par commande). Comparez-la à d’autres "
             "méthodes dans « Comparer des scénarios ».")
    else:
        first = sub.iloc[0]
        tied = winners[day]
        quick = sub[sub["Distance totale (UL)"] <= first["Distance totale (UL)"] * 1.002].sort_values("Temps (s)").iloc[0]
        if len(tied) == 1:
            txt = (f"Sur cette journée, **{first['Méthode']}** donne la distance totale la plus courte "
                   f"({fr(first['Distance totale (UL)'], 0)} UL en {first['Tournées']} tournées).")
        else:
            txt = (f"Sur cette journée, {join_fr([f'**{m}**' for m in tied])} donnent ex æquo la distance totale la "
                   f"plus courte ({fr(first['Distance totale (UL)'], 0)} UL) ; la plus rapide est **{tied[0]}**.")
            first = sub[sub["Méthode"] == tied[0]].iloc[0]
        if quick["Méthode"] not in tied:
            txt += (f" **{quick['Méthode']}** fait presque aussi bien (à moins de 0,2 %) en "
                    f"{fr(quick['Temps (s)'], 2)} s au lieu de {fr(first['Temps (s)'], 2)} s.")
        note(txt, "key")
        st.write("")
        uniq = sub.drop_duplicates("Méthode").copy()
        b0 = uniq["Distance totale (UL)"].min()
        uniq["Écart au meilleur (%)"] = (100 * (uniq["Distance totale (UL)"] - b0) / b0).round(2)
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.altair_chart(method_bars(uniq[["Méthode", "Écart au meilleur (%)", "Distance totale (UL)"]],
                                        "Écart au meilleur (%)", list(uniq["_key"]), zero_label="meilleure",
                                        title="Marche en plus par rapport à la meilleure"), width="stretch")
        with c2:
            st.altair_chart(scatter_tradeoff(uniq[["Méthode", "Distance totale (UL)", "Temps (s)"]],
                                             list(uniq["_key"]), "Temps (s)", "Distance totale (UL)",
                                             title="Qualité ou rapidité ?"), width="stretch")

    st.markdown("### Tous mes calculs")
    shown = df.drop(columns=["_day", "_key", "_avoided"]).sort_values("N°", ascending=False)
    st.dataframe(shown, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(shown)),
                 column_config=num_cols(shown))
    c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom")
    by_n = {h["n"]: h for h in hist}
    pick = c1.selectbox("Revoir un calcul sur le plan", sorted(by_n, reverse=True), key="hist_pick",
                        format_func=lambda n: f"N° {n} : {method_label(by_n[n]['spec'])}, "
                                              f"{by_n[n]['scn']['n']} commandes")
    if c2.button("Ouvrir", icon=":material/map:", width="stretch", key="hist_open"):
        _open_in_simulator(by_n[pick])
    c3.download_button("Télécharger (CSV)", shown.to_csv(index=False).encode(), "mes_resultats.csv", "text/csv",
                       icon=":material/download:", width="stretch")
    with st.popover("Effacer l’historique", icon=":material/delete:"):
        st.write("Tous les calculs de cette page seront retirés. Les scénarios enregistrés pour la comparaison "
                 "sont conservés.")
        if st.button("Effacer", type="primary", key="hist_clear"):
            st.session_state["history"] = []
            st.rerun()
    footer()
