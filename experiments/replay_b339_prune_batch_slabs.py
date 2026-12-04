"""Replay resident-first gadget demands with one charged slab scratch slot."""

import argparse
from functools import cache
from gzip import decompress
from hashlib import sha256
from itertools import combinations
import json
from math import prod
from pathlib import Path

from experiments import replay_b338_prune_key_slabs as b338
from experiments import replay_prune_session_trace as b182
from experiments import replay_b337_prune_key_cache as b337
from experiments import stories_b266_bgv_row_pair as b266
from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/339-prune-batch-slabs-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-339-prune-batch-slabs.json"
B338_HASH = "decc8970e7184f52e27329536683a9b263a525edcb5b322a8219d24f23a236f0"


def replay_grouped(ops, sizes, cap):
    require(cap > 0, "need a charged scratch slot")
    persistent = cap-1
    next_group = [len(ops)]*len(ops)
    upcoming = {}
    for i in range(len(ops)-1, -1, -1):
        key = ops[i]
        next_group[i] = upcoming.get(key, len(ops))
        upcoming[key] = i
    held = {}
    hits = misses = evictions = peak = scratch_uses = 0
    for i, key in enumerate(ops):
        upcoming[key] = next_group[i]
        before = held.get(key, ())
        hits += len(before)
        misses += sizes[key]-len(before)

        # Each shape has one next gadget index shared by all its slabs.
        # Each tuple of local ordinals is already in row/actual-limb order.
        held_here = {**held, key: tuple(range(sizes[key]))}
        selected = {}
        room = persistent
        for shape in sorted(held_here, key=lambda k: (upcoming[k], k)):
            take = held_here[shape][:room]
            if take:
                selected[shape] = take
                room -= len(take)

        # First consume all hits. Then drop unselected old pages, and
        # either retain or release each uploaded lane after its use.
        new_live = sum(len(set(entries).intersection(selected.get(shape, ()))) for shape, entries in held.items())
        evictions += sum(map(len, held.values()))-new_live
        taken = set(selected.get(key, ()))
        for j in range(sizes[key]):
            if j in before:
                continue
            peak = max(peak, new_live+1)
            if j in taken:
                new_live += 1
            else:
                scratch_uses += 1
        require(new_live == sum(map(len, selected.values())) <= persistent and peak <= cap,
                "an exit state could not be realized with the charged scratch")
        peak = max(peak, new_live)
        held = selected
    return {"hits": hits, "misses": misses, "evicted_old_residents": evictions, "one_use_uploaded_slabs": scratch_uses,
            "slab_occurrences": hits+misses, "persistent_slots": persistent,
            "peak_slots_including_active": peak, "end_slots": sum(map(len, held.values()))}


def exact_batch_oracle():
    sizes, ops, cap = {"A": 3, "B": 4, "C": 2}, tuple("ABCBAAABAC"), 4
    demands = [frozenset((key, j) for j in range(sizes[key])) for key in ops]

    @cache
    def minimum(i, held):
        if i == len(ops):
            return 0
        union = held | demands[i]
        return len(demands[i]-held) + min(
            minimum(i+1, frozenset(end)) for sz in range(min(len(union), cap-1)+1) for end in combinations(union, sz)
        )

    optimum = minimum(0, frozenset())
    observed = replay_grouped(ops, sizes, cap)
    require(observed["misses"] == optimum and observed["peak_slots_including_active"] == cap,
            "nearest group reuse differs from the tiny exact exit-state optimum")
    decks = {key: [(key, j) for j in range(size)] for key, size in sizes.items()}
    fixed = b338.model_cache(ops, decks, cap)["misses"]
    return {"ops": ops, "sizes": sizes, "cap": cap, "exact_batch_misses": optimum,
            "nearest_group_misses": observed["misses"], "fixed_order_misses": fixed}


