"""Reusable blocks: scenario form, method picker and result view."""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import pandas as pd
import streamlit as st

from obp.geometry import Evaluator
from obp.methods import DEFAULTS

from .charts import convergence_chart, warehouse_chart
from .importer import ImportProblem, parse_orders, read_table, template_csv, to_instance_json
from .picking import picking_frame, printable_html
from .common import (AISLES_DEFAULT, DEMANDS, EXACT_MAX_C, EXACT_MAX_N, MAX_AISLES, MAX_C, MAX_N, MAX_SLOTS, METHODS,
                     MIN_AISLES, MIN_C, MIN_N, MIN_SLOTS, PICK, PRESETS, SLOTS_DEFAULT, warehouse_text,
                     ROUTINGS, badges, build_spec, dcol, dunit, fmt_ul, fmt_walk, fr, get_instance, instance_json,
                     is_en, keep, kpi_row, method_key, method_label, note, order_namer, pct, preset_label, preset_text,
                     scenario_title, secs, t, tcol, tcols, to_disp,
                     units, walk_minutes)

CUSTOM, UPLOAD = "Personnalisé", "Importer mes commandes"      # option values (shown through _option_label)


def _option_label(choice: str) -> str:
    if choice == CUSTOM:
        return t("Personnalisé", "Custom")
    if choice == UPLOAD:
        return t("Importer mes commandes", "Import my orders")
    return preset_label(choice)


# ------------------------------------------------------------- scenario
def scenario_form(prefix: str, default: str = "Petite journée", routing: bool = True) -> Optional[Dict[str, Any]]:
    """Form that defines a scenario (orders, cart capacity, demand, routing)."""
    options = list(PRESETS) + [CUSTOM, UPLOAD]
    choice = st.selectbox(t("Situation de départ", "Starting situation"), options,
                          **keep(f"{prefix}_preset", index=options.index(default)), key=f"{prefix}_preset", format_func=_option_label,
                          help=t("Des situations prêtes à l’emploi. « Personnalisé » permet de tout régler ; "
                                 "« Importer mes commandes » lit votre propre liste de commandes (Excel ou CSV).",
                                 "Ready-made situations. “Custom” lets you set everything; “Import my orders” "
                                 "reads your own list of orders (Excel or CSV)."))
    scn: Dict[str, Any]
    if choice in PRESETS:
        p = PRESETS[choice]
        st.caption(preset_text(choice))
        scn = dict(demand=p["demand"], n=p["n"], C=p["C"], k=p["k"])
    elif choice == CUSTOM:
        c1, c2 = st.columns(2)
        n = c1.number_input(t("Nombre de commandes", "Number of orders"), MIN_N, MAX_N, 40, step=1,
                            key=f"{prefix}_n",
                            help=t(f"Commandes clients à préparer, de {MIN_N} à {MAX_N} (chacune contient 5 à 25 "
                                   "articles). Tapez la valeur ou utilisez − et +.",
                                   f"Customer orders to prepare, from {MIN_N} to {MAX_N} (each holds 5 to 25 items). "
                                   "Type the value or use − and +."))
        C = c2.number_input(t("Capacité du chariot", "Cart capacity"), MIN_C, MAX_C, 45, step=1, key=f"{prefix}_C",
                            help=t(f"Nombre maximal d’articles par tournée, de {MIN_C} à {MAX_C}. Au moins 25, car "
                                   "une commande peut contenir jusqu’à 25 articles.",
                                   f"Maximum number of items per tour, from {MIN_C} to {MAX_C}. At least 25, because "
                                   "an order can hold up to 25 items."))
        if n > 100 or C > 90:
            st.caption(t(":material/schedule: Grande journée : les méthodes avancées peuvent prendre plusieurs "
                         "minutes. Une limite de temps est disponible dans les réglages avancés de la méthode.",
                         ":material/schedule: Large day: the advanced methods can take several minutes. A time "
                         "limit is available in the method’s advanced settings."))
        demand = st.radio(t("Type de demande", "Demand type"), list(DEMANDS), format_func=lambda d: DEMANDS[d],
                          key=f"{prefix}_d")
        k = st.number_input(t("Tirage des commandes (n°)", "Order draw (no.)"), 0, 99, 0, key=f"{prefix}_k",
                            help=t("Change le tirage aléatoire des commandes, à réglages égaux.",
                                   "Changes the random draw of the orders, with the same settings."))
        st.markdown(t("**L’entrepôt**", "**The warehouse**"))
        w1, w2 = st.columns(2)
        aisles = w1.number_input(t("Nombre d’allées", "Number of aisles"), MIN_AISLES, MAX_AISLES, AISLES_DEFAULT,
                                 step=1, key=f"{prefix}_aisles",
                                 help=t(f"Allées parallèles, de {MIN_AISLES} à {MAX_AISLES}. Le dépôt est devant la "
                                        "première allée.",
                                        f"Parallel aisles, from {MIN_AISLES} to {MAX_AISLES}. The depot is in front of "
                                        "the first aisle."))
        slots = w2.number_input(t("Emplacements par côté", "Locations per side"), MIN_SLOTS, MAX_SLOTS,
                                SLOTS_DEFAULT, step=1, key=f"{prefix}_slots",
                                help=t(f"Emplacements le long de chaque rayonnage, de {MIN_SLOTS} à {MAX_SLOTS}. "
                                       "Chaque allée a un rayonnage de chaque côté.",
                                       f"Locations along each rack, from {MIN_SLOTS} to {MAX_SLOTS}. Each aisle has a "
                                       "rack on each side."))
        scn = dict(demand=demand, n=int(n), C=int(C), k=int(k), aisles=int(aisles), slots=int(slots))
    else:
        scn = _import_form(prefix)
        if scn is None:
            return None
    if routing:
        scn["routing"] = st.radio(
            t("Parcours du préparateur", "Picker routing"), list(ROUTINGS), format_func=lambda r: ROUTINGS[r],
            horizontal=True, key=f"{prefix}_routing",
            help=t("En S : chaque allée visitée est traversée entièrement. Plus grand écart : le préparateur entre et "
                   "ressort du même côté en évitant la plus grande partie vide.",
                   "S-shape: every visited aisle is walked through entirely. Largest gap: the picker enters and "
                   "leaves on the same side, skipping the largest empty stretch."))
    else:
        scn["routing"] = "s_shape"
    inst = get_instance(scn)
    items = sum(inst.sizes)
    st.caption(t(f"**{inst.n} commandes**, {items} articles en tout. Avec un chariot de {inst.C} articles, "
                 f"il faut au moins **{-(-items // inst.C)} tournées**.",
                 f"**{inst.n} orders**, {items} items in all. With a cart of {inst.C} items, at least "
                 f"**{-(-items // inst.C)} tours** are needed."))
    st.caption(t(":material/warehouse: Votre entrepôt : ", ":material/warehouse: Your warehouse: ")
               + warehouse_text(inst))
    return scn


