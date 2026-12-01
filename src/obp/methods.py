"""Method registry: parse specs, merge defaults, run one method on one instance.

A *spec* is ``name`` or ``name:key=value,key=value``; the spec string is the
label used in the result files.  Values: numbers, true/false, none, text, and
``a+b`` for tuples.  Examples::

    ts
    ts:explore=best,stop_factor=10
    abhc:attr=lex
    math_ts:schedule=periodic,period=100,sources=imp+inc
    exact:time_limit=600
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from typing import Any, Dict, List, Tuple

from .abhc import abhc
from .construct import clarke_wright, fcfs
from .exact import solve_exact
from .geometry import Evaluator
from .ils import ils
from .instance import Instance
from .local_search import local_search
from .matheuristic import MathConfig, run_matheuristic
from .solution import SearchResult, Solution, envelope
from .tabu import tabu_search

TS_DEF = dict(init="cw", nbh="com", explore="ap", stop_factor=30.0,
              tenure=(1.5, 2.0), ap_threshold=0.05, ap_min=3.0, ap_max=5.0,
              ap_plus=1.0, time_limit=None, max_iters=None)
ABHC_DEF = dict(init="cw", nbh="com", attr="oo", time_limit=None, max_iters=None)
ILS_DEF = dict(init="cw", k=3, accept=0.05, max_deter=10, nbh="com",
               ls_strategy="best", time_limit=None)
MATH_DEF = dict(sources=("imp", "inc", "nei"), schedule="end", period=100,
                stagnation=50, pool_cap=800, nei_tau=0.02, solver="highs",
                spp_time_limit=20.0, adopt=False, final_call=True,
                max_columns=None)

DEFAULTS: Dict[str, Dict[str, Any]] = {
    "fcfs": {},
    "cw": {},
    "ls": dict(init="cw", nbh="com", strategy="best"),
    # article: ILS-1 = ILS(FCFS/N_com/FI), ILS-2 = ILS(C&W(ii)/N_com/BI)
    "ils1": {**ILS_DEF, "init": "fcfs", "ls_strategy": "first"},
    "ils2": {**ILS_DEF, "init": "cw", "ls_strategy": "best"},
    "ts": dict(TS_DEF),
    "abhc": dict(ABHC_DEF),
    "math_ts": {**TS_DEF, **MATH_DEF},
    "math_abhc": {**ABHC_DEF, **MATH_DEF},
    "exact": dict(solver="highs", time_limit=1800.0, max_batches=3_000_000),
}

TS_KEYS = ("nbh", "explore", "stop_factor", "tenure", "ap_threshold", "ap_min",
           "ap_max", "ap_plus", "max_iters")
ABHC_KEYS = ("nbh", "attr", "max_iters")


def _coerce(v: str) -> Any:
    low = v.lower()
    if low == "none":
        return None
    if low in ("true", "false"):
        return low == "true"
    if "+" in v:
        return tuple(_coerce(p) for p in v.split("+"))
    for cast in (int, float):
        try:
            return cast(v)
        except ValueError:
            pass
    return v


def parse_spec(spec: str) -> Tuple[str, Dict[str, Any]]:
    name, _, rest = spec.partition(":")
    name = name.strip().lower()
    over: Dict[str, Any] = {}
    if rest:
        for kv in rest.split(","):
            k, sep, v = kv.partition("=")
            if not sep:
                raise ValueError(f"bad parameter '{kv}' in spec '{spec}' (use key=value)")
            over[k.strip()] = _coerce(v.strip())
    return name, over


def resolve(spec: str) -> Tuple[str, Dict[str, Any]]:
    name, over = parse_spec(spec)
    if name not in DEFAULTS:
        raise ValueError(f"unknown method '{name}' (choose from {sorted(DEFAULTS)})")
    for k in over:
        if k not in DEFAULTS[name]:
            raise ValueError(f"method '{name}' has no parameter '{k}' "
                             f"(valid: {sorted(DEFAULTS[name])})")
    params = {**DEFAULTS[name], **over}
    if "sources" in params:
        s = params["sources"]
        params["sources"] = (s,) if isinstance(s, str) else tuple(s)
    return name, params


def config_hash(name: str, routing: str, params: Dict[str, Any]) -> str:
    blob = json.dumps({"name": name, "routing": routing, "params": params},
                      sort_keys=True, default=str)
    return hashlib.md5(blob.encode()).hexdigest()[:10]


def _init(ev: Evaluator, kind: str) -> Solution:
    if kind == "cw":
        return clarke_wright(ev)
    if kind == "fcfs":
        return fcfs(ev)
    raise ValueError("init must be 'cw' or 'fcfs'")


def verify(sol: Solution, routing: str) -> float:
    """Feasibility check + total recomputed with a fresh evaluator."""
    sol.check()
    ev2 = Evaluator(sol.ev.inst, routing)
    total = sum(ev2.length(b) for b in sol.batches if b)
    if abs(total - sol.total) > 1e-6:
        raise ValueError(f"objective mismatch: {sol.total} vs {total}")
    return total


def run_method(inst: Instance, routing: str, spec: str, seed: int = 0,
               return_solution: bool = False):
    """Run one method on one instance; return one result row (dict).

    With ``return_solution=True`` the final ``Solution`` is returned as well,
    as ``(row, solution)`` (used by the graphical interface).
    """
    name, p = resolve(spec)
    ev = Evaluator(inst, routing)                    # fresh cache per run
    rng = random.Random(f"{inst.name}|{routing}|{seed}")
    extra: Dict[str, Any] = {}
    trace: List[Tuple[float, float]] = []
    iterations = 0
    t0 = time.perf_counter()

    if name == "exact":
        sol, info = solve_exact(ev, routing, p["solver"], p["time_limit"],
                                p["max_batches"])
        t_total = time.perf_counter() - t0
        extra = {k: v for k, v in info.items()}
        extra["optimal"] = info.get("status") == "optimal"
    else:
        if name == "fcfs":
            sol = fcfs(ev)
        elif name == "cw":
            sol = clarke_wright(ev)
        elif name == "ls":
            sol = local_search(ev, _init(ev, p["init"]), p["nbh"], p["strategy"], rng)
        else:
            init = _init(ev, p["init"])
            t_init = time.perf_counter() - t0
            if name in ("ils1", "ils2"):
                res = ils(ev, init, rng, k=p["k"], accept=p["accept"],
                          max_deter=p["max_deter"], nbh=p["nbh"],
                          ls_strategy=p["ls_strategy"], time_limit=p["time_limit"])
            elif name == "ts":
                res = tabu_search(ev, init, rng, time_limit=p["time_limit"],
                                  **{k: p[k] for k in TS_KEYS})
            elif name == "abhc":
                res = abhc(ev, init, rng=rng, time_limit=p["time_limit"],
                           **{k: p[k] for k in ABHC_KEYS})
            else:                                           # math_ts / math_abhc
                base = "ts" if name == "math_ts" else "abhc"
                cfg = MathConfig(
                    base=base, sources=p["sources"], schedule=p["schedule"],
                    period=p["period"], stagnation=p["stagnation"],
                    pool_cap=p["pool_cap"], nei_tau=p["nei_tau"],
                    solver=p["solver"], spp_time_limit=p["spp_time_limit"],
                    adopt=p["adopt"], final_call=p["final_call"],
                    max_columns=p["max_columns"])
                keys = TS_KEYS if base == "ts" else ABHC_KEYS
                res = run_matheuristic(ev, init, rng, cfg,
                                       {k: p[k] for k in keys},
                                       time_limit=p["time_limit"])
            sol = res.best
            iterations = res.iterations
            extra = dict(res.extra)
            trace = [(t + t_init, v) for t, v in envelope(res.trace)]
        t_total = time.perf_counter() - t0

    if sol is None:
        total, n_batches, verified = float("nan"), 0, False
    else:
        total = verify(sol, routing)
        n_batches, verified = len(sol.nonempty()), True
        if not trace:
            trace = [(t_total, total)]
    row = {
        "instance": inst.name, "demand": inst.demand, "n": inst.n, "C": inst.C,
        "routing": routing, "method": spec, "name": name,
        "config_hash": config_hash(name, routing, p), "seed": seed,
        "total": total, "time": t_total, "iterations": iterations,
        "n_batches": n_batches, "verified": verified,
        "trace": json.dumps([[round(t, 4), round(v, 3)] for t, v in trace]),
        "extra": json.dumps(extra, default=str),
    }
    return (row, sol) if return_solution else row
