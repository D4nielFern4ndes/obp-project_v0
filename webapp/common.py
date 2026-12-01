"""Shared pieces of the web application: catalogue of methods and scenarios,
cached runs, formatting and small UI components.

The algorithms themselves live in ``src/obp``; nothing here re-implements them.
"""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from obp.geometry import Evaluator, Warehouse
from obp.instance import Instance, generate_instance, load_instance, save_instance
from obp.methods import DEFAULTS, run_method

ROOT = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/D4nielFern4ndes/obp-project"
EXACT_MAX_N = 30          # the exact model enumerates every feasible tour
EXACT_MAX_C = 60
MIN_N, MAX_N = 5, 200     # custom scenario limits
MIN_C, MAX_C = 25, 120    # an order holds up to 25 items
AISLES_DEFAULT, SLOTS_DEFAULT = 10, 45            # default warehouse: 10 aisles, 45 locations per side
MIN_AISLES, MAX_AISLES = 2, 20
MIN_SLOTS, MAX_SLOTS = 10, 60
PALETTE = {"teal": "#1F5FBF", "navy": "#14213D", "orange": "#EDA100", "grey": "#AEB9C4",
           "green": "#1baf7a", "light": "#E6EBF0"}

# --------------------------------------------------------------- methods
# key -> description used everywhere in the interface (plain French)
METHODS: Dict[str, Dict[str, Any]] = {
    "fcfs": dict(name="Premier arrivé, premier servi (FCFS)", short="FCFS", family="Règle simple",
                 speed="instantané",
                 idea="Les commandes sont regroupées dans l’ordre où elles arrivent, tant que le chariot n’est pas plein.",
                 analogy="Comme remplir des cartons dans l’ordre de la pile, sans regarder où sont les articles.",
                 role="Utile comme point de comparaison : montre ce que coûte un regroupement sans réflexion."),
    "cw": dict(name="Économies de Clarke & Wright (C&W(ii))", short="C&W(ii)", family="Heuristique constructive",
               speed="instantané",
               idea="On regroupe d’abord les paires de commandes qui font économiser le plus de marche, puis on recalcule les économies après chaque regroupement.",
               analogy="On met ensemble les clients qui habitent dans la même rue.",
               role="Quand il faut un résultat immédiat : déjà nettement meilleur qu’un regroupement dans l’ordre d’arrivée."),
    "ls": dict(name="Recherche locale (LS)", short="Recherche locale", family="Amélioration",
               speed="< 1 s",
               idea="Part de C&W(ii) et teste tous les échanges ou déplacements d’une commande entre deux tournées ; garde le meilleur tant qu’il améliore.",
               analogy="On retouche un planning case par case jusqu’à ce qu’aucune retouche n’aide plus.",
               role="Pour améliorer C&W(ii) en une fraction de seconde ; s’arrête vite au premier « optimum local »."),
    "ils1": dict(name="Recherche locale itérée (ILS-1)", short="ILS-1", family="Métaheuristique",
                 speed="10–20 s",
                 idea="Alterne recherche locale et petites perturbations aléatoires pour sortir des optimums locaux (départ FCFS).",
                 analogy="Quand on est bloqué, on secoue un peu la solution et on recommence.",
                 role="Quand on dispose de quelques secondes et que l’on part de zéro."),
    "ils2": dict(name="Recherche locale itérée (ILS-2)", short="ILS-2", family="Métaheuristique",
                 speed="5–15 s",
                 idea="Même principe qu’ILS-1, mais en partant de C&W(ii).",
                 analogy="On secoue une solution déjà bonne.",
                 role="Quand on dispose de quelques secondes et que l’on veut améliorer une solution déjà bonne."),
    "ts": dict(name="Recherche tabou (TS)", short="Tabou", family="Métaheuristique",
               speed="2–10 s", recommended=True,
               idea="À chaque étape, on prend la meilleure modification possible, même si elle dégrade un peu, et on interdit pendant un temps de revenir en arrière (liste tabou).",
               analogy="Un randonneur qui s’interdit de repasser par les chemins qu’il vient d’emprunter pour ne pas tourner en rond.",
               role="Le meilleur point de départ : très bon compromis entre qualité et temps de calcul."),
    "abhc": dict(name="ABHC (Attribute-Based Hill Climber)", short="ABHC", family="Métaheuristique",
                 speed="5–20 s",
                 idea="N’accepte une nouvelle solution que si elle est la meilleure jamais vue pour au moins une de ses caractéristiques (par ex. deux commandes dans la même tournée).",
                 analogy="Garder un record par catégorie et n’avancer que si l’on bat un record.",
                 role="Une alternative au tabou, presque sans réglages."),
    "math_ts": dict(name="Matheuristique (tabou + solveur)", short="Matheuristique", family="Matheuristique",
                    speed="10–40 s",
                    idea="La recherche tabou mémorise les bonnes tournées rencontrées ; un solveur d’optimisation choisit ensuite la meilleure combinaison de ces tournées.",
                    analogy="Garder les meilleures pièces de plusieurs puzzles et laisser un ordinateur assembler le meilleur.",
                    role="Quand chaque mètre compte et que l’on peut attendre un peu : jamais moins bonne que le tabou seul."),
    "exact": dict(name="Modèle exact (petites instances)", short="Exact", family="Optimisation exacte",
                  speed="variable", exact=True,
                  idea="Énumère toutes les tournées possibles et laisse un solveur choisir la combinaison optimale.",
                  analogy="Essayer toutes les combinaisons : parfait, mais impossible dès que le problème grandit.",
                  role=f"Pour connaître la meilleure solution possible sur un petit cas (jusqu’à {EXACT_MAX_N} commandes et un chariot de {EXACT_MAX_C} articles)."),
}
PICK = {"fcfs": "Premier arrivé, premier servi", "cw": "Économies C&W(ii)", "ls": "Recherche locale", "ils1": "Recherche locale itérée 1", "ils2": "Recherche locale itérée 2", "ts": "Recherche tabou (conseillée)", "abhc": "ABHC", "math_ts": "Matheuristique (tabou + solveur)", "exact": "Modèle exact (petites journées)"}
SPEC_DEFAULT = {"math_ts": "math_ts:sources=imp+inc"}      # recommended setting


