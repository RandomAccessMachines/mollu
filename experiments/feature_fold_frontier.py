"""Exact switch and key budgets for the B249 replicated feature sum."""

import argparse
from collections import Counter, deque
from hashlib import sha256
from itertools import combinations
import json
from math import prod
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/252-feature-fold-frontier-spec.md"
RAW = BENCH / "batch-249-ckks-rms-energy-raw.json"
REPLAY = BENCH / "batch-249-ckks-rms-energy-replay.json"
NATIVE = ROOT / "experiments/quantized/stories_b249_ckks_rms_energy_test.go"
ARCHIVE = BENCH / "batch-252-feature-fold-frontier.json"

LANES, FEATURES, HEADS = 32, 64, 4
SLOTS = LANES * FEATURES * HEADS
EXPONENTS = tuple(range(FEATURES.bit_length() - 1))
ALLOWED_FEATURE_SHIFTS = tuple(1 << p for p in EXPONENTS)
TARGET_COUNTS = (63, 14, 9, 8, 7, 6)
BASELINE_SHA = "f031ce62c2ad473c5ff7e8e60862bb5946d79a824640f8b0d9e43b0385fae3e8"


def product_ceiling(switches, keys):
    """Most offsets permitted with at most keys active shift types."""
    active = min(keys, switches)
    if not active:
        return 1
    each, extra = divmod(switches, active)
    return (each + 1)**(active - extra) * (each + 2)**extra


def exhaustive_ceiling(switches, keys):
    products = [1]
    for active in range(1, min(switches, keys) + 1):
        for cuts in combinations(range(1, switches), active - 1):
            ends = (0, *cuts, switches)
            products.append(prod(b - a + 1 for a, b in zip(ends, ends[1:])))
    return max(products)


def composed_binary_steps(retained):
    """Shortest nonnegative decompositions of the Algorithm 3 steps."""
    choices = {0: ()}
    for target in range(1, ALLOWED_FEATURE_SHIFTS[-1] + 1):
        choices[target] = min((choices[target - shift] + (shift,) for shift in retained if shift <= target),
                              key=lambda terms: (len(terms), terms))
    cyclic_distance = {0: 0}
    pending = deque([0])
    while pending:
        offset = pending.popleft()
        for shift in retained:
            new = (offset + shift) % FEATURES
            if new not in cyclic_distance:
                cyclic_distance[new] = cyclic_distance[offset] + 1
                pending.append(new)
    require(all(len(choices[step]) == cyclic_distance[step] for step in ALLOWED_FEATURE_SHIFTS),
            "cyclic wrap gives a shorter prior rotation composition")
    return [choices[step] for step in ALLOWED_FEATURE_SHIFTS]


def best_prior_composition(keys):
    plans = []
    for tail in combinations(ALLOWED_FEATURE_SHIFTS[1:], keys - 1):
        retained = (1, *tail)
        steps = composed_binary_steps(retained)
        plans.append((sum(map(len, steps)), retained, steps))
    return min(plans), len(plans)


def balanced_radices(keys):
    base_bits, extra = divmod(len(EXPONENTS), keys)
    return [1 << base_bits] * (keys - extra) + [1 << (base_bits + 1)] * extra


def rotate(values, shift):
    return values[shift:] + values[:shift]


def add(values, other):
    return [value + rhs for value, rhs in zip(values, other, strict=True)]


def radix_fold(values, radices, stride):
    prefix = 1
    for radix in radices:
        shifted, accumulator = values, values
        for _ in range(radix - 1):
            shifted = rotate(shifted, prefix * stride)
            accumulator = add(accumulator, shifted)
        values = accumulator
        prefix *= radix
    return values


def composed_fold(values, steps, stride):
    for shifts in steps:
        shifted = values
        for step in shifts:
            shifted = rotate(shifted, step * stride)
        values = add(values, shifted)
    return values


def logical_sources(slot, weights):
    sources = Counter()
    for feature_offset, weight in enumerate(weights):
        origin = (slot + LANES * feature_offset) % SLOTS
        sources[origin % (LANES * FEATURES)] += weight
    return sources


