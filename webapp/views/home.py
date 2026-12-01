"""Accueil : le problème en une image, un essai en un clic, et l’accès aux pages."""
from __future__ import annotations

import streamlit as st

from obp.geometry import Evaluator

from ..charts import hero_svg
from ..common import PRESETS, fmt_ul, footer, get_instance, lang, log_run, method_label, note, pct, run, t
from ..nav import go, link

_P = PRESETS["Petite journée"]
DEMO = dict(demand=_P["demand"], n=_P["n"], C=_P["C"], k=_P["k"], routing="s_shape")   # same dict as the form

HERO_CSS = """
<style>
.st-key-hero {background: #14213D; border-radius: 14px; padding: 2.2rem 2.2rem 1.8rem 2.4rem; margin: 3rem 0 1.8rem 0;}
.st-key-hero h1 {color: #FFFFFF; font-size: 3.1rem; line-height: 1.02; margin: 0 0 1rem 0; padding: 0;
                 font-variation-settings: "wdth" 76;}
.st-key-hero p {color: #C8D3DF; font-size: 1.07rem; line-height: 1.6; max-width: 46ch;}
.st-key-hero b {color: #FFFFFF;}
.st-key-hero .fact {border-left: 4px solid #F2B705; padding: .2rem 0 .2rem .9rem; color: #E9EEF4;
                    font-size: .98rem; margin: 1.2rem 0 1.4rem 0; max-width: 48ch;}
.st-key-hero .plan svg {width: 100%; height: auto; display: block;}
.st-key-hero .legend {font-size: .82rem; color: #9FB0C2; margin-top: .4rem;}
.st-key-hero .legend i {display: inline-block; width: 18px; height: 4px; vertical-align: middle; margin: 0 6px 0 14px;}
.st-key-hero .legend i.first {margin-left: 0;}
.st-key-hero [data-testid="stPageLink"] a span, .st-key-hero [data-testid="stPageLink"] p {color: #FFFFFF !important;}
.st-key-hero [data-testid="stPageLink"] a {border: 1px solid #3A4E73; border-radius: .4rem;}
.st-key-hero button[kind="primary"] {background: #F2B705; border-color: #F2B705; color: #14213D;}
.st-key-hero button[kind="primary"]:hover {background: #FFC823; border-color: #FFC823; color: #14213D;}
.st-key-hero button[kind="primary"] p {color: #14213D; font-weight: 600;}
.entry {border-top: 3px solid #14213D; padding-top: .7rem;}
.entry h4 {margin: 0 0 .3rem 0; padding: 0;}
.entry p {color: #5A6878; font-size: .95rem; margin: 0 0 .4rem 0; line-height: 1.55;}
@media (max-width: 900px) {.st-key-hero {padding: 1.4rem;} .st-key-hero h1 {font-size: 2.2rem;}}
</style>
"""


@st.cache_data(show_spinner=False)
def _hero_data(language: str):
    inst = get_instance(DEMO)
    res = run(DEMO, "cw", 0)
    ev = Evaluator(inst, "s_shape")
    batch = max(res["batches"], key=lambda b: (len(b), -ev.length(frozenset(b))))
    alone = sum(ev.length(frozenset([j])) for j in batch)
    return hero_svg(inst, batch), len(batch), ev.length(frozenset(batch)), alone


def _demo() -> None:
    run(DEMO, "ts", 0)
    log_run(DEMO, "ts", 0, "Essai en un clic")
    st.session_state["sim_last"] = dict(scn=DEMO, spec="ts", seed=0)
    go("simulate")


