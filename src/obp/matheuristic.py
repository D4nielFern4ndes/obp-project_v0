"""Matheuristic: TS / ABHC + restricted set partitioning over the visited batches.

The metaheuristic runs with its own logic.  A ``Recorder`` stores batches in a
``BatchPool`` along the search; at moments fixed by the *schedule* the
restricted set-partitioning model is solved over the pool and, if it improves
the best known solution, that solution replaces it.

pool sources (``sources``)
  imp : batches of every new best solution
  inc : batches of every accepted current solution (the trajectory)
  nei : batches of evaluated admissible neighbours within ``nei_tau`` of the
        current total

schedules
  end        : one call when the search stops
  periodic   : every ``period`` iterations
  stagnation : every ``stagnation`` consecutive iterations without a new best

``final_call=True`` (default) adds one call at the end to every schedule, so
all three finish with the same last opportunity and differ only in the calls
made *during* the search.  A call is skipped when the pool did not change since
the previous call.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from .abhc import abhc
from .geometry import Evaluator
from .pool import BatchPool, Recorder
from .solution import SearchResult, Solution
from .spp import solve_restricted
from .tabu import tabu_search


@dataclass
class MathConfig:
    base: str = "ts"                              # 'ts' | 'abhc'
    sources: Tuple[str, ...] = ("imp", "inc", "nei")
    schedule: str = "end"                         # 'end' | 'periodic' | 'stagnation'
    period: int = 100
    stagnation: int = 50
    pool_cap: int = 800
    nei_tau: float = 0.02
    solver: str = "highs"
    spp_time_limit: float = 20.0
    adopt: bool = False                           # continue the search from the solver solution
    final_call: bool = True
    max_columns: Optional[int] = None


class Scheduler:
    def __init__(self, ev: Evaluator, pool: BatchPool, cfg: MathConfig) -> None:
        if cfg.schedule not in ("end", "periodic", "stagnation"):
            raise ValueError("schedule must be 'end', 'periodic' or 'stagnation'")
        self.ev, self.pool, self.cfg = ev, pool, cfg
        self.calls = 0
        self.improving_calls = 0
        self.solver_time = 0.0
        self.last_version = -1
        self.history = []

    def _due(self, it: int, since: int, final: bool) -> bool:
        cfg = self.cfg
        if final:
            return cfg.schedule == "end" or cfg.final_call
        if cfg.schedule == "periodic":
            return it > 0 and it % cfg.period == 0
        if cfg.schedule == "stagnation":
            return since > 0 and since % cfg.stagnation == 0
        return False

    def __call__(self, it: int, best: Solution, since: int,
                 final: bool) -> Optional[Solution]:
        if not self._due(it, since, final):
            return None
        if self.pool.version == self.last_version:
            return None
        self.last_version = self.pool.version
        t = time.perf_counter()
        sol, info = solve_restricted(self.ev, self.pool, best, self.cfg.solver,
                                     self.cfg.spp_time_limit, self.cfg.max_columns)
        dt = time.perf_counter() - t
        self.calls += 1
        self.solver_time += dt
        self.history.append({"it": it, "status": info.get("status"),
                             "cols": info.get("pool_cols"), "time": round(dt, 4),
                             "improved": sol is not None})
        if sol is not None:
            self.improving_calls += 1
        return sol


def run_matheuristic(ev: Evaluator, init: Solution, rng: random.Random,
                     cfg: MathConfig, base_kwargs: Dict,
                     time_limit: Optional[float] = None) -> SearchResult:
    pool = BatchPool(cfg.pool_cap, ev.inst.sizes)
    rec = Recorder(pool, cfg.sources, cfg.nei_tau)
    sched = Scheduler(ev, pool, cfg)
    if cfg.base == "ts":
        res = tabu_search(ev, init, rng, recorder=rec, hook=sched,
                          adopt=cfg.adopt, time_limit=time_limit, **base_kwargs)
    elif cfg.base == "abhc":
        res = abhc(ev, init, rng=rng, recorder=rec, hook=sched,
                   adopt=cfg.adopt, time_limit=time_limit, **base_kwargs)
    else:
        raise ValueError("base must be 'ts' or 'abhc'")
    res.extra.update({
        "pool_size": len(pool),
        "pool_versions": pool.version,
        "solver_calls": sched.calls,
        "solver_improving_calls": sched.improving_calls,
        "solver_time": sched.solver_time,
        "solver_share": sched.solver_time / max(res.time, 1e-9),
        "solver_history": sched.history[:50],
    })
    return res