def check_slot_contract(radices, steps):
    # A delta at feature zero under positive left rotations indexes negative
    # offsets. Reverse the cyclic index to recover source multiplicities.
    unit = [1] + [0] * (FEATURES - 1)
    output = radix_fold(unit, radices, 1)
    require(output == composed_fold(unit, steps, 1) == [1] * FEATURES, "exact symbolic feature multiplicities")
    weights = [output[-index % FEATURES] for index in range(FEATURES)]
    for slot in range(SLOTS):
        expected = Counter(slot % LANES + feature * LANES for feature in range(FEATURES))
        require(logical_sources(slot, weights) == expected, "exact physical query/feature sources at every slot")

    def fixture(query, feature):
        return ((13 * query + 17 * feature)**2 % 211) - 105

    source = [fixture(slot % LANES, slot // LANES % FEATURES) for slot in range(SLOTS)]
    sums = [sum(fixture(query, feature) for feature in range(FEATURES)) for query in range(LANES)]
    goal = [sums[slot % LANES] for slot in range(SLOTS)]
    require(radix_fold(source, radices, LANES) == composed_fold(source, steps, LANES) == goal,
            "signed integer fold differs at a physical slot")
    return {"verified_physical_slots": SLOTS, "last_slot": SLOTS - 1,
            "last_slot_plus_one_feature": (SLOTS - 1 + LANES) % SLOTS,
            "signed_sums_sha256": sha256(json.dumps(sums, separators=(",", ":")).encode()).hexdigest()}


def baseline():
    raw = strict_json(RAW.read_bytes())
    replay = strict_json(REPLAY.read_bytes())
    require(file_sha256(RAW) == replay["raw_sha256"] == BASELINE_SHA and raw["passed"] and replay["passed"],
            "pinned native B249 receipt")
    require(raw["ring_degree"] == SLOTS * 2 and raw["slots"] == SLOTS and len(raw["draws"]) == 2
            and raw["q"] == [36028797017456641, 9007199253921793] and raw["p"] == [9007199252840449],
            "B249 ordered bases, layout and independent draws")
    n = raw["ring_degree"]
    q, p = raw["q"], raw["p"]
    banks, packet_costs = [], []
    for draw in raw["draws"]:
        require(draw["passed"], "B249 native accuracy not admitted")
        keys = draw["evaluation_keys"]
        high, low = keys[:4], keys[4:]
        require([row["galois_element"] for row in high] == [0, pow(5, 2048, 2*n), pow(5, 4096, 2*n), 2*n-1]
                and [row["uses"] for row in high] == [2, 1, 1, 1]
                and [row["galois_element"] for row in low] == [pow(5, step * LANES, 2*n) for step in ALLOWED_FEATURE_SHIFTS]
                and all(row["uses"] == 1 for row in low)
                and len({row["seeded_wire"]["sha256"] for row in keys}) == 10,
                "actual per-consumer key closure")
        for row in keys:
            level = row["q_level"]
            wire = row["seeded_wire"]
            limbs = q[:level + 1] + p
            require(level in (0, 1) and level == int(row in high) and row["p_level"] == 0
                    and row["rows"] == level + 1
                    and wire["native_coefficient_bytes"] == row["rows"] * n * len(limbs) * 8
                    and wire["tight_coefficient_bytes"] == row["rows"] * n * sum(x.bit_length() for x in limbs) // 8
                    and row["expanded_coefficient_bytes"] == 2 * wire["native_coefficient_bytes"],
                    "actual cap and singleton shape")
        packets = draw["request"] + [draw["residual_frame"], draw["energy_frame"]]
        packet_costs.append({
            "native": sum(row["native_bytes"] for row in packets),
            "tight": sum(row["tight_with_native_headers_bytes"] for row in packets),
        })
        banks.append(keys)
    require(packet_costs[0] == packet_costs[1], "matching B249 recurrent packet costs")
    return raw, banks, packet_costs[0]


def inventory(banks, retained, recurrent):
    shifts = [step * LANES for step in retained]
    names = {f"rotate_{shift}" for shift in shifts}
    selections, costs = [], []
    for bank in banks:
        selected = bank[:4] + [row for row in bank[4:] if row["seeded_wire"]["name"] in names]
        require(len(selected) == 4 + len(names), "missing compatible native key")
        wires = [row["seeded_wire"] for row in selected]
        selections.append([wire["sha256"] for wire in wires])
        native = sum(wire["native_bytes"] for wire in wires)
        tight = sum(wire["tight_with_native_headers_bytes"] for wire in wires)
        costs.append({"seeded_key_native_bytes": native, "seeded_key_tight_bytes_with_headers": tight,
                      "expanded_key_coefficient_bytes": sum(row["expanded_coefficient_bytes"] for row in selected),
                      "expanded_key_serialized_bytes": sum(row["expanded_native_bytes"] for row in selected),
                      "first_packet_native_bytes": recurrent["native"] + native,
                      "first_packet_tight_bytes_with_headers": recurrent["tight"] + tight})
    require(costs[0] == costs[1], "same shape across the two actual banks")
    return {**costs[0], "selected_slot_shifts": shifts, "selected_key_hashes_by_b249_draw": selections}


def run():
    raw, banks, recurrent = baseline()
    rows = []
    for keys, expected in enumerate(TARGET_COUNTS, start=1):
        minimum = next(m for m in range(FEATURES) if product_ceiling(m, keys) >= FEATURES)
        require(all(product_ceiling(m, keys) == exhaustive_ceiling(m, keys) for m in range(minimum+1)),
                "balanced support ceiling and exhaustive count disagree")
        require(minimum == expected, "frozen switch-count hypothesis fails")
        radices = balanced_radices(keys)
        retained = tuple(prod(radices[:i]) for i in range(keys))
        call_counts = [r-1 for r in radices]
        require(prod(radices) == FEATURES and sum(call_counts) == minimum, "attaining radix counts")
        (prior_count, prior_keys, prior_steps), subsets = best_prior_composition(keys)
        require((prior_count, prior_keys) == (minimum, retained), "optimized prior strategy differs from frontier")
        prior_uses = Counter(step for terms in prior_steps for step in terms)
        require([prior_uses[step] for step in retained] == call_counts, "prior per-key reuse differs")
        stride = [step * LANES for step in retained]
        checks = check_slot_contract(radices, prior_steps)
        record = inventory(banks, retained, recurrent)
        require(stride == record["selected_slot_shifts"], "slot/key correspondence")
        rows.append({"distinct_feature_keys": keys, "minimum_feature_switches": minimum,
                     "predecessor_max_dependence": product_ceiling(minimum-1, keys),
                     "winning_budget_max_dependence": product_ceiling(minimum, keys),
                     "feature_radices": radices, "per_key_switches": call_counts,
                     "radix_feature_additions": minimum, "prior_composed_binary_additions": len(EXPONENTS),
                     "prior_subset_count": subsets, "prior_primitive_steps_in_feature_units": prior_steps,
                     "modeled_unhoisted_low_limb_transforms": 7*minimum, "whole_evaluator_key_switch_calls": minimum + 5,
                     "layout_checks": checks, "key_and_packet_costs": record})
    require(rows[-1]["key_and_packet_costs"]["first_packet_native_bytes"] == 7080902,
            "six-key row must reproduce the B249 native first packet")
    return {"schema": "mollu/batch-252/feature-fold-frontier/v1",
            "source_sha256": {str(path.relative_to(ROOT)): file_sha256(path) for path in (SPEC, RAW, REPLAY, NATIVE, Path(__file__))},
            "lanes": LANES, "features": FEATURES, "replicated_head_blocks": HEADS, "physical_slots": SLOTS,
            "ring_degree": raw["ring_degree"], "q": raw["q"], "p": raw["p"], "recurrent_packet_bytes": recurrent,
            "frontier": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    encoded = json.dumps(run(), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.verify:
        require(encoded == ARCHIVE.read_text(), "deterministic B252 receipt differs")
        print("B252 exact shift frontier, prior comparator and B249 bank costs match")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
