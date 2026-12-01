"""Attribute-Based Hill Climber (Whittley & Smith 2004; Henn & Waescher 2012,
Section 5).

attribute sets
  'oo'  : A_{o,o}      -- pairs (i1, i2) of orders assigned to the same batch;
  'lex' : A^lex_{b,o}  -- pairs (batch, order) with batches ranked by their
                          smallest order index (avoids equivalent encodings).

For every attribute k, ``best[k]`` is the best objective value found so far by
a current solution containing k.  A neighbour s is *acceptable* when
``f(s) < best[k]`` for at least one attribute k of s (unseen attributes count
as +infinity), and a solution that has already been the current one is never
selected again.  Among the acceptable neighbours the best one becomes the next
current solution.  The search stops when no neighbour is acceptable.
"""
from __future__ import annotations

import random
import time
from itertools import combinations
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Set

from .geometry import Evaluator
from .pool import Recorder
from .solution import (EPS, SearchResult, Solution, apply_move, eval_move,
                       generate_moves)

Hook = Callable[[int, Solution, int, bool], Optional[Solution]]
INF = float("inf")


def attributes(batches: Sequence[frozenset], kind: str) -> Set[tuple]:
    if kind == "oo":
        out: Set[tuple] = set()
        for b in batches:
            if len(b) >= 2:
                out.update(combinations(sorted(b), 2))
        return out
    if kind == "lex":
        ne = sorted((b for b in batches if b), key=min)
        return {(rank, o) for rank, b in enumerate(ne) for o in b}
    raise ValueError("attr must be 'oo' or 'lex'")


def abhc(ev: Evaluator, init: Solution, rng: Optional[random.Random] = None,
         nbh: str = "com", attr: str = "oo",
         time_limit: Optional[float] = None, max_iters: Optional[int] = None,
         recorder: Optional[Recorder] = None, hook: Optional[Hook] = None,
         adopt: bool = False) -> SearchResult:
    t0 = time.perf_counter()
    cur = init.copy()
    best = init.copy()
    trace = [(0.0, best.total)]
    best_attr: Dict[tuple, float] = {}
    visited = {cur.signature()}
    for k in attributes(cur.batches, attr):
        best_attr[k] = cur.total
    min_cur = cur.total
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
                visited.add(cur.signature())
                for k in attributes(cur.batches, attr):
                    if cur.total < best_attr.get(k, INF):
                        best_attr[k] = cur.total

    while True:
        if time_limit is not None and time.perf_counter() - t0 >= time_limit:
            break
        if max_iters is not None and it >= max_iters:
            break
        moves = generate_moves(cur, nbh)
        if not moves:
            break
        if rng is not None:
            rng.shuffle(moves)                      # random tie-breaking
        scored = []
        cur_total = cur.total
        for idx, mv in enumerate(moves):
            delta, ch = eval_move(cur, mv)
            if recorder is not None:
                recorder.record_neighbour(ch, cur_total + delta, cur_total)
            scored.append((delta, idx, mv, ch))
        scored.sort(key=lambda s: (s[0], s[1]))
        chosen = None
        for delta, _idx, mv, ch in scored:
            new_total = cur_total + delta
            nb: List[frozenset] = list(cur.batches)
            for bi, fs, _l in ch:
                nb[bi] = fs
            attrs = attributes(nb, attr)
            if not any(new_total < best_attr.get(k, INF) - EPS for k in attrs):
                continue
            sig = frozenset(b for b in nb if b)
            if sig in visited:
                continue
            chosen = (mv, ch, attrs, sig, new_total)
            break
        if chosen is None:
            break
        mv, ch, attrs, sig, new_total = chosen
        apply_move(cur, mv, ch)
        visited.add(sig)
        for k in attrs:
            if cur.total < best_attr.get(k, INF):
                best_attr[k] = cur.total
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
