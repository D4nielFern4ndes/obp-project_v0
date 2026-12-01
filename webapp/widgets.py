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
                     kpi_row, method_key, method_label, note, order_namer, pct, preset_label, scenario_title, secs, to_disp,
                     units, walk_minutes)

CUSTOM, UPLOAD = "Personnalisé", "Importer mes commandes"


# ------------------------------------------------------------- scenario
def scenario_form(prefix: str, default: str = "Petite journée", routing: bool = True) -> Optional[Dict[str, Any]]:
    """Form that defines a scenario (orders, cart capacity, demand, routing)."""
    options = list(PRESETS) + [CUSTOM, UPLOAD]
    choice = st.selectbox("Situation de départ", options, index=options.index(default),
                          key=f"{prefix}_preset", format_func=preset_label,
                          help="Des situations prêtes à l’emploi. « Personnalisé » permet de tout régler ; "
                               "« Importer mes commandes » lit votre propre liste de commandes (Excel ou CSV).")
    scn: Dict[str, Any]
    if choice in PRESETS:
        p = PRESETS[choice]
        st.caption(p["text"])
        scn = dict(demand=p["demand"], n=p["n"], C=p["C"], k=p["k"])
    elif choice == CUSTOM:
        c1, c2 = st.columns(2)
        n = c1.number_input("Nombre de commandes", MIN_N, MAX_N, 40, step=1, key=f"{prefix}_n",
                            help=f"Commandes clients à préparer, de {MIN_N} à {MAX_N} (chacune contient 5 à 25 "
                                 "articles). Tapez la valeur ou utilisez − et +.")
        C = c2.number_input("Capacité du chariot", MIN_C, MAX_C, 45, step=1, key=f"{prefix}_C",
                            help=f"Nombre maximal d’articles par tournée, de {MIN_C} à {MAX_C}. Au moins 25, car une "
                                 "commande peut contenir jusqu’à 25 articles.")
        if n > 100 or C > 90:
            st.caption(":material/schedule: Grande journée : les méthodes avancées peuvent prendre plusieurs "
                       "minutes. Une limite de temps est disponible dans les réglages avancés de la méthode.")
        demand = st.radio("Type de demande", list(DEMANDS), format_func=lambda d: DEMANDS[d],
                          key=f"{prefix}_d")
        k = st.number_input("Tirage des commandes (n°)", 0, 99, 0, key=f"{prefix}_k",
                            help="Change le tirage aléatoire des commandes, à réglages égaux.")
        st.markdown("**L’entrepôt**")
        w1, w2 = st.columns(2)
        aisles = w1.number_input("Nombre d’allées", MIN_AISLES, MAX_AISLES, AISLES_DEFAULT, step=1,
                                 key=f"{prefix}_aisles",
                                 help=f"Allées parallèles, de {MIN_AISLES} à {MAX_AISLES}. Le dépôt est devant la "
                                      "première allée.")
        slots = w2.number_input("Emplacements par côté", MIN_SLOTS, MAX_SLOTS, SLOTS_DEFAULT, step=1,
                                key=f"{prefix}_slots",
                                help=f"Emplacements le long de chaque rayonnage, de {MIN_SLOTS} à {MAX_SLOTS}. "
                                     "Chaque allée a un rayonnage de chaque côté.")
        scn = dict(demand=demand, n=int(n), C=int(C), k=int(k), aisles=int(aisles), slots=int(slots))
    else:
        scn = _import_form(prefix)
        if scn is None:
            return None
    if routing:
        scn["routing"] = st.radio(
            "Parcours du préparateur", list(ROUTINGS), format_func=lambda r: ROUTINGS[r],
            horizontal=True, key=f"{prefix}_routing",
            help="En S : chaque allée visitée est traversée entièrement. Plus grand écart : le "
                 "préparateur entre et ressort du même côté en évitant la plus grande partie vide.")
    else:
        scn["routing"] = "s_shape"
    inst = get_instance(scn)
    items = sum(inst.sizes)
    st.caption(f"**{inst.n} commandes**, {items} articles en tout. Avec un chariot de {inst.C} articles, "
               f"il faut au moins **{-(-items // inst.C)} tournées**.")
    st.caption(":material/warehouse: Votre entrepôt : " + warehouse_text(inst))
    return scn


