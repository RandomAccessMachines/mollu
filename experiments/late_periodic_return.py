"""Reproduce the small-base, late-gather screening result in exact arithmetic."""

from fractions import Fraction
from hashlib import sha256
from itertools import count, product
import json
from math import isqrt, prod
from statistics import median

from experiments.compact_periodic_gain_screen import (
    GAIN_ERROR,
    ROOT,
    SOURCE_DEGREE,
    bit_reverse,
    center,
    compatible_primes,
    gain_bounds,
    groups_for,
    key_coeff_bytes,
    read_json,
    round_out,
)


BASIS = "batch-166-projected-full-raw.json"
BUDGET = "batch-168-shared-weighted-comparison-raw.json"
PROJECTED = "batch-178-module-sign-raw.json"
WITNESSES = "batch-173-guarded-coordinates.json"
PACKET = "batch-154-projection-fixture.json"
WEIGHT = 32
WIDE_STEP = 2 * SOURCE_DEGREE


def first_transport_prime():
    for k in count((1 << 26) // WIDE_STEP):
        q = WIDE_STEP * k + 1
        if all(q % d for d in range(3, isqrt(q) + 1, 2)):
            return q


def nearest(x, q):
    return (2 * x + q) // (2 * q)


def transport_screen(q, p, phase, words, packet):
    assert p % WIDE_STEP == 1

    def transport(word):
        old = center(phase["k"] * word, phase["q0"])
        return center(nearest(q * old, phase["q0"]), q)

    residues = list(map(transport, words))
    intervals = list(map(gain_bounds, words))
    difference = (
        intervals[1][0] - intervals[0][1],
        intervals[1][1] - intervals[0][0],
    )
    assert difference[0] > 2 * GAIN_ERROR
    assert residues[0] < residues[1]
    carry_extent = WEIGHT // 2
    lifted = [q * carry + r for carry in range(-carry_extent, carry_extent + 1) for r in residues]
    assert lifted == sorted(set(lifted))
    for value in lifted:
        part, remaining = divmod(value, WEIGHT + 1)
        assert all(center(v, q) == v for v in (part, part + bool(remaining)))
    depth = (len(lifted) - 2).bit_length()
    assert depth == 7

    inputs = [word for row in (packet["warmup"], *packet["pairs"]) for word in row["new_gap_f40"]]
    ideal_gap_error = max(abs(Fraction(64 * transport(word), q) - Fraction(word, 1 << 40)) for word in inputs)
    input_rounding = Fraction(WEIGHT + 1, 2 * q)
    # Each row receives all three projected residue classes in one digit.
    mask_terms = SOURCE_DEGREE * len(groups_for(len(packet["pairs"])))
    row_error = Fraction(mask_terms * (q - 1) * 20, 2 * p * q)
    lowering_rounding = Fraction(WEIGHT + 1, 2 * q)
    source_budget = Fraction(1, 1 << 20)
    total_turn_error = source_budget + input_rounding + row_error + lowering_rounding
    assert 64 * total_turn_error < Fraction(1, 1 << 13)
    return depth, {
        "transport_prime": q,
        "low_auxiliary_prime": p,
        "source_modulus": phase["q0"],
        "witness_f40_words": words,
        "rounded_witness_residues": residues,
        "stationary_gain_separation_outward_f52": round_out(difference, 1 << 52),
        "lift_representatives": len(lifted),
        "minimum_degree_ordinary_scalar": len(lifted) - 1,
        "minimum_depth_ordinary_scalar": depth,
        "ideal_phase_words_checked": len(inputs),
        "largest_ideal_round_gap_error": str(ideal_gap_error),
        "source_budget_turns": str(source_budget),
        "component_rounding_turns": str(input_rounding),
        "packed_mask_terms_per_output_coefficient": mask_terms,
        "projected_row_error_turns": str(row_error),
        "receiver_lowering_turns": str(lowering_rounding),
        "conditional_total_low_gap_error": str(64 * total_turn_error),
    }


def ntt_floors(degree, q, depth, max_bits):
    floor = 1 << max_bits
    available = [p for p in compatible_primes(degree, depth + 8) if p != q]
    first_wide = next(p for p in available if p % WIDE_STEP == 1)
    levels = []
    for gather_rescale, cts_rescales in product((0, 1), range(4)):
        cap = 1 + gather_rescale + depth + cts_rescales
        extra = available[:cap + 1]
        if first_wide not in extra:
            extra[-1] = first_wide
        joint = q * prod(extra)
        levels.append({
            "gather_rescale": gather_rescale,
            "cts_rescales": cts_rescales,
            "top_q_cap": cap,
            "positive_extra_primes_with_one_p": extra,
            "first_eligible_wide_value_prime": first_wide,
            "exact_joint_prime_product": joint,
            "joint_product_bit_length": joint.bit_length(),
            "within_representative_screen": joint <= floor,
        })
    return levels


def gather_layout(degree, replicas):
    slots = degree // 2
    selected = [{}, {}]
    desired = {}
    job = 0
    for group, labels in enumerate(groups_for(32)):
        for label in labels:
            half, coefficient = divmod((degree // 1024) * label + group, slots)
            source = bit_reverse(coefficient, slots.bit_length() - 1)
            token, head = divmod(job, 8)
            for replica in range(replicas):
                output = token + 32 * head + 256 * replica
                assert output not in desired
                desired[output] = job + 1
                rotation = (source - output) % slots
                selected[half].setdefault(rotation, []).append((source, output, job + 1))
            job += 1
    found = {}
    for half in selected:
        for k, entries in half.items():
            for source, output, value in entries:
                assert (output + k) % slots == source and output not in found
                found[output] = value
    assert job == 256 and desired == found and len(found) == 256 * replicas
    return [set(layer) for layer in selected]


def gather_schedule(degree, replicas, depth, budget):
    halves = gather_layout(degree, replicas)
    splits = [1 << s for s in range((degree // 2).bit_length())]

    def search(offsets):
        for split in splits:
            babies = {k % split for k in offsets} - {0}
            giants = {k // split * split for k in offsets} - {0}
            yield split, babies | giants, len(babies) + len(giants)

    candidates = [
        (len(left[1] | right[1]), left[2] + right[2], left[0], right[0], sorted(left[1] | right[1]))
        for left, right in product(*(search(layer) for layer in halves))
    ]
    key_count, occurrences, left, right, keys = min(candidates)
    after, before = 2, 2 + depth
    late = key_count * key_coeff_bytes(degree, after, after + 1)
    return {
        "replicas": replicas,
        "direct_key_count": len(set.union(*halves) - {0}),
        "power_of_two_split_pairs_checked": len(candidates),
        "bsgs_key_count": key_count,
        "bsgs_rotation_occurrences": occurrences,
        "chosen_splits": [left, right],
        "effective_direct_offsets": keys,
        "early_q_cap": before,
        "early_coefficient_bytes_for_same_map": key_count * key_coeff_bytes(degree, before, before + 1),
        "late_q_cap": after,
        "late_singleton_coefficients_bytes": late,
        "late_singleton_exceeds_complete_bank_alone": late > budget,
    }


def canonical_cts_cost(degree, depth, ingress, budget):
    slots = degree // 2
    lower = next(k for k in count() if (k + 1) * (k + 2) // 2 >= slots)
    standard = min(step + slots // step - 2 for step in (1 << k for k in range(slots.bit_length())))
    caps = []
    for gather in (0, 1):
        level = depth + 1 + gather + 1
        expanded = lower * key_coeff_bytes(degree, level, 1)
        caps.append({
            "gather_rescale": gather,
            "top_q_cap": level,
            "minimum_one_row_expanded_bytes": expanded,
            "minimum_one_row_one_stored_polynomial_bytes": expanded // 2,
            "minimum_one_row_one_stored_polynomial_bytes_plus_ingress": expanded // 2 + ingress,
            "exceeds_budget_even_before_ingress_and_with_one_stored_polynomial": expanded // 2 > budget,
        })
    return {"slots": slots, "whole_transform_support_from_one_coordinate": slots,
            "minimum_two_direct_step_nonidentity_offsets": lower,
            "best_native_power_of_two_split_offsets": standard, "storage": caps}


def run():
    compact, base, paid, packet, witness = map(read_json, (PROJECTED, BASIS, BUDGET, PACKET, WITNESSES))
    inputs = witness["independent_gain_witness"]["inputs"]
    words = [x["f40"] for x in inputs]
    for x in inputs:
        query, previous, current = x["operands"]
        assert sum(a * (b - c) for a, b, c in zip(query, previous, current, strict=True)) == x["f40"]
    phase = base["phase_profile"]
    assert base["sparse_weight"] == WEIGHT and compact["q_source"] == phase["q0"]
    assert base["fixture_sha256"] == paid["fixture_sha256"] == compact["fixture_sha256"]
    incumbent = [next(arm for arm in draw if arm["arm"] == "shared_weighted") for draw in paid["draws"]]
    banks = {arm["key_bank"]["bytes"] for arm in incumbent}
    assert len(banks) == 1
    budget = banks.pop()
    source_names = {"bgv_relin", "low_dense_to_sparse_q0", "bgv_trace_0", "bgv_trace_1"}
    costs = [sum(row["bytes"] for row in draw["published_material"] if row["name"] in source_names)
             for draw in base["draws"]]
    assert len(set(costs)) == 1
    ingress = costs[0]
    q = first_transport_prime()
    depth, transport = transport_screen(q, compact["aux_p"], phase, words, packet)
    profiles = []
    for degree, category in ((4096, 106), (8192, 214)):
        cts = canonical_cts_cost(degree, depth, ingress, budget)
        profiles.append({
            "compact_degree": degree,
            "representative_qp_bits": category,
            "modulus_floors": ntt_floors(degree, q, depth, category),
            "late_gather_variants": [gather_schedule(degree, n, depth, budget) for n in (1, degree // 512)],
            "single_stage_canonical_cts": cts,
            "sixteen_low_qp_rows_coefficient_bytes": key_coeff_bytes(degree, 0, 16),
            "one_high_forward_row_coefficient_bytes_at_q10": key_coeff_bytes(degree, 10, 1),
        })
    assert not any(x["within_representative_screen"] for x in profiles[0]["modulus_floors"])
    assert all(not x["within_representative_screen"] for x in profiles[1]["modulus_floors"] if x["cts_rescales"] > 1)
    assert all(x["exceeds_budget_even_before_ingress_and_with_one_stored_polynomial"]
               for x in profiles[1]["single_stage_canonical_cts"]["storage"])
    names = [f"benchmarks/{n}" for n in (PROJECTED, BASIS, BUDGET, PACKET, WITNESSES)]
    names.extend(("experiments/late_periodic_return.py", "experiments/compact_periodic_gain_screen.py"))
    return {
        "schema": "mollu/batch-185/late-periodic-return-screen/v1",
        "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in names},
        "source_ingress_actual_serialized_bytes": ingress,
        "b168_complete_actual_serialized_key_bytes": budget,
        "b168_complete_diagnostic_median_cpu_ns": int(median(arm["packet"]["online_process_cpu_ns"] for arm in incumbent)),
        "transport_and_lift": transport,
        "candidate_degrees": profiles,
        "native_admission": False,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
