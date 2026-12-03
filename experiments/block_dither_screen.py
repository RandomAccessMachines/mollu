"""Public blockwise dither for the B192 continuous gain screen."""

from fractions import Fraction
import json
from math import factorial
from random import Random

from experiments.periodic_state_screen import QK_FIXTURE, VALUE_FIXTURE, digest, gap_data, nearest, read
from experiments.smooth_affine_gain_screen import (
    B166, FEATURE_GATE, GAIN_GATE, SHORT_WEIGHT, bound_data, coarse_cells, safe_feature_bound,
)


B192 = "benchmarks/batch-192-smooth-affine-gain.json"
SOURCES = (B166, QK_FIXTURE, VALUE_FIXTURE, B192, "experiments/periodic_state_screen.py",
           "experiments/smooth_affine_gain_screen.py", "experiments/block_dither_screen.py",
           "experiments/quantized/stories_aligned_torus_test.go",
           "experiments/quantized/stories_module_sign_return_test.go",
           "experiments/quantized/stories_packed_gain_slots_test.go",
           "research/batches/195-block-dither-spec.md")


def quantize(a, step):
    return step * nearest(Fraction(a, step))


def uniform_law_checks():
    tests = 0
    for step in (2, 4, 8, 16, 32, 64):
        uniform = {Fraction(1 - step + 2 * i, 2) for i in range(step)}
        for a in range(-step, step):
            residuals = set()
            for u in uniform:
                assert quantize(u, step) == 0
                residuals.add(quantize(a + u, step) - a - u)
                tests += 1
            assert residuals == uniform

    seed = 195
    rng = Random(seed)
    selected_empty = 0
    for _ in range(32):
        step = 1 << rng.randrange(1, 17)
        body = rng.randrange(-(1 << 34), 1 << 34)
        blocks = [[0, *(rng.randrange(-(1 << 34), 1 << 34) for _ in range(3))]
                  for _ in range(SHORT_WEIGHT)]
        choice = [rng.randrange(4) for _ in blocks]
        dither = [Fraction(1 - step + 2 * rng.randrange(step), 2) for _ in blocks]
        atoms = [row[i] for row, i in zip(blocks, choice, strict=True)]
        rb = quantize(body - sum(dither), step)
        switched = [quantize(x + u, step) for x, u in zip(atoms, dither, strict=True)]
        body_error = rb - body + sum(dither)
        local_errors = [v - x - u for x, u, v in zip(atoms, dither, switched, strict=True)]
        assert abs(body_error) <= step // 2 and all(abs(e) < step // 2 for e in local_errors)
        assert rb + sum(switched) - body - sum(atoms) == body_error + sum(local_errors)
        assert all(v == 0 for i, v in zip(choice, switched, strict=True) if i == 0)
        selected_empty += choice.count(0)
    return {"uniform_law_points_checked": tests, "affine_phase_seed": seed, "affine_phase_trials": 32,
            "implicit_empty_choices_tested": selected_empty}


def complete_tail(blocks, lanes):
    # e^0.7 > 2 from the first four nonzero Taylor terms.
    assert sum(Fraction(7, 10)**i / factorial(i) for i in range(4)) > 2
    exponent = Fraction(6 * 37**2, blocks)
    assert 2 * lanes * (1 << 40) < 1 << 50 and exponent > 50 * Fraction(7, 10)
    for n in range(1, 64):
        assert (2*n+1)*(2*n) >= 6*n
    return {"blocks": blocks, "lanes_including_warmup": lanes, "tail_exponent_at_37_cells": str(exponent),
            "maximum_residual_cells_including_body": "75/2", "failure_probability_upper": "1/1099511627776"}


