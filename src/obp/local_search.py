"""Simple local search (LS) used as a benchmark and inside ILS."""
from __future__ import annotations

import random
from typing import Optional

from .solution import (EPS, Solution, apply_move, eval_move, generate_moves)


def local_search(ev, sol: Solution, kind: str = "com", strategy: str = "best",
                 rng: Optional[random.Random] = None,
                 max_iters: Optional[int] = None) -> Solution:
    """Descend until a local optimum.

    ``strategy='best'``  : apply the best improving move (best improvement);
    ``strategy='first'`` : apply the first improving move in random order
                           (first improvement; needs ``rng``).
    Returns a new solution; the argument is not modified.
    """
    if strategy == "first" and rng is None:
        raise ValueError("first improvement needs an rng")
    cur = sol.copy()
    it = 0
    while max_iters is None or it < max_iters:
        moves = generate_moves(cur, kind)
        chosen = None
        if strategy == "first":
            rng.shuffle(moves)
            for mv in moves:
                delta, ch = eval_move(cur, mv)
                if delta < -EPS:
                    chosen = (mv, ch)
                    break
        else:
            best_delta = -EPS
            for mv in moves:
                delta, ch = eval_move(cur, mv)
                if delta < best_delta:
                    best_delta = delta
                    chosen = (mv, ch)
        if chosen is None:
            break
        apply_move(cur, chosen[0], chosen[1])
        it += 1
    return cur