# --------------------------------------------------------------- method
def _import_form(prefix: str) -> Optional[Dict[str, Any]]:
    """Upload of the visitor's orders: Excel / CSV (one row per item) or an instance file (.json)."""
    up = st.file_uploader("Fichier de commandes", type=["xlsx", "xls", "csv", "json"], key=f"{prefix}_up",
                          help="Excel ou CSV : une ligne par article à prélever, avec les colonnes commande, allée, "
                               "côté (G/D, facultatif) et emplacement. Ou un fichier .json exporté par "
                               "l’application.")
    st.download_button("Télécharger le modèle (CSV)", template_csv(), "modele_commandes.csv", "text/csv",
                       key=f"{prefix}_tpl", icon=":material/download:", width="stretch",
                       help="Un exemple à compléter : une ligne par article. Il s’ouvre dans Excel.")
    if up is None:
        st.caption("Une ligne par article : **commande**, **allée** (1 = la plus proche du dépôt), **côté** (G ou "
                   "D) et **emplacement** (1 = à l’entrée de l’allée).")
        return None
    data = up.getvalue()
    if up.name.lower().endswith(".json"):
        scn = dict(json=data.decode("utf-8"), demand="IMPORT", n=0, C=0, k=0, fname=up.name)
        try:
            inst = get_instance(scn)
        except Exception as exc:
            st.error(f"Ce fichier n’est pas une instance valide ({exc}). Utilisez un fichier exporté par "
                     "l’application, ou un fichier Excel ou CSV de commandes.")
            return None
        scn.update(n=inst.n, C=inst.C, demand=inst.demand)
        return scn
    try:
        ids, orders, stats = parse_orders(read_table(up.name, data))
    except ImportProblem as exc:
        st.error(str(exc))
        return None
    st.caption(f":material/check_circle: **{stats['n']} commandes**, {stats['items']} articles lus "
               f"({stats['rows']} lignes). La plus grande commande compte {stats['max_size']} articles."
               + (f" {stats['duplicates']} ligne(s) en double dans une même commande ont été fusionnées."
                  if stats["duplicates"] else ""))
    C = st.number_input("Capacité du chariot (articles)", stats["max_size"], max(MAX_C, stats["max_size"]),
                      max(45, stats["max_size"]), step=1, key=f"{prefix}_impC",
                      help="Nombre maximal d’articles par tournée ; au moins la taille de la plus grande commande.")
    c2, c3 = st.columns(2)
    aisles = c2.number_input("Nombre d’allées", stats["max_aisle"], max(MAX_AISLES, stats["max_aisle"]),
                             max(stats["max_aisle"], MIN_AISLES), step=1, key=f"{prefix}_impA",
                             help="Nombre d’allées de l’entrepôt ; au moins la plus grande allée du fichier.")
    slots = c3.number_input("Emplacements par côté", stats["max_slot"], max(MAX_SLOTS, stats["max_slot"]),
                            max(stats["max_slot"], MIN_SLOTS), step=1, key=f"{prefix}_impS",
                            help="Emplacements le long de chaque rayonnage ; au moins le plus grand emplacement "
                                 "du fichier.")
    name = up.name.rsplit(".", 1)[0][:40] or "import"
    js = to_instance_json(name, ids, orders, int(C), int(aisles), int(slots))
    return dict(json=js, demand="IMPORT", n=stats["n"], C=int(C), k=0, fname=up.name)


def _method_option(k: str) -> str:
    return PICK[k]


WAITS = {"now": "Tout de suite (moins d’une seconde)", "secs": "Quelques secondes",
         "long": "Une minute ou plus, si le résultat est meilleur"}
GOALS = {"fast": "Avoir une réponse vite", "balance": "Un bon compromis", "best": "La distance la plus courte"}


