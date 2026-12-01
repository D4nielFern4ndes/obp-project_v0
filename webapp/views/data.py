"""Données des instances : contenu d’une journée de commandes, commande par commande."""
from __future__ import annotations

from collections import Counter

import pandas as pd
import streamlit as st

from obp.geometry import Evaluator

from ..charts import aisle_bars, histogram, warehouse_chart
from ..common import dcol, demand_label, fmt_ul, fmt_walk, fr, footer, get_instance, instance_json, kpi_row, order_namer, page_header, to_disp
from ..widgets import scenario_form


@st.cache_data(show_spinner=False)
def orders_table(scn_key: str, _inst) -> pd.DataFrame:
    inst = _inst
    ev = Evaluator(inst, "s_shape")
    rows = []
    for j, o in enumerate(inst.orders):
        aisles = sorted({inst.wh.locate(loc)[0] + 1 for loc in o})
        rows.append({"Commande": j + 1, "Articles": inst.sizes[j], "Allées visitées": len(aisles),
                     "Allées": ", ".join(map(str, aisles)),
                     "_alone": ev.length(frozenset([j])),
                     "Part du chariot": inst.sizes[j] / inst.C,
                     "Emplacements": ", ".join(str(loc + 1) for loc in sorted(o))})
    return pd.DataFrame(rows)


def _one_instance() -> None:
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("#### Instance")
            scn = scenario_form("data", default="Petite journée", routing=False)
    if scn is None:
        with right:
            st.caption("Choisissez une situation de départ pour voir son contenu.")
        return
    inst = get_instance(scn)
    df = orders_table(f"{inst.name}|{inst.wh}|{hash(tuple(inst.orders))}", inst).copy()
    alone_ul = df.pop("_alone")                  # cached in UL, shown in the chosen unit
    on = order_namer(scn)
    df["Commande"] = [on(j) for j in range(inst.n)]
    TS = dcol("Tournée seule")
    df.insert(4, TS, [round(to_disp(x), 1) for x in alone_ul])
    locs = [loc for o in inst.orders for loc in o]
    with right:
        kpi_row([("Commandes", str(inst.n), f"demande : {demand_label(inst.demand)}", False),
                 ("Articles à prélever", str(sum(inst.sizes)),
                  f"{fr(sum(inst.sizes) / inst.n, 1)} par commande en moyenne", False),
                 ("Taille des commandes", f"{min(inst.sizes)} à {max(inst.sizes)}", "articles", False),
                 ("Tournées au minimum", str(-(-sum(inst.sizes) // inst.C)), f"chariot de {inst.C} articles", True)])
        st.write("")
        c1, c2 = st.columns(2)
        c1.altair_chart(histogram(inst.sizes, "Combien d’articles par commande ?", "Articles par commande"),
                        width="stretch")
        per_aisle = Counter(inst.wh.locate(loc)[0] + 1 for loc in locs)
        c2.altair_chart(aisle_bars({a: per_aisle.get(a, 0) for a in range(1, inst.wh.n_aisles + 1)},
                                   "Dans quelles allées sont les articles ?"), width="stretch")
        st.caption(f"{len(set(locs))} emplacements différents sont visités sur les "
                   f"{inst.wh.n_aisles * 2 * inst.wh.slots_per_side} de l’entrepôt.")
    st.markdown("#### Les commandes une par une")
    st.caption("Cliquez sur un en-tête pour trier ; la loupe en haut à droite du tableau permet de chercher. "
               "« Tournée seule » : distance si la commande était préparée seule (parcours en S).")
    st.dataframe(df, hide_index=True, width="stretch", height=380,
                 column_config={"Part du chariot": st.column_config.ProgressColumn(
                     format="percent", min_value=0, max_value=1),
                     TS: st.column_config.NumberColumn(format="localized"),
                     "Emplacements": st.column_config.TextColumn(width="large")})
    c1, c2, _ = st.columns([1, 1, 2])
    c1.download_button("Télécharger le tableau (CSV)", df.to_csv(index=False).encode(), f"{inst.name}_commandes.csv",
                       "text/csv", icon=":material/download:", width="stretch")
    c2.download_button("Télécharger l’instance (JSON)", instance_json(inst), f"{inst.name}.json",
                       "application/json", icon=":material/download:", width="stretch")

    st.markdown("#### Où se trouvent les articles d’une commande ?")
    c1, c2 = st.columns([5, 2], gap="medium")
    with c2:
        j = st.selectbox("Commande", range(inst.n), format_func=lambda i: f"Commande {on(i)}", key="data_order")
        r = df.iloc[j]
        st.markdown(f"**{r['Articles']} articles** dans {r['Allées visitées']} allées ({r['Allées']}).  \n"
                    f"Préparée seule, elle demande **{fmt_ul(alone_ul.iloc[j])}** de marche, environ "
                    f"{fmt_walk(alone_ul.iloc[j])}.")
    with c1:
        st.altair_chart(warehouse_chart(inst, [j], "s_shape", height=420), width="content")


def render() -> None:
    page_header("Données des instances",
                "Une instance, c’est la liste des commandes d’une journée : combien d’articles, et où ils sont "
                "rangés. Explorez-en le contenu avant de lancer un calcul.")
    _one_instance()
    footer()
