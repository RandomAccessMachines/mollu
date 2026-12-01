"""Exact small-instance planning for public two-role CKKS slot schedules."""

import itertools
import json
from collections import deque
from dataclasses import asdict, dataclass

from experiments.finite import apply_diagonals, fusion_fixture


@dataclass(frozen=True)
class Plan:
    splits: tuple[tuple[int, int, int], ...]
    rotations: int
    keys: tuple[int, ...]


def direct_plan(n, support, baby_offsets):
    splits = tuple((k, b, (k - b) % n) for k, b in zip(support, baby_offsets, strict=True))
    baby = {b for _, b, _ in splits} - {0}
    giant = {g for _, _, g in splits} - {0}
    return Plan(splits, len(baby) + len(giant), tuple(sorted(baby | giant)))


def stage_plans(n, support, family, max_assignments=1_000_000):
    """Keep the best local plan for every exact direct-key set."""
    if n < 1 or n & (n - 1):
        raise ValueError("expected a positive power-of-two slot count")
    support = tuple(sorted({k % n for k in support}))
    match family:
        case "canonical" | "rebased":
            steps = (1 << exponent for exponent in range(n.bit_length()))
            origins = range(n) if family == "rebased" else (0,)
            choices = (
                tuple((k % width + origin) % n for k in support)
                for width in steps for origin in origins
            )
        case "arbitrary":
            if n ** len(support) > max_assignments:
                raise ValueError("arbitrary split search exceeds the assignment budget")
            choices = itertools.product(range(n), repeat=len(support))
        case _:
            raise ValueError(f"unknown plan family {family!r}")

    best = {}
    for babies in choices:
        plan = direct_plan(n, support, babies)
        current = best.get(plan.keys)
        if current is None or (plan.rotations, plan.splits) < (current.rotations, current.splits):
            best[plan.keys] = plan
    return tuple(best.values())


def shared_composite_plan(n, plan, available_keys):
    """Score one deterministic BFS rotation tree and independent giant paths."""
    steps = sorted({k % n for k in available_keys} - {0})
    incoming = {0: (0, 0)}
    work = deque([0])
    while work:
        parent = work.popleft()
        for k in steps:
            child = (parent + k) % n
            if child not in incoming:
                incoming[child] = (parent, k)
                work.append(child)

    def path(target):
        edges = []
        while target:
            parent, k = incoming[target]
            edges.append((target, k))
            target = parent
        return edges

    babies = {b for _, b, _ in plan.splits}
    giants = {g for _, _, g in plan.splits}
    if not (babies | giants) <= incoming.keys():
        return None
    baby_edges = {edge for b in babies for edge in path(b)}
    giant_edges = [edge for g in giants for edge in path(g)]
    used_keys = {k for _, k in (*baby_edges, *giant_edges)}
    return Plan(plan.splits, len(baby_edges) + len(giant_edges), tuple(sorted(used_keys)))


def apply_splits(diagonals, vector, modulus, plan):
    """Evaluate the unrounded grouped specification with explicit offset pairs."""
    n = len(vector)
    groups = {}
    for k, b, g in plan.splits:
        values = groups.setdefault(g, [0] * n)
        mask = diagonals[k]
        for i in range(n):
            values[i] += mask[(i - g) % n] * vector[(i + b) % n]
    return [sum(values[(i + g) % n] for g, values in groups.items()) % modulus for i in range(n)]


@dataclass(frozen=True)
class Point:
    rotations: int
    added_key_bytes: int
    demand: tuple[int, ...]
    plans: tuple[Plan, ...]


