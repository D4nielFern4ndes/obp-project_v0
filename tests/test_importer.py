"""Spreadsheet import: one row per item -> an instance the methods can solve."""
import io
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from obp.instance import load_instance  # noqa: E402
from obp.methods import run_method  # noqa: E402
from webapp.importer import (ImportProblem, parse_orders, read_table, template_csv,  # noqa: E402
                             to_instance_json)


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
