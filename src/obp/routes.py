"""Route of one batch as drawable segments (used by the web interface)."""
from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

from .instance import Instance


def _largest_gap_segment(ys: List[float], h: float) -> Tuple[float, float]:
    """(lo, hi) of the largest gap, end gaps included (same rule as geometry)."""
    prev, best, seg = 0.0, 0.0, (0.0, 0.0)
    for y in ys:
        if y - prev > best:
            best, seg = y - prev, (prev, y)
        prev = y
    if h - prev > best:
        seg = (prev, h)
    return seg


def route_segments(inst: Instance, batch: Sequence[int],
                   routing: str) -> Tuple[List[Tuple[Tuple[float, float],
                                                     Tuple[float, float], str]],
                                          float]:
    """Segments ``(p, q, kind)`` of the route of one batch and its length.

    Coordinates: x = aisle * spacing, y = 0 at the front cross-aisle and
    y = h at the rear cross-aisle; the depot is at (0, -depot_offset).
    ``kind`` is 'go' or 'back' (back segments are drawn slightly offset).
    The length is recomputed from the segments, so that it can be checked
    against the evaluator.
    """
    wh = inst.wh
    h, dx, d0 = wh.aisle_length, wh.aisle_spacing, wh.depot_offset
    ys: Dict[int, List[float]] = {}
    for j in batch:
        for loc in inst.orders[j]:
            a, y = wh.locate(loc)
            ys.setdefault(a, []).append(wh.position(y))
    aisles = sorted(ys)
    for a in aisles:
        ys[a] = sorted(set(ys[a]))
    seg: List[Tuple[Tuple[float, float], Tuple[float, float], str]] = []
    if not aisles:
        return seg, 0.0

    def line(p, q, kind="go"):
        seg.append((p, q, kind))

    def excursion(x, y_from, y_to):
        line((x, y_from), (x, y_to), "go")
        line((x, y_to), (x, y_from), "back")

    line((0.0, -d0), (0.0, 0.0))
    if routing == "s_shape":
        k = len(aisles)
        y_cur, x_cur = 0.0, 0.0
        for i, a in enumerate(aisles):
            x = a * dx
            line((x_cur, y_cur), (x, y_cur))
            x_cur = x
            if i == k - 1 and k % 2 == 1:          # last aisle, odd number
                excursion(x, 0.0, max(ys[a]))
            else:
                y_new = h if y_cur == 0.0 else 0.0
                line((x, y_cur), (x, y_new))
                y_cur = y_new
        line((x_cur, 0.0), (0.0, 0.0), "back")
    else:                                          # largest gap
        if len(aisles) == 1:
            x = aisles[0] * dx
            line((0.0, 0.0), (x, 0.0))
            excursion(x, 0.0, max(ys[aisles[0]]))
            line((x, 0.0), (0.0, 0.0), "back")
        else:
            first, last, mid = aisles[0], aisles[-1], aisles[1:-1]
            gaps = {a: _largest_gap_segment(ys[a], h) for a in mid}
            line((0.0, 0.0), (first * dx, 0.0))
            line((first * dx, 0.0), (first * dx, h))
            x_cur = first * dx
            for a in mid:                          # rear parts, left to right
                lo, hi = gaps[a]
                line((x_cur, h), (a * dx, h))
                x_cur = a * dx
                if hi < h:
                    excursion(x_cur, h, hi)
            line((x_cur, h), (last * dx, h))
            line((last * dx, h), (last * dx, 0.0))
            x_cur = last * dx
            for a in reversed(mid):                # front parts, right to left
                lo, hi = gaps[a]
                line((x_cur, 0.0), (a * dx, 0.0), "back")
                x_cur = a * dx
                if lo > 0.0:
                    excursion(x_cur, 0.0, lo)
            line((x_cur, 0.0), (0.0, 0.0), "back")
    line((0.0, 0.0), (0.0, -d0), "back")
    length = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q, _ in seg)
    return seg, length
