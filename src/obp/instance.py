"""Instances: data structure, generator (Henn & Waescher 2012, Sec. 6.1), I/O.

The original instances are not available, so they are regenerated from the
description of the article.  Results are therefore NOT a numerical replication:
compare relative improvements over C&W(ii), never absolute tour lengths.
"""
from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterator, List, Tuple

from .geometry import Warehouse


@dataclass
class Instance:
    name: str
    C: int
    orders: List[Tuple[int, ...]]            # location ids requested by each order
    wh: Warehouse = field(default_factory=Warehouse)
    demand: str = "UDD"
    seed: str = ""
    sizes: List[int] = field(init=False, repr=False)
    order_pairs: List[Tuple[Tuple[int, int], ...]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.orders = [tuple(sorted(set(o))) for o in self.orders]
        self.sizes = [len(o) for o in self.orders]           # c_j = number of items
        n_loc = self.wh.n_locations
        pairs = []
        for o in self.orders:
            masks = {}
            for loc in o:
                if not 0 <= loc < n_loc:
                    raise ValueError(f"location {loc} outside the warehouse")
                a, y = self.wh.locate(loc)
                masks[a] = masks.get(a, 0) | (1 << y)
            pairs.append(tuple(sorted(masks.items())))
        self.order_pairs = pairs
        if self.sizes and max(self.sizes) > self.C:
            raise ValueError("an order is larger than the capacity C")

    @property
    def n(self) -> int:
        return len(self.orders)


def generate_instance(demand: str, n: int, C: int, k: int,
                      wh: Warehouse | None = None) -> Instance:
    """Instance number ``k`` of the class (demand, n, C).

    * items per order ~ U{5..25}; the items of an order are distinct articles;
    * UDD: every article has probability 1/N;
    * CBD: class A = first 10% of the locations (aisle 1) with 52% of the
      demand, class B = next 30% (aisles 2-4) with 36%, class C = last 60%
      (aisles 5-10) with 12%; uniform inside a class.
    """
    wh = wh or Warehouse()
    demand = demand.upper()
    if demand not in ("UDD", "CBD"):
        raise ValueError("demand must be 'UDD' or 'CBD'")
    seed = f"HW|{demand}|{n}|{C}|{k}"
    rng = random.Random(seed)              # string seeds are stable across runs
    N = wh.n_locations
    a_end = int(round(0.10 * N))
    b_end = int(round(0.40 * N))

    def draw() -> int:
        if demand == "UDD":
            return rng.randrange(N)
        r = rng.random()
        if r < 0.52:
            return rng.randrange(0, a_end)
        if r < 0.88:
            return rng.randrange(a_end, b_end)
        return rng.randrange(b_end, N)

    orders = []
    for _ in range(n):
        m = rng.randint(5, 25)
        chosen = set()
        while len(chosen) < m:
            chosen.add(draw())
        orders.append(tuple(sorted(chosen)))
    return Instance(name=f"HW_{demand}_n{n}_C{C}_{k:02d}", C=C, orders=orders,
                    wh=wh, demand=demand, seed=seed)


def instance_class(demand: str, n: int, C: int, count: int = 40,
                   wh: Warehouse | None = None) -> Iterator[Instance]:
    for k in range(count):
        yield generate_instance(demand, n, C, k, wh)


# ------------------------------------------------------------------ I/O ----
def save_instance(inst: Instance, path: str | Path) -> None:
    data = {"name": inst.name, "demand": inst.demand, "C": inst.C,
            "seed": inst.seed, "warehouse": asdict(inst.wh),
            "orders": [list(o) for o in inst.orders]}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def load_instance(path: str | Path) -> Instance:
    with open(path, "r", encoding="utf-8") as f:
        d = json.load(f)
    wh = Warehouse(**d["warehouse"]) if "warehouse" in d else Warehouse()
    return Instance(name=d["name"], C=int(d["C"]),
                    orders=[tuple(o) for o in d["orders"]], wh=wh,
                    demand=d.get("demand", "UDD"), seed=d.get("seed", ""))