def optimize(n, stages, price, cached=None, max_transitions=2_000_000):
    """Return one witness per nondominated (rotations, incremental key bytes) point.

    Stages supply an input level and a finite tuple of valid plans. Price is
    indexed by demand (0 means absent, otherwise level + 1). Cached offsets
    are assigned their available levels. A maximum-level key serves below it.
    """
    if n < 1 or not price or price[0] != 0 or any(a > b for a, b in itertools.pairwise(price)):
        raise ValueError("expected a positive slot count and nondecreasing prices from zero")

    initial = [0] * n
    for k, level in (cached or {}).items():
        if not 0 <= level < len(price) - 1:
            raise ValueError("cached key level outside the price profile")
        if k % n:
            initial[k % n] = max(initial[k % n], level + 1)
    initial_cost = sum(price[d] for d in initial)
    # Preserve key identities: equal current bytes do not imply equal future
    # costs. An exact-demand collision does permit dropping more rotations.
    states = {tuple(initial): (0, ())}
    transitions = 0
    for level, options in stages:
        if not 0 <= level < len(price) - 1:
            raise ValueError("stage level outside the price profile")
        transitions += len(states) * len(options)
        if transitions > max_transitions:
            raise ValueError("joint search exceeds the transition budget")
        demand = level + 1
        following = {}
        for current, (rotations, prefix) in states.items():
            for plan in options:
                joined = list(current)
                for k in plan.keys:
                    joined[k] = max(joined[k], demand)
                joined = tuple(joined)
                total = rotations + plan.rotations
                if joined not in following or total < following[joined][0]:
                    following[joined] = (total, (*prefix, plan))
        states = following

    scored = sorted(
        (
            Point(rotations, sum(price[d] for d in demand) - initial_cost, demand, plans)
            for demand, (rotations, plans) in states.items()
        ),
        key=lambda point: (point.rotations, point.added_key_bytes, point.demand),
    )
    frontier = []
    for point in scored:
        if not frontier or point.added_key_bytes < frontier[-1].added_key_bytes:
            frontier.append(point)
    return frontier


def check_semantics(n, support, plan):
    q = 31
    diagonals = {k: [(i * i + k + 1) % q for i in range(n)] for k in support}
    vector = [(2 * i + i * i + 3) % q for i in range(n)]
    expected = apply_diagonals(diagonals, vector, q)
    if apply_splits(diagonals, vector, q, plan) != expected:
        raise AssertionError("split evaluation disagrees with direct output")


def report():
    price = (0, 80, 120, 180, 260)
    n, q, masks, _, vector = fusion_fixture()
    cached = {1: 3, 5: 3, 9: 3}
    zero_free = {}
    for family in ("canonical", "rebased", "arbitrary"):
        frontier = optimize(n, [(3, stage_plans(n, masks, family))], price, cached)
        for point in frontier:
            if apply_splits(masks, vector, q, point.plans[0]) != apply_diagonals(masks, vector, q):
                raise AssertionError("zero-free fixture changed semantics")
        zero_free[family] = [asdict(point) for point in frontier]

    n = 8
    support = (0, 1, 2)
    supplied = direct_plan(n, support, (1, 1, 1))
    shared = direct_plan(n, support, (0, 0, 1))
    for plan in (supplied, shared):
        check_semantics(n, support, plan)

    zero_active = {"supplied": asdict(supplied), "shared_offset": asdict(shared)}
    for family in ("canonical", "rebased", "arbitrary"):
        frontier = optimize(n, [(3, stage_plans(n, support, family))], price)
        for point in frontier:
            check_semantics(n, support, point.plans[0])
        zero_active[family] = [asdict(point) for point in frontier]
    diagonal = direct_plan(n, support, support)
    zero_active["shared_baby_path_key_1"] = asdict(shared_composite_plan(n, diagonal, (1,)))

    def graph(supports, family):
        levels = (3, 2)
        local = [(level, stage_plans(n, s, family)) for level, s in zip(levels, supports, strict=True)]
        greedy = [(level, (min(plans, key=lambda p: (p.rotations, len(p.keys), p.keys, p.splits)),))
                  for level, plans in local]
        frontier = optimize(n, local, price)
        for point in frontier:
            for s, plan in zip(supports, point.plans, strict=True):
                check_semantics(n, s, plan)
        return {
            "greedy": asdict(optimize(n, greedy, price)[0]),
            "joint": [asdict(point) for point in frontier],
        }

    tradeoff_supports = ((0, 1, 2), (0, 2))
    tradeoff = {
        family: graph(tradeoff_supports, family)
        for family in ("canonical", "rebased", "arbitrary")
    }
    chain = []
    for level, stage_support in zip((3, 2), tradeoff_supports, strict=True):
        direct = direct_plan(n, stage_support, stage_support)
        composite = shared_composite_plan(n, direct, (1,))
        if composite is None:
            raise AssertionError("stride-one composite fixture is unreachable")
        chain.append((level, (composite,)))
    tradeoff["shared_baby_paths_key_1"] = [asdict(point) for point in optimize(n, chain, price)]

    return {
        "price_by_demand_model_bytes": price,
        "zero_free_16": zero_free,
        "zero_active_8": zero_active,
        "graph_same_rotations": {
            family: graph(((1, 3), (0, 3)), family)
            for family in ("canonical", "rebased", "arbitrary")
        },
        "graph_pareto_tradeoff": tradeoff,
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
