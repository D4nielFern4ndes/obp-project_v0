"""Solution representation and the swap / shift neighbourhoods.

A solution is a list of batch *slots* (``frozenset`` of order ids; a slot may be
empty after a shift).  Moves are tuples ``(kind, a, b)``:

* ``(0, i, j)``  swap the orders ``i < j`` that sit in different batches;
* ``(1, i, b)``  shift order ``i`` to batch slot ``b``.

Evaluating a move only recomputes the two batches that change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from .geometry import Evaluator

EPS = 1e-9
SWAP, SHIFT = 0, 1

# (batch slot, new frozenset, new length)
Change = Tuple[int, frozenset, float]
Move = Tuple[int, int, int]


class Solution:
    __slots__ = ("ev", "batches", "lens", "loads", "assign", "total")

    def __init__(self, ev: Evaluator, batches: Sequence) -> None:
        self.ev = ev
        self.batches: List[frozenset] = [frozenset(b) for b in batches]
        sizes = ev.inst.sizes
        self.loads: List[int] = [sum(sizes[j] for j in b) for b in self.batches]
        self.lens: List[float] = [ev.length(b) for b in self.batches]
        self.total: float = sum(self.lens)
        self.assign: List[int] = [-1] * ev.inst.n
        for bi, b in enumerate(self.batches):
            for j in b:
                self.assign[j] = bi
        if all(self.batches):                 # keep one empty slot available so
            self.batches.append(frozenset())  # that a shift can open a new batch
            self.loads.append(0)
            self.lens.append(0.0)

    def copy(self) -> "Solution":
        new = Solution.__new__(Solution)
        new.ev = self.ev
        new.batches = list(self.batches)
        new.lens = list(self.lens)
        new.loads = list(self.loads)
        new.assign = list(self.assign)
        new.total = self.total
        return new

    def nonempty(self) -> List[frozenset]:
        return [b for b in self.batches if b]

    def signature(self) -> frozenset:
        return frozenset(b for b in self.batches if b)

    def check(self) -> None:
        """Raise ValueError if the solution is not a feasible partition."""
        inst = self.ev.inst
        seen = [0] * inst.n
        for b in self.batches:
            load = 0
            for j in b:
                seen[j] += 1
                load += inst.sizes[j]
            if load > inst.C:
                raise ValueError("capacity exceeded")
        if any(s != 1 for s in seen):
            raise ValueError("orders not partitioned exactly once")


@dataclass
class SearchResult:
    best: Solution
    iterations: int
    time: float
    trace: List[Tuple[float, float]]          # (seconds since search start, best total)
    extra: dict = field(default_factory=dict)


def envelope(trace: Sequence[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """Keep only the points where the running best strictly improves."""
    out: List[Tuple[float, float]] = []
    best = float("inf")
    for t, v in sorted(trace):
        if v < best - EPS:
            out.append((t, v))
            best = v
    return out


# ------------------------------------------------------------ neighbourhoods
def moves_swap(sol: Solution) -> List[Move]:
    inst = sol.ev.inst
    n, C, sizes = inst.n, inst.C, inst.sizes
    assign, loads = sol.assign, sol.loads
    out: List[Move] = []
    for i in range(n - 1):
        bi = assign[i]
        ci = sizes[i]
        li = loads[bi]
        for j in range(i + 1, n):
            bj = assign[j]
            if bi == bj:
                continue
            cj = sizes[j]
            if li - ci + cj <= C and loads[bj] - cj + ci <= C:
                out.append((SWAP, i, j))
    return out


def moves_shift(sol: Solution) -> List[Move]:
    inst = sol.ev.inst
    n, C, sizes = inst.n, inst.C, inst.sizes
    assign, loads, batches = sol.assign, sol.loads, sol.batches
    m = len(batches)
    first_empty = next((b for b in range(m) if not batches[b]), -1)
    out: List[Move] = []
    for i in range(n):
        bi = assign[i]
        ci = sizes[i]
        single = len(batches[bi]) == 1
        for b in range(m):
            if b == bi:
                continue
            if not batches[b]:
                # only the first empty slot is a distinct move, and moving a
                # lone order into an empty slot changes nothing
                if b != first_empty or single:
                    continue
            if loads[b] + ci <= C:
                out.append((SHIFT, i, b))
    return out


def generate_moves(sol: Solution, kind: str) -> List[Move]:
    if kind == "swap":
        return moves_swap(sol)
    if kind == "shift":
        return moves_shift(sol)
    if kind == "com":
        return moves_swap(sol) + moves_shift(sol)
    raise ValueError(f"unknown neighbourhood '{kind}' (swap, shift, com)")


def eval_move(sol: Solution, mv: Move) -> Tuple[float, Tuple[Change, Change]]:
    """Return ``(delta, changes)`` without modifying the solution."""
    kind, a, b = mv
    ev = sol.ev
    batches = sol.batches
    if kind == SWAP:
        ba, bb = sol.assign[a], sol.assign[b]
        new_a = (batches[ba] - {a}) | {b}
        new_b = (batches[bb] - {b}) | {a}
        la, lb = ev.length(new_a), ev.length(new_b)
        delta = la + lb - sol.lens[ba] - sol.lens[bb]
        return delta, ((ba, new_a, la), (bb, new_b, lb))
    ba = sol.assign[a]
    new_a = batches[ba] - {a}
    new_b = batches[b] | {a}
    la, lb = ev.length(new_a), ev.length(new_b)
    delta = la + lb - sol.lens[ba] - sol.lens[b]
    return delta, ((ba, new_a, la), (b, new_b, lb))


def apply_move(sol: Solution, mv: Move, changes: Tuple[Change, Change]) -> None:
    kind, a, b = mv
    sizes = sol.ev.inst.sizes
    (b1, f1, l1), (b2, f2, l2) = changes
    if kind == SWAP:
        sol.loads[b1] += sizes[b] - sizes[a]
        sol.loads[b2] += sizes[a] - sizes[b]
        sol.assign[a], sol.assign[b] = b2, b1
    else:
        sol.loads[b1] -= sizes[a]
        sol.loads[b2] += sizes[a]
        sol.assign[a] = b2
    opened_new = kind == SHIFT and not sol.batches[b2]   # filled an empty slot
    sol.batches[b1], sol.batches[b2] = f1, f2
    sol.lens[b1], sol.lens[b2] = l1, l2
    if opened_new and all(sol.batches):
        sol.batches.append(frozenset())
        sol.loads.append(0)
        sol.lens.append(0.0)
    sol.total = sum(sol.lens)