def method_key(spec: str) -> str:
    return spec.split(":")[0]


def method_label(spec: str) -> str:
    """Readable name of a spec, e.g. 'Matheuristique' or 'Tabou (stop_factor=150)'."""
    key = method_key(spec)
    base = METHODS.get(key, {}).get("short", key)
    rest = spec.partition(":")[2]
    if spec == SPEC_DEFAULT.get(key) or not rest:
        return base
    return f"{base} ({rest})"


def build_spec(name: str, values: Dict[str, Any], time_limit: float = 0) -> str:
    """Spec with only the parameters that differ from DEFAULTS (same labels as the result files)."""
    d = DEFAULTS[name]
    over: Dict[str, str] = {}
    for key, val in values.items():
        if key == "sources":
            if tuple(val) != tuple(d["sources"]):
                over[key] = "+".join(val)
        elif isinstance(d[key], bool):
            if bool(val) != d[key]:
                over[key] = "true" if val else "false"
        elif isinstance(d[key], (int, float)) or d[key] is None:
            v = float(val)
            v = int(v) if v.is_integer() else v
            if d[key] is None or v != d[key]:
                over[key] = str(v)
        elif str(val) != str(d[key]):
            over[key] = str(val)
    if time_limit and "time_limit" in d and name != "exact":
        over["time_limit"] = str(int(time_limit))
    return name if not over else name + ":" + ",".join(f"{k}={v}" for k, v in over.items())


# ------------------------------------------------------------- scenarios
PRESETS: Dict[str, Dict[str, Any]] = {
    "Petite journée": dict(demand="UDD", n=30, C=45, k=3,
                           text="Demande uniforme. Idéal pour découvrir l’outil : résultats en quelques secondes."),
    "Journée type": dict(demand="UDD", n=60, C=45, k=0,
                         text="Demande uniforme : une journée ordinaire."),
    "Grand chariot": dict(demand="UDD", n=60, C=75, k=0,
                          text="Un chariot plus grand : moins de tournées, chacune plus longue."),
    "Produits populaires": dict(demand="CBD", n=60, C=45, k=0,
                                text="Demande par classes : 10 % des produits font la moitié de la demande et sont rangés près du dépôt."),
    "Pic d’activité": dict(demand="UDD", n=100, C=45, k=0,
                           text="Un gros volume : les méthodes avancées prennent plus de temps."),
}