def compare(gaps, rows, q):
    _, affine_error = bound_data(q)
    old = read(B192)
    reference = next(v for v in old["screen"] if v["full_turn_cells"] == 65536 and v["Taylor_order"] == 2)
    counts = reference["pricing"]
    options = []
    for order in (1, 2):
        for cells in (16384, 32768, 65536, 131072):
            delta = Fraction(75, 2) * 64 / cells
            remainder = delta**2 / 20 if order == 1 else delta**3 / 48
            gain = affine_error / 4 + remainder
            features, witness = safe_feature_bound(gaps, rows, gain)
            support = coarse_cells(gaps, cells, affine_error + delta)
            options.append({"Taylor_order": order, "full_turn_cells": cells, "residue_gap_bound": str(delta),
                            "gain_bound": str(gain), "weighted_feature_bound": str(features),
                            "worst_bounded_feature": witness, **support,
                            "passes_all_clear_gates": gain <= GAIN_GATE and features <= FEATURE_GATE and
                            support["occupied_antipodal_pairs"] == 0,
                            "modeled_pinned_extended_interior_calls": counts["pinned_extended_interior_external_products_all_lanes"]
                            * cells // 65536})
    return {"options": options, "unchanged_seeded_late_return_price": old["separate_late_residue_value_fold_price"],
            "archived_b168_complete_serialized_key_bytes": counts["B168_complete_serialized_budget_bytes"],
            "directly_issued_selector_cost_unchanged": True}


def adjacent_dither_constraints(indices, degree):
    # A three-term block is exactly two signed adjacent equalities.
    edges = {}
    for slot in indices:
        for block in range(SHORT_WEIGHT):
            for i in (3 * block, 3 * block + 1):
                left, right = slot - i - 1, slot - i
                assert right == left + 1
                sign = -1 if left < 0 and right >= 0 else 1
                edges.setdefault(left % degree, (sign, slot, i))
                assert edges[left % degree][0] == sign
    return edges


def check_reuse(indices, degree):
    edges = adjacent_dither_constraints(indices, degree)
    groups = [-1] * degree
    if len(edges) == degree:
        lengths = [degree]
        groups = [0] * degree
        assert list(k for k, (sign, _, _) in edges.items() if sign < 0) == [degree-1]
    else:
        missing = next(k for k in range(degree) if k not in edges)
        lengths = []
        component, count = 0, 0
        for step in range(1, degree+1):
            j = (missing + step) % degree
            groups[j] = component
            count += 1
            if j not in edges:
                lengths.append(count)
                component, count = component + 1, 0
        assert sum(lengths) == degree
    touched = [len({groups[(j-i) % degree] for i in range(0, 3 * SHORT_WEIGHT, 3)}) for j in indices]
    return {"positions": len(indices), "distinct_adjacent_constraints": len(edges),
            "component_size_histogram": {n: lengths.count(n) for n in sorted(set(lengths))},
            "full_negative_cycle": len(edges) == degree,
            "signed_wrap_example": edges.get(degree-1), "max_component_sources_per_position": max(touched)}


def check_shared_layout():
    labels = []
    for ordinal in range(128):
        address = sum(((ordinal >> d) & 1) * 3**d for d in range(7))
        if 16 * address + 14 >= 16384:
            break
        labels.append(address)
    degree, retained = 1024, 256
    positions = [labels[:min(len(labels), retained - first)] for first in range(0, retained, len(labels))]
    groups = [check_reuse(indices, degree) for indices in positions]
    assert [r["positions"] for r in groups] == [112, 112, 32]
    # Same phase shift mod 3 gives a common partition on unwrapped
    # coordinates. Limit the union's span so reduction introduces
    # no repeated coefficient with a different sign.
    cohorts = []
    for indices in positions:
        partition = []
        for residue in range(3):
            remaining = [j for j in indices if j % 3 == residue]
            while remaining:
                group = [j for j in remaining if j - remaining[0] <= degree - 3*SHORT_WEIGHT]
                remaining = remaining[len(group):]
                info = check_reuse(group, degree)
                assert info["max_component_sources_per_position"] == SHORT_WEIGHT
                partition.append({"positions": len(group), "range": [group[0], group[-1]],
                                  "residue_mod_3": residue, "independent_blocks_per_position": SHORT_WEIGHT})
        assert sum(c["positions"] for c in partition) == len(indices)
        cohorts.append(partition)
    return {"original_masks": groups, "sufficient_shared_cohorts": cohorts,
            "cohort_count": sum(map(len, cohorts))}


def main():
    f, values, profile, old = map(read, (QK_FIXTURE, VALUE_FIXTURE, B166, B192))
    gaps = gap_data([*f["pairs"], f["warmup"]], profile["phase_profile"])
    rows = [*values["pairs"], values["warmup"]]
    result = {"schema": "mollu/batch-195/block-dither/v1", "exact_phase": uniform_law_checks(),
              "tail": complete_tail(SHORT_WEIGHT, len(gaps)), "screen": compare(gaps, rows, old["protected_phase_basis"][0]),
              "shared_coefficient_dither": check_shared_layout(),
              "source_sha256": {name: digest(name) for name in SOURCES}}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
