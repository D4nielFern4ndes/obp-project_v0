"""Mes résultats : tous les calculs lancés par le visiteur, regroupés par journée."""
from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import streamlit as st

from ..charts import method_bars, scatter_tradeoff
from ..common import (best_methods, dcol, empty_state, fmt_d, fmt_ul, footer, fr, history_file, join_fr, kpi_row,
                      method_key, method_label, note, num_cols, page_header, pct, restore_history, run, scenario_key,
                      scenario_title, t, tcols, to_disp)
from ..nav import go, link


ORIGINS = {"Simulation": "Simulation", "Essai en un clic": "One-click try",
           "Comparaison de méthodes": "Method comparison", "Effet d’un paramètre": "Effect of a setting",
           "Scénario enregistré": "Saved scenario"}


def _origin(o: str) -> str:
    return t(o, ORIGINS.get(o, o))


def _rows(hist: List[Dict[str, Any]]) -> pd.DataFrame:
    DT = dcol("Distance totale")
    rows = []
    for h in hist:
        r = run(h["scn"], h["spec"], h["seed"])
        rows.append({"N°": h["n"], "Origine": _origin(h["origin"]), "Journée": scenario_title(h["scn"]),
                     "_day": scenario_key(h["scn"]), "_key": method_key(h["spec"]),
                     "Méthode": method_label(h["spec"]),
                     DT: round(to_disp(r["row"]["total"]), 1),
                     "Tournées": r["row"]["n_batches"], "Temps (s)": round(r["row"]["time"], 2),
                     "Gain du regroupement (%)": round(r["saving"], 2),
                     "_avoided": r["alone"] - r["row"]["total"]})
    return pd.DataFrame(rows)


def _open_in_simulator(h: Dict[str, Any]) -> None:
    st.session_state["sim_last"] = dict(scn=h["scn"], spec=h["spec"], seed=h["seed"], from_history=True)
    go("simulate")


def _plural(n: int) -> str:
    return "s" if n > 1 else ""


def _restore_box(expanded: bool) -> None:
    """Upload of a file made with « Sauvegarder mon historique »."""
    with st.expander(t("Reprendre un historique sauvegardé", "Restore a saved history"), icon=":material/upload_file:",
                     expanded=expanded):
        up = st.file_uploader(t("Fichier d’historique (.json)", "History file (.json)"), type=["json"], key="hist_up",
                              help=t("Le fichier créé par le bouton « Sauvegarder mon historique ». Les résultats "
                                     "reviennent tels quels, sans refaire les calculs.",
                                     "The file created by the “Save my history” button. The results come back as "
                                     "they were, without redoing the calculations."))
        if up is not None and st.session_state.get("hist_loaded") != up.file_id:
            try:
                added, saved = restore_history(up.getvalue())
            except ValueError as exc:
                st.error(t(f"Impossible de reprendre ce fichier : {exc}.", f"This file cannot be restored: {exc}."))
                return
            st.session_state["hist_loaded"] = up.file_id
            for k in ("u_mode_w", "u_mpu_w", "u_kmh_w"):        # show the restored display settings
                st.session_state.pop(k, None)
            pa, ps = _plural(added), _plural(saved)
            st.toast(t(f"Historique repris : {added} calcul{pa} et {saved} scénario{ps} enregistré{ps}.",
                       f"History restored: {added} calculation{pa} and {saved} saved scenario{ps}."),
                     icon=":material/check_circle:")
            st.rerun()


