"""Interactive charts of the web interface (Altair) and the floor-plan drawing of the home page.

The route geometry comes from ``obp.routes.route_segments``, the same function that
the tests compare with the algorithms' evaluator.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import altair as alt
import pandas as pd

from obp.instance import Instance
from obp.routes import route_segments

from .common import INK, METHOD_COLORS, MUTED, RACK, ROUTE, dunit, is_en, t, tcol, to_disp
from .picking import pick_sequence

# colours of the orders inside one tour (reference categorical palette, fixed order)
ORDER_COLORS = ["#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#4a3aa7", "#e34948", "#008300", "#2a78d6"]
NEUTRAL = "#8A96A3"
FONT = "IBM Plex Sans, sans-serif"


COMMA = "replace(datum.label, '.', ',')"         # French decimal comma on numeric axes


def dec() -> Dict[str, str]:
    """Axis options for the decimal separator of the interface language."""
    return {} if is_en() else {"labelExpr": COMMA}


def tips(cols) -> List[alt.Tooltip]:
    """Tooltips showing the columns under their translated names."""
    return [alt.Tooltip(c, title=tcol(c)) for c in cols]


def _theme(ch: alt.Chart) -> alt.Chart:
    return (ch.configure(font=FONT)
            .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#E6EBF0", domainColor=RACK,
                            tickColor=RACK, labelFontSize=12, titleFontSize=12, titleFontWeight="normal")
            .configure_legend(labelColor=INK, titleColor=MUTED, labelFontSize=12, titleFontSize=12,
                              titleFontWeight="normal", orient="top", symbolType="square")
            .configure_title(color=INK, fontSize=14, anchor="start", fontWeight=600, offset=12)
            .configure_view(stroke=None))


def method_color(key: str) -> str:
    return METHOD_COLORS.get(key, NEUTRAL)


# ------------------------------------------------------------- warehouse
def _xy(inst: Instance, loc: int):
    """Drawing position of a storage location (left or right rack of its aisle)."""
    wh = inst.wh
    a, yi = wh.locate(loc)
    side = (loc // wh.slots_per_side) % 2
    return a * wh.aisle_spacing + (-1.5 if side == 0 else 1.5), wh.position(yi), a + 1, yi + 1


def warehouse_chart(inst: Instance, batch: Optional[Sequence[int]], routing: str,
                    height: int = 470, numbers: bool = False, max_width: int = 560,
                    name=lambda j: str(j + 1)) -> alt.LayerChart:
    """Floor plan with racks, all picks (grey) and the route of one tour; hover a dot for details."""
    wh = inst.wh
    h, dx = wh.aisle_length, wh.aisle_spacing
    top, bottom = wh.position(wh.slots_per_side - 1) + .5, wh.position(0) - .5
    xmax = (wh.n_aisles - 1) * dx
    xs = alt.Scale(domain=[-3.5, xmax + 3.5], nice=False, zero=False)
    ys = alt.Scale(domain=[-4, h + 3], nice=False, zero=False)
    X = lambda f: alt.X(f, scale=xs, axis=None)          # noqa: E731
    Y = lambda f: alt.Y(f, scale=ys, axis=None)          # noqa: E731

    racks = pd.DataFrame([dict(x=a * dx + o, x2=a * dx + o + 1.6, y=bottom, y2=top)
                          for a in range(wh.n_aisles) for o in (-2.3, 0.7)])
    layers: List[alt.Chart] = [
        alt.Chart(racks).mark_rect(fill="#EEF1F4", stroke=RACK, strokeWidth=.6).encode(
            x=X("x:Q"), x2="x2", y=Y("y:Q"), y2="y2"),
        alt.Chart(pd.DataFrame({"x": [a * dx for a in range(wh.n_aisles)], "y": [h + 1.8] * wh.n_aisles,
                                "t": [t(f"Allée {a + 1}", f"Aisle {a + 1}") if a == 0 else str(a + 1)
                                      for a in range(wh.n_aisles)]}))
        .mark_text(fontSize=11, color=MUTED).encode(x=X("x:Q"), y=Y("y:Q"), text="t:N"),
    ]
    in_batch = set(batch or [])
    others = pd.DataFrame([dict(x=p[0], y=p[1]) for j, o in enumerate(inst.orders) if j not in in_batch
                           for p in (_xy(inst, loc) for loc in o)])
    if not others.empty:
        layers.append(alt.Chart(others).mark_circle(size=9, color="#B9C3CD", opacity=.8).encode(
            x=X("x:Q"), y=Y("y:Q")))
    if batch:
        seg, _ = route_segments(inst, batch, routing)
        rows = []
        for p, q, kind in seg:
            ox = oy = 0.0
            if kind == "back":
                ox, oy = (0.45, 0.0) if p[0] == q[0] else (0.0, -0.45)
            rows.append(dict(x=p[0] + ox, y=p[1] + oy, x2=q[0] + ox, y2=q[1] + oy,
                             Trajet="Aller" if kind == "go" else "Retour"))
        layers.append(alt.Chart(pd.DataFrame(rows)).mark_rule(strokeWidth=2.2, color=ROUTE).encode(
            x=X("x:Q"), y=Y("y:Q"), x2="x2:Q", y2="y2:Q",
            strokeDash=alt.StrokeDash("Trajet:N", scale=alt.Scale(domain=["Aller", "Retour"],
                                                                  range=[[1, 0], [5, 4]]), legend=None),
            opacity=alt.value(.85)))
        step = {s["loc"]: s["step"] for s in pick_sequence(inst, batch, routing)}
        word = t("Commande", "Order")
        picks = pd.DataFrame([dict(x=p[0], y=p[1], Commande=f"{word} {name(j)}", Allée=p[2], Emplacement=p[3],
                                   Arrêt=step[loc], side=(loc // wh.slots_per_side) % 2)
                              for j in batch for loc in inst.orders[j] for p in [_xy(inst, loc)]])
        names = [f"{word} {name(j)}" for j in batch]
        layers.append(alt.Chart(picks).mark_point(size=80, filled=True, stroke="white", strokeWidth=1,
                                                  opacity=1).encode(
            x=X("x:Q"), y=Y("y:Q"),
            color=alt.Color("Commande:N", scale=alt.Scale(domain=names, range=ORDER_COLORS[:len(names)]),
                            legend=alt.Legend(title=None, orient="bottom", columns=5, labelLimit=120)),
            shape=alt.value("circle"),
            tooltip=tips(["Arrêt", "Commande", "Allée", "Emplacement"])))
        if numbers:                                    # visiting order, written outside the racks
            lab = picks.drop_duplicates(["x", "y"])
            for side, dxp, align in ((0, -6, "right"), (1, 6, "left")):
                layers.append(alt.Chart(lab[lab["side"] == side]).mark_text(
                    dx=dxp, align=align, baseline="middle", fontSize=9, fontWeight=600, color=INK).encode(
                    x=X("x:Q"), y=Y("y:Q"), text="Arrêt:Q"))
    depot = pd.DataFrame({"x": [0.0], "y": [-wh.depot_offset - 1.2], "t": [t("Dépôt", "Depot")]})
    layers += [alt.Chart(depot).mark_square(size=140, color=INK).encode(x=X("x:Q"), y=Y("y:Q")),
               alt.Chart(depot).mark_text(dx=10, align="left", fontSize=12, color=INK, fontWeight=600)
               .encode(x=X("x:Q"), y=Y("y:Q"), text="t:N")]
    ratio = (xmax + 7) / (h + 7) * 1.05
    width = int(height * ratio)
    if width > max_width:                       # wide warehouse: keep it inside the column
        width, height = max_width, max(220, int(max_width / ratio))
    return _theme(alt.layer(*layers).properties(height=height, width=width))


# ------------------------------------------------------------ hero plan
def hero_svg(inst: Instance, batch: Sequence[int], routing: str = "s_shape") -> str:
    """The floor plan as a small SVG on the dark hero panel: racks, picks and one route in yellow."""
    wh = inst.wh
    h, dx = wh.aisle_length, wh.aisle_spacing
    k = 9.0                                     # pixels per length unit
    xmax = (wh.n_aisles - 1) * dx
    W, H = (xmax + 7) * k, (h + 9) * k
    X = lambda x: (x + 3.5) * k                 # noqa: E731
    Y = lambda y: (h + 3 - y) * k               # noqa: E731
    top, bottom = wh.position(wh.slots_per_side - 1) + .5, wh.position(0) - .5
    out = [f'<svg viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="{t('Plan de l’entrepôt avec une tournée', 'Warehouse plan with one tour')}">']
    for a in range(wh.n_aisles):
        for o in (-2.3, 0.7):
            out.append(f'<rect x="{X(a * dx + o):.1f}" y="{Y(top):.1f}" width="{1.6 * k:.1f}" '
                       f'height="{(top - bottom) * k:.1f}" fill="#1E2F52" stroke="#2F4470" stroke-width="1"/>')
    in_batch = set(batch)
    for j, o in enumerate(inst.orders):
        if j in in_batch:
            continue
        for loc in o:
            x, y, _, _ = _xy(inst, loc)
            out.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="1.6" fill="#4A6290"/>')
    seg, _ = route_segments(inst, batch, routing)
    for p, q, kind in seg:
        ox, oy = ((0.45, 0) if p[0] == q[0] else (0, -0.45)) if kind == "back" else (0, 0)
        dash = ' stroke-dasharray="6 5"' if kind == "back" else ""
        out.append(f'<line x1="{X(p[0] + ox):.1f}" y1="{Y(p[1] + oy):.1f}" x2="{X(q[0] + ox):.1f}" '
                   f'y2="{Y(q[1] + oy):.1f}" stroke="#F2B705" stroke-width="3" stroke-linecap="round"{dash}/>')
    for j in batch:
        for loc in inst.orders[j]:
            x, y, _, _ = _xy(inst, loc)
            out.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4" fill="#FFFFFF" stroke="#14213D" '
                       f'stroke-width="1.5"/>')
    out.append(f'<rect x="{X(0) - 7:.1f}" y="{Y(-wh.depot_offset - 1.2) - 7:.1f}" width="14" height="14" '
               f'fill="#F2B705"/>')
    out.append(f'<text x="{X(0) + 14:.1f}" y="{Y(-wh.depot_offset - 1.2) + 5:.1f}" fill="#C8D3DF" '
               f'font-size="14" font-family="IBM Plex Sans, sans-serif">{t("Dépôt", "Depot")}</text>')
    out.append("</svg>")
    return "".join(out)


# ------------------------------------------------------------ convergence
def convergence_chart(runs: List[Dict[str, Any]], ref_total: Optional[float] = None) -> Optional[alt.LayerChart]:
    """Best total distance found so far against time; runs = [{'label','key','res'}]."""
    rows = []
    for r in runs:
        tr = r["res"]["trace"]
        if len(tr) < 2:
            continue
        pts = [(max(tt, 1e-3), v) for tt, v in tr] + [(max(r["res"]["row"]["time"], 1e-3), tr[-1][1])]
        rows += [dict(Temps=tt, Distance=to_disp(v), Méthode=r["label"]) for tt, v in pts]
    if not rows:
        return None
    df = pd.DataFrame(rows)
    names = list(dict.fromkeys(df["Méthode"]))
    colors = [method_color(r["key"]) for r in runs if r["label"] in names]
    line = alt.Chart(df).mark_line(interpolate="step-after", strokeWidth=2.2).encode(
        x=alt.X("Temps:Q", scale=alt.Scale(type="log"),
                title=t("Temps de calcul (s, échelle log)", "Computing time (s, log scale)"), axis=alt.Axis(**dec())),
        y=alt.Y("Distance:Q", scale=alt.Scale(zero=False),
                title=t(f"Meilleure distance trouvée ({dunit()})", f"Best distance found ({dunit()})"),
                axis=alt.Axis(format="~d")),
        color=alt.Color("Méthode:N", scale=alt.Scale(domain=names, range=colors),
                        legend=alt.Legend(title=None) if len(names) > 1 else None),
        tooltip=[alt.Tooltip("Méthode:N", title=tcol("Méthode")),
                 alt.Tooltip("Temps:Q", format=".2f", title=tcol("Temps (s)")),
                 alt.Tooltip("Distance:Q", format=".1f", title=f"Distance ({dunit()})")])
    layers = [line]
    if ref_total is not None:
        ref = pd.DataFrame({"y": [ref_total], "x": [df["Temps"].max()], "t": [t("Référence", "Reference")]})
        layers += [alt.Chart(ref).mark_rule(color=MUTED, strokeDash=[4, 4]).encode(y="y:Q"),
                   alt.Chart(ref).mark_text(align="right", baseline="top", dy=5, color=MUTED, fontSize=12)
                   .encode(y="y:Q", x="x:Q", text="t:N")]
    return _theme(alt.layer(*layers).properties(height=330))


# ------------------------------------------------------------ bars
def method_bars(df: pd.DataFrame, value: str, keys: List[str], label: str = "Méthode",
                fmt: str = ".2f", unit: str = " %", title: str = "", zero_label: str = "") -> alt.LayerChart:
    """Horizontal bars, one per method, in the method's own colour, value written at the end."""
    d = df.copy()
    d["_k"] = keys
    d["_c"] = [method_color(k) for k in keys]
    d["_t"] = [zero_label if (zero_label and abs(v) < 1e-9)
               else (f"{v:{fmt}}{unit.strip() if unit.strip() == '%' else unit}" if is_en()
                     else f"{v:{fmt}}{unit}".replace(".", ",")) for v in d[value]]
    base = alt.Chart(d, title=title).encode(
        y=alt.Y(f"{label}:N", sort=None, title=None, axis=alt.Axis(labelLimit=220, labelFontSize=13,
                                                                   labelColor=INK, ticks=False, domain=False)),
        x=alt.X(f"{value}:Q", title=tcol(value), axis=alt.Axis(grid=True, **dec())),
        tooltip=tips(df.columns))
    bars = base.mark_bar(height={"band": .62}, cornerRadiusEnd=3).encode(color=alt.Color("_c:N", scale=None))
    pos = base.transform_filter(f"datum['{value}'] >= 0").mark_text(align="left", dx=5, fontSize=12, color=INK)
    neg = base.transform_filter(f"datum['{value}'] < 0").mark_text(align="left", dx=6, fontSize=12, color="white",
                                                                    fontWeight=600)
    rule = alt.Chart(pd.DataFrame({"z": [0]})).mark_rule(color=MUTED).encode(x="z:Q")
    return _theme((bars + rule + pos.encode(text="_t:N") + neg.encode(text="_t:N"))
                  .properties(height=max(150, 44 * len(d))))


