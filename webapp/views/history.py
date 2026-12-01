"""Mes résultats : tous les calculs lancés par le visiteur, regroupés par journée."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from ..charts import method_bars, scatter_tradeoff
from ..common import (empty_state, fr, footer, kpi_row, method_key, method_label, note, num_cols, page_header,
                      pct, run, scenario_key, scenario_title)
from ..nav import go, link


def _rows(hist: List[Dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for h in hist:
        r = run(h["scn"], h["spec"], h["seed"])
        rows.append({"N°": h["n"], "Origine": h["origin"], "Journée": scenario_title(h["scn"]),
                     "_day": scenario_key(h["scn"]), "_key": method_key(h["spec"]),
                     "Méthode": method_label(h["spec"]),
                     "Distance totale (UL)": round(r["row"]["total"], 1),
                     "Gain vs C&W(ii) (%)": round(r["impr"], 2),
                     "Marche économisée (UL)": round(r["cw"] - r["row"]["total"], 1),
                     "Tournées": r["row"]["n_batches"], "Temps (s)": round(r["row"]["time"], 2)})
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
    top = best.loc[best["Gain vs C&W(ii) (%)"].idxmax()]
    kpi_row([("Calculs lancés", str(len(df)), f"sur {len(days)} journée{'s' if len(days) > 1 else ''}", False),
             ("Meilleure économie", pct(top["Gain vs C&W(ii) (%)"]), f"{top['Méthode']}, vs C&W(ii)", True),
             ("Marche économisée", fr(best["Marche économisée (UL)"].sum(), 0) + " UL",
              "meilleure méthode de chaque journée, vs C&W(ii)", False),
             ("Temps de calcul total", fr(df["Temps (s)"].sum(), 1) + " s", "tous calculs confondus", False)])
    st.write("")
    st.caption("L’historique est conservé tant que cet onglet reste ouvert. Téléchargez-le pour le garder.")

    st.markdown("### La meilleure méthode pour chaque journée")
    tab = best.reset_index(drop=True)[["Journée", "Méthode", "Distance totale (UL)", "Gain vs C&W(ii) (%)",
                                       "Tournées", "Temps (s)"]]
    tab.insert(1, "Méthodes testées", [int((df["_day"] == d).sum()) for d in days])
    tab = tab.rename(columns={"Méthode": "Meilleure méthode"})
    st.dataframe(tab, hide_index=True, width="stretch", column_config=num_cols(tab))

    st.markdown("### Le détail d’une journée")
    labels = {d: f"{df.loc[df['_day'] == d, 'Journée'].iloc[0]}" for d in days}
    day = st.selectbox("Journée", days[::-1], format_func=lambda d: labels[d], key="hist_day",
                       label_visibility="collapsed")
    sub = df[df["_day"] == day].sort_values("Distance totale (UL)")
    if len(sub) == 1:
        r = sub.iloc[0]
        note(f"Une seule méthode testée sur cette journée : **{r['Méthode']}**, {fr(r['Distance totale (UL)'], 0)} UL "
             f"en {r['Tournées']} tournées ({pct(r['Gain vs C&W(ii) (%)'])} vs C&W(ii)). Comparez-la à d’autres "
             "méthodes dans « Comparer des scénarios ».")
    else:
        first = sub.iloc[0]
        quick = sub[sub["Distance totale (UL)"] <= first["Distance totale (UL)"] * 1.002].sort_values("Temps (s)").iloc[0]
        txt = (f"Sur cette journée, **{first['Méthode']}** donne la tournée la plus courte "
               f"({fr(first['Distance totale (UL)'], 0)} UL, {pct(first['Gain vs C&W(ii) (%)'])} vs C&W(ii)).")
        if quick["Méthode"] != first["Méthode"]:
            txt += (f" **{quick['Méthode']}** fait presque aussi bien (à moins de 0,2 %) en "
                    f"{fr(quick['Temps (s)'], 2)} s au lieu de {fr(first['Temps (s)'], 2)} s.")
        note(txt, "key")
        st.write("")
        uniq = sub.drop_duplicates("Méthode")
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.altair_chart(method_bars(uniq[["Méthode", "Gain vs C&W(ii) (%)", "Temps (s)"]],
                                        "Gain vs C&W(ii) (%)", list(uniq["_key"]),
                                        title="Marche économisée vs C&W(ii)"), width="stretch")
        with c2:
            st.altair_chart(scatter_tradeoff(uniq[["Méthode", "Gain vs C&W(ii) (%)", "Temps (s)"]],
                                             list(uniq["_key"]), "Temps (s)", "Gain vs C&W(ii) (%)",
                                             title="Qualité ou rapidité ?"), width="stretch")

    st.markdown("### Tous mes calculs")
    shown = df.drop(columns=["_day", "_key"]).sort_values("N°", ascending=False)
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
