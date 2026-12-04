"""Verify the fixed-group slab model by interval overlap and direct lowering."""

from collections import Counter, defaultdict, deque
from gzip import decompress
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def require(check, detail):
    if not check:
        raise ValueError(detail)


def interval_optimum(requests, slabs, cap):
    """Count accepted consecutive-demand intervals, grouped by finishing gadget."""
    future = defaultdict(deque)
    for i, key in enumerate(requests):
        future[key].append(i)
    active, space, hits = Counter(), 0, 0
    for i, key in enumerate(requests):
        ending = active.pop(i, 0)
        hits += ending
        space -= ending
        require(future[key].popleft() == i, "inconsistent future demand")
        end = future[key][0] if future[key] else len(requests)
        active[end] += slabs[key]
        space += slabs[key]
        while space > cap:
            last = max(active)
            discarded = min(active[last], space-cap)
            active[last] -= discarded
            if active[last] == 0:
                active.pop(last)
            space -= discarded
    return hits, sum(slabs[k] for k in requests)-hits


def tiny_optimum(requests, sizes, cap):
    """Forward dynamic programming over all feasible persistent exit sets."""
    best = {frozenset(): 0}
    for key in requests:
        demand = {(key, page) for page in range(sizes[key])}
        candidates = {}
        for old, accumulated in best.items():
            cost = accumulated + len(demand-old)
            union = old | demand
            for n in range(min(cap, len(union))+1):
                for keep in combinations(union, n):
                    state = frozenset(keep)
                    candidates[state] = min(cost, candidates.get(state, cost))
        best = candidates
    return min(best.values())


def signed_lowered_digest(order):
    q, p = (17, 41, 97), (113, 193)
    product = p[0]*p[1]
    digits = ((3, -2), (-4, 5))
    accumulators = {m: [[0, 0] for _ in range(2)] for m in (*q, *p)}
    direct = [[0, 0] for _ in range(2)]
    for r, m in order:
        a, b = digits[r]
        for c in range(2):
            e = 1210 + 3011*r + 5741*c
            f = -1163 + 731*r + 1019*c
            parts = a*e - b*f, a*f + b*e
            for i, value in enumerate(parts):
                accumulators[m][c][i] = (accumulators[m][c][i] + value) % m
                if m == q[0]:
                    direct[c][i] += value
    require(all(accumulators[m] == [[x % m for x in poly] for poly in direct] for m in (*q, *p)),
            "signed reordered QP sum differs")
    # This floor form is the quotient after removal of the centered P representative.
    output = [[[(x + product//2)//product % m for x in poly] for m in q] for poly in direct]
    return sha256(json.dumps(output, separators=(",", ":")).encode()).hexdigest()


def main():
    directory = ROOT / "benchmarks"
    replay = json.loads((directory / "batch-339-prune-batch-slabs.json").read_text())
    trace = json.loads(decompress((directory / "prune-pinned-session-key-traces.json.gz").read_bytes()))
    slab_bytes, payload = replay["slab_bytes"], replay["held_and_active_cap_bytes"]
    require((slab_bytes, payload) == (4194304, 768 << 20), "changed page geometry")
    cap = payload//slab_bytes - 1
    relaxed_stock = None
    for name, accesses in trace.items():
        requests = [(a["galois"], a["q_limbs"]) for a in accesses]
        sizes = {(g, q): ((q+15)//16)*(q+16) for g, q in set(requests)}
        hits, misses = interval_optimum(requests, sizes, cap)
        row = replay["trace_results"][name]
        require((hits, misses, misses*slab_bytes) == (row["hits"], row["misses"], row["modeled_upload_bytes"]),
                "independent interval optimum differs from B339")
        if name == "archived_stock":
            _, relaxed_misses = interval_optimum(requests, sizes, cap+1)
            relaxed_stock = relaxed_misses*slab_bytes
    stock = replay["trace_results"]["archived_stock"]
    require(stock["whole_key_b337_upload_bytes"] == 7306959912960 and
            stock["modeled_upload_bytes"] - stock["fixed_slab_b338_upload_bytes"] == 395*slab_bytes and
            20*stock["modeled_upload_bytes"] > 19*stock["whole_key_b337_upload_bytes"], "stock gate differs")
    require(relaxed_stock == 6958128037888 and 20*relaxed_stock > 19*stock["whole_key_b337_upload_bytes"],
            "the favorable transient-slot relaxation changed")
    toy = replay["tiny_exhaustive_batch"]
    cap = toy["cap"]-1
    expected = toy["exact_batch_misses"]
    require(interval_optimum(toy["ops"], toy["sizes"], cap)[1] == tiny_optimum(toy["ops"], toy["sizes"], cap) == expected,
            "interval model differs from independent feasible-state enumeration")
    toy_phase = replay["exact_permuted_gadget"]
    require(signed_lowered_digest(toy_phase["ordinary"]) == signed_lowered_digest(toy_phase["resident_first"])
            == toy_phase["lowered_output_sha256"], "reordered signed gadget output differs")
    print("Verified the three fixed-group optima, relaxed 192-slot bound, stock gate and gadget example in B339")


if __name__ == "__main__":
    main()
