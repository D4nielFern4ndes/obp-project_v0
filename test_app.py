"""Tests of the web interface helpers: spreadsheet import and picking list.
Run with:  python -m pytest -q"""
import io
import json
import random
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from obp.geometry import Evaluator  # noqa: E402
from obp.instance import generate_instance, load_instance  # noqa: E402
from obp.methods import run_method  # noqa: E402
from webapp.importer import (ImportProblem, parse_orders, read_table, template_csv,  # noqa: E402
                             to_instance_json)
from webapp.picking import pick_sequence  # noqa: E402


def _instance(js):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        f.write(js)
    return load_instance(f.name)


def test_template_round_trip_and_solve():
    ids, orders, st = parse_orders(read_table("modele.csv", template_csv()))
    assert ids == ["C-001", "C-002", "C-003"] and st["items"] == 9 and st["max_aisle"] == 9
    inst = _instance(to_instance_json("modele", ids, orders, 45, 10, 45))
    assert inst.n == 3 and inst.sizes == [3, 4, 2]
    # aisle 2, left, slot 14 -> location (2-1)*90 + 0*45 + 13
    assert inst.orders[0][0] == 90 + 13
    row = run_method(inst, "s_shape", "ts", seed=0)
    assert row["verified"]


def test_excel_english_headers_duplicates_and_default_side():
    df = pd.DataFrame({"Order": [7, 7, 7, 8], "Aisle": [1, 1, 3, 2], "Slot": [5, 5, 9, 1]})
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    ids, orders, st = parse_orders(read_table("orders.xlsx", buf.getvalue()))
    assert ids == ["7", "8"] and st["duplicates"] == 1 and st["max_size"] == 2
    assert all(side == 0 for o in orders for _, side, _ in o)
    js = json.loads(to_instance_json("x", ids, orders, 30, 3, 10))
    assert js["warehouse"]["n_aisles"] == 3 and js["order_ids"] == ids


def test_readable_errors():
    with pytest.raises(ImportProblem, match="Colonnes introuvables"):
        parse_orders(pd.DataFrame({"commande": [1], "rayon": [2]}))
    with pytest.raises(ImportProblem, match="illisible"):
        parse_orders(pd.DataFrame({"commande": [1, 1], "allée": [2, "x"], "emplacement": [3, 4]}))
    with pytest.raises(ImportProblem, match="illisible"):
        parse_orders(pd.DataFrame({"commande": [1], "allée": [2], "côté": ["haut"], "emplacement": [3]}))


# ------------------------------------------------------------ picking list
# The picking list visits every location of a tour once, in walking order.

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