def preset_label(name: str) -> str:
    """'Petite journée — 30 commandes, chariot de 45' for the scenario lists."""
    p = PRESETS.get(name)
    return f"{name} — {p['n']} commandes, chariot de {p['C']}" if p else name


ROUTINGS = {"s_shape": "En S (S-shape)", "largest_gap": "Plus grand écart (largest gap)"}
DEMANDS = {"UDD": "Uniforme (tous les produits aussi demandés)",
           "CBD": "Par classes (quelques produits très demandés)"}


def wh_of(scn: Dict[str, Any]) -> Tuple[int, int]:
    """(aisles, locations per side) of a generated scenario."""
    return int(scn.get("aisles", AISLES_DEFAULT)), int(scn.get("slots", SLOTS_DEFAULT))


def scenario_key(scn: Dict[str, Any]) -> str:
    if scn.get("json"):
        return "json:" + hashlib.md5(scn["json"].encode()).hexdigest()[:10]
    a, sl = wh_of(scn)
    extra = "" if (a, sl) == (AISLES_DEFAULT, SLOTS_DEFAULT) else f"|{a}x{sl}"
    return f"{scn['demand']}|{scn['n']}|{scn['C']}|{scn['k']}{extra}"


def demand_label(code: str) -> str:
    return {"UDD": "uniforme", "CBD": "par classes", "IMPORT": "vos commandes"}.get(code, code)


def order_namer(scn: Dict[str, Any]):
    """j -> name of order j: the identifier of an imported file, else its number."""
    names = None
    if scn.get("json"):
        try:
            names = json.loads(scn["json"]).get("order_ids")
        except Exception:
            names = None
    return (lambda j: str(names[j])) if names else (lambda j: str(j + 1))


def scenario_title(scn: Dict[str, Any]) -> str:
    if scn.get("json"):
        src = scn.get("fname") or "fichier importé"
        base = f"Vos commandes ({src}) : {scn.get('n', '?')} commandes, chariot de {scn.get('C', '?')} articles"
    else:
        base = (f"{scn['n']} commandes, chariot de {scn['C']} articles, demande "
                f"{'uniforme' if scn['demand'] == 'UDD' else 'par classes'}")
        a, sl = wh_of(scn)
        if (a, sl) != (AISLES_DEFAULT, SLOTS_DEFAULT):
            base += f", entrepôt de {a} allées × {2 * sl} emplacements"
    return f"{base}, parcours {'en S' if scn['routing'] == 's_shape' else 'au plus grand écart'}"


@st.cache_data(show_spinner=False, max_entries=64)
def _instance_from(demand: str, n: int, C: int, k: int, js: Optional[str],
                   aisles: int = AISLES_DEFAULT, slots: int = SLOTS_DEFAULT) -> Instance:
    if js:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write(js)
        return load_instance(f.name)
    if (aisles, slots) == (AISLES_DEFAULT, SLOTS_DEFAULT):
        return generate_instance(demand, n, C, k)
    return generate_instance(demand, n, C, k, wh=Warehouse(n_aisles=aisles, slots_per_side=slots))


def get_instance(scn: Dict[str, Any]) -> Instance:
    return _instance_from(scn.get("demand", "UDD"), int(scn.get("n", 0)), int(scn.get("C", 0)),
                          int(scn.get("k", 0)), scn.get("json"), *wh_of(scn))


def instance_json(inst: Instance) -> bytes:
    tmp = Path(tempfile.gettempdir()) / f"obp_{inst.name}.json"
    save_instance(inst, tmp)
    return tmp.read_bytes()


@st.cache_data(show_spinner=False, max_entries=256)
def _run_cached(demand: str, n: int, C: int, k: int, js: Optional[str], routing: str,
                spec: str, seed: int, aisles: int = AISLES_DEFAULT, slots: int = SLOTS_DEFAULT) -> Dict[str, Any]:
    inst = _instance_from(demand, n, C, k, js, aisles, slots)
    row, sol = run_method(inst, routing, spec, seed=seed, return_solution=True)
    ev = Evaluator(inst, routing)
    alone = sum(ev.length(frozenset([j])) for j in range(inst.n))   # one tour per order, no batching
    return dict(row=row, extra=json.loads(row["extra"]) if row.get("extra") else {},
                trace=json.loads(row["trace"]),
                batches=[sorted(b) for b in sol.nonempty()] if sol is not None else [],
                alone=alone, saving=100.0 * (alone - row["total"]) / alone)