# --------------------------------------------------------------- method
def _import_form(prefix: str) -> Optional[Dict[str, Any]]:
    """Upload of the visitor's orders: Excel / CSV (one row per item) or an instance file (.json)."""
    up = st.file_uploader(t("Fichier de commandes", "Orders file"), type=["xlsx", "xls", "csv", "json"],
                          key=f"{prefix}_up",
                          help=t("Excel ou CSV : une ligne par article à prélever, avec les colonnes commande, allée, "
                                 "côté (G/D, facultatif) et emplacement. Ou un fichier .json exporté par "
                                 "l’application.",
                                 "Excel or CSV: one row per item to pick, with the columns order, aisle, side (L/R, "
                                 "optional) and location. Or a .json file exported by the application."))
    st.download_button(t("Télécharger le modèle (CSV)", "Download the template (CSV)"), template_csv(),
                       t("modele_commandes.csv", "orders_template.csv"), "text/csv",
                       key=f"{prefix}_tpl", icon=":material/download:", width="stretch",
                       help=t("Un exemple à compléter : une ligne par article. Il s’ouvre dans Excel.",
                              "An example to fill in: one row per item. It opens in Excel."))
    if up is None:
        st.caption(t("Une ligne par article : **commande**, **allée** (1 = la plus proche du dépôt), **côté** (G ou "
                     "D) et **emplacement** (1 = à l’entrée de l’allée).",
                     "One row per item: **order**, **aisle** (1 = closest to the depot), **side** (L or R) and "
                     "**location** (1 = at the entrance of the aisle)."))
        return None
    data = up.getvalue()
    if up.name.lower().endswith(".json"):
        scn = dict(json=data.decode("utf-8"), demand="IMPORT", n=0, C=0, k=0, fname=up.name)
        try:
            inst = get_instance(scn)
        except Exception as exc:
            st.error(t(f"Ce fichier n’est pas une instance valide ({exc}). Utilisez un fichier exporté par "
                       "l’application, ou un fichier Excel ou CSV de commandes.",
                       f"This file is not a valid instance ({exc}). Use a file exported by the application, or an "
                       "Excel or CSV file of orders."))
            return None
        scn.update(n=inst.n, C=inst.C, demand=inst.demand)
        return scn
    try:
        ids, orders, stats = parse_orders(read_table(up.name, data))
    except ImportProblem as exc:
        st.error(str(exc))
        return None
    dup = stats["duplicates"]
    st.caption(t(f":material/check_circle: **{stats['n']} commandes**, {stats['items']} articles lus "
                 f"({stats['rows']} lignes). La plus grande commande compte {stats['max_size']} articles."
                 + (f" {dup} ligne(s) en double dans une même commande ont été fusionnées." if dup else ""),
                 f":material/check_circle: **{stats['n']} orders**, {stats['items']} items read ({stats['rows']} "
                 f"rows). The largest order holds {stats['max_size']} items."
                 + (f" {dup} duplicate row(s) within an order were merged." if dup else "")))
    C = st.number_input(t("Capacité du chariot (articles)", "Cart capacity (items)"), stats["max_size"],
                        max(MAX_C, stats["max_size"]), max(45, stats["max_size"]), step=1, key=f"{prefix}_impC",
                        help=t("Nombre maximal d’articles par tournée ; au moins la taille de la plus grande "
                               "commande.", "Maximum number of items per tour; at least the size of the largest "
                                            "order."))
    c2, c3 = st.columns(2)
    aisles = c2.number_input(t("Nombre d’allées", "Number of aisles"), stats["max_aisle"],
                             max(MAX_AISLES, stats["max_aisle"]), max(stats["max_aisle"], MIN_AISLES), step=1,
                             key=f"{prefix}_impA",
                             help=t("Nombre d’allées de l’entrepôt ; au moins la plus grande allée du fichier.",
                                    "Number of aisles of the warehouse; at least the highest aisle in the file."))
    slots = c3.number_input(t("Emplacements par côté", "Locations per side"), stats["max_slot"],
                            max(MAX_SLOTS, stats["max_slot"]), max(stats["max_slot"], MIN_SLOTS), step=1,
                            key=f"{prefix}_impS",
                            help=t("Emplacements le long de chaque rayonnage ; au moins le plus grand emplacement "
                                   "du fichier.", "Locations along each rack; at least the highest location in "
                                                  "the file."))
    name = up.name.rsplit(".", 1)[0][:40] or "import"
    js = to_instance_json(name, ids, orders, int(C), int(aisles), int(slots))
    return dict(json=js, demand="IMPORT", n=stats["n"], C=int(C), k=0, fname=up.name)


