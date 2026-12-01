"""Tests of the engine (obp).  Run with:  python -m pytest -q"""
import random

import pytest

from obp.abhc import abhc
from obp.construct import clarke_wright, fcfs
from obp.exact import solve_exact
from obp.geometry import (Evaluator, Warehouse, tour_largest_gap,
                          tour_s_shape)
from obp.instance import Instance, generate_instance
from obp.local_search import local_search
from obp.methods import run_method, verify
from obp.routes import route_segments
from obp.tabu import tabu_search

WH = Warehouse()


# ------------------------------------------------------------ tour lengths
def test_tour_lengths_by_hand():
    # one item at the front of aisle 1: 2 * 1.0 (in/out) + 2 * 0.5 (depot)
    assert tour_s_shape([1] + [0] * 9, WH) == pytest.approx(3.0)
    assert tour_largest_gap([1] + [0] * 9, WH) == pytest.approx(3.0)
    # two aisles: horizontal 2*1*5 = 10, vertical 2*46 = 92, depot 1
    two = [1, 1] + [0] * 8
    assert tour_s_shape(two, WH) == pytest.approx(103.0)
    assert tour_largest_gap(two, WH) == pytest.approx(103.0)
    # three aisles, one item at the front of each:
    three = [1, 1, 1] + [0] * 7
    # S-shape (k=3 odd): 20 + 2*46 + 2*1 + 1
    assert tour_s_shape(three, WH) == pytest.approx(115.0)
    # largest gap: middle aisle gap = 45 -> 2*(46-45) = 2; 20 + 92 + 2 + 1
    assert tour_largest_gap(three, WH) == pytest.approx(115.0)


# ------------------------------------------------------------- heuristics
@pytest.fixture(scope="module")
def inst():
    return generate_instance("UDD", 20, 30, 0)


@pytest.mark.parametrize("routing", ["s_shape", "largest_gap"])
def test_constructive_and_search_are_feasible_and_monotone(inst, routing):
    ev = Evaluator(inst, routing)
    f, cw = fcfs(ev), clarke_wright(ev)
    f.check(); cw.check()
    assert cw.total <= f.total + 1e-9
    ls = local_search(ev, cw)
    ls.check()
    assert ls.total <= cw.total + 1e-9
    ts = tabu_search(ev, cw, random.Random(1), max_iters=60)
    ts.best.check()
    assert ts.best.total <= cw.total + 1e-9
    ab = abhc(ev, cw, rng=random.Random(1), max_iters=60)
    ab.best.check()
    assert ab.best.total <= cw.total + 1e-9
    verify(ts.best, routing)
    verify(ab.best, routing)


def test_cbd_instance_has_demand_skew():
    inst = generate_instance("CBD", 40, 45, 0)
    aisle0 = sum(1 for o in inst.orders for loc in o if loc < 90)
    total = sum(len(o) for o in inst.orders)
    assert aisle0 / total > 0.35          # class A (52% expected)


@pytest.mark.parametrize("spec", [
    "fcfs", "cw", "ls", "ils2:max_deter=1", "ts:max_iters=40",
    "abhc:max_iters=40", "abhc:attr=lex,max_iters=20",
    "math_ts:max_iters=40,schedule=periodic,period=10",
    "math_abhc:max_iters=40,schedule=stagnation,stagnation=5"])
def test_run_method_rows(inst, spec):
    row = run_method(inst, "s_shape", spec, seed=0)
    assert row["verified"] is True
    assert row["total"] > 0


# ------------------------------------------------------------ exact model
def _partitions(items):
    if not items:
        yield []
        return
    first, rest = items[0], items[1:]
    for p in _partitions(rest):
        for i in range(len(p)):
            yield p[:i] + [[first] + p[i]] + p[i + 1:]
        yield [[first]] + p


def test_exact_matches_brute_force():
    wh = Warehouse(n_aisles=3, slots_per_side=4)
    rng = random.Random(7)
    orders = [tuple(rng.sample(range(wh.n_locations), rng.randint(2, 4)))
              for _ in range(7)]
    tiny = Instance(name="tiny", C=8, orders=orders, wh=wh)
    for routing in ("s_shape", "largest_gap"):
        ev = Evaluator(tiny, routing)
        best = float("inf")
        for part in _partitions(list(range(tiny.n))):
            if all(sum(tiny.sizes[j] for j in b) <= tiny.C for b in part):
                best = min(best, sum(ev.length(frozenset(b)) for b in part))
        sol, info = solve_exact(Evaluator(tiny, routing), routing, time_limit=60)
        assert sol is not None
        assert sol.total == pytest.approx(best)


# ------------------------------------------------------------ drawn routes
# The route drawn by the web interface must have the length used by the algorithms.

@pytest.mark.parametrize("routing", ["s_shape", "largest_gap"])
@pytest.mark.parametrize("demand", ["UDD", "CBD"])
def test_drawn_route_length_matches_evaluator(routing, demand):
    inst = generate_instance(demand, 60, 45, 3)
    ev = Evaluator(inst, routing)
    rng = random.Random(0)
    for _ in range(300):
        batch = rng.sample(range(inst.n), rng.randint(1, 4))
        _, length = route_segments(inst, batch, routing)
        assert length == pytest.approx(ev.length(frozenset(batch)))
