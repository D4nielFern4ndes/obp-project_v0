"""Matplotlib figures used by the web interface.

* ``warehouse_figure``   layout, requested locations and the route of one batch
* ``convergence_figure`` best total length found so far against time
* ``tradeoff_figure``    mean improvement against mean time (experiment results)
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from .geometry import Evaluator
from .instance import Instance
from .routes import route_segments

COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300",
          "#6250d6", "#e34948"]
ROUTE_COLOR = "#2a78d6"


def _xy(inst: Instance, loc: int) -> Tuple[float, float]:
    """Drawing position of a storage location (left or right rack of its aisle)."""
    wh = inst.wh
    a, yi = wh.locate(loc)
    side = (loc // wh.slots_per_side) % 2
    return a * wh.aisle_spacing + (-1.5 if side == 0 else 1.5), wh.position(yi)


def warehouse_figure(inst: Instance, batch: Optional[Sequence[int]] = None,
                     routing: str = "s_shape") -> Tuple[Figure, Optional[float], Optional[float]]:
    """Figure of the warehouse; with ``batch``, its picks and its route.

    Returns ``(figure, drawn_length, evaluator_length)``; the two lengths must
    be equal (the drawn route is checked against the algorithms' evaluator).
    """
    wh = inst.wh
    h, dx, S = wh.aisle_length, wh.aisle_spacing, wh.slots_per_side
    fig = Figure(figsize=(11, 6.2), dpi=110)
    ax = fig.add_subplot(111)
    top = wh.position(S - 1) + wh.slot_length / 2
    bottom = wh.position(0) - wh.slot_length / 2
    for a in range(wh.n_aisles):                       # racks on both sides
        x = a * dx
        for x0 in (x - 2.3, x + 0.7):
            ax.add_patch(Rectangle((x0, bottom), 1.6, top - bottom,
                                   fc="#eeeeea", ec="#bbbbb5", lw=0.6))
        ax.text(x, h + 1.5, str(a + 1), ha="center", fontsize=8, color="#666")
    xmax = (wh.n_aisles - 1) * dx
    for y in (0.0, h):                                 # cross-aisles
        ax.plot([-2.5, xmax + 2.5], [y, y], color="#d0d0cc", lw=6,
                solid_capstyle="butt", zorder=0)
    ax.plot(0, -wh.depot_offset, marker="s", ms=9, color="#222", zorder=5)
    ax.text(0.8, -wh.depot_offset - 1.8, "depot", fontsize=8)

    allp = [_xy(inst, loc) for o in inst.orders for loc in o]
    ax.scatter([p[0] for p in allp], [p[1] for p in allp], s=6, c="#c8c8c2",
               zorder=2, linewidths=0)

    drawn = ref = None
    if batch:
        seg, drawn = route_segments(inst, batch, routing)
        for p, q, kind in seg:
            ox = oy = 0.0
            if kind == "back":                         # return trips slightly offset
                if p[0] == q[0]:
                    ox = 0.45
                else:
                    oy = -0.45
            ax.plot([p[0] + ox, q[0] + ox], [p[1] + oy, q[1] + oy],
                    color=ROUTE_COLOR, lw=1.8, alpha=0.9 if kind == "go" else 0.6,
                    ls="-" if kind == "go" else "--", zorder=3)
        for k, j in enumerate(batch):
            pts = [_xy(inst, loc) for loc in inst.orders[j]]
            ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=34,
                       c=COLORS[(k + 1) % len(COLORS)], edgecolors="white",
                       linewidths=0.8, zorder=4, label=f"order {j + 1}")
        ref = Evaluator(inst, routing).length(frozenset(batch))
        ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8,
                  frameon=False)
    ax.set_xlim(-3.5, xmax + 3.5)
    ax.set_ylim(-3.5, h + 3.5)
    ax.set_aspect("equal")
    ax.set_axis_off()
    fig.tight_layout()
    return fig, drawn, ref


def convergence_figure(runs: List[Dict], cw_total: Optional[float],
                       highlight: Optional[int] = None) -> Optional[Figure]:
    """Best total length against time (log scale) for runs that have a trace."""
    shown = [(i, r) for i, r in enumerate(runs) if len(r["trace"]) > 1]
    if not shown:
        return None
    fig = Figure(figsize=(10, 5.2), dpi=110)
    ax = fig.add_subplot(111)
    for k, (i, run) in enumerate(shown):
        t = [max(p[0], 1e-3) for p in run["trace"]] + [max(run["row"]["time"], 1e-3)]
        v = [p[1] for p in run["trace"]] + [run["trace"][-1][1]]
        sel = highlight is None or i == highlight
        ax.step(t, v, where="post", lw=2.2 if i == highlight else 1.3,
                alpha=1.0 if sel else 0.4, color=COLORS[k % len(COLORS)],
                label=run["row"]["method"])
    if cw_total is not None:
        ax.axhline(cw_total, color="#888", lw=1, ls="--")
        ax.annotate("C&W(ii)", (1, cw_total), xycoords=("axes fraction", "data"),
                    ha="right", va="bottom", fontsize=8, color="#666")
    ax.set_xscale("log")
    ax.set_xlabel("Time (s, log scale)")
    ax.set_ylabel("Best total tour length (LU)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    return fig


def tradeoff_figure(points: List[Tuple[str, float, float, str]]) -> Figure:
    """Scatter of (label, mean time, mean improvement, group) on a log time axis."""
    colors = {"article": "#9a9a94", "ts": "#2a78d6", "math": "#eb6834"}
    fig = Figure(figsize=(10, 5.4), dpi=110)
    ax = fig.add_subplot(111)
    for label, t, v, group in points:
        ax.scatter(t, v, s=46, color=colors.get(group, "#444"), edgecolor="white",
                   lw=1.2, zorder=3)
        ax.annotate(label, (t, v), xytext=(5, 4), textcoords="offset points",
                    fontsize=8, color="#333")
    ax.set_xscale("log")
    ax.set_xlabel("Mean computing time per instance (s, log scale)")
    ax.set_ylabel("Improvement over C&W(ii) (%)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig
