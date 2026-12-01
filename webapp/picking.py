"""Picking lists: the order in which the picker visits the locations of one tour.

The order follows the drawn route (``obp.routes.route_segments``): every stretch walked
inside an aisle picks, in walking order, the locations of that aisle it passes. The
algorithms themselves are untouched; this only reads their solution.
"""
from __future__ import annotations

import html
from typing import Any, Dict, List, Sequence

import pandas as pd

from obp.instance import Instance
from obp.routes import route_segments

from .i18n import is_en, t

SIDES = {0: ("gauche", "left"), 1: ("droite", "right")}


def side_name(side: int) -> str:
    return SIDES[side][1 if is_en() else 0]


def side_letter(side: int) -> str:
    return t("G", "L") if side == 0 else t("D", "R")


def pick_sequence(inst: Instance, batch: Sequence[int], routing: str) -> List[Dict[str, Any]]:
    """Stops of a tour in visiting order: aisle, side, slot, orders served and distance walked so far (UL)."""
    wh = inst.wh
    dx = wh.aisle_spacing
    todo: Dict[int, Dict[str, Any]] = {}                      # location -> stop
    for j in batch:
        for loc in inst.orders[j]:
            a, yi = wh.locate(loc)
            stop = todo.setdefault(loc, dict(loc=loc, aisle=a, slot=yi, side=(loc // wh.slots_per_side) % 2,
                                              y=wh.position(yi), orders=[]))
            stop["orders"].append(j)
    by_aisle: Dict[int, List[Dict[str, Any]]] = {}
    for st in todo.values():
        by_aisle.setdefault(st["aisle"], []).append(st)

    seg, _ = route_segments(inst, batch, routing)
    out: List[Dict[str, Any]] = []
    walked = 0.0
    for p, q, _kind in seg:
        if p[0] == q[0] and p[1] != q[1]:                     # a stretch inside an aisle (or the depot lane)
            a = int(round(p[0] / dx))
            y1, y2 = p[1], q[1]
            lo, hi = min(y1, y2), max(y1, y2)
            here = [s for s in by_aisle.get(a, []) if "step" not in s and lo - 1e-9 <= s["y"] <= hi + 1e-9]
            here.sort(key=lambda s: (abs(s["y"] - y1), s["side"]))
            for s in here:
                s["step"] = len(out) + 1
                s["walked"] = walked + abs(s["y"] - y1)
                out.append(s)
        walked += abs(p[0] - q[0]) + abs(p[1] - q[1])
    for s in out:
        s["total"] = walked
    return out


def picking_frame(inst: Instance, batch: Sequence[int], routing: str, to_disp, unit: str,
                  name=lambda j: str(j + 1)) -> pd.DataFrame:
    """One row per stop, ready to show or export; ``name(j)`` labels order j."""
    rows = []
    for s in pick_sequence(inst, batch, routing):
        rows.append({"Arrêt": s["step"], "Allée": s["aisle"] + 1, "Côté": side_name(s["side"]),
                     "Emplacement": s["slot"] + 1,
                     "Adresse": f"A{s['aisle'] + 1:02d}-{side_letter(s['side'])}-{s['slot'] + 1:02d}",
                     "Articles": len(s["orders"]),
                     "Commande(s)": ", ".join(name(j) for j in sorted(s["orders"])),
                     f"Distance parcourue ({unit})": round(to_disp(s["walked"]), 1)})
    return pd.DataFrame(rows)


def printable_html(title: str, subtitle: str, tours: List[Dict[str, Any]]) -> str:
    """A self-contained page with one picking sheet per tour (print it, or save it as PDF)."""
    esc = html.escape
    parts = []
    for tour in tours:
        df: pd.DataFrame = tour["frame"]
        head = "".join(f"<th>{esc(c)}</th>" for c in df.columns)
        body = "".join("<tr>" + "".join(f"<td>{esc(str(v))}</td>" for v in r) + "<td class='box'></td></tr>"
                       for r in df.itertuples(index=False))
        parts.append(f"""
<section>
  <h2>{t(f"Tournée {tour['n']} sur {tour['of']}", f"Tour {tour['n']} of {tour['of']}")}</h2>
  <p class="meta">{t("Commandes :", "Orders:")} {esc(tour['orders'])}<br>{tour['items']} {t("articles", "items")} ·
     {len(df)} {t("arrêts", "stops")} · {esc(tour['length'])} · {t("environ", "about")} {esc(tour['walk'])}
     {t("de marche", "of walking")}</p>
  <table><thead><tr>{head}<th>{t("Fait", "Done")}</th></tr></thead><tbody>{body}</tbody></table>
  <p class="end">{t("Retour au dépôt.", "Back to the depot.")}</p>
</section>""")
    return f"""<!DOCTYPE html>
<html lang="{'en' if is_en() else 'fr'}"><head><meta charset="utf-8"><title>{esc(title)}</title>
<style>
 body {{font-family: Arial, Helvetica, sans-serif; color: #14213D; margin: 24px;}}
 h1 {{font-size: 20px; margin: 0 0 4px 0;}} .sub {{color: #5A6878; margin: 0 0 18px 0;}}
 section {{page-break-after: always; margin-bottom: 28px;}}
 h2 {{font-size: 17px; border-left: 6px solid #F2B705; padding-left: 8px; margin: 0 0 4px 0;}}
 .meta {{color: #5A6878; margin: 0 0 10px 0; font-size: 13px;}}
 table {{border-collapse: collapse; width: 100%; font-size: 11.5px;}}
 th, td {{border: 1px solid #C9D1D9; padding: 2px 6px; text-align: left;}}
 th {{background: #E6EBF0;}} td.box {{width: 36px;}}
 .end {{font-size: 13px; color: #5A6878;}}
 @media print {{body {{margin: 0;}} .noprint {{display: none;}} @page {{size: A4; margin: 10mm;}}}}
</style></head><body>
<p class="noprint"><button onclick="window.print()">{t("Imprimer ou enregistrer en PDF", "Print or save as PDF")}</button></p>
<h1>{esc(title)}</h1><p class="sub">{esc(subtitle)}</p>
{''.join(parts)}
</body></html>"""
