"""The picking list visits every location of a tour once, in walking order."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from obp.geometry import Evaluator  # noqa: E402
from obp.instance import generate_instance  # noqa: E402
from webapp.picking import pick_sequence  # noqa: E402


def test_every_location_once_and_full_length():
    rng = random.Random(1)
    for demand in ("UDD", "CBD"):
        inst = generate_instance(demand, 40, 45, 2)
        for routing in ("s_shape", "largest_gap"):
            ev = Evaluator(inst, routing)
            for _ in range(30):
                k = rng.randint(1, 4)
                batch = rng.sample(range(inst.n), k)
                if sum(inst.sizes[j] for j in batch) > inst.C:
                    continue
                stops = pick_sequence(inst, batch, routing)
                locs = {loc for j in batch for loc in inst.orders[j]}
                assert sorted(s["loc"] for s in stops) == sorted(locs)
                assert [s["step"] for s in stops] == list(range(1, len(stops) + 1))
                walked = [s["walked"] for s in stops]
                assert walked == sorted(walked)
                assert abs(stops[0]["total"] - ev.length(frozenset(batch))) < 1e-6


def test_custom_warehouse_routes_and_methods():
    from obp.geometry import Warehouse
    from obp.methods import run_method
    from obp.routes import route_segments
    for aisles, slots in ((2, 10), (6, 30), (20, 60)):
        inst = generate_instance("CBD", 25, 45, 1, wh=Warehouse(n_aisles=aisles, slots_per_side=slots))
        for routing in ("s_shape", "largest_gap"):
            ev = Evaluator(inst, routing)
            for spec in ("cw", "ts"):
                row, sol = run_method(inst, routing, spec, seed=0, return_solution=True)
                assert row["verified"]
                for b in sol.nonempty():
                    _, drawn = route_segments(inst, sorted(b), routing)
                    assert abs(drawn - ev.length(frozenset(b))) < 1e-6
                    stops = pick_sequence(inst, sorted(b), routing)
                    assert len(stops) == len({loc for j in b for loc in inst.orders[j]})