def res_key(scn: Dict[str, Any], spec: str, seed: int) -> str:
    return f"{scenario_key(scn)}|{scn['routing']}|{spec}|{int(seed)}"


def run(scn: Dict[str, Any], spec: str, seed: int = 0) -> Dict[str, Any]:
    """Run one method on one scenario (cached: the same run is instantaneous the second time).

    Results restored from a saved history file are used as they are, without recomputing."""
    stored = st.session_state.get("res_store", {}).get(res_key(scn, spec, seed))
    if stored is not None:
        return stored
    return _run_cached(scn.get("demand", "UDD"), int(scn.get("n", 0)), int(scn.get("C", 0)),
                       int(scn.get("k", 0)), scn.get("json"), scn["routing"], spec, int(seed), *wh_of(scn))


# ------------------------------------------------------------ formatting
def fr(x: float, d: int = 1) -> str:
    """French number format: 12 345,6."""
    s = f"{x:,.{d}f}"
    return s.replace(",", " ").replace(".", ",")


# ------------------------------------------------------------------ units
# Every distance is computed in UL (1 UL = the width of one storage location) and converted
# only for display, with the visitor's settings (popover « Unités » in each page header).
UNIT_DEFAULT = {"mode": "m", "mpu": 1.0, "kmh": 3.6}


def units() -> Dict[str, Any]:
    return st.session_state.setdefault("units", dict(UNIT_DEFAULT))


def dunit() -> str:
    return "m" if units()["mode"] == "m" else "UL"


def dcol(base: str) -> str:
    """Column name with the display unit, e.g. 'Distance totale (m)'."""
    return f"{base} ({dunit()})"


def to_disp(x_ul: float) -> float:
    return x_ul * units()["mpu"] if units()["mode"] == "m" else x_ul


def fmt_d(v: float) -> str:
    """Format a distance already in the display unit: '5,20 km', '459 m' or '5 198 UL'."""
    if dunit() == "UL":
        return f"{fr(v, 0)} UL"
    return f"{fr(v / 1000, 2)} km" if abs(v) >= 1000 else f"{fr(v, 0)} m"


def fmt_ul(x_ul: float) -> str:
    return fmt_d(to_disp(x_ul))


def walk_minutes(x_ul: float) -> float:
    u = units()
    return x_ul * u["mpu"] / (u["kmh"] * 1000 / 60)


def fmt_walk(x_ul: float) -> str:
    """Walking time of a distance in UL: '37 min' or '1 h 27 min'."""
    m = int(round(walk_minutes(x_ul)))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def warehouse_text(inst: Instance) -> str:
    """One-line description of the warehouse of an instance."""
    wh = inst.wh
    per = 2 * wh.slots_per_side
    return (f"**{wh.n_aisles} allées** de **{per} emplacements** ({wh.slots_per_side} de chaque côté), soit "
            f"**{wh.n_aisles * per} emplacements** ; allées de {fmt_ul(wh.aisle_length)}, "
            f"{fmt_ul(wh.aisle_spacing)} entre deux allées.")


def _units_changed(field: str) -> None:
    units()[field] = st.session_state[f"u_{field}_w"]


def units_control() -> None:
    """Popover to choose how distances are shown (used in every page header)."""
    u = units()       # the current values are passed to each widget (a value preset in session state is
    #                   not shown by number inputs inside a popover)
    with st.popover("Unités", icon=":material/straighten:", width="stretch"):
        st.radio("Afficher les distances en", ["m", "UL"], index=["m", "UL"].index(u["mode"]), key="u_mode_w",
                 on_change=_units_changed, args=("mode",), horizontal=True,
                 format_func=lambda m: {"m": "mètres et kilomètres", "UL": "unités de longueur (UL)"}[m])
        st.number_input("Largeur d’un emplacement (m)", 0.3, 5.0, value=float(u["mpu"]), step=0.1, key="u_mpu_w",
                        on_change=_units_changed, args=("mpu",),
                        help="1 UL = la largeur d’un emplacement de stockage. Sert à convertir les distances en mètres.")
        st.number_input("Vitesse de marche (km/h)", 1.0, 8.0, value=float(u["kmh"]), step=0.1, key="u_kmh_w",
                        on_change=_units_changed, args=("kmh",),
                        help="Sert à estimer le temps de marche ; 3,6 km/h = 1 m par seconde, avec un chariot.")
        st.caption("Ces réglages changent seulement l’affichage : les tournées calculées restent les mêmes.")