def _method_option(k: str) -> str:
    return PICK[k]


WAITS_FR = {"now": "Tout de suite (moins d’une seconde)", "secs": "Quelques secondes",
            "long": "Une minute ou plus, si le résultat est meilleur"}
WAITS_EN = {"now": "Right away (under a second)", "secs": "A few seconds",
            "long": "A minute or more, if the result is better"}
GOALS_FR = {"fast": "Avoir une réponse vite", "balance": "Un bon compromis", "best": "La distance la plus courte"}
GOALS_EN = {"fast": "Getting an answer fast", "balance": "A good balance", "best": "The shortest distance"}


def recommend(scn: Dict[str, Any], wait: str, goal: str) -> Tuple[str, str]:
    """Method advised for a scenario, a waiting time and a priority, with the reason in plain words."""
    n, C = int(scn.get("n", 0)), int(scn.get("C", 0))
    small = n <= EXACT_MAX_N and C <= EXACT_MAX_C
    big = n > 100
    if wait == "now":
        if goal == "fast":
            return "cw", t("Elle donne un résultat instantané, déjà bien meilleur qu’un regroupement dans l’ordre "
                           "d’arrivée.", "It gives an instant result, already much better than batching in order "
                                         "of arrival.")
        return "ls", t("Elle améliore C&W(ii) en une fraction de seconde : le meilleur résultat possible quand la "
                       "réponse doit être immédiate.", "It improves C&W(ii) in a fraction of a second: the best "
                                                       "result possible when the answer must be immediate.")
    if wait == "secs":
        if goal == "fast" and big:
            return "ls", t(f"Avec {n} commandes, c’est la méthode la plus sûre de répondre en quelques secondes.",
                           f"With {n} orders, it is the safest method to answer within a few seconds.")
        return "ts", t("Le meilleur compromis entre qualité et temps : en quelques secondes, elle trouve une "
                       "solution proche des meilleures.", "The best balance between quality and time: in a few "
                                                          "seconds, it finds a solution close to the best ones.")
    if goal == "best" and small:
        return "exact", t(f"La journée est assez petite ({n} commandes, chariot de {C}) pour calculer la meilleure "
                          "solution possible, avec la preuve qu’on ne peut pas faire mieux.",
                          f"The day is small enough ({n} orders, cart of {C}) to compute the best possible "
                          "solution, with the proof that nothing better exists.")
    if goal == "best":
        return "math_ts", t("Elle part de la solution du tabou et demande à un solveur de recombiner les tournées : "
                            "jamais moins bonne que le tabou, parfois meilleure, en contrepartie de plus de temps.",
                            "It starts from the tabu solution and asks a solver to recombine the tours: never worse "
                            "than tabu search, sometimes better, at the cost of more time.")
    return "ts", t("Même avec du temps disponible, le tabou reste le meilleur compromis ; pour gagner encore un peu, "
                   "choisissez « La distance la plus courte ».",
                   "Even with time available, tabu search remains the best balance; to gain a little more, choose "
                   "“The shortest distance”.")