def render() -> None:
    page_header(t("Mes résultats", "My results"),
                t("Tous vos calculs au même endroit : la meilleure méthode pour chaque journée testée, et le détail "
                  "de chaque simulation.",
                  "All your calculations in one place: the best method for each day tested, and the details of "
                  "each simulation."))
    hist: List[Dict[str, Any]] = st.session_state.get("history", [])
    if not hist:
        empty_state(t("Aucun calcul pour l’instant", "No calculation yet"),
                    t("Chaque simulation ou comparaison que vous lancez s’ajoute ici automatiquement. Commencez par "
                      "**Simuler un scénario** : le premier calcul prend moins d’une seconde.",
                      "Every simulation or comparison you run is added here automatically. Start with **Simulate a "
                      "scenario**: the first calculation takes less than a second."))
        st.write("")
        c1, c2, _ = st.columns([1, 1, 2])
        with c1:
            link("simulate", t("Simuler un scénario", "Simulate a scenario"), ":material/play_circle:")
        with c2:
            link("compare", t("Comparer des méthodes", "Compare methods"), ":material/compare_arrows:")
        st.write("")
        _restore_box(expanded=True)
        footer()
        return

    df = _rows(hist)
    DT = dcol("Distance totale")
    days = list(dict.fromkeys(df["_day"]))
    best = df.loc[df.groupby("_day")[DT].idxmin()].set_index("_day").loc[days]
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
        pc, pt = _plural(len(champs)), _plural(top)
        champ_kpi = (t("Méthode la plus souvent meilleure", "Most often best method") if len(champs) == 1 else
                     t("Méthodes les plus souvent meilleures", "Most often best methods"), join_fr(champs),
                     t(f"meilleure{pc} sur {top} journée{pt} parmi {len(contested)} où plusieurs méthodes ont été "
                       "testées (ex æquo compris)",
                       f"best on {top} day{pt} out of {len(contested)} where several methods were tested "
                       "(ties included)"), True)
    else:
        champ_kpi = (t("Méthode la plus souvent meilleure", "Most often best method"), "–",
                     t("comparez au moins deux méthodes sur une journée", "compare at least two methods on one day"),
                     True)
    pd_ = _plural(len(days))
    kpi_row([(t("Calculs lancés", "Calculations run"), str(len(df)),
              t(f"sur {len(days)} journée{pd_}", f"on {len(days)} day{pd_}"), False),
             champ_kpi,
             (t("Marche évitée grâce au regroupement", "Walking avoided by batching"), fmt_ul(best["_avoided"].sum()),
              t("meilleure méthode de chaque journée, vs une tournée par commande",
                "best method of each day, vs one tour per order"), False),
             (t("Temps de calcul total", "Total computing time"), fr(df["Temps (s)"].sum(), 1) + " s",
              t("tous calculs confondus", "all calculations together"), False)])
    st.write("")
    s1, s2 = st.columns([2.2, 1], vertical_alignment="center")
    s1.caption(t("L’historique est conservé tant que cet onglet reste ouvert. Sauvegardez-le dans un fichier pour le "
                 "reprendre plus tard, sur cet ordinateur ou un autre.",
                 "The history is kept as long as this tab stays open. Save it to a file to pick it up later, on "
                 "this computer or another one."))
    s2.download_button(t("Sauvegarder mon historique", "Save my history"), history_file(),
                       t("historique_regroupement.json", "batching_history.json"),
                       "application/json", icon=":material/save:", width="stretch", type="primary",
                       help=t("Un fichier avec tous vos calculs et leurs résultats, vos scénarios enregistrés et vos "
                              "réglages d’unités.",
                              "A file with all your calculations and their results, your saved scenarios and your "
                              "unit settings."))

    st.markdown(t("### La meilleure méthode pour chaque journée", "### The best method for each day"))
    tab = best.reset_index(drop=True)[["Journée", "Méthode", DT, "Tournées", "Temps (s)",
                                       "Gain du regroupement (%)"]]
    tab.insert(1, "Méthodes testées", [int((df["_day"] == d).sum()) for d in days])
    tab = tcols(tab.rename(columns={"Méthode": "Meilleure(s) méthode(s)"}))
    st.dataframe(tab, hide_index=True, width="stretch", column_config=num_cols(tab))

    st.markdown(t("### Le détail d’une journée", "### Details of one day"))
    labels = {d: f"{df.loc[df['_day'] == d, 'Journée'].iloc[0]}" for d in days}
    day = st.selectbox(t("Journée", "Day"), days[::-1], format_func=lambda d: labels[d], key="hist_day",
                       label_visibility="collapsed")
    sub = df[df["_day"] == day].sort_values(DT)
    if len(sub) == 1:
        r = sub.iloc[0]
        g = pct(r["Gain du regroupement (%)"])
        note(t(f"Une seule méthode testée sur cette journée : **{r['Méthode']}**, {fmt_d(r[DT])} en {r['Tournées']} "
               f"tournées ({g} de marche en moins qu’avec une tournée par commande). Comparez-la à d’autres "
               "méthodes dans « Comparer des scénarios ».",
               f"Only one method tested on this day: **{r['Méthode']}**, {fmt_d(r[DT])} in {r['Tournées']} tours "
               f"({g} less walking than with one tour per order). Compare it with other methods in “Compare”."))
    else:
        first = sub.iloc[0]
        tied = winners[day]
        quick = sub[sub[DT] <= first[DT] * 1.002].sort_values("Temps (s)").iloc[0]
        if len(tied) == 1:
            txt = t(f"Sur cette journée, **{first['Méthode']}** donne la distance totale la plus courte "
                    f"({fmt_d(first[DT])} en {first['Tournées']} tournées).",
                    f"On this day, **{first['Méthode']}** gives the shortest total distance "
                    f"({fmt_d(first[DT])} in {first['Tournées']} tours).")
        else:
            names = join_fr([f"**{m}**" for m in tied])
            txt = t(f"Sur cette journée, {names} donnent ex æquo la distance totale la plus courte "
                    f"({fmt_d(first[DT])}) ; la plus rapide est **{tied[0]}**.",
                    f"On this day, {names} tie for the shortest total distance ({fmt_d(first[DT])}); the fastest "
                    f"is **{tied[0]}**.")
            first = sub[sub["Méthode"] == tied[0]].iloc[0]
        if quick["Méthode"] not in tied:
            txt += t(f" **{quick['Méthode']}** fait presque aussi bien (à moins de 0,2 %) en "
                     f"{fr(quick['Temps (s)'], 2)} s au lieu de {fr(first['Temps (s)'], 2)} s.",
                     f" **{quick['Méthode']}** does almost as well (within 0.2%) in "
                     f"{fr(quick['Temps (s)'], 2)} s instead of {fr(first['Temps (s)'], 2)} s.")
        note(txt, "key")
        st.write("")
        uniq = sub.drop_duplicates("Méthode").copy()
        b0 = uniq[DT].min()
        uniq["Écart au meilleur (%)"] = (100 * (uniq[DT] - b0) / b0).round(2)
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.altair_chart(method_bars(uniq[["Méthode", "Écart au meilleur (%)", DT]],
                                        "Écart au meilleur (%)", list(uniq["_key"]),
                                        zero_label=t("meilleure", "best"),
                                        title=t("Marche en plus par rapport à la meilleure",
                                                "Extra walking compared with the best")), width="stretch")
        with c2:
            st.altair_chart(scatter_tradeoff(uniq[["Méthode", DT, "Temps (s)"]],
                                             list(uniq["_key"]), "Temps (s)", DT,
                                             title=t("Qualité ou rapidité ?", "Quality or speed?")), width="stretch")

    st.markdown(t("### Tous mes calculs", "### All my calculations"))
    shown = tcols(df.drop(columns=["_day", "_key", "_avoided"]).sort_values("N°", ascending=False))
    st.dataframe(shown, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(shown)),
                 column_config=num_cols(shown))
    c1, c2, c3 = st.columns([2, 1, 1], vertical_alignment="bottom")
    by_n = {h["n"]: h for h in hist}
    pick = c1.selectbox(t("Revoir un calcul sur le plan", "See a calculation again on the plan"),
                        sorted(by_n, reverse=True), key="hist_pick",
                        format_func=lambda n: t(f"N° {n} : {method_label(by_n[n]['spec'])}, "
                                                f"{by_n[n]['scn']['n']} commandes",
                                                f"No. {n}: {method_label(by_n[n]['spec'])}, "
                                                f"{by_n[n]['scn']['n']} orders"))
    if c2.button(t("Ouvrir", "Open"), icon=":material/map:", width="stretch", key="hist_open"):
        _open_in_simulator(by_n[pick])
    c3.download_button(t("Télécharger (CSV)", "Download (CSV)"), shown.to_csv(index=False).encode(),
                       t("mes_resultats.csv", "my_results.csv"), "text/csv",
                       icon=":material/download:", width="stretch")
    with st.popover(t("Effacer l’historique", "Clear the history"), icon=":material/delete:"):
        st.write(t("Tous les calculs de cette page seront retirés. Les scénarios enregistrés pour la comparaison "
                   "sont conservés.",
                   "All the calculations on this page will be removed. The scenarios saved for comparison are kept."))
        if st.button(t("Effacer", "Clear"), type="primary", key="hist_clear"):
            st.session_state["history"] = []
            st.rerun()
    st.write("")
    _restore_box(expanded=False)
    footer()
