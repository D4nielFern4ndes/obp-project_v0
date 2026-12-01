"""Set-partitioning solver interface (HiGHS via SciPy, or CPLEX via docplex).

``solve_cover`` solves  min sum(l_i x_i)  s.t. every order in exactly one
chosen batch, x binary, for an explicit list of columns (batches).  It is used
both for the restricted model of the matheuristic and for the full exact model.

backends
  'highs' : scipy.optimize.milp (HiGHS).  No warm start available.
  'cplex' : docplex + CPLEX with a MIP start.  The free Community edition
            accepts at most 1000 variables and 1000 constraints, so the
            restricted model must stay below that (see ``max_columns``).
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional, Sequence, Tuple

from .geometry import Evaluator
from .pool import BatchPool
from .solution import EPS, Solution


def _highs(members, costs, n, time_limit):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import csc_matrix

    m = len(members)
    rows: List[int] = []
    cols: List[int] = []
    for ci, mem in enumerate(members):
        for j in mem:
            rows.append(j)
            cols.append(ci)
    A = csc_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, m))
    res = milp(c=np.asarray(costs, dtype=float),
               constraints=LinearConstraint(A, np.ones(n), np.ones(n)),
               integrality=np.ones(m),
               bounds=Bounds(np.zeros(m), np.ones(m)),
               options={"time_limit": float(time_limit), "disp": False})
    info = {"backend": "highs", "n_cols": m, "status_code": int(res.status),
            "message": str(res.message)}
    x = getattr(res, "x", None)
    if x is None:
        info["status"] = "no_solution"
        return None, info
    chosen = [i for i in range(m) if x[i] > 0.5]
    info["status"] = "optimal" if res.status == 0 else "time_limit"
    info["bound"] = getattr(res, "mip_dual_bound", None)
    info["gap"] = getattr(res, "mip_gap", None)
    return chosen, info


def _cplex(members, costs, n, time_limit, start_idx):
    from docplex.mp.model import Model

    m = len(members)
    mdl = Model(name="spp")
    x = mdl.binary_var_list(m, name="x")
    cover: List[List[int]] = [[] for _ in range(n)]
    for ci, mem in enumerate(members):
        for j in mem:
            cover[j].append(ci)
    for j in range(n):
        mdl.add_constraint(mdl.sum(x[i] for i in cover[j]) == 1)
    mdl.minimize(mdl.sum(costs[i] * x[i] for i in range(m)))
    mdl.parameters.timelimit = float(time_limit)
    if start_idx:
        ms = mdl.new_solution()
        for i in start_idx:
            ms.add_var_value(x[i], 1)
        mdl.add_mip_start(ms)
    sol = mdl.solve(log_output=False)
    info = {"backend": "cplex", "n_cols": m}
    if sol is None:
        info["status"] = "no_solution"
        return None, info
    chosen = [i for i in range(m) if sol.get_value(x[i]) > 0.5]
    status = str(mdl.solve_details.status).lower()
    info["status"] = "optimal" if "optimal" in status else "time_limit"
    try:
        info["bound"] = mdl.solve_details.best_bound
        info["gap"] = mdl.solve_details.mip_relative_gap
    except Exception:  # pragma: no cover
        pass
    return chosen, info


def solve_cover(members: Sequence[Tuple[int, ...]], costs: Sequence[float],
                n: int, backend: str = "highs", time_limit: float = 30.0,
                start_idx: Optional[List[int]] = None):
    """Return ``(indices of chosen columns or None, info dict)``."""
    t0 = time.perf_counter()
    if backend == "highs":
        chosen, info = _highs(members, costs, n, time_limit)
    elif backend == "cplex":
        chosen, info = _cplex(members, costs, n, time_limit, start_idx)
    else:
        raise ValueError("backend must be 'highs' or 'cplex'")
    info["solve_time"] = time.perf_counter() - t0
    return chosen, info


def solve_restricted(ev: Evaluator, pool: BatchPool, best: Solution,
                     backend: str = "highs", time_limit: float = 20.0,
                     max_columns: Optional[int] = None):
    """Restricted set partitioning over the pool.

    The columns are the pool batches, the batches of ``best`` and one singleton
    per order, so the model is always feasible and its optimum is never worse
    than ``best``.  Returns ``(Solution or None, info)``; a solution is
    returned only if it strictly improves on ``best``.
    """
    inst = ev.inst
    n = inst.n
    cols: Dict[frozenset, float] = {}
    for j in range(n):
        fs = frozenset([j])
        cols[fs] = ev.length(fs)
    for b, l in zip(best.batches, best.lens):
        if b:
            cols[b] = l
    extra = [(fs, l) for fs, l in pool.items.items() if fs not in cols]
    if backend == "cplex" and max_columns is None:
        max_columns = 1000
    if max_columns is not None:
        room = max(0, max_columns - len(cols))
        if len(extra) > room:
            sizes = inst.sizes
            extra.sort(key=lambda kv: kv[1] / sum(sizes[j] for j in kv[0]))
            extra = extra[:room]
    for fs, l in extra:
        cols[fs] = l
    names = list(cols)
    members = [tuple(sorted(fs)) for fs in names]
    costs = [cols[fs] for fs in names]
    index = {fs: i for i, fs in enumerate(names)}
    start = [index[b] for b in best.batches if b]
    chosen, info = solve_cover(members, costs, n, backend, time_limit, start)
    info["pool_cols"] = len(names)
    if chosen is None:
        return None, info
    sol = Solution(ev, [names[i] for i in chosen])
    try:
        sol.check()
    except ValueError:
        info["status"] = "invalid_solution"
        return None, info
    info["obj"] = sol.total
    if sol.total < best.total - EPS:
        return sol, info
    return None, info
