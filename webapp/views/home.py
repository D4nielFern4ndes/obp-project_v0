"""Accueil : le problème en une image, un essai en un clic, et l’accès aux pages."""
from __future__ import annotations

import streamlit as st

from obp.geometry import Evaluator

from ..charts import hero_svg
from ..common import PRESETS, footer, fr, get_instance, log_run, method_label, note, pct, run
from ..nav import go, link

DEMO = dict(PRESETS["Petite journée"], routing="s_shape")
DEMO = {k: v for k, v in DEMO.items() if k != "text"}

HERO_CSS = """
<style>
.st-key-hero {background: #14213D; border-radius: 14px; padding: 2.2rem 2.2rem 1.8rem 2.4rem; margin-bottom: 1.8rem;}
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
def _hero_data():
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
    svg, nb, joint, alone = _hero_data()
    with st.container(key="hero"):
        c1, c2 = st.columns([5, 6], gap="large", vertical_alignment="center")
        with c1:
            st.markdown("<h1>Marcher moins en regroupant les commandes</h1>"
                        "<p>Dans un entrepôt, un préparateur pousse un chariot dans les allées pour prélever les "
                        "articles commandés. Préparer <b>plusieurs commandes dans la même tournée</b> évite de "
                        "parcourir plusieurs fois les mêmes allées. Encore faut-il bien choisir lesquelles.</p>"
                        f'<div class="fact">La tournée dessinée regroupe {nb} commandes : {fr(joint, 0)} unités de '
                        f"longueur de marche, contre {fr(alone, 0)} si chaque commande était préparée seule.</div>",
                        unsafe_allow_html=True)
            b1, b2 = st.columns([1.15, 1], vertical_alignment="center")
            if b1.button("Essayer en un clic", type="primary", icon=":material/play_arrow:", width="stretch",
                         help="Lance la recherche tabou sur une petite journée de 30 commandes."):
                _demo()
            with b2:
                link("guide", "Lire le guide", ":material/menu_book:")
        with c2:
            st.markdown(f'<div class="plan">{svg}</div><div class="legend"><i class="first" '
                        f'style="background:#F2B705"></i>trajet de la tournée'
                        f'<i style="background:#FFFFFF;height:8px;width:8px;border-radius:50%"></i>articles à prélever'
                        f'<i style="background:#4A6290;height:6px;width:6px;border-radius:50%"></i>autres commandes</div>',
                        unsafe_allow_html=True)

    entries = [("guide", "Comprendre", "Le problème expliqué pas à pas, chaque méthode avec une image concrète, "
                "et comment lire les résultats.", "Ouvrir le guide", ":material/menu_book:"),
               ("simulate", "Simuler", "Choisissez une journée et une méthode : les tournées sont calculées puis "
                "dessinées sur le plan.", "Simuler un scénario", ":material/play_circle:"),
               ("compare", "Comparer", "Mettez les méthodes en concurrence ou mesurez l’effet de la taille du "
                "chariot, du nombre de commandes…", "Comparer", ":material/compare_arrows:"),
               ("data", "Explorer les données", "Le contenu d’une journée commande par commande : tailles, "
                "allées visitées, emplacements.", "Voir les données", ":material/table_view:")]
    cols = st.columns(4, gap="medium")
    for col, (key, title, text, cta, icon) in zip(cols, entries):
        with col:
            st.markdown(f'<div class="entry"><h4>{title}</h4><p>{text}</p></div>', unsafe_allow_html=True)
            link(key, cta, icon)

    st.write("")
    st.markdown("### Ce que vous obtenez")
    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.markdown("""
:material/route: **Les tournées à préparer** : quelles commandes mettre ensemble, dessinées sur le plan.

:material/directions_walk: **La distance et le temps de marche**, et ce qu’une bonne méthode fait gagner.

:material/compare_arrows: **La comparaison des méthodes** sur vos propres commandes, ou l’effet d’un réglage
comme la taille du chariot.

:material/download: **Des exports** (CSV, JSON) pour reprendre les tournées dans un tableur.
""")
    with c2:
        hist = st.session_state.get("history", [])
        if hist:
            h = hist[-1]
            r = run(h["scn"], h["spec"], h["seed"])
            note(f"**Votre dernier calcul.** {method_label(h['spec'])} sur {h['scn']['n']} commandes : "
                 f"{fr(r['row']['total'], 0)} UL en {r['row']['n_batches']} tournées, soit "
                 f"{pct(r['saving'])} de marche en moins qu’en préparant chaque commande seule.", "key")
            st.write("")
            link("history", f"Voir mes résultats ({len(hist)} calcul{'s' if len(hist) > 1 else ''})",
                 ":material/history:")
        else:
            note("Aucune donnée à préparer : l’application génère une journée de commandes réaliste, ou "
                 "charge la vôtre. Le premier calcul prend moins d’une seconde.")
            st.write("")
            link("simulate", "Simuler un scénario", ":material/play_circle:")
    footer()
