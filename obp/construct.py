"""Constructive heuristics: FCFS and the savings algorithm C&W(ii)."""
from __future__ import annotations

from .geometry import Evaluator
from .solution import Solution


def fcfs(ev: Evaluator) -> Solution:
    """First-come-first-served: orders are taken by index and added to the
    current batch while capacity allows, otherwise a new batch is opened.
    Instance orders come in random order, so this is a random solution."""
    inst = ev.inst
    batches, cur, load = [], [], 0
    for j in range(inst.n):
        c = inst.sizes[j]
        if load + c <= inst.C:
            cur.append(j)
            load += c
        else:
            batches.append(cur)
            cur, load = [j], c
    if cur:
        batches.append(cur)
    return Solution(ev, batches)


def clarke_wright(ev: Evaluator) -> Solution:
    """Savings algorithm with recalculation, C&W(ii) (Elsayed & Unal, 1989).

    Every order starts as its own cluster.  The saving of merging clusters a
    and b is ``l_a + l_b - l_(a u b)``.  The feasible pair with the largest
    positive saving is merged and the savings involving the new cluster are
    recalculated.  Stops when no feasible pair has a positive saving.
    (Agglomerative reading of C&W(ii); see README, 'Assumptions'.)
    """
    inst = ev.inst
    C, sizes = inst.C, inst.sizes
    clusters = {j: frozenset([j]) for j in range(inst.n)}
    loads = {j: sizes[j] for j in range(inst.n)}
    lens = {j: ev.length(clusters[j]) for j in range(inst.n)}

    def saving(a: int, b: int) -> float:
        return lens[a] + lens[b] - ev.length(clusters[a] | clusters[b])

    sav = {}
    ids = sorted(clusters)
    for x in range(len(ids)):
        for y in range(x + 1, len(ids)):
            a, b = ids[x], ids[y]
            if loads[a] + loads[b] <= C:
                sav[(a, b)] = saving(a, b)

    next_id = inst.n
    while sav:
        (a, b), s = max(sav.items(), key=lambda kv: (kv[1], -kv[0][0], -kv[0][1]))
        if s <= 1e-9:
            break
        new = next_id
        next_id += 1
        clusters[new] = clusters[a] | clusters[b]
        loads[new] = loads[a] + loads[b]
        lens[new] = ev.length(clusters[new])
        for old in (a, b):
            del clusters[old], loads[old], lens[old]
        for key in [k for k in sav if a in k or b in k]:
            del sav[key]
        for c in clusters:
            if c != new and loads[c] + loads[new] <= C:
                sav[(c, new)] = saving(c, new)       # c < new always
    return Solution(ev, list(clusters.values()))
