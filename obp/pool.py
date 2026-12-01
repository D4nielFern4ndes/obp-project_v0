"""Batch pool and the recorder that feeds it during TS / ABHC runs."""
from __future__ import annotations

from typing import Dict, Iterable, Sequence, Set

from .solution import Solution


class BatchPool:
    """Set of distinct batches (>= 2 orders) with their tour lengths.

    ``version`` increases whenever a new batch enters, so the solver is only
    called again when the pool changed.  When the pool exceeds ``cap`` the
    batches with the worst tour length per item are dropped (down to 90% of
    the cap); the batches of the best known solution are never dropped.
    """

    def __init__(self, cap: int, sizes: Sequence[int]) -> None:
        self.cap = cap
        self.sizes = sizes
        self.items: Dict[frozenset, float] = {}
        self.protected: Set[frozenset] = set()
        self.version = 0

    def __len__(self) -> int:
        return len(self.items)

    def add(self, batch: frozenset, length: float) -> None:
        if len(batch) < 2 or batch in self.items:
            return
        self.items[batch] = length
        self.version += 1
        if len(self.items) > self.cap:
            self._evict()

    def _evict(self) -> None:
        need = len(self.items) - int(0.9 * self.cap)
        sizes = self.sizes
        scored = sorted(self.items.items(),
                        key=lambda kv: kv[1] / sum(sizes[j] for j in kv[0]),
                        reverse=True)
        for fs, _ in scored:
            if need <= 0:
                break
            if fs in self.protected:
                continue
            del self.items[fs]
            need -= 1


class Recorder:
    """Collects batches while the metaheuristic runs.

    sources (any subset of {"imp", "inc", "nei"}):
      imp : batches of every new best solution of the search;
      inc : batches of every accepted current solution (the trajectory);
      nei : batches created by evaluated admissible neighbours whose total is
            within ``nei_tau`` (relative) of the current total.
    """

    def __init__(self, pool: BatchPool, sources: Iterable[str] = ("imp", "inc", "nei"),
                 nei_tau: float = 0.02) -> None:
        self.pool = pool
        self.sources = set(sources)
        self.nei_tau = nei_tau

    def record_best(self, sol: Solution) -> None:
        self.pool.protected = set(b for b in sol.batches if b)
        if "imp" in self.sources:
            for b, l in zip(sol.batches, sol.lens):
                self.pool.add(b, l)

    def record_current(self, sol: Solution) -> None:
        if "inc" in self.sources:
            for b, l in zip(sol.batches, sol.lens):
                self.pool.add(b, l)

    def record_neighbour(self, changes, new_total: float, cur_total: float) -> None:
        if "nei" in self.sources and new_total <= (1.0 + self.nei_tau) * cur_total:
            for _, fs, l in changes:
                self.pool.add(fs, l)
