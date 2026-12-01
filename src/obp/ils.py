"""Iterated Local Search used as reference method (Henn et al. 2010; Henn &
Waescher 2012, Section 6.3).

ILS-1 = ILS(FCFS / N_com / first improvement)
ILS-2 = ILS(C&W(ii) / N_com / best improvement)

Following the article: after ``n`` local-search phases without improvement, a
solution at most ``accept`` (5%) worse than the best is accepted (a
"deterioration"); the search stops after ``max_deter`` (10) deteriorations.

ASSUMPTION (the article does not specify the perturbation): ``k`` random
swap/shift moves, k small and fixed.  Document it in the report as our own
hypothesis.
"""
from __future__ import annotations

import random
import time
from typing import Optional

from .geometry import Evaluator
from .local_search import local_search
from .solution import (EPS, SearchResult, Solution, apply_move, eval_move,
                       generate_moves)


def _perturb(sol: Solution, k: int, rng: random.Random, nbh: str) -> Solution:
    cand = sol.copy()
    for _ in range(k):
        moves = generate_moves(cand, nbh)
        if not moves:
            break
        mv = rng.choice(moves)
        _, ch = eval_move(cand, mv)
        apply_move(cand, mv, ch)
    return cand


def ils(ev: Evaluator, init: Solution, rng: random.Random, k: int = 3,
        accept: float = 0.05, max_deter: int = 10, nbh: str = "com",
        ls_strategy: str = "best",
        time_limit: Optional[float] = None) -> SearchResult:
    t0 = time.perf_counter()
    n = ev.inst.n
    cur = local_search(ev, init, nbh, ls_strategy, rng)
    best = cur.copy()
    trace = [(0.0, best.total)]
    no_imp = 0
    deter = 0
    phases = 0
    max_phases = 200 * n * (max_deter + 1)         # safety net
    while deter < max_deter and phases < max_phases:
        if time_limit is not None and time.perf_counter() - t0 >= time_limit:
            break
        cand = local_search(ev, _perturb(cur, k, rng, nbh), nbh, ls_strategy, rng)
        phases += 1
        if cand.total < cur.total - EPS:
            cur = cand
            no_imp = 0
            if cur.total < best.total - EPS:
                best = cur.copy()
                trace.append((time.perf_counter() - t0, best.total))
        else:
            no_imp += 1
            if (no_imp >= n and cand.total <= (1.0 + accept) * best.total
                    and cand.signature() != cur.signature()):
                cur = cand
                deter += 1
                no_imp = 0
    return SearchResult(best=best, iterations=phases,
                        time=time.perf_counter() - t0, trace=trace,
                        extra={"deteriorations": deter})