def scatter_tradeoff(df: pd.DataFrame, keys: List[str], x: str, y: str, label: str = "Méthode",
                     title: str = "") -> alt.LayerChart:
    d = df.copy()
    d["_c"] = [method_color(k) for k in keys]
    d[x + " "] = d[x].clip(lower=0.01)
    base = alt.Chart(d, title=title).encode(
        x=alt.X(f"{x} :Q", scale=alt.Scale(type="log"), title=t(f"{tcol(x)}, échelle log", f"{tcol(x)}, log scale"),
                axis=alt.Axis(**dec())),
        y=alt.Y(f"{y}:Q", scale=alt.Scale(zero=False), title=tcol(y), axis=alt.Axis(**dec())),
        tooltip=tips(df.columns))
    pts = base.mark_circle(size=150, opacity=1, stroke="white", strokeWidth=1.5).encode(
        color=alt.Color("_c:N", scale=None))
    lab = base.mark_text(dx=10, align="left", fontSize=12, color=INK).encode(text=f"{label}:N")
    return _theme((pts + lab).properties(height=340))


def lines_by_method(df: pd.DataFrame, x: str, y: str, order: List[str], keys: List[str],
                    names: List[str]) -> alt.LayerChart:
    colors = [method_color(k) for k in keys]
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:N", sort=order, axis=alt.Axis(labelAngle=0), title=tcol(x)),
        y=alt.Y(f"{y}:Q", scale=alt.Scale(zero=False), title=tcol(y), axis=alt.Axis(**dec())),
        color=alt.Color("Méthode:N", scale=alt.Scale(domain=names, range=colors), legend=alt.Legend(title=None)),
        tooltip=tips([c for c in df.columns if not c.startswith("_")]))
    line = base.mark_line(strokeWidth=2.2)
    pts = base.mark_point(size=80, filled=True, stroke="white", strokeWidth=1.5, opacity=1)
    return _theme((line + pts).properties(height=360))


