"""Exhaustive budget tradeoffs for the fixed-basis Trace coefficient model."""

import argparse
import json
import math
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from experiments.rns_joint import pair_partitions


def size(layout, q):
    return sum(math.prod(q[i] for i in group) - 1 for group in layout)


def catalog(q, primes):
    p = math.prod(primes)
    count = Counter()
    best = {}
    for layout in pair_partitions(q, p // 4):
        rows = len(layout)
        count[rows] += 1
        key = (size(layout, q), layout)
        if rows not in best or key < best[rows]:
            best[rows] = key
    return best, count


def recurrence(scaled_bounds):
    bound = 0
    for current in scaled_bounds:
        bound = 2 * bound + current
    return bound


def make_records(n, q, primes, rotation_ids):
    p = math.prod(primes)
    parts, counts = catalog(q, primes)
    limbs = len(q) + len(primes)
    options = {}
    for rows, (digit_size, groups) in sorted(parts.items()):
        options[rows] = {
            "groups": groups,
            "number_of_layouts": counts[rows],
            "digit_size_sum_minus_ones": digit_size,
            # Multiply the coefficient bound by 2 P for integer enumeration.
            "scaled_switch_bound": n * 20 * digit_size + p * (1 + n // 2),
            "limb_transforms": (rows + 2) * limbs,
            "gadget_product_coeff_multiplications": 2 * n * limbs * rows,
            "key_coeff_bytes": 2 * n * limbs * 8 * rows,
        }

    stages = len(rotation_ids)
    weights = [2**i for i in reversed(range(stages))]
    scratch = n * (6 * len(q) + 3 * limbs) * 8

    def plan(rows, stage_keys=False):
        choices = [options[r] for r in rows]
        scaled = [c["scaled_switch_bound"] for c in choices]
        bound = recurrence(scaled)
        if bound != sum(b * w for b, w in zip(scaled, weights, strict=True)):
            raise AssertionError("weighted bound disagrees with recurrence")
        key_bytes = sum(c["key_coeff_bytes"] for c in choices)
        record = {
            "rows": rows,
            "final_coeff_envelope": str(Fraction(bound, 2 * p)),
            "limb_transforms": sum(c["limb_transforms"] for c in choices),
            "gadget_product_coeff_multiplications": sum(c["gadget_product_coeff_multiplications"] for c in choices),
            "eager_key_coeff_bytes": key_bytes,
            "one_pass_key_coeff_read_bytes": key_bytes,
            "peak_single_stage_key_coeff_bytes": max(c["key_coeff_bytes"] for c in choices),
            "peak_reusable_coeff_scratch_bytes": scratch,
        }
        if stage_keys:
            record["planned_stage_key_ids"] = [
                f"g{gal}/q{len(q)-1}/p{'x'.join(map(str, primes))}/"
                + '-'.join('.'.join(map(str, g)) for g in c["groups"])
                for gal, c in zip(rotation_ids, choices, strict=True)
            ]
        return record

    return options, plan


def search(data):
    n, q = data["n"], data["q"]
    blocks = data["blocks"]
    block = blocks[0]
    native = next(a for a in block["arms"] if a["arm"] == "A")
    grouped = next(a for a in block["arms"] if a["arm"] == "E")
    rotations = [step["galois_element"] for step in grouped["steps"]]
    if len(rotations) != 7 or len(set(rotations)) != 7 or n != 32768 or data["slots"] != 128:
        raise ValueError("expected seven distinct full-ring Trace Galois elements")
    if [s["galois_element"] for s in native["steps"]] != rotations:
        raise ValueError("native control does not use the same schedule")
    ps = grouped["p"]
    if ps != [72057594038321153, 786433]:
        raise ValueError("unexpected frozen small auxiliary basis")
    options, plan = make_records(n, q, ps, rotations)
    if list(options) != [14, 15, 16, 17]:
        raise ValueError("unexpected exact digit catalog")
    scaled = {r: o["scaled_switch_bound"] for r, o in options.items()}
    # Every modeled additive cost depends only on the total row count at
    # fixed P, so retain the lowest error for each count after enumeration.
    lowest = {}
    num_assignments = 0
    for rows in product(options, repeat=len(rotations)):
        num_assignments += 1
        error = recurrence(scaled[r] for r in rows)
        total = sum(rows)
        if total not in lowest or (error, rows) < lowest[total]:
            lowest[total] = error, rows
    uniform = [plan((r,) * len(rotations)) for r in options]
    envelope = []
    minimum_error = None
    for total in sorted(lowest):
        error, rows = lowest[total]
        if minimum_error is None or error < minimum_error:
            envelope.append(plan(rows))
            minimum_error = error

    def error(record):
        return Fraction(record["final_coeff_envelope"])

    work = next(m["limb_transforms"] for m in uniform if m["rows"][0] == 15)
    mixed = min((m for m in envelope if m["limb_transforms"] <= work), key=error)
    same_work_uniform = min((m for m in uniform if m["limb_transforms"] <= work), key=error)
    if mixed["limb_transforms"] != work or error(mixed) >= error(same_work_uniform):
        raise ValueError("same-work comparison did not yield the frozen budget witness")
    target = (error(mixed) + error(same_work_uniform)) / 2
    best_mixed_for_error = min((m for m in envelope if error(m) <= target), key=lambda m: m["limb_transforms"])
    best_uniform_for_error = min((m for m in uniform if error(m) <= target), key=lambda m: m["limb_transforms"])
    other_p = []
    for factor in (17367041, 269221889):
        primes = [ps[0], factor]
        alt, alt_plan = make_records(n, q, primes, rotations)
        other_p.append({
            "p": primes,
            "minimum_bound_at_each_row_count": alt,
            "uniform_catalog": [
                alt_plan((r,) * len(rotations))
                for r in alt
            ],
        })
    greedy_groups = tuple(tuple(g["q_indices"]) for g in grouped["steps"][0]["groups"])
    if len(greedy_groups) != 14:
        raise ValueError("unexpected E group count")
    greedy_bound = n * 20 * size(greedy_groups, q) + math.prod(ps) * (1 + n // 2)
    e_uniform = next(x for x in uniform if x["rows"][0] == 14)
    return {
        "ring_degree": n,
        "slots": data["slots"],
        "q": q,
        "fixed_p": ps,
        "galois_sequence": rotations,
        "error_weights": [2**i for i in reversed(range(len(rotations)))],
        "minimum_bound_at_each_row_count": options,
        "num_stage_assignments": num_assignments,
        "fixed_basis_uniform_front": uniform,
        "fixed_basis_mixed_front": envelope,
        "optimal_uniform14_vs_greedy_E": {
            "uniform_14": plan(e_uniform["rows"], stage_keys=True),
            "greedy_E_groups": greedy_groups,
            "greedy_E_coeff_envelope": str(Fraction(127 * greedy_bound, 2 * math.prod(ps))),
            "identical_modeled_cost": True,
        },
        "fixed_work_witness": {
            "work_limb_transforms": work,
            "mixed": plan(mixed["rows"], stage_keys=True),
            "best_available_uniform": same_work_uniform,
        },
        "budget_boundary_witness": {
            "coefficient_budget_exact": str(target),
            "cheapest_mixed": plan(best_mixed_for_error["rows"], stage_keys=True),
            "cheapest_uniform": best_uniform_for_error,
        },
        "larger_p_uniform_sensitivity": other_p,
        "native_A_observation_outside_exact_catalog": {
            "p": native["p"],
            "galois_sequence": rotations,
            "limb_transforms": sum(s["limb_transforms"] for s in native["steps"]),
            "eager_key_coeff_bytes": native["trace_key_coefficient_bytes"],
            "final_observed_residual": native["steps"][-1]["accumulated_residual_coeff_max"],
            "sampled_projected_complex_error": native["suffix"]["abs_complex_application_error"],
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(search(json.loads(args.trace.read_text())), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