def render() -> None:
    st.markdown(HERO_CSS, unsafe_allow_html=True)
    svg, nb, joint, alone = _hero_data(lang())
    with st.container(key="hero"):
        c1, c2 = st.columns([5, 6], gap="large", vertical_alignment="center")
        with c1:
            st.markdown(t("<h1>Marcher moins en regroupant les commandes</h1>"
                          "<p>Dans un entrepôt, un préparateur pousse un chariot dans les allées pour prélever les "
                          "articles commandés. Préparer <b>plusieurs commandes dans la même tournée</b> évite de "
                          "parcourir plusieurs fois les mêmes allées. Encore faut-il bien choisir lesquelles.</p>"
                          f'<div class="fact">La tournée dessinée regroupe {nb} commandes : {fmt_ul(joint)} de '
                          f"marche, contre {fmt_ul(alone)} si chaque commande était préparée seule.</div>",
                          "<h1>Walk less by batching orders</h1>"
                          "<p>In a warehouse, a picker pushes a cart through the aisles to collect the items "
                          "ordered. Picking <b>several orders in the same tour</b> avoids walking the same aisles "
                          "several times. The question is which orders to put together.</p>"
                          f'<div class="fact">The tour drawn here groups {nb} orders: {fmt_ul(joint)} of walking, '
                          f"against {fmt_ul(alone)} if each order were picked alone.</div>"),
                        unsafe_allow_html=True)
            b1, b2 = st.columns([1.15, 1], vertical_alignment="center")
            if b1.button(t("Essayer en un clic", "Try it in one click"), type="primary", icon=":material/play_arrow:",
                         width="stretch", help=t("Lance la recherche tabou sur une petite journée de 30 commandes.",
                                                 "Runs tabu search on a small day of 30 orders.")):
                _demo()
            with b2:
                link("guide", t("Lire le guide", "Read the guide"), ":material/menu_book:")
        with c2:
            st.markdown(f'<div class="plan">{svg}</div><div class="legend"><i class="first" '
                        f'style="background:#F2B705"></i>{t("trajet de la tournée", "route of the tour")}'
                        f'<i style="background:#FFFFFF;height:8px;width:8px;border-radius:50%"></i>'
                        f'{t("articles à prélever", "items to pick")}'
                        f'<i style="background:#4A6290;height:6px;width:6px;border-radius:50%"></i>'
                        f'{t("autres commandes", "other orders")}</div>',
                        unsafe_allow_html=True)

    entries = [("guide", t("Comprendre", "Understand"),
                t("Le problème expliqué pas à pas, chaque méthode avec une image concrète, et comment lire les "
                  "résultats.", "The problem explained step by step, each method with a concrete picture, and how "
                                "to read the results."), t("Ouvrir le guide", "Open the guide"), ":material/menu_book:"),
               ("simulate", t("Simuler", "Simulate"),
                t("Choisissez une journée et une méthode : les tournées sont calculées puis dessinées sur le plan.",
                  "Choose a day and a method: the tours are computed, then drawn on the plan."),
                t("Simuler un scénario", "Simulate a scenario"), ":material/play_circle:"),
               ("compare", t("Comparer", "Compare"),
                t("Mettez les méthodes en concurrence ou mesurez l’effet de la taille du chariot, du nombre de "
                  "commandes…", "Put the methods head to head, or measure the effect of the cart size, the number "
                                "of orders…"), t("Comparer", "Compare"), ":material/compare_arrows:"),
               ("data", t("Explorer les données", "Explore the data"),
                t("Le contenu d’une journée commande par commande : tailles, allées visitées, emplacements.",
                  "The content of a day, order by order: sizes, aisles visited, locations."),
                t("Voir les données", "See the data"), ":material/table_view:")]
    cols = st.columns(4, gap="medium")
    for col, (key, title, text, cta, icon) in zip(cols, entries):
        with col:
            st.markdown(f'<div class="entry"><h4>{title}</h4><p>{text}</p></div>', unsafe_allow_html=True)
            link(key, cta, icon)

    st.write("")
    st.markdown(t("### Ce que vous obtenez", "### What you get"))
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.markdown(t("""
:material/route: **Les tournées à préparer** : quelles commandes mettre ensemble, dessinées sur le plan.

:material/checklist: **Une liste de picking par tournée**, arrêt par arrêt, à imprimer ou à exporter.

:material/directions_walk: **La distance et le temps de marche**, et ce qu’une bonne méthode fait gagner.

:material/compare_arrows: **La comparaison des méthodes** sur vos propres commandes, ou l’effet d’un réglage
comme la taille du chariot.

:material/upload_file: **Vos commandes** importées depuis un tableur (Excel ou CSV), et des exports pour les reprendre.
""", """
:material/route: **The tours to pick**: which orders to put together, drawn on the plan.

:material/checklist: **A picking list per tour**, stop by stop, to print or export.

:material/directions_walk: **The walking distance and time**, and what a good method saves.

:material/compare_arrows: **A comparison of the methods** on your own orders, or the effect of a setting such as
the cart size.

:material/upload_file: **Your orders** imported from a spreadsheet (Excel or CSV), and exports to reuse them.
"""))
    with c2:
        hist = st.session_state.get("history", [])
        if hist:
            h = hist[-1]
            r = run(h["scn"], h["spec"], h["seed"])
            note(t(f"**Votre dernier calcul.** {method_label(h['spec'])} sur {h['scn']['n']} commandes : "
                   f"{fmt_ul(r['row']['total'])} en {r['row']['n_batches']} tournées, soit "
                   f"{pct(r['saving'])} de marche en moins qu’en préparant chaque commande seule.",
                   f"**Your last calculation.** {method_label(h['spec'])} on {h['scn']['n']} orders: "
                   f"{fmt_ul(r['row']['total'])} in {r['row']['n_batches']} tours, i.e. "
                   f"{pct(r['saving'])} less walking than picking each order alone."), "key")
            st.write("")
            nh = len(hist)
            link("history", t(f"Voir mes résultats ({nh} calcul{'s' if nh > 1 else ''})",
                              f"See my results ({nh} calculation{'s' if nh > 1 else ''})"), ":material/history:")
        else:
            note(t("Aucune donnée à préparer : l’application génère une journée de commandes réaliste, ou "
                   "charge la vôtre. Le premier calcul prend moins d’une seconde.",
                   "No data to prepare: the app generates a realistic day of orders, or loads yours. The first "
                   "calculation takes less than a second."))
            st.write("")
            link("simulate", t("Simuler un scénario", "Simulate a scenario"), ":material/play_circle:")
    footer()