def join_fr(names: List[str]) -> str:
    """'A', 'A et B', 'A, B et C'."""
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " et " + names[-1]


def best_methods(df: pd.DataFrame, value: Optional[str] = None, label: str = "Méthode") -> List[str]:
    """Every method that reaches the shortest distance (ties included), fastest first when a time is known."""
    value = value or next(c for c in df.columns if c.startswith("Distance totale"))
    top = df[df[value] <= df[value].min() + 1e-6]
    if "Temps (s)" in top.columns:
        top = top.sort_values("Temps (s)", kind="stable")
    return list(dict.fromkeys(top[label]))


def pct(x: float, d: int = 1) -> str:
    return fr(x, d) + " %"


def secs(t: float) -> str:
    return "< 0,1 s" if t < 0.1 else (fr(t, 1) + " s")


# ------------------------------------------------------------ UI pieces
# One fixed colour per method (validated for colour-blind readers); charts always
# carry a legend or labels and a table, so colour is never the only cue.
METHOD_COLORS = {"fcfs": "#e34948", "cw": "#1baf7a", "ts": "#2a78d6", "abhc": "#4a3aa7",
                 "math_ts": "#eda100"}
INK, MUTED, RACK, ROUTE, TAPE = "#14213D", "#5A6878", "#C9D1D9", "#1F5FBF", "#F2B705"

CSS = """
<style>
:root {--ink:#14213D; --muted:#5A6878; --line:#D3DAE1; --paper:#FFFFFF; --floor:#F3F5F7;
       --route:#1F5FBF; --tape:#F2B705; --tape-soft:#FFF4CC; --warn:#B3261E;}
.block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1240px;}
h1, h2, h3, h4 {color: var(--ink); letter-spacing: -0.01em; font-variation-settings: "wdth" 82;}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {line-height: 1.6;}

/* page header: title, one-sentence purpose, floor-marking rule */
.ph {margin: 0.2rem 0 0 0;}
.ph-rule {border-bottom: 1px solid var(--line); margin: .2rem 0 1.4rem 0;}
.ph h1 {margin: 0; padding: 0; font-size: 2.6rem; line-height: 1.05;}
.ph p {margin: .5rem 0 0 0; color: var(--muted); font-size: 1.05rem; max-width: 72ch;}
.ph .mark {display:block; width: 56px; height: 6px; background: var(--tape); margin-bottom: .8rem;}

/* statistics strip: one surface split by hairlines, the key figure marked with tape */
.stats {display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); background: var(--paper);
        border: 1px solid var(--line); border-radius: 10px; overflow: hidden;}
.stat {padding: .9rem 1.1rem 1rem 1.1rem; border-left: 1px solid var(--line);}
.stat:first-child {border-left: none;}
.stat .lab {color: var(--muted); font-size: .86rem;}
.stat .val {font-family: Archivo, sans-serif; font-variation-settings: "wdth" 85; font-weight: 700;
            font-size: 1.75rem; color: var(--ink); line-height: 1.2; margin-top: .15rem;}
.stat .sub {color: var(--muted); font-size: .82rem; margin-top: .1rem; line-height: 1.45;}
.stat .val, .stat .lab {overflow-wrap: normal; word-break: normal; hyphens: manual;}
.stat .val.txt {font-size: 1.3rem; line-height: 1.25; margin-top: .3rem;}
.stat.key {box-shadow: inset 0 -5px 0 var(--tape); background: #FFFCF0;}
@media (max-width: 700px) {.stats {grid-template-columns: 1fr 1fr;}
  .stat:nth-child(odd) {border-left: none;} .stat:nth-child(n+3) {border-top: 1px solid var(--line);}}

/* explanation boxes */
.note {background: var(--paper); border: 1px solid var(--line); border-left: 4px solid var(--route);
       padding: .8rem 1rem; border-radius: 8px; color: var(--ink); font-size: .97rem; line-height: 1.6;}
.note.key {border-left-color: var(--tape); background: #FFFCF0;}
.note.warn {border-left-color: var(--warn);}

/* small tags */
.badge {display: inline-block; border-radius: 4px; padding: 1px 8px; font-size: .78rem; font-weight: 600;
        background: #E6EBF0; color: var(--ink); margin: 0 6px 4px 0;}
.badge.ours {background: var(--tape); color: var(--ink);}
.badge.rec {background: var(--route); color: #FFFFFF;}

/* empty states invite the next action */
.empty {border: 2px dashed var(--line); border-radius: 12px; padding: 2.2rem 1.6rem; text-align: center;
        color: var(--muted); background: rgba(255,255,255,.55);}
.empty .t {display: block; color: var(--ink); font-size: 1.1rem; font-weight: 600; margin-bottom: .35rem;}
.empty b {color: var(--ink);}

/* method swatch in legends and tables */
.sw {display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px;}

.footer {margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--line); color: var(--muted);
         font-size: .85rem;}
[data-testid="stExpander"] details {background: var(--paper);}
div[data-testid="stTabs"] button p {font-size: .95rem;}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def _md(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def page_header(title: str, lede: str = "", with_units: bool = True) -> None:
    """Title of a page, one sentence on what it is for, and the display-units setting."""
    c1, c2 = st.columns([5, 1], vertical_alignment="top")
    c1.markdown(f'<div class="ph"><span class="mark"></span><h1>{title}</h1>'
                f'{f"<p>{_md(lede)}</p>" if lede else ""}</div>', unsafe_allow_html=True)
    if with_units:
        with c2:
            st.write("")
            units_control()
    st.markdown('<div class="ph-rule"></div>', unsafe_allow_html=True)


def kpi_row(items: List[Tuple[str, str, str, bool]]) -> None:
    """Row of figures (label, value, comment, is_key) on one surface."""
    def cls(val: str) -> str:            # method names get a smaller size than figures
        return "val txt" if not re.search(r"\d", val) or len(val) > 12 else "val"
    cells = "".join(f'<div class="stat{" key" if acc else ""}"><div class="lab">{lab}</div>'
                    f'<div class="{cls(val)}">{val}</div><div class="sub">{sub}</div></div>'
                    for lab, val, sub, acc in items)
    st.markdown(f'<div class="stats" style="--n:{len(items)}">{cells}</div>', unsafe_allow_html=True)


def note(text: str, kind: str = "") -> None:
    """Explanation box; **bold** markdown is kept. kind: '' (info), 'key', 'warn'."""
    st.markdown(f'<div class="note {kind}">{_md(text)}</div>', unsafe_allow_html=True)


LOADER_CSS = """
<style>
.loader {display: flex; gap: 1.1rem; align-items: center; background: var(--paper); border: 1px solid var(--line);
         border-left: 4px solid var(--tape); border-radius: 10px; padding: 1.1rem 1.3rem; margin: .4rem 0 1rem 0;}
