"""Public active-shape slab cache replay and conditional exact gadget oracle."""

import argparse
from functools import cache
from gzip import decompress
from hashlib import sha256
from heapq import heapify, heappop, heappush
import json
from math import prod
import os
from pathlib import Path
import subprocess

from experiments import replay_b337_prune_key_cache as b337
from experiments import replay_prune_session_trace as b182
from experiments import stories_b266_bgv_row_pair as b266
from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/338-prune-key-slabs-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-338-prune-key-slabs.json"
B337_HASH = "61b8e31b3b07846705df570ad02e128b8f4adf03e343091ac0bdcf3b9b851782"
KEY_SOURCE = "backends/rnsckks/keys.go"
KEY_SHA = "5b18fac1d2f5cace10ffcea77d982b53bfef5b34ae9f907deb1a9013f14c8011"
BASIS_SHA = "67349324afc827cd402e4cef545263d421c1e2222932b01eadc887534b05651f"
N, P, WORD = b182.N, b182.P, 8
SLAB = 2*N*WORD
BUDGET = b182.BUDGETS[0]


def digest(value):
    return sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def public_basis(checkout):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    git = ["git", "-C", str(checkout), "show"]
    source = subprocess.check_output([*git, f"{b337.PIN}:{KEY_SOURCE}"], env=env)
    plan = subprocess.check_output([*git, f"{b337.PIN}:{b337.PLAN}"], env=env)
    require(sha256(source).hexdigest() == KEY_SHA and sha256(plan).hexdigest() == b182.PLAN_SHA,
            "Prune source or public working basis changed")
    p = strict_json(plan)["security_exposure"]["working_bootstrap"]["Parameters"]
    require(p["RingDimension"] == N, "wrong public ring size")
    return [p["Q"], p["P"]]