def _use_method(prefix: str, key: str) -> None:
    st.session_state[f"{prefix}_method"] = key


def method_assistant(prefix: str, scn: Dict[str, Any]) -> None:
    waits, goals = (WAITS_EN, GOALS_EN) if is_en() else (WAITS_FR, GOALS_FR)
    with st.popover(t("Quelle méthode pour moi ?", "Which method for me?"), icon=":material/assistant:",
                    width="stretch"):
        st.markdown(t("**Deux questions pour choisir**", "**Two questions to choose**"))
        wait = st.radio(t("Combien de temps pouvez-vous attendre le résultat ?",
                          "How long can you wait for the result?"), list(waits), **keep(f"{prefix}_a_wait", index=1),
                        format_func=waits.get, key=f"{prefix}_a_wait")
        goal = st.radio(t("Qu’est-ce qui compte le plus ?", "What matters most?"), list(goals), **keep(f"{prefix}_a_goal", index=1),
                        format_func=goals.get, key=f"{prefix}_a_goal")
        key, why = recommend(scn, wait, goal)
        note(t(f"**Conseil : {PICK[key]}.** {why}  \nTemps habituel pour 60 commandes : {METHODS[key]['speed']}.",
               f"**Advice: {PICK[key]}.** {why}  \nUsual time for 60 orders: {METHODS[key]['speed']}."), "key")
        st.write("")
        st.button(t("Utiliser cette méthode", "Use this method"), type="primary", icon=":material/check:",
                  width="stretch", key=f"{prefix}_a_use", on_click=_use_method, args=(prefix, key))