.loader .ring {width: 34px; height: 34px; flex: 0 0 34px; border-radius: 50%; border: 4px solid #E6EBF0;
               border-top-color: var(--route); animation: obp-spin .9s linear infinite;}
.loader b {display: block; color: var(--ink); font-size: 1.05rem;}
.loader span {color: var(--muted); font-size: .92rem;}
@keyframes obp-spin {to {transform: rotate(360deg);}}
@media (prefers-reduced-motion: reduce) {.loader .ring {animation-duration: 3s;}}
</style>
"""


def loader(title: str, text: str = "") -> Any:
    """Show an animated 'calculation in progress' card; returns the placeholder to clear afterwards."""
    ph = st.empty()
    ph.markdown(LOADER_CSS + f'<div class="loader" role="status"><div class="ring"></div><div><b>{title}</b>'
                f'<span>{_md(text)}</span></div></div>', unsafe_allow_html=True)
    return ph


def empty_state(title: str, text: str) -> None:
    st.markdown(f'<div class="empty"><span class="t">{title}</span>{_md(text)}</div>', unsafe_allow_html=True)


def footer() -> None:
    st.markdown('<div class="footer">Projet CL02 – Université de Technologie de Troyes (automne 2026)<br>'
                'Daniel Oliveira Fernandes · Tasnim Leseur · Antonio Pereira Queiroz</div>',
                unsafe_allow_html=True)


HISTORY_FORMAT = "obp-regroupement-historique"


def history_file() -> bytes:
    """Everything needed to restore the visitor's session: calculations with their results, saved scenarios
    and display settings."""
    hist = st.session_state.get("history", [])
    data = {"format": HISTORY_FORMAT, "version": 1, "units": dict(units()),
            "history": [dict(n=h["n"], origin=h["origin"], scn=h["scn"], spec=h["spec"], seed=h["seed"],
                             res=run(h["scn"], h["spec"], h["seed"])) for h in hist],
            "saved": [dict(name=x["name"], scn=x["scn"], spec=x["spec"], seed=x.get("seed", 0))
                      for x in st.session_state.get("saved", [])]}
    return json.dumps(data, default=float, ensure_ascii=False).encode("utf-8")


def restore_history(raw: bytes) -> Tuple[int, int]:
    """Merge a saved history file into the session; returns (calculations added, scenarios added)."""
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ValueError("ce n’est pas un fichier d’historique lisible") from exc
    if not isinstance(data, dict) or data.get("format") != HISTORY_FORMAT:
        raise ValueError("ce fichier n’a pas été créé par « Sauvegarder mon historique »")
    store = st.session_state.setdefault("res_store", {})
    hist = st.session_state.setdefault("history", [])
    known = {h["key"] for h in hist}
    added = 0
    for h in data.get("history", []):
        scn, spec, seed = h["scn"], h["spec"], int(h.get("seed", 0))
        store[res_key(scn, spec, seed)] = h["res"]
        key = (scenario_key(scn), spec, seed)
        if key in known:
            continue
        st.session_state["history_n"] = st.session_state.get("history_n", 0) + 1
        hist.append(dict(key=key, n=st.session_state["history_n"], scn=scn, spec=spec, seed=seed,
                         origin=h.get("origin", "Historique importé")))
        known.add(key)
        added += 1
    saved = st.session_state.setdefault("saved", [])
    names = {x["name"] for x in saved}
    s_added = 0
    for x in data.get("saved", []):
        if x["name"] not in names:
            saved.append(dict(name=x["name"], scn=x["scn"], spec=x["spec"], seed=int(x.get("seed", 0))))
            s_added += 1
    if isinstance(data.get("units"), dict):
        units().update({k: v for k, v in data["units"].items() if k in UNIT_DEFAULT})
    return added, s_added


def log_run(scn: Dict[str, Any], spec: str, seed: int, origin: str) -> None:
    """Add a finished calculation to the visitor's history (page « Mes résultats »)."""
    hist = st.session_state.setdefault("history", [])
    key = (scenario_key(scn), spec, seed)
    hist[:] = [h for h in hist if h["key"] != key]
    st.session_state["history_n"] = st.session_state.get("history_n", 0) + 1
    hist.append(dict(key=key, n=st.session_state["history_n"], scn=scn, spec=spec, seed=seed, origin=origin))