def recommend(scn: Dict[str, Any], wait: str, goal: str) -> Tuple[str, str]:
    """Method advised for a scenario, a waiting time and a priority, with the reason in plain words."""
    n, C = int(scn.get("n", 0)), int(scn.get("C", 0))
    small = n <= EXACT_MAX_N and C <= EXACT_MAX_C
    big = n > 100
    if wait == "now":
        if goal == "fast":
            return "cw", "Elle donne un résultat instantané, déjà bien meilleur qu’un regroupement dans l’ordre d’arrivée."
        return "ls", ("Elle améliore C&W(ii) en une fraction de seconde : le meilleur résultat possible quand la "
                      "réponse doit être immédiate.")
    if wait == "secs":
        if goal == "fast" and big:
            return "ls", f"Avec {n} commandes, c’est la méthode la plus sûre de répondre en quelques secondes."
        return "ts", ("Le meilleur compromis entre qualité et temps : en quelques secondes, elle trouve une "
                      "solution proche des meilleures.")
    if goal == "best" and small:
        return "exact", (f"La journée est assez petite ({n} commandes, chariot de {C}) pour calculer la meilleure "
                         "solution possible, avec la preuve qu’on ne peut pas faire mieux.")
    if goal == "best":
        return "math_ts", ("Elle part de la solution du tabou et demande à un solveur de recombiner les tournées : "
                           "jamais moins bonne que le tabou, parfois meilleure, en contrepartie de plus de temps.")
    return "ts", ("Même avec du temps disponible, le tabou reste le meilleur compromis ; pour gagner encore un peu, "
                  "choisissez « La distance la plus courte ».")


def _use_method(prefix: str, key: str) -> None:
    st.session_state[f"{prefix}_method"] = key


def method_assistant(prefix: str, scn: Dict[str, Any]) -> None:
    with st.popover("Quelle méthode pour moi ?", icon=":material/assistant:", width="stretch"):
        st.markdown("**Deux questions pour choisir**")
        wait = st.radio("Combien de temps pouvez-vous attendre le résultat ?", list(WAITS), index=1,
                        format_func=WAITS.get, key=f"{prefix}_a_wait")
        goal = st.radio("Qu’est-ce qui compte le plus ?", list(GOALS), index=1, format_func=GOALS.get,
                        key=f"{prefix}_a_goal")
        key, why = recommend(scn, wait, goal)
        note(f"**Conseil : {PICK[key]}.** {why}  \nTemps habituel pour 60 commandes : {METHODS[key]['speed']}.",
             "key")
        st.write("")
        st.button("Utiliser cette méthode", type="primary", icon=":material/check:", width="stretch",
                  key=f"{prefix}_a_use", on_click=_use_method, args=(prefix, key))


