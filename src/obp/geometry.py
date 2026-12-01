"""Warehouse geometry, routing strategies and the cached batch evaluator.

Location model
--------------
A location id is ``aisle * 2 * S + side * S + y`` with ``S = slots_per_side``.
Both sides of an aisle at the same depth ``y`` are reached from the same point
of the aisle, so only ``(aisle, y)`` matters for the tour length.  The items of
a batch are stored as one integer bit-mask per aisle (bit ``y`` set when some
item is at depth ``y``), which makes merging the orders of a batch a few ORs.

Distances (defaults follow Section 6.1 of Henn & Waescher 2012)
---------------------------------------------------------------
* aisle length between the two cross-aisles: ``h = 1 + 44 + 1 = 46`` LU
  (1 LU to leave the first/last slot, 45 slots of 1 LU each);
* distance between adjacent aisles: 5 LU;
* the depot is below the front cross-aisle of aisle 0 (0.5 LU), so every
  non-empty tour pays ``2 * depot_offset`` extra.

These are *assumptions of this implementation*; document them in the report.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, FrozenSet, List, Sequence, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from .instance import Instance


@dataclass(frozen=True)
class Warehouse:
    n_aisles: int = 10
    slots_per_side: int = 45
    slot_length: float = 1.0
    first_offset: float = 1.0     # front cross-aisle -> position of first slot
    exit_offset: float = 1.0      # position of last slot -> rear cross-aisle
    aisle_spacing: float = 5.0    # horizontal distance between adjacent aisles
    depot_offset: float = 0.5     # depot -> front cross-aisle

    @property
    def n_locations(self) -> int:
        return self.n_aisles * 2 * self.slots_per_side

    @property
    def aisle_length(self) -> float:
        """Distance ``h`` between the front and the rear cross-aisle."""
        return (self.first_offset + (self.slots_per_side - 1) * self.slot_length
                + self.exit_offset)

    def locate(self, loc: int) -> Tuple[int, int]:
        """Return ``(aisle, y_index)`` of a location id."""
        aisle, rest = divmod(loc, 2 * self.slots_per_side)
        return aisle, rest % self.slots_per_side

    def position(self, y_index: int) -> float:
        """Distance from the front cross-aisle to the pick point of depth y."""
        return self.first_offset + y_index * self.slot_length


# --------------------------------------------------------------------------
# Routing strategies.  ``masks[a]`` is the depth bit-mask of aisle ``a``.
# --------------------------------------------------------------------------
def tour_s_shape(masks: Sequence[int], wh: Warehouse) -> float:
    k = 0
    last = -1
    last_mask = 0
    for a, m in enumerate(masks):
        if m:
            k += 1
            last = a
            last_mask = m
    if k == 0:
        return 0.0
    h = wh.aisle_length
    horizontal = 2.0 * last * wh.aisle_spacing
    if k % 2 == 0:
        vertical = k * h
    else:
        # last aisle is entered and left from the front cross-aisle
        far = wh.position(last_mask.bit_length() - 1)
        vertical = (k - 1) * h + 2.0 * far
    return horizontal + vertical + 2.0 * wh.depot_offset


def _largest_gap(mask: int, wh: Warehouse) -> float:
    """Largest gap of an aisle, end gaps (to the cross-aisles) included."""
    h = wh.aisle_length
    prev = 0.0
    gap = 0.0
    m = mask
    while m:
        low = m & -m
        pos = wh.position(low.bit_length() - 1)
        if pos - prev > gap:
            gap = pos - prev
        prev = pos
        m ^= low
    if h - prev > gap:
        gap = h - prev
    return gap


def tour_largest_gap(masks: Sequence[int], wh: Warehouse) -> float:
    """Largest-gap routing.

    Convention (document it in the report): the leftmost and rightmost aisles
    with items are fully traversed; every other aisle with items costs
    ``2 * (h - largest_gap)``; if only ONE aisle has items it is entered and
    left from the front cross-aisle (cost ``2 * farthest item``).
    """
    aisles = [a for a, m in enumerate(masks) if m]
    k = len(aisles)
    if k == 0:
        return 0.0
    h = wh.aisle_length
    horizontal = 2.0 * aisles[-1] * wh.aisle_spacing
    if k == 1:
        vertical = 2.0 * wh.position(masks[aisles[0]].bit_length() - 1)
    else:
        vertical = 2.0 * h
        for a in aisles[1:-1]:
            vertical += 2.0 * (h - _largest_gap(masks[a], wh))
    return horizontal + vertical + 2.0 * wh.depot_offset


ROUTINGS = {"s_shape": tour_s_shape, "largest_gap": tour_largest_gap}


# --------------------------------------------------------------------------
class Evaluator:
    """Tour length of a batch (``frozenset`` of order ids) with a cache.

    One evaluator per (instance, run) so that CPU times are comparable: a
    shared cache would favour whichever method runs last.
    """

    def __init__(self, inst: "Instance", routing: str = "s_shape",
                 cache_limit: int = 2_000_000) -> None:
        if routing not in ROUTINGS:
            raise ValueError(f"unknown routing '{routing}' (use {list(ROUTINGS)})")
        self.inst = inst
        self.routing = routing
        self._fn = ROUTINGS[routing]
        self._pairs = inst.order_pairs
        self._n_aisles = inst.wh.n_aisles
        self._wh = inst.wh
        self._cache: Dict[FrozenSet[int], float] = {}
        self._cache_limit = cache_limit
        self.n_evals = 0  # cache misses = real tour computations

    def length(self, batch: FrozenSet[int]) -> float:
        if not batch:
            return 0.0
        v = self._cache.get(batch)
        if v is None:
            masks: List[int] = [0] * self._n_aisles
            for j in batch:
                for a, m in self._pairs[j]:
                    masks[a] |= m
            v = self._fn(masks, self._wh)
            if len(self._cache) >= self._cache_limit:
                self._cache.clear()
            self._cache[batch] = v
            self.n_evals += 1
        return v

    def clear_cache(self) -> None:
        self._cache.clear()
