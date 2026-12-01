"""Tabu Search of Henn & Waescher (2012), Section 4.

* neighbourhoods: swap / shift / com (see solution.py);
* tabu list: after a swap of orders (i, j) that exact swap is tabu; after a
  shift of order i out of batch b the move "i back to b" is tabu;
  tenure ~ U{floor(1.5 n), ..., 2 n} iterations;
* exploration: 'best' = best improvement over the full neighbourhood,
  'ap' = Aspiration Plus (neighbours in random order; once a *good* admissible
  neighbour -- at most ``ap_threshold`` worse than the current solution -- is
  found, ``ap_plus * n`` more are examined; at least ``ap_min * n`` and at
  most ``ap_max * n`` admissible neighbours are examined);
* aspiration by objective (a tabu move leading to a new best solution is
  allowed) and by default (if every move is tabu, the one with the shortest
  remaining tenure is released);
* stopping rule: ``stop_factor * n`` iterations without improving the best.

Optional hooks used by the matheuristic (they never change the base logic):
``recorder`` collects batches, ``hook(it, best, since, final)`` may return a
better solution, which replaces the best known one.
"""
from __future__ import annotations

import random
import time
from typing import Callable, Optional

from .geometry import Evaluator
from .pool import Recorder
from .solution import (EPS, SHIFT, SWAP, SearchResult, Solution, apply_move,
                       eval_move, generate_moves)

Hook = Callable[[int, Solution, int, bool], Optional[Solution]]
INF = float("inf")


def _select(cur, best, moves, tabu, it, rng, explore, lim_min, lim_max,
            lim_plus, thr, recorder):
    """Choose the move to apply; returns (move, changes, delta) or None."""
    rng.shuffle(moves)
    best_total = best.total
    cur_total = cur.total
    good_val = (1.0 + thr) * cur_total
    cand = None
    cand_delta = INF
    fallback = None
    fb_exp = INF
    examined = 0
    good = False
    plus = 0
    for mv in moves:
        delta, ch = eval_move(cur, mv)
        new_total = cur_total + delta
        exp = tabu.get(mv, -1)
        if exp > it:                                   # tabu move
            if new_total < best_total - EPS:           # aspiration by objective
                if explore == "ap":
                    return mv, ch, delta
                if delta < cand_delta:
                    cand, cand_delta = (mv, ch, delta), delta
                continue
            if exp < fb_exp:
                fallback, fb_exp = (mv, ch, delta), exp
            continue
        if recorder is not None:
            recorder.record_neighbour(ch, new_total, cur_total)
        if delta < cand_delta:
            cand, cand_delta = (mv, ch, delta), delta
        if explore == "ap":
            examined += 1
            if good:
                plus += 1
            elif new_total <= good_val:
                good = True
            if examined >= lim_max or (good and examined >= lim_min
                                       and plus >= lim_plus):
                break
    return cand if cand is not None else fallback      # aspiration by default


def tabu_search(ev: Evaluator, init: Solution, rng: random.Random,
                nbh: str = "com", explore: str = "ap",
                stop_factor: float = 30.0, tenure=(1.5, 2.0),
                ap_threshold: float = 0.05, ap_min: float = 3.0,
                ap_max: float = 5.0, ap_plus: float = 1.0,
                time_limit: Optional[float] = None,
                max_iters: Optional[int] = None,
                recorder: Optional[Recorder] = None,
                hook: Optional[Hook] = None,
                adopt: bool = False) -> SearchResult:
    if explore not in ("ap", "best"):
        raise ValueError("explore must be 'ap' or 'best'")
    t0 = time.perf_counter()
    n = ev.inst.n
    cur = init.copy()
    best = init.copy()
    trace = [(0.0, best.total)]
    tabu: dict = {}
    ten_lo = max(1, int(tenure[0] * n))
    ten_hi = max(ten_lo, int(round(tenure[1] * n)))
    stop_limit = max(1, int(round(stop_factor * n)))
    lim_min = int(round(ap_min * n))
    lim_max = max(lim_min, int(round(ap_max * n)))
    lim_plus = int(round(ap_plus * n))
    min_cur = cur.total                    # best total reached by the search itself
    if recorder is not None:
        recorder.record_best(best)
        recorder.record_current(cur)
    it = 0
    since = 0

    def take(imp: Optional[Solution]) -> None:
        nonlocal best, cur
        if imp is not None and imp.total < best.total - EPS:
            best = imp.copy()
            trace.append((time.perf_counter() - t0, best.total))
            if recorder is not None:
                recorder.record_best(best)
            if adopt:
                cur = imp.copy()
                tabu.clear()

    while since < stop_limit:
        if time_limit is not None and time.perf_counter() - t0 >= time_limit:
            break
        if max_iters is not None and it >= max_iters:
            break
        moves = generate_moves(cur, nbh)
        if not moves:
            break
        sel = _select(cur, best, moves, tabu, it, rng, explore, lim_min,
                      lim_max, lim_plus, ap_threshold, recorder)
        if sel is None:
            break
        mv, ch, _ = sel
        kind, a, _b = mv
        reverse = mv if kind == SWAP else (SHIFT, a, cur.assign[a])
        apply_move(cur, mv, ch)
        tabu[reverse] = it + rng.randint(ten_lo, ten_hi) + 1
        it += 1
        if cur.total < min_cur - EPS:
            min_cur = cur.total
        if recorder is not None:
            recorder.record_current(cur)
        if cur.total < best.total - EPS:
            best = cur.copy()
            since = 0
            trace.append((time.perf_counter() - t0, best.total))
            if recorder is not None:
                recorder.record_best(best)
        else:
            since += 1
        if hook is not None:
            take(hook(it, best, since, False))
    if hook is not None:
        take(hook(it, best, since, True))
    return SearchResult(best=best, iterations=it,
                        time=time.perf_counter() - t0, trace=trace,
                        extra={"search_best": min_cur})