def method_form(prefix: str, scn: Dict[str, Any], default: str = "ts",
                keys: Optional[list] = None, assistant: bool = False) -> Tuple[Optional[str], bool]:
    """Method picker with a plain-language explanation, an optional assistant and advanced settings."""
    keys = keys or list(METHODS)
    if assistant:
        method_assistant(prefix, scn)
    kw = {} if f"{prefix}_method" in st.session_state else {"index": keys.index(default)}   # assistant may set it
    key = st.selectbox(t("Méthode de regroupement", "Batching method"), keys, **kw, key=f"{prefix}_method",
                       format_func=_method_option,
                       help=t("Classées de la plus simple à la plus poussée. Le guide méthodologique les explique "
                              "une par une.", "Listed from the simplest to the most advanced. The guide explains "
                                              "them one by one."))
    m = METHODS[key]
    st.markdown(badges(key), unsafe_allow_html=True)
    st.markdown(f"{m['idea']}  \n*{m['analogy']}*")
    d = DEFAULTS[key]
    values: Dict[str, Any] = {}
    time_limit = 0
    ok = True
    if key == "exact" and (scn["n"] > EXACT_MAX_N or scn["C"] > EXACT_MAX_C):
        st.warning(t(f"Le modèle exact essaie toutes les tournées possibles : il est limité à {EXACT_MAX_N} commandes "
                     f"et à un chariot de {EXACT_MAX_C} articles. Choisissez « Petite journée » ou un scénario "
                     "personnalisé plus petit.",
                     f"The exact model tries every possible tour: it is limited to {EXACT_MAX_N} orders and a cart "
                     f"of {EXACT_MAX_C} items. Choose “Small day” or a smaller custom scenario."))
        ok = False
    if key == "math_ts":
        values["sources"] = ["imp", "inc"]
    if key in ("fcfs", "cw"):
        return key, ok
    with st.expander(t("Réglages avancés (facultatif)", "Advanced settings (optional)")):
        st.caption(t("Les valeurs proposées conviennent à la plupart des journées.",
                     "The proposed values suit most days."))
        if key in ("ts", "math_ts"):
            values["stop_factor"] = st.number_input(
                t("Arrêt après N × (nombre de commandes) itérations sans progrès",
                  "Stop after N × (number of orders) iterations without progress"), 5, 1000,
                int(d["stop_factor"]), key=f"{prefix}_sf",
                help=t("30 par défaut. Plus grand = recherche plus longue, souvent un peu meilleure.",
                       "30 by default. Larger = longer search, often slightly better."))
            values["explore"] = st.selectbox(t("Exploration des modifications", "Exploration of the moves"),
                                             ["ap", "best"],
                                             format_func=lambda v: {"ap": t("Aspiration Plus (par défaut)",
                                                                            "Aspiration Plus (default)"),
                                                                    "best": t("Toutes les modifications",
                                                                              "All moves")}[v],
                                             key=f"{prefix}_ex")
        if key in ("abhc",):
            values["attr"] = st.selectbox(t("Caractéristiques suivies", "Tracked features"), ["oo", "lex"],
                                          key=f"{prefix}_attr",
                                          format_func=lambda v: {"oo": t("Paires de commandes (par défaut)",
                                                                         "Pairs of orders (default)"),
                                                                 "lex": t("Couples tournée / commande",
                                                                          "Tour / order pairs")}[v])
        if key in ("ils1", "ils2"):
            values["k"] = st.number_input(t("Modifications aléatoires par perturbation",
                                            "Random moves per perturbation"), 1, 20, int(d["k"]), key=f"{prefix}_k")
        if key == "math_ts":
            src = st.multiselect(t("Tournées mémorisées", "Tours remembered"), ["imp", "inc", "nei"],
                                 **keep(f"{prefix}_src", default=["imp", "inc"]), key=f"{prefix}_src",
                                 format_func=lambda s: {"imp": t("des meilleures solutions", "from the best solutions"),
                                                        "inc": t("de toute la trajectoire", "from the whole search"),
                                                        "nei": t("des voisins proches", "from close neighbours")}[s],
                                 help=t("Réglage conseillé : meilleures solutions + trajectoire.",
                                        "Recommended setting: best solutions + whole search."))
            values["sources"] = [s for s in ("imp", "inc", "nei") if s in src]
            if not src:
                st.error(t("Choisissez au moins une source de tournées.", "Choose at least one source of tours."))
                ok = False
            values["schedule"] = st.selectbox(
                t("Moment d’appel du solveur", "When to call the solver"), ["end", "periodic", "stagnation"],
                key=f"{prefix}_sch",
                format_func=lambda v: {"end": t("Une fois, à la fin (recommandé)", "Once, at the end (recommended)"),
                                       "periodic": t("Toutes les 100 itérations", "Every 100 iterations"),
                                       "stagnation": t("Après 50 itérations sans progrès",
                                                       "After 50 iterations without progress")}[v])
            values["spp_time_limit"] = st.number_input(t("Temps max. par appel du solveur (s)",
                                                         "Max. time per solver call (s)"), 1, 120,
                                                       int(d["spp_time_limit"]), key=f"{prefix}_spp")
        if key == "exact":
            values["time_limit"] = st.number_input(t("Temps max. du solveur (s)", "Max. solver time (s)"), 5, 600,
                                                   120, key=f"{prefix}_etl")
        elif "time_limit" in d:
            time_limit = st.number_input(t("Limite de temps (s, 0 = aucune)", "Time limit (s, 0 = none)"), 0, 600,
                                         0, key=f"{prefix}_tl",
                                         help=t("Utile pour les grands scénarios sur le serveur en ligne.",
                                                "Useful for large scenarios on the online server."))
        seed = st.number_input(t("Graine aléatoire", "Random seed"), 0, 9999, 0, key=f"{prefix}_seed",
                               help=t("Même graine = même résultat.", "Same seed = same result."))
        st.session_state[f"{prefix}_seedval"] = int(seed)
    spec = build_spec(key, values, time_limit)
    if key == "math_ts" and spec == "math_ts":            # all three sources ticked
        spec = "math_ts"
    return spec, ok


def seed_of(prefix: str) -> int:
    return int(st.session_state.get(f"{prefix}_seedval", 0))