def method_form(prefix: str, scn: Dict[str, Any], default: str = "ts",
                keys: Optional[list] = None, assistant: bool = False) -> Tuple[Optional[str], bool]:
    """Method picker with a plain-language explanation, an optional assistant and advanced settings."""
    keys = keys or list(METHODS)
    if assistant:
        method_assistant(prefix, scn)
    kw = {} if f"{prefix}_method" in st.session_state else {"index": keys.index(default)}   # assistant may set it
    key = st.selectbox("Méthode de regroupement", keys, **kw, key=f"{prefix}_method",
                       format_func=_method_option,
                       help="Classées de la plus simple à la plus poussée. Le guide méthodologique les "
                            "explique une par une.")
    m = METHODS[key]
    st.markdown(badges(key), unsafe_allow_html=True)
    st.markdown(f"{m['idea']}  \n*{m['analogy']}*")
    d = DEFAULTS[key]
    values: Dict[str, Any] = {}
    time_limit = 0
    ok = True
    if key == "exact" and (scn["n"] > EXACT_MAX_N or scn["C"] > EXACT_MAX_C):
        st.warning(f"Le modèle exact essaie toutes les tournées possibles : il est limité à "
                   f"{EXACT_MAX_N} commandes et à un chariot de {EXACT_MAX_C} articles. Choisissez « Petite "
                   f"journée » ou un scénario personnalisé plus petit.")
        ok = False
    if key == "math_ts":
        values["sources"] = ["imp", "inc"]
    if key in ("fcfs", "cw"):
        return key, ok
    with st.expander("Réglages avancés (facultatif)"):
        st.caption("Les valeurs proposées conviennent à la plupart des journées.")
        if key in ("ts", "math_ts"):
            values["stop_factor"] = st.number_input(
                "Arrêt après N × (nombre de commandes) itérations sans progrès", 5, 1000,
                int(d["stop_factor"]), key=f"{prefix}_sf",
                help="30 par défaut. Plus grand = recherche plus longue, souvent un peu meilleure.")
            values["explore"] = st.selectbox("Exploration des modifications", ["ap", "best"],
                                             format_func=lambda v: {"ap": "Aspiration Plus (par défaut)",
                                                                    "best": "Toutes les modifications"}[v],
                                             key=f"{prefix}_ex")
        if key in ("abhc",):
            values["attr"] = st.selectbox("Caractéristiques suivies", ["oo", "lex"], key=f"{prefix}_attr",
                                          format_func=lambda v: {"oo": "Paires de commandes (par défaut)",
                                                                 "lex": "Couples tournée / commande"}[v])
        if key in ("ils1", "ils2"):
            values["k"] = st.number_input("Modifications aléatoires par perturbation", 1, 20, int(d["k"]),
                                          key=f"{prefix}_k")
        if key == "math_ts":
            src = st.multiselect("Tournées mémorisées", ["imp", "inc", "nei"], default=["imp", "inc"],
                                 key=f"{prefix}_src",
                                 format_func=lambda s: {"imp": "des meilleures solutions",
                                                        "inc": "de toute la trajectoire",
                                                        "nei": "des voisins proches"}[s],
                                 help="Réglage conseillé : meilleures solutions + trajectoire.")
            values["sources"] = [s for s in ("imp", "inc", "nei") if s in src]
            if not src:
                st.error("Choisissez au moins une source de tournées.")
                ok = False
            values["schedule"] = st.selectbox(
                "Moment d’appel du solveur", ["end", "periodic", "stagnation"], key=f"{prefix}_sch",
                format_func=lambda v: {"end": "Une fois, à la fin (recommandé)",
                                       "periodic": "Toutes les 100 itérations",
                                       "stagnation": "Après 50 itérations sans progrès"}[v])
            values["spp_time_limit"] = st.number_input("Temps max. par appel du solveur (s)", 1, 120,
                                                       int(d["spp_time_limit"]), key=f"{prefix}_spp")
        if key == "exact":
            values["time_limit"] = st.number_input("Temps max. du solveur (s)", 5, 600, 120, key=f"{prefix}_etl")
        elif "time_limit" in d:
            time_limit = st.number_input("Limite de temps (s, 0 = aucune)", 0, 600, 0, key=f"{prefix}_tl",
                                         help="Utile pour les grands scénarios sur le serveur en ligne.")
        seed = st.number_input("Graine aléatoire", 0, 9999, 0, key=f"{prefix}_seed",
                               help="Même graine = même résultat.")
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
    txt = (f"**{name}** regroupe les {n_orders} commandes en **{row['n_batches']} tournées** : "
           f"**{fmt_ul(row['total'])}** de marche au total (environ {fmt_walk(row['total'])}), contre "
           f"{fmt_ul(res['alone'])} si chaque commande "
           f"était préparée seule, soit **{pct(res['saving'])} de marche en moins**.")
    ex = res["extra"]
    if "solver_calls" in ex:
        gain = 100 * (ex["search_best"] - row["total"]) / ex["search_best"] if ex.get("search_best") else 0
        limit = any(h.get("status") == "time_limit" for h in ex.get("solver_history", []))
        if gain > 1e-9:
            txt += (f" Le solveur a recombiné {ex.get('pool_size', '?')} tournées mémorisées et raccourci "
                    f"la solution du tabou de **{pct(gain, 2)}**.")
        else:
            txt += (f" Le solveur n’a pas trouvé mieux que le tabou"
                    f"{' dans le temps imparti' if limit else ''} : la solution du tabou est conservée.")
    txt += (" Pour savoir si une autre méthode fait encore mieux sur cette journée, comparez-les dans "
            "« Comparer des scénarios ».")
    return txt


