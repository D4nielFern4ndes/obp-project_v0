"""Batch runner: grid of classes x instances x routings x methods -> CSV.

* one CSV row per run, appended and flushed immediately;
* resumable: a run whose (instance, routing, method, config_hash) is already in
  the CSV is skipped, so an interrupted battery can simply be restarted;
* ``workers > 1`` runs tasks in parallel processes.  CPU times then depend on
  the machine load: keep the number of workers constant across all methods of
  a comparison (and below the number of physical cores).
"""
from __future__ import annotations

import csv
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set, Tuple

from .instance import Instance, generate_instance
from .methods import config_hash, resolve, run_method

FIELDS = ["instance", "demand", "n", "C", "routing", "method", "name",
          "config_hash", "seed", "total", "time", "iterations", "n_batches",
          "verified", "trace", "extra"]


def _task(args):
    inst, routing, spec, seed = args
    try:
        return run_method(inst, routing, spec, seed)
    except Exception as e:  # keep the battery alive, but be loud about it
        name, p = resolve(spec)
        return {"instance": inst.name, "demand": inst.demand, "n": inst.n,
                "C": inst.C, "routing": routing, "method": spec, "name": name,
                "config_hash": config_hash(name, routing, p), "seed": seed,
                "total": float("nan"), "time": float("nan"), "iterations": 0,
                "n_batches": 0, "verified": False, "trace": "[]",
                "extra": json.dumps({"error": f"{type(e).__name__}: {e}"})}


def _done_keys(path: Path) -> Set[Tuple[str, str, str, str]]:
    if not path.exists() or path.stat().st_size == 0:
        return set()
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise SystemExit(f"{path} has a different column layout; use a new file.")
        # An 'exact' row without solution (time limit, too many batches) is a
        # legitimate outcome and counts as done; error rows are always re-run.
        return {(r["instance"], r["routing"], r["method"], r["config_hash"])
                for r in reader
                if r["verified"] == "True"
                or (r["name"] == "exact" and '"error"' not in r["extra"])}


def run_battery(demands: Sequence[str], ns: Sequence[int], Cs: Sequence[int],
                count: int, routings: Sequence[str], methods: Sequence[str],
                out: str, seed: int = 0, workers: int = 1) -> None:
    path = Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = _done_keys(path)
    meta = []
    for spec in methods:
        name, p = resolve(spec)          # validates every spec before starting
        meta.append(spec)

    tasks = []
    for demand in demands:
        for n in ns:
            for C in Cs:
                for k in range(count):
                    inst = generate_instance(demand, n, C, k)
                    for routing in routings:
                        for spec in meta:
                            name, p = resolve(spec)
                            key = (inst.name, routing, spec, config_hash(name, routing, p))
                            if key not in done:
                                tasks.append((inst, routing, spec, seed))
    total = len(tasks)
    print(f"{total} runs to do ({len(done)} already in {path})")
    if total == 0:
        return

    new_file = not path.exists() or path.stat().st_size == 0
    t_start = time.time()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()

        def emit(i: int, row: Dict) -> None:
            writer.writerow(row)
            f.flush()
            err = "  ERROR " + json.loads(row["extra"]).get("error", "") \
                if not row["verified"] else ""
            print(f"[{i}/{total}] {row['instance']} {row['routing']} "
                  f"{row['method']}: total={row['total']:.1f} "
                  f"time={row['time']:.2f}s{err}", flush=True)

        if workers <= 1:
            for i, t in enumerate(tasks, 1):
                emit(i, _task(t))
        else:
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(_task, t) for t in tasks]
                for i, fut in enumerate(as_completed(futs), 1):
                    emit(i, fut.result())
    print(f"done in {time.time() - t_start:.0f}s -> {path}")