# --------------------------------------------------------------- result
def interpretation(spec: str, res: Dict[str, Any], n_orders: int) -> str:
    row = res["row"]
    name = method_label(spec)
    total, alone, nb = fmt_ul(row["total"]), fmt_ul(res["alone"]), row["n_batches"]
    ps = "s" if nb > 1 else ""
    txt = t(f"**{name}** regroupe les {n_orders} commandes en **{nb} tournée{ps}** : **{total}** de marche au total "
            f"(environ {fmt_walk(row['total'])}), contre {alone} si chaque commande était préparée seule, soit "
            f"**{pct(res['saving'])} de marche en moins**.",
            f"**{name}** groups the {n_orders} orders into **{nb} tour{ps}**: **{total}** of walking in total "
            f"(about {fmt_walk(row['total'])}), against {alone} if each order were picked alone, i.e. "
            f"**{pct(res['saving'])} less walking**.")
    ex = res["extra"]
    if "solver_calls" in ex:
        gain = 100 * (ex["search_best"] - row["total"]) / ex["search_best"] if ex.get("search_best") else 0
        limit = any(h.get("status") == "time_limit" for h in ex.get("solver_history", []))
        pool = ex.get("pool_size", "?")
        if gain > 1e-9:
            txt += t(f" Le solveur a recombiné {pool} tournées mémorisées et raccourci la solution du tabou de "
                     f"**{pct(gain, 2)}**.", f" The solver recombined {pool} remembered tours and shortened the "
                                             f"tabu solution by **{pct(gain, 2)}**.")
        else:
            txt += t(f" Le solveur n’a pas trouvé mieux que le tabou{' dans le temps imparti' if limit else ''} : "
                     "la solution du tabou est conservée.",
                     f" The solver found nothing better than tabu search{' within the time allowed' if limit else ''}: "
                     "the tabu solution is kept.")
    txt += t(" Pour savoir si une autre méthode fait encore mieux sur cette journée, comparez-les dans « Comparer des "
             "scénarios ».", " To find out whether another method does even better on this day, compare them in "
                             "“Compare”.")
    return txt


def _picking_tab(prefix: str, scn: Dict[str, Any], spec: str, res: Dict[str, Any]) -> None:
    """Stop-by-stop list of each tour, with CSV and printable exports."""
    inst = get_instance(scn)
    on = order_namer(scn)
    batches = res["batches"]
    if not batches:
        st.caption(t("Pas de tournée à afficher.", "No tour to show."))
        return
    nb = len(batches)
    ev = Evaluator(inst, scn["routing"])
    DP = dcol("Distance parcourue")
    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    bi = c1.selectbox(t("Tournée", "Tour"), range(1, nb + 1), key=f"{prefix}_pick",
                      format_func=lambda i: t(f"Tournée {i} sur {nb}", f"Tour {i} of {nb}"))
    batch = batches[bi - 1]
    df = picking_frame(inst, batch, scn["routing"], to_disp, dunit(), on)
    length = ev.length(frozenset(batch))
    items = sum(inst.sizes[j] for j in batch)
    names = ", ".join(on(j) for j in batch)
    c2.markdown(t(f"**{len(df)} arrêts**, {items} articles, commandes {names} : {fmt_ul(length)}, environ "
                  f"{fmt_walk(length)} de marche.",
                  f"**{len(df)} stops**, {items} items, orders {names}: {fmt_ul(length)}, about "
                  f"{fmt_walk(length)} of walking."))
    st.dataframe(tcols(df), hide_index=True, width="stretch", height=min(460, 38 + 35 * len(df)),
                 column_config={tcol(DP): st.column_config.NumberColumn(format="localized"),
                                tcol("Adresse"): st.column_config.TextColumn(
                                    help=t("Allée, côté (G = gauche, D = droite) et emplacement compté depuis "
                                           "l’allée avant (01 = le plus proche du dépôt).",
                                           "Aisle, side (L = left, R = right) and location counted from the front "
                                           "of the aisle (01 = closest to the depot)."))})
    st.caption(t("Le préparateur suit les arrêts dans l’ordre, puis revient au dépôt. « Côté » : rayonnage à gauche "
                 "ou à droite de l’allée en regardant vers le fond de l’entrepôt ; « Emplacement » : compté depuis "
                 "l’avant de l’allée.",
                 "The picker follows the stops in order, then returns to the depot. “Side”: rack on the left or the "
                 "right of the aisle, looking towards the back of the warehouse; “Location”: counted from the front "
                 "of the aisle."))
    frames = [picking_frame(inst, b, scn["routing"], to_disp, dunit(), on) for b in batches]
    allcsv = pd.concat([f.assign(Tournée=i) for i, f in enumerate(frames, 1)], ignore_index=True)
    allcsv = allcsv[["Tournée"] + [c for c in allcsv.columns if c != "Tournée"]]
    sheets = printable_html(
        t("Feuilles de picking", "Picking sheets"),
        f"{scenario_title(scn)} · {t('méthode :', 'method:')} {method_label(spec)}",
        [dict(n=i, of=nb, frame=tcols(f), orders=", ".join(on(j) for j in b), items=sum(inst.sizes[j] for j in b),
              length=fmt_ul(ev.length(frozenset(b))), walk=fmt_walk(ev.length(frozenset(b))))
         for i, (b, f) in enumerate(zip(batches, frames), 1)])
    d1, d2, d3 = st.columns(3)
    d1.download_button(t("Imprimer les feuilles", "Print the sheets"), sheets.encode("utf-8"),
                       t("feuilles_picking.html", "picking_sheets.html"), "text/html",
                       key=f"{prefix}_dlh", icon=":material/print:", width="stretch",
                       help=t("Une page par tournée, avec une case à cocher par arrêt. Ouvrez le fichier dans le "
                              "navigateur, puis Imprimer ou Enregistrer en PDF.",
                              "One page per tour, with a box to tick per stop. Open the file in the browser, then "
                              "Print or Save as PDF."))
    d2.download_button(t("CSV, toutes", "CSV, all tours"), tcols(allcsv).to_csv(index=False).encode(),
                       t("picking_toutes.csv", "picking_all.csv"),
                       "text/csv", key=f"{prefix}_dlp", icon=":material/download:", width="stretch")
    d3.download_button(t(f"CSV, tournée {bi}", f"CSV, tour {bi}"), tcols(df).to_csv(index=False).encode(),
                       t(f"picking_tournee_{bi}.csv", f"picking_tour_{bi}.csv"),
                       "text/csv", key=f"{prefix}_dl1", icon=":material/download:", width="stretch")