def histogram(values: Sequence[float], title: str, xlab: str, step: int = 1, color: str = ROUTE) -> alt.Chart:
    d = pd.DataFrame({xlab: list(values)})
    ch = alt.Chart(d, title=title).mark_bar(color=color, cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X(f"{xlab}:Q", bin=alt.Bin(step=step), title=xlab, axis=alt.Axis(format="d")),
        y=alt.Y("count():Q", title=t("Nombre de commandes", "Number of orders")),
        tooltip=[alt.Tooltip(f"{xlab}:Q", bin=alt.Bin(step=step)),
                 alt.Tooltip("count():Q", title=t("Commandes", "Orders"))])
    return _theme(ch.properties(height=260))


def aisle_bars(counts: Dict[int, int], title: str) -> alt.Chart:
    d = pd.DataFrame({"Allée": [str(a) for a in counts], "Articles demandés": list(counts.values())})
    ch = alt.Chart(d, title=title).mark_bar(color=ROUTE, cornerRadiusTopLeft=2, cornerRadiusTopRight=2).encode(
        x=alt.X("Allée:N", sort=None, axis=alt.Axis(labelAngle=0), title=t("Allée", "Aisle")),
        y=alt.Y("Articles demandés:Q", title=t("Articles demandés", "Items requested")),
        tooltip=[alt.Tooltip("Allée", title=t("Allée", "Aisle")),
                 alt.Tooltip("Articles demandés", title=t("Articles demandés", "Items requested"))])
    return _theme(ch.properties(height=260))