def _picking_tab(prefix: str, scn: Dict[str, Any], spec: str, res: Dict[str, Any]) -> None:
    """Stop-by-stop list of each tour, with CSV and printable exports."""
    inst = get_instance(scn)
    on = order_namer(scn)
    batches = res["batches"]
    if not batches:
        st.caption("Pas de tournée à afficher.")
        return
    nb = len(batches)
    ev = Evaluator(inst, scn["routing"])
    DP = dcol("Distance parcourue")
    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    bi = c1.selectbox("Tournée", range(1, nb + 1), key=f"{prefix}_pick",
                      format_func=lambda i: f"Tournée {i} sur {nb}")
    batch = batches[bi - 1]
    df = picking_frame(inst, batch, scn["routing"], to_disp, dunit(), on)
    length = ev.length(frozenset(batch))
    c2.markdown(f"**{len(df)} arrêts**, {sum(inst.sizes[j] for j in batch)} articles, commandes "
                f"{', '.join(on(j) for j in batch)} : {fmt_ul(length)}, environ {fmt_walk(length)} de marche.")
    st.dataframe(df, hide_index=True, width="stretch", height=min(460, 38 + 35 * len(df)),
                 column_config={DP: st.column_config.NumberColumn(format="localized"),
                                "Adresse": st.column_config.TextColumn(
                                    help="Allée, côté (G = gauche, D = droite) et emplacement compté depuis "
                                         "l’allée avant (01 = le plus proche du dépôt).")})
    st.caption("Le préparateur suit les arrêts dans l’ordre, puis revient au dépôt. « Côté » : rayonnage à gauche "
               "ou à droite de l’allée en regardant vers le fond de l’entrepôt ; « Emplacement » : compté depuis "
               "l’avant de l’allée.")
    frames = [picking_frame(inst, b, scn["routing"], to_disp, dunit(), on) for b in batches]
    allcsv = pd.concat([f.assign(Tournée=i) for i, f in enumerate(frames, 1)], ignore_index=True)
    allcsv = allcsv[["Tournée"] + [c for c in allcsv.columns if c != "Tournée"]]
    sheets = printable_html(
        "Feuilles de picking", f"{scenario_title(scn)} · méthode : {method_label(spec)}",
        [dict(n=i, of=nb, frame=f, orders=", ".join(on(j) for j in b), items=sum(inst.sizes[j] for j in b),
              length=fmt_ul(ev.length(frozenset(b))), walk=fmt_walk(ev.length(frozenset(b))))
         for i, (b, f) in enumerate(zip(batches, frames), 1)])
    d1, d2, d3 = st.columns(3)
    d1.download_button("Imprimer les feuilles", sheets.encode("utf-8"), "feuilles_picking.html", "text/html",
                       key=f"{prefix}_dlh", icon=":material/print:", width="stretch",
                       help="Une page par tournée, avec une case à cocher par arrêt. Ouvrez le fichier dans le "
                            "navigateur, puis Imprimer ou Enregistrer en PDF.")
    d2.download_button("CSV, toutes", allcsv.to_csv(index=False).encode(), "picking_toutes.csv",
                       "text/csv", key=f"{prefix}_dlp", icon=":material/download:", width="stretch")
    d3.download_button(f"CSV, tournée {bi}", df.to_csv(index=False).encode(), f"picking_tournee_{bi}.csv",
                       "text/csv", key=f"{prefix}_dl1", icon=":material/download:", width="stretch")