def exact_permuted_arithmetic():
    q, p, n = (17, 41, 97), (113, 193), 2
    terms = {}
    integer = [[0]*n for c in range(2)]
    for row, digit in enumerate(([3, -2], [-4, 5])):
        for c in range(2):
            key = [1210+3011*row+5741*c, -1163+731*row+1019*c]
            contribution = b338.toy_negacyclic(digit, key)
            integer[c] = [a+b for a, b in zip(integer[c], contribution, strict=True)]
            for m in (*q, *p):
                terms[row, m, c] = [x % m for x in contribution]
    ordinary = [(r, m) for r in range(2) for m in (*q, *p)]
    resident = {(0, 193), (1, 17), (1, 113)}
    chosen = [s for s in ordinary if s in resident] + [s for s in ordinary if s not in resident]
    require(chosen != ordinary and sorted(chosen) == sorted(ordinary), "arbitrary term order was not exercised")

    acc = {(m, c): [0]*n for m in (*q, *p) for c in range(2)}
    for r, m in chosen:
        for c in range(2):
            acc[m, c] = [(a+b) % m for a, b in zip(acc[m, c], terms[r, m, c], strict=True)]
    require(all(acc[m, c] == [x % m for x in integer[c]] for m in (*q, *p) for c in range(2)),
            "resident-first accumulation differs before lowering")
    modulus = prod(p)
    weights = [modulus//m*pow(modulus//m, -1, m) for m in p]
    output = []
    for c in range(2):
        rho = [b266.center(sum(acc[m, c][j]*w for m, w in zip(p, weights, strict=True)), modulus)
               for j in range(n)]
        exact = [[((x-b266.center(x, modulus))//modulus) % m for x in integer[c]] for m in q]
        emitted = [[(x-y)*pow(modulus, -1, m) % m for x, y in zip(acc[m, c], rho, strict=True)] for m in q]
        require(exact == emitted, "resident-first one-final-lowering differs")
        output.append(emitted)
    return {"ordinary": ordinary, "resident_first": chosen, "lowered_output_sha256": b338.digest(output)}


def replay():
    require(file_sha256(b338.ARCHIVE) == B338_HASH, "B338 archived basis or receipt changed")
    prior = strict_json(b338.ARCHIVE.read_bytes())
    basis = prior["working_basis"]
    require(b338.digest(basis) == b338.BASIS_SHA, "wrong public ordered Q/P geometry")
    raw = decompress(b337.TRACE.read_bytes())
    require(sha256(raw).hexdigest() == "3dc58c843b815256b9451ce0d8773fa04344a837cb887e60deb85d649bd019d5",
            "changed B182 public trace")
    traces = strict_json(raw)
    rows = {}
    for label in b182.LABELS:
        keys = b182.cache_keys(traces[label])
        decks = b338.source_slabs(keys, *basis)
        run = replay_grouped(keys, {k: len(v) for k, v in decks.items()}, prior["capacity_slabs"])
        fixed = prior["public_trace_results"][label]["slab_stream_active_next_use"]
        whole = prior["public_trace_results"][label]["whole_key_active_next_use"]["counters"]["UploadBytes"]
        require(run["slab_occurrences"] == fixed["slab_occurrences"], "requested slab multiset changed")
        upload = b338.SLAB*run["misses"]
        peak = b338.SLAB*run["peak_slots_including_active"]
        rows[label] = {**run, "modeled_upload_bytes": upload, "peak_live_key_bytes": peak,
                       "logical_dispatches_if_one_per_slab": run["slab_occurrences"],
                       "whole_key_b337_upload_bytes": whole, "fixed_slab_b338_upload_bytes": fixed["upload_bytes"],
                       "saved_vs_whole_key_bytes": whole-upload, "saved_vs_fixed_slab_bytes": fixed["upload_bytes"]-upload,
                       "outside_key_payload_cap": prior["public_trace_results"][label]["outside_key_cap"]}
    threshold = prior["primary_max_upload_bytes_at_five_percent_gain"]
    stock = rows[b182.STOCK]
    passed = stock["modeled_upload_bytes"] <= threshold and all(
        case["peak_live_key_bytes"] <= prior["key_payload_cap"] and case["saved_vs_whole_key_bytes"] >= 0
        for case in rows.values())
    return {"schema": "mollu/batch-339/prune-batch-slabs/v1", "prune_public_revision": b337.PIN,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in (SPEC, Path(__file__), b338.ARCHIVE)},
            "held_and_active_cap_bytes": prior["key_payload_cap"], "slab_bytes": b338.SLAB,
            "primary_max_upload_bytes_at_five_percent_gain": threshold, "primary_material_upload_gate_passed": passed,
            "contract": "resident hits first; 191 persistent slots plus one charged scratch; nearest next gadget at exit",
            "trace_results": rows, "tiny_exhaustive_batch": exact_batch_oracle(),
            "exact_permuted_gadget": exact_permuted_arithmetic()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(result == ARCHIVE.read_text(), "B339 exact replay differs")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
