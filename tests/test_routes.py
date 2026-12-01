"""The route drawn by the web interface must have the length used by the algorithms."""
import random

import pytest

from obp.geometry import Evaluator
from obp.routes import route_segments
from obp.instance import generate_instance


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