def result_view(prefix: str, scn: Dict[str, Any], spec: str, res: Dict[str, Any]) -> None:
    inst = get_instance(scn)
    on = order_namer(scn)
    row = res["row"]
    fill = 100 * sum(inst.sizes) / (inst.C * max(row["n_batches"], 1))
    kpi_row([
        ("Distance totale", fmt_ul(row["total"]), f"environ {fmt_walk(row['total'])} de marche", False),
        ("Gain du regroupement", pct(res["saving"]),
         f"vs une tournée par commande ({fmt_ul(res['alone'])})", True),
        ("Tournées", str(row["n_batches"]), f"chariot rempli à {fr(fill, 0)} % en moyenne", False),
        ("Temps de calcul", secs(row["time"]),
         f"{int(row['iterations'])} itérations" if row["iterations"] else "calcul direct", False),
    ])
    st.write("")
    note(interpretation(spec, res, inst.n), "key")
    st.write("")
    t1, tp, t2, t3, t4 = st.tabs(["Plan de l’entrepôt", "Liste de picking", "Liste des tournées",
                                  "Progression du calcul", "En temps de marche"])
    ev = Evaluator(inst, scn["routing"])
    with t1:
        nb = len(res["batches"])
        if nb == 0:
            st.caption("Pas de tournée à afficher.")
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
                    bi = st.number_input(f"Tournée affichée (1 à {nb})", 1, nb, 1, key=f"{prefix}_batch") \
                        if nb > 1 else 1
                batch = res["batches"][bi - 1]
                items = sum(inst.sizes[j] for j in batch)
                length = ev.length(frozenset(batch))
                with d2:
                    st.markdown(f"**Tournée {bi}** : {len(batch)} commandes "
                                f"({', '.join(on(j) for j in batch)})  \n"
                                f"Longueur : **{fmt_ul(length)}**, environ {fmt_walk(length)} de marche")
                    st.progress(min(items / inst.C, 1.0), text=f"Chariot rempli : {items} / {inst.C} articles")
                with d3:
                    nums = st.toggle("Numéros d’arrêt", value=True, key=f"{prefix}_nums",
                                     help="Affiche sur le plan l’ordre dans lequel les emplacements sont visités.")
                if not wide:
                    st.caption("Survolez un point pour voir la commande et l’emplacement. Trait plein : aller ; "
                               "pointillés : retour vers le dépôt ; points gris : articles des autres tournées. "
                               "L’ordre détaillé est dans l’onglet « Liste de picking ».")
            with c1:
                st.altair_chart(warehouse_chart(inst, batch, scn["routing"], numbers=nums,
                                                max_width=640 if wide else 450), width="content")
                if wide:
                    st.caption("Survolez un point pour voir la commande et l’emplacement. Trait plein : aller ; "
                               "pointillés : retour vers le dépôt. L’ordre détaillé est dans « Liste de picking ».")
    with tp:
        _picking_tab(prefix, scn, spec, res)
    with t2:
        bdf = pd.DataFrame([{"Tournée": i, "Commandes": ", ".join(on(j) for j in b),
                             "Articles": sum(inst.sizes[j] for j in b),
                             "Remplissage": sum(inst.sizes[j] for j in b) / inst.C,
                             dcol("Longueur"): round(to_disp(ev.length(frozenset(b))), 1),
                             "Marche (min)": round(walk_minutes(ev.length(frozenset(b))), 1)}
                            for i, b in enumerate(res["batches"], 1)])
        st.dataframe(bdf, hide_index=True, width="stretch",
                     column_config={"Remplissage": st.column_config.ProgressColumn(
                         "Remplissage du chariot", format="percent", min_value=0, max_value=1),
                         dcol("Longueur"): st.column_config.NumberColumn(format="localized"),
                         "Marche (min)": st.column_config.NumberColumn(format="localized")})
        c1, c2, _ = st.columns([1, 1, 2])
        c1.download_button("Télécharger les tournées (CSV)", bdf.to_csv(index=False).encode(), "tournees.csv",
                           "text/csv", key=f"{prefix}_dlb", icon=":material/download:", width="stretch")
        c2.download_button("Télécharger l’instance (JSON)", instance_json(inst), f"{inst.name}.json",
                           "application/json", key=f"{prefix}_dli", icon=":material/download:", width="stretch")
    with t3:
        ch = convergence_chart([dict(label=method_label(spec), key=method_key(spec), res=res)])
        if ch is None:
            st.caption("Cette méthode construit sa solution en une fois : il n’y a pas de progression à "
                       "montrer. Essayez la recherche tabou ou la matheuristique.")
        else:
            st.altair_chart(ch, width="stretch")
            st.caption("Meilleure distance trouvée au fil du calcul. Une courbe qui descend vite puis s’aplatit "
                       "signifie que l’essentiel du gain est obtenu rapidement.")
    with t4:
        u = units()
        avoided = res["alone"] - row["total"]
        kpi_row([("Distance parcourue", fmt_ul(row["total"]), f"pour {inst.n} commandes", False),
                 ("Temps de marche", fmt_walk(row["total"]), "hors temps de prélèvement", False),
                 ("Marche évitée grâce au regroupement", fmt_walk(avoided), fmt_ul(avoided) + " de moins", True)])
        st.caption(f"Calcul avec un emplacement de {fr(u['mpu'], 1)} m et une vitesse de {fr(u['kmh'], 1)} km/h : "
                   "modifiez ces hypothèses avec le bouton « Unités » en haut de la page. Sur une journée de "
                   "plusieurs vagues de commandes, l’effet s’additionne.")