def badges(key: str) -> str:
    m = METHODS[key]
    out = f'<span class="badge">{m["family"]}</span><span class="badge">Temps : {m["speed"]}</span>'
    if m.get("recommended"):
        out += '<span class="badge rec">Recommandé pour commencer</span>'
    return out


NUM = st.column_config.NumberColumn


def num_cols(df: pd.DataFrame) -> Dict[str, Any]:
    """Column formats for result tables (decimal comma follows the reader's locale)."""
    return {c: NUM(c, format="localized") for c in df.columns
            if any(u in c for u in ("(%)", "(UL)", "(m)", "Temps", "Écart"))}


def runs_frame(runs: List[Tuple[str, Dict[str, Any]]]) -> pd.DataFrame:
    """Ranking of (label, result) pairs on the same day: shortest total distance first."""
    rows = []
    for label, r in runs:
        row = r["row"]
        rows.append({"Méthode": label,
                     dcol("Distance totale"): round(to_disp(row["total"]), 1),
                     "Tournées": row["n_batches"],
                     "Temps (s)": round(row["time"], 2),
                     "Gain du regroupement (%)": round(r["saving"], 2),
                     "Itérations": str(int(row["iterations"])) if row["iterations"] else "–",
                     "Solution vérifiée": "✅" if row.get("verified") else "—"})
    DT = dcol("Distance totale")
    df = pd.DataFrame(rows).sort_values([DT, "Temps (s)"], kind="stable").reset_index(drop=True)
    best = df[DT].min()
    df.insert(0, "Rang", df[DT].rank(method="min").astype(int))
    df.insert(3, "Écart au meilleur (%)", (100 * (df[DT] - best) / best).round(2))
    return df