def result_view(prefix: str, scn: Dict[str, Any], spec: str, res: Dict[str, Any]) -> None:
    inst = get_instance(scn)
    on = order_namer(scn)
    row = res["row"]
    fill = 100 * sum(inst.sizes) / (inst.C * max(row["n_batches"], 1))
    iters = int(row["iterations"]) if row["iterations"] else 0
    kpi_row([
        (t("Distance totale", "Total distance"), fmt_ul(row["total"]),
         t(f"environ {fmt_walk(row['total'])} de marche", f"about {fmt_walk(row['total'])} of walking"), False),
        (t("Gain du regroupement", "Batching saving"), pct(res["saving"]),
         t(f"vs une tournée par commande ({fmt_ul(res['alone'])})", f"vs one tour per order ({fmt_ul(res['alone'])})"),
         True),
        (t("Tournées", "Tours"), str(row["n_batches"]),
         t(f"chariot rempli à {fr(fill, 0)} % en moyenne", f"cart {fr(fill, 0)}% full on average"), False),
        (t("Temps de calcul", "Computing time"), secs(row["time"]),
         (t(f"{iters} itérations", f"{iters} iterations") if iters else t("calcul direct", "direct calculation")),
         False),
    ])
    st.write("")
    note(interpretation(spec, res, inst.n), "key")
    st.write("")
    t1, tp, t2, t3, t4 = st.tabs([t("Plan de l’entrepôt", "Warehouse plan"), t("Liste de picking", "Picking list"),
                                  t("Liste des tournées", "List of tours"), t("Progression du calcul", "Search progress"),
                                  t("En temps de marche", "In walking time")])
    ev = Evaluator(inst, scn["routing"])
    hover = t("Survolez un point pour voir la commande et l’emplacement. Trait plein : aller ; pointillés : retour "
              "vers le dépôt ; points gris : articles des autres tournées. L’ordre détaillé est dans l’onglet "
              "« Liste de picking ».",
              "Hover over a dot to see the order and the location. Solid line: way out; dashed line: way back to the "
              "depot; grey dots: items of the other tours. The detailed order is in the “Picking list” tab.")
    with t1:
        nb = len(res["batches"])
        if nb == 0:
            st.caption(t("Pas de tournée à afficher.", "No tour to show."))
        else:
            wh = inst.wh
            wide = (wh.n_aisles - 1) * wh.aisle_spacing + 7 > 1.05 * (wh.aisle_length + 7)   # wider than tall
            if wide:                                   # details above, plan across the whole tab
                c2 = st.container()
                c1 = st.container()
            else:
                c1, c2 = st.columns([5, 2], gap="medium")
            with c2:
                if wide:
                    d1, d2, d3 = st.columns([1, 1.6, 1], vertical_alignment="bottom")
                else:
                    d1 = d2 = d3 = st.container()
                with d1:
                    bi = st.number_input(t(f"Tournée affichée (1 à {nb})", f"Tour shown (1 to {nb})"), 1, nb, 1,
                                         key=f"{prefix}_batch") if nb > 1 else 1
                batch = res["batches"][bi - 1]
                items = sum(inst.sizes[j] for j in batch)
                length = ev.length(frozenset(batch))
                names = ", ".join(on(j) for j in batch)
                with d2:
                    st.markdown(t(f"**Tournée {bi}** : {len(batch)} commandes ({names})  \n"
                                  f"Longueur : **{fmt_ul(length)}**, environ {fmt_walk(length)} de marche",
                                  f"**Tour {bi}**: {len(batch)} orders ({names})  \n"
                                  f"Length: **{fmt_ul(length)}**, about {fmt_walk(length)} of walking"))
                    st.progress(min(items / inst.C, 1.0),
                                text=t(f"Chariot rempli : {items} / {inst.C} articles",
                                       f"Cart filled: {items} / {inst.C} items"))
                with d3:
                    nums = st.toggle(t("Numéros d’arrêt", "Stop numbers"), value=True, key=f"{prefix}_nums",
                                     help=t("Affiche sur le plan l’ordre dans lequel les emplacements sont visités.",
                                            "Shows on the plan the order in which the locations are visited."))
                if not wide:
                    st.caption(hover)
            with c1:
                st.altair_chart(warehouse_chart(inst, batch, scn["routing"], numbers=nums,
                                                max_width=640 if wide else 450, name=on), width="content")
                if wide:
                    st.caption(hover)
    with tp:
        _picking_tab(prefix, scn, spec, res)
    with t2:
        bdf = pd.DataFrame([{"Tournée": i, "Commandes": ", ".join(on(j) for j in b),
                             "Articles": sum(inst.sizes[j] for j in b),
                             "Remplissage": sum(inst.sizes[j] for j in b) / inst.C,
                             dcol("Longueur"): round(to_disp(ev.length(frozenset(b))), 1),
                             "Marche (min)": round(walk_minutes(ev.length(frozenset(b))), 1)}
                            for i, b in enumerate(res["batches"], 1)])
        st.dataframe(tcols(bdf), hide_index=True, width="stretch",
                     column_config={tcol("Remplissage"): st.column_config.ProgressColumn(
                         t("Remplissage du chariot", "Cart fill"), format="percent", min_value=0, max_value=1),
                         tcol(dcol("Longueur")): st.column_config.NumberColumn(format="localized"),
                         tcol("Marche (min)"): st.column_config.NumberColumn(format="localized")})
        c1, c2, _ = st.columns([1, 1, 2])
        c1.download_button(t("Télécharger les tournées (CSV)", "Download the tours (CSV)"),
                           tcols(bdf).to_csv(index=False).encode(), t("tournees.csv", "tours.csv"),
                           "text/csv", key=f"{prefix}_dlb", icon=":material/download:", width="stretch")
        c2.download_button(t("Télécharger l’instance (JSON)", "Download the instance (JSON)"), instance_json(inst),
                           f"{inst.name}.json", "application/json", key=f"{prefix}_dli", icon=":material/download:",
                           width="stretch")
    with t3:
        ch = convergence_chart([dict(label=method_label(spec), key=method_key(spec), res=res)])
        if ch is None:
            st.caption(t("Cette méthode construit sa solution en une fois : il n’y a pas de progression à montrer. "
                         "Essayez la recherche tabou ou la matheuristique.",
                         "This method builds its solution in one go: there is no progress to show. Try tabu "
                         "search or the matheuristic."))
        else:
            st.altair_chart(ch, width="stretch")
            st.caption(t("Meilleure distance trouvée au fil du calcul. Une courbe qui descend vite puis s’aplatit "
                         "signifie que l’essentiel du gain est obtenu rapidement.",
                         "Best distance found during the search. A curve that drops quickly then flattens means that "
                         "most of the gain is obtained early."))
    with t4:
        u = units()
        avoided = res["alone"] - row["total"]
        kpi_row([(t("Distance parcourue", "Distance walked"), fmt_ul(row["total"]),
                  t(f"pour {inst.n} commandes", f"for {inst.n} orders"), False),
                 (t("Temps de marche", "Walking time"), fmt_walk(row["total"]),
                  t("hors temps de prélèvement", "picking time not included"), False),
                 (t("Marche évitée grâce au regroupement", "Walking avoided by batching"), fmt_walk(avoided),
                  t(f"{fmt_ul(avoided)} de moins", f"{fmt_ul(avoided)} less"), True)])
        st.caption(t(f"Calcul avec un emplacement de {fr(u['mpu'], 1)} m et une vitesse de {fr(u['kmh'], 1)} km/h : "
                     "modifiez ces hypothèses avec le bouton « Unités » en haut de la page. Sur une journée de "
                     "plusieurs vagues de commandes, l’effet s’additionne.",
                     f"Computed with a location width of {fr(u['mpu'], 1)} m and a speed of {fr(u['kmh'], 1)} km/h: "
                     "change these assumptions with the “Units” button at the top of the page. Over a day of "
                     "several waves of orders, the effect adds up."))
