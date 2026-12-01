"""Exact set-partitioning model (1)-(3) over ALL feasible batches.

Every non-empty subset of orders whose total item count is <= C is a column.
For n = 40 the article reports on average 2,436 / 39,295 / 354,256 batches for
C = 30 / 45 / 60 (CBD, S-shape); C = 75 is far larger, hence ``max_batches``.

NOTE: the free CPLEX Community edition (1000 variables) cannot hold this
model; use the default HiGHS backend, or an academic CPLEX licence.
"""
from __future__ import annotations

import time
from typing import List, Tuple

from .geometry import ROUTINGS
from .instance import Instance
from .solution import Solution
from .spp import solve_cover


class TooManyBatches(Exception):
    pass


def enumerate_batches(inst: Instance, routing: str, max_batches: int = 3_000_000):
    """Depth-first enumeration; returns (members, lengths)."""
    fn = ROUTINGS[routing]
    wh, n, C = inst.wh, inst.n, inst.C
    sizes, pairs = inst.sizes, inst.order_pairs
    members: List[Tuple[int, ...]] = []
    lengths: List[float] = []

    def rec(start: int, mem: Tuple[int, ...], load: int, masks: List[int]) -> None:
        for j in range(start, n):
            c = sizes[j]
            if load + c > C:
                continue
            m2 = list(masks)
            for a, m in pairs[j]:
                m2[a] |= m
            mem2 = mem + (j,)
            members.append(mem2)
            lengths.append(fn(m2, wh))
            if len(members) > max_batches:
                raise TooManyBatches(f"more than {max_batches} feasible batches")
            rec(j + 1, mem2, load + c, m2)

    rec(0, (), 0, [0] * wh.n_aisles)
    return members, lengths


def solve_exact(ev, routing: str, solver: str = "highs",
                time_limit: float = 1800.0, max_batches: int = 3_000_000):
    """Return ``(Solution or None, info)``; info has generation/solve times,
    status, bound, gap and the number of feasible batches."""
    inst = ev.inst
    t0 = time.perf_counter()
    try:
        members, lengths = enumerate_batches(inst, routing, max_batches)
    except TooManyBatches as e:
        return None, {"status": "too_many_batches", "message": str(e),
                      "t_gen": time.perf_counter() - t0}
    t_gen = time.perf_counter() - t0
    chosen, info = solve_cover(members, lengths, inst.n, solver, time_limit)
    info["t_gen"] = t_gen
    info["n_batches_total"] = len(members)
    if chosen is None:
        return None, info
    sol = Solution(ev, [frozenset(members[i]) for i in chosen])
    sol.check()
    return sol, info