@cache
def slab_count(q):
    return ((q-1)//P+1)*(q+P)


def source_slabs(keys, q_primes, p_primes):
    out = {}
    for shape in sorted(set(keys)):
        gal, q = shape
        axes = (*q_primes[:q], *p_primes)
        coordinates = [(gal, q, row, prime) for row in range((q-1)//P+1) for prime in axes]
        require(len(set(coordinates)) == len(coordinates) == slab_count(q) and
                len(coordinates)*SLAB == b182.payload(q), "slab inventory does not reproduce whole packed key bytes")
        out[shape] = coordinates
    return out


def model_cache(keys, decks, cap):
    require(cap > 0, "slab cache needs room for the active slab")
    base, position, future = [], 0, {}
    for key in keys:
        base.append(position)
        position += len(decks[key])
    span = position
    next_base = [span]*len(keys)
    for i in range(len(keys)-1, -1, -1):
        key = keys[i]
        next_base[i] = future.get(key, span)
        future[key] = base[i]
    rank, heap = {}, []
    miss = hit = eviction = peak = large_miss = large_occurrences = 0
    for i, key in enumerate(keys):
        # Every slab in the same active shape has a next use at its
        # same local offset in the next request for that shape.
        needed = decks[key]
        is_oversize = len(needed) > cap
        if is_oversize:
            large_occurrences += 1
        for local, page in enumerate(needed):
            now = base[i]+local
            nxt = next_base[i]+local if next_base[i] < span else span
            if page in rank:
                hit += 1
            else:
                miss += 1
                if is_oversize:
                    large_miss += 1
                if len(rank) == cap:
                    while True:
                        _, last, evict = heappop(heap)
                        if rank.get(evict, (None, None))[1] == last:
                            del rank[evict]
                            eviction += 1
                            break
            rank[page] = -nxt, now
            heappush(heap, (-nxt, now, page))
            if len(heap) > 4*cap:
                heap = [(*value, resident) for resident, value in rank.items()]
                heapify(heap)
            peak = max(peak, len(rank))
    require(hit+miss == span and eviction+len(rank) == miss and peak <= cap,
            "slab occurrences, resident states or active cap differ")
    return {"requests": len(keys), "slab_occurrences": span, "hits": hit, "misses": miss, "evictions": eviction,
            "upload_bytes": SLAB*miss, "cold_every_occurrence_bytes": SLAB*span,
            "peak_live_key_bytes_including_active": SLAB*peak, "resident_bytes_at_end": SLAB*len(rank),
            "whole_key_oversize_requests": large_occurrences, "uploads_on_those_same_requests": SLAB*large_miss}


def toy_cache_optimum():
    decks = {"A": (0, 1), "B": (2, 3, 4), "C": (5,)}
    operations = tuple("ABCBAAB")
    ordered = tuple(page for key in operations for page in decks[key])
    slots = 3

    @cache
    def optimum(i, residents):
        if i == len(ordered):
            return 0
        item = ordered[i]
        if item in residents:
            return optimum(i+1, residents)
        if len(residents) < slots:
            return 1 + optimum(i+1, residents | {item})
        return 1 + min(optimum(i+1, (residents-{victim}) | {item}) for victim in residents)

    best = optimum(0, frozenset())
    result = model_cache(operations, decks, slots)
    require(result["misses"] == best, "slab next-use differs from exact tiny cache states")
    return {"operations": operations, "pages_per_key": decks, "capacity_slabs": slots, "exact_minimum_misses": best}


def toy_negacyclic(left, right):
    n = len(left)
    out = [0]*n
    for j, a in enumerate(left):
        for k, b in enumerate(right):
            if j+k < n:
                out[j+k] += a*b
            else:
                out[j+k-n] -= a*b
    return out


def toy_accumulator():
    n, q, p = 8, (97, 113, 193), (241, 257)
    moduli = (*q, *p)
    all_sup = prod(p)
    coefficients = [(-1 if j % 2 else 1)*(102451+43541*j) for j in range(n)]
    digits = [[b266.center(v, prod(q[j:j+len(p)])) for v in coefficients] for j in range(0, len(q), len(p))]
    key = [[[(-1)**(r+c+k)*(12397*(c+1)*(r+2)+9119*k*k+31*k) for k in range(n)]
            for c in range(2)] for r in range(len(digits))]
    integer = [[0]*n, [0]*n]
    for digit, row in zip(digits, key, strict=True):
        for c, poly in enumerate(row):
            integer[c] = [a+b for a, b in zip(integer[c], toy_negacyclic(digit, poly), strict=True)]

    @cache
    def roots(prime):
        root = next(pow(g, (prime-1)//(2*n), prime) for g in range(2, prime)
                    if pow(pow(g, (prime-1)//(2*n), prime), n, prime) == prime-1)
        return [pow(root, 2*j+1, prime) for j in range(n)]

    def evaluate(poly, prime):
        return [sum(a*pow(x, i, prime) for i, a in enumerate(poly)) % prime for x in roots(prime)]

    def inverse(values, prime):
        return [sum(a*pow(x, -i, prime) for a, x in zip(values, roots(prime), strict=True))*pow(n, -1, prime) % prime
                for i in range(n)]

    acc_ntt = {mod: [[0]*n, [0]*n] for mod in moduli}
    processed = 0
    for digit, row in zip(digits, key, strict=True):
        for mod in moduli:
            lifted = evaluate(digit, mod)
            # One slab supplies both components at this same row and actual modulus.
            for c, part in enumerate(row):
                packed = evaluate(part, mod)
                acc_ntt[mod][c] = [(v+x*y) % mod for v, x, y in
                                   zip(acc_ntt[mod][c], lifted, packed, strict=True)]
            processed += 1
    accumulators = {mod: [inverse(x, mod) for x in acc_ntt[mod]] for mod in moduli}
    require(all(accumulators[mod] == [[x % mod for x in poly] for poly in integer] for mod in moduli),
            "streamed fixed-digit accumulator differs from independent integer ring sum")
    lowered = []
    for c in range(2):
        divisors = [all_sup//m*pow(all_sup//m, -1, m) for m in p]
        rho = [b266.center(sum(accumulators[m][c][i]*d for m, d in zip(p, divisors, strict=True)), all_sup)
               for i in range(n)]
        result = [[(x-y)*pow(all_sup, -1, m) % m for x, y in zip(accumulators[m][c], rho, strict=True)] for m in q]
        expected = [[((x-b266.center(x, all_sup))//all_sup) % m for x in integer[c]] for m in q]
        require(result == expected, "one final exact centered P lowering")
        lowered.append(result)
    a = all_sup//3
    lower = lambda x: (x-b266.center(x, all_sup))//all_sup
    require(lower(2*a) == 1 and 2*lower(a) == 0, "per-row lowering counterexample")
    return {"n": n, "q": q, "p": p, "digit_limb_widths": [2, 1], "slab_visits": processed,
            "checked_qp_coefficients": len(moduli)*2*n, "checked_lowered_coefficients": len(q)*2*n,
            "accumulator_and_output_digest": digest([[accumulators[m] for m in moduli], lowered]),
            "lower_per_row_counterexample": {"row_values": [a, a], "lower_sum": 1, "sum_lowered_rows": 0}}


def replay(basis):
    require(digest(basis) == BASIS_SHA and len(basis[0]) == 64 and len(basis[1]) == P
            and len(set(basis[0]+basis[1])) == 64+P, "wrong pinned ordered Q/P limbs")
    require(file_sha256(b337.ARCHIVE) == B337_HASH, "B337 comparator changed")
    comparator = strict_json(b337.ARCHIVE.read_bytes())
    raw = decompress(b337.TRACE.read_bytes())
    require(sha256(raw).hexdigest() == comparator["uncompressed_trace_sha256"], "public trace bytes changed")
    traces = strict_json(raw)
    require(set(traces) == set(b182.LABELS) and BUDGET % SLAB == 0, "trace labels or budget changed")
    rows = {}
    for label in b182.LABELS:
        keys = b182.cache_keys(traces[label])
        decks = source_slabs(keys, *basis)
        streamed = model_cache(keys, decks, BUDGET//SLAB)
        before = comparator["models"][label][str(BUDGET)][b337.ACTIVE_NEXT]
        require(streamed["whole_key_oversize_requests"] == before["counters"]["Bypasses"], "different baseline bypass requests")
        qmax = max(q for _, q in keys)
        digit_arrays = N*WORD*slab_count(qmax)
        accumulator = SLAB*(qmax+P)
        rows[label] = {
            "whole_key_active_next_use": before,
            "slab_stream_active_next_use": streamed,
            "saved_upload_bytes": before["counters"]["UploadBytes"]-streamed["upload_bytes"],
            "distinct_slab_cache_identities": sum(len(x) for x in decks.values()),
            "outside_key_cap": {"maximum_q_limbs": qmax, "maximum_pinned_full_digit_bytes": digit_arrays,
                                "maximum_pinned_decomposition_source_scratch_bytes": N*WORD*min(qmax, P),
                                "maximum_qp_accumulator_bytes": accumulator,
                                "maximum_p_centered_lowering_scratch_bytes": N*WORD*P,
                                "raw_active_shape_key_bytes_if_all_distinct_views_materialized": sum(len(d) for d in decks.values())*SLAB,
                                "possible_one_slab_host_staging_bytes": SLAB,
                                "logical_dispatches_if_one_slab_per_kernel": streamed["slab_occurrences"]},
        }
    source_cache_bound = {}
    for label in traces:
        largest = {}
        for g, q in b182.cache_keys(traces[label]):
            largest[g] = max(q, largest.get(g, 0))
        source_cache_bound[label] = sum(b182.payload(x) for x in largest.values())
    chief = rows[b182.STOCK]
    baseline = chief["whole_key_active_next_use"]["counters"]["UploadBytes"]
    required_upload = baseline*19//20
    passes = (chief["slab_stream_active_next_use"]["upload_bytes"] <= required_upload and
              all(v["saved_upload_bytes"] >= 0 for v in rows.values()))
    return {"schema": "mollu/batch-338/prune-key-slabs/v1", "prune_source_revision": b337.PIN,
            "pinned_keys_source_sha256": KEY_SHA, "working_basis": basis, "public_plan_sha256": b182.PLAN_SHA,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in (SPEC, Path(__file__), b337.ARCHIVE)},
            "key_payload_cap": BUDGET, "slab_key_payload_bytes": SLAB, "capacity_slabs": BUDGET//SLAB,
            "modeled_original_source_caps_coefficients_once_per_galois": source_cache_bound,
            "primary_material_gain_gate": passes, "primary_max_upload_bytes_at_five_percent_gain": required_upload,
            "primary_additional_slab_hits_needed": max(
                0, (chief["slab_stream_active_next_use"]["upload_bytes"] - required_upload + SLAB - 1)//SLAB),
            "public_trace_results": rows, "exact_small_accumulator": toy_accumulator(),
            "small_unit_paging_reference": toy_cache_optimum()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prune-checkout", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    require(args.prune_checkout is not None or args.verify, "need the pinned Prune public basis")
    basis = public_basis(args.prune_checkout) if args.prune_checkout else strict_json(ARCHIVE.read_bytes())["working_basis"]
    output = json.dumps(replay(basis), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B338 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
